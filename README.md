# Scrapbook → Efficient HTML-CSS

Turn a [WebScrapBook](https://github.com/danny0838/webscrapbook) capture into standalone, visually accurate **HTML + CSS** — with **content-addressed dedupe** so the stylesheet stays small.

Capture with WebScrapBook → extract with Playwright → efficient deduped HTML-CSS you can open anywhere.

---

## 1. Capture the page

### Install WebScrapBook (Chrome)

**[WebScrapBook on Chrome Web Store](https://chromewebstore.google.com/detail/webscrapbook/oegnpmiddfljlloiklpkeelagaeejfai)**

- GitHub: [danny0838/webscrapbook](https://github.com/danny0838/webscrapbook)
- Documentation: [WebScrapBook wiki](https://github.com/danny0838/webscrapbook/wiki)

### Save the page

1. Open the target page in Chrome (log in, navigate to the view you want).
2. Click the **WebScrapBook** toolbar button → **Capture tab** (or **Capture tab as**).
3. Recommended settings:
   - **Save as:** `Folder` (HTML + assets — required for images/fonts)
   - Capture **after** the page has fully rendered (tables loaded, components hydrated).
4. Note the output folder — it contains `index.html` plus co-located assets.

> Set your browser viewport to the size you want before capturing (e.g. 1440×900).

---

## 2. Install

```bash
git clone https://github.com/dennis-best/scrapbook-to-efficient-html-css.git
cd scrapbook-to-efficient-html-css

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

---

## 3. Extract

```bash
python3 scripts/extract_efficient_html_css.py \
  --source "/path/to/capture/index.html" \
  --root body \
  --out "./output/my-page" \
  --title "My Page"
```

### Region only (e.g. a data table)

```bash
python3 scripts/extract_efficient_html_css.py \
  --source "/path/to/capture/index.html" \
  --root "#table_wrapper" \
  --out "./output/table-only" \
  --title "Students table"
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--source` | *(required)* | Path to scrapbook `index.html` |
| `--out` | *(required)* | Output directory |
| `--root` | `body` | CSS selector for extract root |
| `--title` | `Efficient HTML-CSS export` | Document title |
| `--viewport` | `1440x900` | Chromium viewport |
| `--wait-ms` | `5000` | Wait after load (hydration) |
| `--wait-selector` | `body` | Selector to wait for |
| `--assets-dir` | parent of source | Folder for `@font-face` discovery |
| `--no-fonts` | off | Skip auto `@font-face` rules |

### Output

| File | Purpose |
|------|---------|
| `index.html` | Standalone page (original DOM + `pr--*` classes) |
| `styles.css` | Deduped computed styles (`.pr--*` only) |
| `manifest.json` | Node counts, dedupe ratio, top reuse groups |

---

## 4. Verify

Open `output/.../index.html` in a browser and compare to the scrapbook capture.

**Human eye is the source of truth** — check layout, borders, hidden menus, pagination, images.

---

## How it works

1. Load capture in Chromium (hydrated shadow DOM).
2. Walk constructed DOM including open shadow roots.
3. Preserve original tags, `id`, and `class`.
4. Add `pr--*` classes — CSS targets **`.pr--*` only**.
5. Dump full `getComputedStyle()` per node.
6. **Dedupe at extract time** by hashing identical style blobs.

Example (Navigate360 Staff Home): **2,556 nodes → 791 CSS rules**, ~27 MB CSS.

See [docs/pipeline.md](docs/pipeline.md) for full documentation.

---

## Cursor skill

Install for Cursor agents:

```bash
mkdir -p ~/.cursor/skills/scrapbook-to-efficient-html-css
cp .cursor/skills/scrapbook-to-efficient-html-css/SKILL.md ~/.cursor/skills/scrapbook-to-efficient-html-css/
```

Or symlink this repo's skill folder into `~/.cursor/skills/`.

---

## License

MIT — see [LICENSE](LICENSE).
