# Pipeline — Scrapbook → Efficient HTML-CSS

Detailed documentation for the extraction pipeline. See [README.md](../README.md) for quick start.

## Overview

**Goal:** Reproduce what the browser actually rendered, without guessing CSS or hand-rebuilding components.

**Method:**

1. Load the scrapbook capture in Chromium (hydrated shadow DOM).
2. Walk the live constructed DOM (including open shadow roots).
3. Preserve original tags, `id`, and `class` attributes.
4. Add `pr--*` styling classes — CSS targets **`.pr--*` only**.
5. Copy **full `getComputedStyle()`** per node into CSS.
6. **Dedupe at extract time** by hashing identical computed-style blobs.

**Verification:** Open the export in a browser and compare to the scrapbook capture. Human eye is the source of truth.

---

## Capture with WebScrapBook

**Chrome extension:** [WebScrapBook](https://chromewebstore.google.com/detail/webscrapbook/oegnpmiddfljlloiklpkeelagaeejfai)

Save as **Folder** so `index.html` and assets (fonts, images) stay together.

---

## Pipeline diagram

```
capture/index.html     (WebScrapBook folder)
        │
        ▼
  Playwright Chromium  (viewport + hydration wait)
        │
        ▼
  EXTRACT_JS           (walk DOM + getComputedStyle + hash dedupe)
        │
        ├── index.html
        ├── styles.css
        └── manifest.json
```

---

## Extraction behavior

| Rule | Behavior |
|------|----------|
| **Shadow DOM** | Walk open `shadowRoot`, inline content |
| **Skip tags** | `script`, `style`, `template`, `link`, `meta`, `noscript` |
| **Preserve** | Original tag, `id`, `class` |
| **Add** | `pr--*` class (shared when computed style hash matches) |
| **Styles** | Full `getComputedStyle()`, every non-empty property |

### Content-addressed dedupe

1. Hash the full computed-style string for each node.
2. If hash seen → reuse existing `pr--*` class.
3. If new → allocate class (semantic hint when free, else `pr--s0001`).
4. Emit one CSS rule per unique hash.

Safe because merge requires **byte-identical** computed output — not guessed from class names.

---

## Design decisions

### Why `pr--*`?

- Original classes preserved but not used as CSS selectors.
- Avoids collision with scrapbook stylesheets.
- Marks styling as reconstructed computed values.

### Why not dedupe by class name?

Same class often has different computed styles (column width, thead vs tbody). Example: 16 `.dt-column-order` nodes → 11 unique bodies.

### Why standalone export?

Works without the scrapbook HTML, its JS, or its stylesheets — only exported DOM + `pr--` CSS (+ asset paths in DOM).

---

## Proven results (Navigate360 Staff Home)

| Scope | Nodes | Unique rules | CSS size |
|-------|-------|--------------|----------|
| `#table_wrapper` | 1,427 | 167 | ~5 MB |
| `body` (full page) | 2,556 | 791 | ~27 MB |

---

## Abandoned approaches

| Approach | Why rejected |
|----------|--------------|
| Hand-authored semantic rebuild | Guessed CSS |
| Shadow flatten + mechanical CSS | Wrong/truncated styles |
| Curated property filter + fake verification | False PASS |
| Post-extract aggressive dedupe | Stripped `display: none`, broke layout |

---

## CLI reference

```bash
python3 scripts/extract_efficient_html_css.py \
  --source "/path/to/capture/index.html" \
  --root body \
  --out "./output" \
  --title "Page title" \
  --viewport 1440x900 \
  --wait-ms 5000 \
  --assets-dir "/path/to/capture"
```
