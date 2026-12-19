# nutrition-facts

**An FDA-style Nutrition Facts label for any GitHub repo, package, or `SKILL.md` — before you install it.**

Nobody reads a 4,000-word README, a dependency tree, or every shell command inside an agent skill before running `npm install`, `pip install`, or `npx skills add`. `nutrition-facts` scans local files or live package registries and prints a deterministic, black-and-white **Nutrition Facts** card (SVG, HTML, and PNG) using only real, verifiable data — never guessed or fabricated.

## Examples

| npm Package (`express`) | Agent Skill (`nutrition-facts`) |
| :---: | :---: |
| ![express Nutrition Facts](examples/express-npm.svg) | ![nutrition-facts SKILL.md Nutrition Facts](examples/nutrition-facts-skill.svg) |

```bash
npx skills add 4etherieem/nutrition-facts
```

## What It Measures

- **npm & PyPI packages:** Unpacked/package size, direct & optional dependencies, install lifecycle hooks (`preinstall`/`postinstall`), external hosts or env vars in install scripts, license, latest release date, and top ingredients.
- **GitHub repositories & local projects:** Repo/source footprint, direct & dev dependencies, tracked file count, install hooks, external network hosts, `.env` / secret references, license, and last commit/push date.
- **`SKILL.md` agent skills:** Estimated context load in tokens (`~chars/4`), line/byte length, bundled file & script counts, shell/install command patterns (pipe-to-shell scripts, `npx`, `pip`), external hosts, env/secret references, and license.
- **Zero fabrication:** Any metric that cannot be verified from files or the live registry is explicitly marked `Not specified`. Every generated HTML report includes a **Verified Sources** table pointing to the exact file or API URL.

## Quick Start

Zero external Python dependencies (Python 3.9+ stdlib only).

```bash
# Scan an npm package
python3 scripts/nutrition_facts.py npm:express -o ./out --png

# Scan a PyPI package
python3 scripts/nutrition_facts.py pypi:requests -o ./out --png

# Scan a GitHub repository
python3 scripts/nutrition_facts.py owner/repo -o ./out --png

# Scan a local project or SKILL.md
python3 scripts/nutrition_facts.py ./path/to/SKILL.md -o ./out --png
```

### Use as an Agent Skill

Copy this folder (`SKILL.md` and `scripts/nutrition_facts.py`) into your agent's skills directory (for example `.claude/skills/nutrition-facts`, `.cursor/skills/nutrition-facts`, or `.agents/skills/nutrition-facts`), or install once published:

```bash
npx skills add 4etherieem/nutrition-facts
```

Then ask your coding agent:

> "Generate a nutrition facts label for `npm:express`"  
> "Print the nutrition facts card for this `SKILL.md` before I install it"

## License

MIT
