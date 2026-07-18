#!/usr/bin/env python3
"""
Extract efficient standalone HTML+CSS from a WebScrapBook capture.

Content-addressed dedupe at extract time: identical getComputedStyle() blobs
share one pr--* class / one CSS rule.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

EXTRACT_JS = r"""
(rootSelector) => {
  const SKIP_TAGS = new Set(["script", "style", "template", "link", "meta", "noscript"]);
  const SKIP_ATTR = (n) =>
    n.startsWith("data-scrapbook") || n === "x-hip" || n === "x-io";

  const styleByHash = new Map();
  const usedClassNames = new Set();
  let styleCounter = 0;
  let nodeCount = 0;

  function slug(s) {
    return String(s || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 56);
  }

  function hintFor(el) {
    if (el.id) return el.id;
    const tag = el.tagName.toLowerCase();
    const role = el.getAttribute("role");
    if (role) return `${tag}-${role}`;
    if (el.classList && el.classList.length) {
      for (const c of el.classList) {
        if (c && !c.startsWith("pr--")) return c;
      }
    }
    if (tag === "th") {
      const label = el.textContent.replace(/\s+/g, " ").trim().split(" ")[0];
      if (label) return `head-${label}`;
    }
    if (tag === "td") {
      const idx = el.cellIndex;
      if (idx !== undefined && idx >= 0) return `cell-${idx}`;
    }
    if (tag === "tr") {
      if (el.closest("thead")) return "head-row";
      return "body-row";
    }
    if (el.classList && el.classList.contains("dt-paging-button")) {
      return `page-${slug(el.textContent.trim()) || "btn"}`;
    }
    if (tag === "a" && el.textContent.trim()) {
      return slug(el.textContent.trim().slice(0, 24));
    }
    if (tag === "hi-icon") {
      return `hi-icon-${el.getAttribute("kind") || "icon"}`;
    }
    return tag;
  }

  function styleDecls(el) {
    const cs = getComputedStyle(el);
    const parts = [];
    for (let i = 0; i < cs.length; i++) {
      const prop = cs[i];
      const val = cs.getPropertyValue(prop);
      if (val !== "") parts.push(`${prop}: ${val};`);
    }
    return parts.join("\n  ");
  }

  function hashStyle(text) {
    let h = 5381;
    for (let i = 0; i < text.length; i++) {
      h = ((h << 5) + h + text.charCodeAt(i)) >>> 0;
    }
    return h.toString(16).padStart(8, "0");
  }

  function allocStyleClass(el, cssText) {
    nodeCount += 1;
    const hash = hashStyle(cssText);
    const existing = styleByHash.get(hash);
    if (existing) return existing.class;

    styleCounter += 1;
    let hint = slug(hintFor(el) || el.tagName.toLowerCase());
    let candidate = hint ? `pr--${hint}` : "pr--node";
    if (candidate === "pr--") candidate = "pr--node";
    if (usedClassNames.has(candidate)) {
      candidate = `pr--s${String(styleCounter).padStart(4, "0")}`;
    }
    usedClassNames.add(candidate);
    styleByHash.set(hash, { class: candidate, css: cssText, hash, nodes: 1 });
    return candidate;
  }

  function noteReuse(cssText) {
    const hash = hashStyle(cssText);
    const entry = styleByHash.get(hash);
    if (entry) entry.nodes = (entry.nodes || 1) + 1;
  }

  function prClassFor(el) {
    const cssText = styleDecls(el);
    const hash = hashStyle(cssText);
    if (styleByHash.has(hash)) {
      nodeCount += 1;
      noteReuse(cssText);
      return styleByHash.get(hash).class;
    }
    return allocStyleClass(el, cssText);
  }

  function copyAttrs(from, to, prClass) {
    for (const attr of from.attributes) {
      if (SKIP_ATTR(attr.name)) continue;
      if (attr.name === "style") continue;
      if (attr.name === "class") continue;
      to.setAttribute(attr.name, attr.value);
    }
    const orig = from.getAttribute("class") || "";
    const merged = orig ? `${orig} ${prClass}` : prClass;
    to.setAttribute("class", merged.trim());
  }

  function appendExported(parent, exported) {
    if (exported == null) return;
    if (exported instanceof DocumentFragment) {
      while (exported.firstChild) parent.appendChild(exported.firstChild);
    } else if (exported instanceof Node) {
      parent.appendChild(exported);
    } else {
      parent.appendChild(document.createTextNode(String(exported)));
    }
  }

  function exportNode(node, slotHost) {
    if (node.nodeType === Node.TEXT_NODE) {
      const t = node.textContent;
      return t && /\S/.test(t) ? node.textContent : null;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return null;

    const el = node;
    const tag = el.tagName.toLowerCase();
    if (SKIP_TAGS.has(tag)) return null;

    if (tag === "slot" && slotHost) {
      const name = el.getAttribute("name") || "";
      const frag = document.createDocumentFragment();
      for (const child of slotHost.childNodes) {
        const slotAttr =
          child.nodeType === Node.ELEMENT_NODE ? child.getAttribute("slot") || "" : "";
        if ((name && slotAttr === name) || (!name && !slotAttr)) {
          appendExported(frag, exportNode(child, null));
        }
      }
      return frag.childNodes.length ? frag : null;
    }

    const prClass = prClassFor(el);

    const out = document.createElement(el.tagName);
    copyAttrs(el, out, prClass);

    if (el.shadowRoot) {
      for (const c of el.shadowRoot.childNodes) {
        appendExported(out, exportNode(c, el));
      }
    } else {
      for (const c of el.childNodes) {
        appendExported(out, exportNode(c, slotHost));
      }
    }

    return out;
  }

  const root = document.querySelector(rootSelector);
  if (!root) throw new Error(`Root not found: ${rootSelector}`);

  const rootTag = root.tagName.toLowerCase();
  const exportRoot = document.createElement(
    rootTag === "html" ? "html" : rootTag === "body" ? "body" : "div"
  );
  const prRoot = prClassFor(root);
  copyAttrs(root, exportRoot, prRoot);

  for (const child of root.childNodes) {
    appendExported(exportRoot, exportNode(child, null));
  }

  const cssBlocks = Array.from(styleByHash.values())
    .sort((a, b) => a.class.localeCompare(b.class))
    .map(({ class: cls, css }) => ({ class: cls, css }));

  const reuseGroups = Array.from(styleByHash.values())
    .filter((e) => e.nodes > 1)
    .sort((a, b) => b.nodes - a.nodes)
    .slice(0, 15)
    .map((e) => ({ class: e.class, nodes: e.nodes, hash: e.hash }));

  return {
    html: exportRoot.outerHTML,
    rootTag,
    cssBlocks,
    nodeCount,
    uniqueStyles: cssBlocks.length,
    reuseGroups,
  };
}
"""


def rel_url(from_dir: Path, to_file: Path) -> str:
    return Path(os.path.relpath(to_file.resolve(), from_dir.resolve())).as_posix()


def build_font_faces(assets_dir: Path, css_out_dir: Path) -> list[str]:
    lines: list[str] = []
    for path in sorted(assets_dir.glob("**/*")):
        if path.suffix.lower() not in {".woff", ".woff2", ".ttf", ".otf"}:
            continue
        family = path.stem.replace("-", " ").title()
        if family.lower() in ("regular", "light", "medium", "bold"):
            family = "Roboto"
        fmt = "woff2" if path.suffix.lower() == ".woff2" else "woff"
        if path.suffix.lower() in {".ttf", ".otf"}:
            fmt = path.suffix.lower().lstrip(".")
        weight = "400"
        lower = path.stem.lower()
        if "light" in lower:
            weight = "300"
        elif "medium" in lower:
            weight = "500"
        elif "bold" in lower:
            weight = "700"
        url = rel_url(css_out_dir, path)
        lines.extend(
            [
                "@font-face {",
                f'  font-family: "{family}";',
                f'  src: url("{url}") format("{fmt}");',
                f"  font-weight: {weight};",
                "  font-display: swap;",
                "}",
            ]
        )
    return lines


def build_css_header(assets_dir: Path | None, css_out_dir: Path) -> str:
    lines = [
        "/* Efficient HTML-CSS — content-addressed dedupe (one rule per unique computed style) */",
        "",
    ]
    if assets_dir and assets_dir.is_dir():
        fonts = build_font_faces(assets_dir, css_out_dir)
        if fonts:
            lines.extend(fonts)
            lines.append("")
    lines.extend(
        [
            "*, *::before, *::after { box-sizing: border-box; }",
            "",
        ]
    )
    return "\n".join(lines)


def build_css(blocks: list[dict], header: str) -> str:
    lines = [header.rstrip(), ""]
    for block in blocks:
        cls = block["class"]
        css = block["css"]
        lines.append(f".{cls} {{")
        lines.append(f"  {css}")
        lines.append("}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_html(inner: str, root_tag: str, title: str) -> str:
    head = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <link rel="stylesheet" href="styles.css" />
</head>
"""
    if root_tag == "body":
        return head + inner + "\n</html>\n"
    return head + f"<body>\n{inner}\n</body>\n</html>\n"


def parse_viewport(s: str) -> dict[str, int]:
    w, _, h = s.partition("x")
    return {"width": int(w), "height": int(h)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract efficient HTML+CSS from a WebScrapBook capture."
    )
    parser.add_argument(
        "--source",
        required=True,
        type=Path,
        help="Path to scrapbook index.html",
    )
    parser.add_argument(
        "--root",
        default="body",
        help="CSS selector for extract root (default: body)",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Output directory for index.html, styles.css, manifest.json",
    )
    parser.add_argument(
        "--title",
        default="Efficient HTML-CSS export",
        help="HTML document title",
    )
    parser.add_argument(
        "--viewport",
        default="1440x900",
        help="Chromium viewport WxH (default: 1440x900)",
    )
    parser.add_argument(
        "--wait-ms",
        type=int,
        default=5000,
        help="Ms to wait after load for hydration (default: 5000)",
    )
    parser.add_argument(
        "--wait-selector",
        default="body",
        help="Selector to wait for before extract (default: body)",
    )
    parser.add_argument(
        "--assets-dir",
        type=Path,
        default=None,
        help="Capture asset folder for @font-face (default: parent of --source)",
    )
    parser.add_argument(
        "--no-fonts",
        action="store_true",
        help="Skip auto @font-face from assets dir",
    )
    args = parser.parse_args()

    source = args.source.resolve()
    if not source.is_file():
        print(f"Missing source: {source}", file=sys.stderr)
        sys.exit(1)

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    assets_dir = args.assets_dir.resolve() if args.assets_dir else source.parent
    if args.no_fonts:
        assets_dir = None

    url = source.as_uri()
    viewport = parse_viewport(args.viewport)

    print(f"Extracting {args.root!r} from {source} …")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=viewport)
        page.goto(url, wait_until="load", timeout=180_000)
        page.wait_for_timeout(args.wait_ms)
        page.wait_for_selector(args.wait_selector, timeout=120_000)
        print("Page loaded, running extract …")
        result = page.evaluate(EXTRACT_JS, args.root)
        browser.close()

    header = build_css_header(assets_dir, out_dir)
    css = build_css(result["cssBlocks"], header)
    doc = build_html(result["html"], result.get("rootTag", "body"), args.title)

    (out_dir / "styles.css").write_text(css, encoding="utf-8")
    (out_dir / "index.html").write_text(doc, encoding="utf-8")

    node_count = result["nodeCount"]
    unique = result["uniqueStyles"]
    manifest = {
        "source": str(source),
        "rootSelector": args.root,
        "nodeCount": node_count,
        "uniqueStyles": unique,
        "cssRules": unique,
        "dedupeRatio": round(node_count / max(unique, 1), 2),
        "strategy": "content_addressed_at_extract",
        "viewport": args.viewport,
        "topReuseGroups": result.get("reuseGroups", []),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    css_mb = len(css) / 1024 / 1024
    html_mb = len(doc) / 1024 / 1024
    print(f"Wrote {out_dir / 'index.html'} ({html_mb:.2f} MB)")
    print(f"Wrote {out_dir / 'styles.css'} ({css_mb:.1f} MB)")
    print(f"Nodes styled: {node_count} → {unique} unique rules ({manifest['dedupeRatio']}× reuse)")


if __name__ == "__main__":
    main()
