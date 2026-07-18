# Scrapbook → Efficient HTML-CSS

Standalone HTML+CSS exports from extract runs.
Add your WebScrapBook capture folders here, or point `--source` anywhere on disk.

## Example (from another project)

```bash
python3 scripts/extract_efficient_html_css.py \
  --source "/path/to/capture/index.html" \
  --root body \
  --out "./examples/my-export" \
  --title "My captured page"
```

## Full page vs region

```bash
# Full page
--root body

# Table or panel only
--root "#table_wrapper"
```

Open `examples/<name>/index.html` in a browser to verify against the scrapbook capture.
