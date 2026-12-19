---
name: nutrition-facts
description: Generate a black-and-white FDA-style Nutrition Facts label (SVG, HTML, and optional PNG) for any GitHub repository, npm package, PyPI package, local project, or SKILL.md file before installing it. Use when the user asks to inspect, summarize, audit, or generate a nutrition label for a repo, package, or agent skill.
license: MIT
---

# nutrition-facts

Turn any GitHub repo, npm/PyPI package, local project, or `SKILL.md` into an authentic black-and-white FDA-style **Nutrition Facts** label so a developer can see what is inside before installing it.

## Rules

1. **Never fabricate metrics.** Every value on the label must come directly from local files or live registry metadata returned by `scripts/nutrition_facts.py`. If a field is absent, keep it as `Not specified`.
2. **Always run the deterministic script.** Do not hand-draw SVG or guess counts when the script can measure them directly.
3. **Report findings alongside the visual.** After generating the SVG/HTML/PNG files, summarize any notable flags (such as `postinstall` hooks, external network hosts, required secrets, or heavy dependency counts) in two or three plain sentences and point the user to the generated files.

## Usage

Run the bundled zero-dependency Python 3 script against any supported target:

```bash
# Local repository or SKILL.md directory
python3 scripts/nutrition_facts.py /path/to/repo -o ./out --png

# Single SKILL.md file
python3 scripts/nutrition_facts.py /path/to/SKILL.md -o ./out --png

# GitHub repository (owner/repo or full URL)
python3 scripts/nutrition_facts.py owner/repo -o ./out --png

# npm package
python3 scripts/nutrition_facts.py npm:express -o ./out --png

# PyPI package
python3 scripts/nutrition_facts.py pypi:requests -o ./out --png
```

### Flags

- `-o, --out-dir <dir>`: Output directory (default: current directory).
- `--name <basename>`: Base filename without extension (default: `nutrition-facts`).
- `--png`: Also render a 2x PNG via headless Chrome/Chromium when installed.
- `--json`: Print structured JSON metrics and output paths to stdout.

## Outputs

- `<name>.svg`: Fixed-layout black-and-white FDA Nutrition Facts card ready to embed in a GitHub `README.md`.
- `<name>.html`: Self-contained preview page with the SVG card and a **Verified Sources** table showing where every measured number came from.
- `<name>.png`: High-DPI image ready to share in chat, PRs, or social posts (when `--png` is passed).
