---
name: scrapbook-to-efficient-html-css
description: >-
  Build efficient standalone HTML+CSS from a WebScrapBook scrapbook capture.
  Playwright walks constructed DOM (shadow roots), dumps getComputedStyle per node,
  dedupes identical styles at extract time. Use for scrapbook captures, WebScrapBook,
  flat HTML/CSS export, pr-- classes, or computed-style extraction.
---

# Scrapbook → Efficient HTML-CSS

## When to use

User has (or will create) a **WebScrapBook folder capture** and wants **standalone efficient HTML + CSS** that matches what the browser rendered.

## Capture (user step)

Install **WebScrapBook** for Chrome:

https://chromewebstore.google.com/detail/webscrapbook/oegnpmiddfljlloiklpkeelagaeejfai

- Capture tab as **Folder** (not single-file MHTML).
- Capture **after** the page is fully hydrated (tables, shadow components loaded).
- Set viewport to desired size before capture (e.g. 1440×900).

## Extract (agent step)

1. Confirm capture path (`index.html` + asset folder).
2. Install deps if needed:

```bash
pip install -r requirements.txt
playwright install chromium
```

3. Run extractor:

```bash
python3 scripts/extract_efficient_html_css.py \
  --source "<capture>/index.html" \
  --root body \
  --out "<output-dir>" \
  --title "<page title>"
```

For a sub-region: `--root "#table_wrapper"` (any CSS selector).

4. User opens `<output-dir>/index.html` and verifies visually against the capture.

## Rules

- **Do not** guess CSS or hand-rebuild components.
- **Do not** dedupe by original class name — only by identical full computed-style hash.
- **Do not** post-extract aggressive property stripping (breaks `display: none`, layout).
- Preserve original tags, `id`, and `class`; add `pr--*` only; CSS targets `.pr--*` only.
- Walk open shadow roots; inline shadow content (e.g. custom element SVGs).
- Skip tags: `script`, `style`, `template`, `link`, `meta`, `noscript`.
- Skip attrs: `data-scrapbook*`, `x-hip`, `x-io`.

## Abandoned approaches (do not use)

- Hand-authored semantic HTML/CSS rebuild
- Mechanical shadow flatten without per-node computed styles
- Curated property filters with automated "PASS" verification
- Post-extract dedupe after stripping "inert" computed values

## Reference

Full pipeline: `docs/pipeline.md` in this repo.
