<p align="center">
  <img src="assets/banner.png" alt="nutrition-facts banner with logo, title, and example Nutrition Facts cards" width="100%" />
</p>

<p align="center">
  <img src="assets/logo.png" alt="nutrition-facts logo" width="96" height="96" />
</p>

<h1 align="center">nutrition-facts</h1>

<p align="center">
  <strong>See what is inside a GitHub repo, npm/PyPI package, or agent skill before you install it.</strong>
</p>

<p align="center">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-111111?style=for-the-badge" />
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-111111?style=for-the-badge" />
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-111111?style=for-the-badge" />
  <img alt="Outputs: SVG HTML PNG" src="https://img.shields.io/badge/outputs-SVG%20%C2%B7%20HTML%20%C2%B7%20PNG-111111?style=for-the-badge" />
</p>

<p align="center">
  <code>npx skills add 4etherieem/nutrition-facts</code>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#examples">Examples</a> ·
  <a href="#what-the-label-measures">What it measures</a> ·
  <a href="#use-as-an-agent-skill">Agent skill</a>
</p>

---

`nutrition-facts` turns a target into a black-and-white FDA-style **Nutrition Facts** card. The card is generated from local files or live registry metadata, then written as SVG, HTML, and optional PNG. Every number on the label is measured. Anything that cannot be verified is printed as `Not specified`.

## Why this exists

A README, a dependency list, and an install script are easy to skip. `nutrition-facts` compresses the install-time facts that matter into one card:

- How large is this package or skill?
- How many direct dependencies come with it?
- Does install run `preinstall`, `install`, `postinstall`, or `prepare`?
- Do scripts or skill files mention external hosts, env vars, or shell/install commands?
- What license and release date does the registry or repo report?

The HTML report keeps a **Verified Sources** table next to the card, so each measured field points back to a file path or API URL.

## Examples

These cards were generated from live npm and PyPI metadata and from this repository's own `SKILL.md`. Open the HTML reports for the source table behind each value.

<p align="center">
  <img src="examples/showcase.png" alt="Nutrition Facts cards for express and the nutrition-facts skill" width="860" />
</p>

<table align="center">
  <tr>
    <th align="center">npm: <code>express</code></th>
    <th align="center">PyPI: <code>requests</code></th>
    <th align="center">This skill</th>
  </tr>
  <tr>
    <td align="center"><img src="examples/express-npm.svg" alt="express Nutrition Facts" width="280" /></td>
    <td align="center"><img src="examples/requests-pypi.svg" alt="requests Nutrition Facts" width="280" /></td>
    <td align="center"><img src="examples/nutrition-facts-skill.svg" alt="nutrition-facts SKILL.md Nutrition Facts" width="280" /></td>
  </tr>
  <tr>
    <td align="center"><a href="examples/express-npm.html">HTML report</a> · <a href="examples/express-npm.png">PNG</a></td>
    <td align="center"><a href="examples/requests-pypi.html">HTML report</a> · <a href="examples/requests-pypi.png">PNG</a></td>
    <td align="center"><a href="examples/nutrition-facts-skill.html">HTML report</a> · <a href="examples/nutrition-facts-skill.png">PNG</a></td>
  </tr>
</table>

<p align="center">
  The <code>express</code> card reports a 74.8 KB unpacked size, 28 direct dependencies (<code>HEAVY</code>), no install hooks (<code>CLEAN</code>), MIT license, and the latest published version.<br />
  The <code>requests</code> card reports package size, 4 core dependencies, wheel + sdist distribution, and Apache-2.0.<br />
  The skill card reports estimated context load, bundled files, one executable script, and the hosts and env names found in the skill folder.
</p>

## Quick start

The scanner is a single Python 3.9+ script. It uses only the standard library.

```bash
git clone https://github.com/4etherieem/nutrition-facts.git
cd nutrition-facts

# npm package
python3 scripts/nutrition_facts.py npm:express -o ./out --png

# PyPI package
python3 scripts/nutrition_facts.py pypi:requests -o ./out --png

# GitHub repository
python3 scripts/nutrition_facts.py 4etherieem/nutrition-facts -o ./out --png
python3 scripts/nutrition_facts.py https://github.com/4etherieem/nutrition-facts -o ./out --png

# Local project, skill folder, or SKILL.md file
python3 scripts/nutrition_facts.py . -o ./out --png
python3 scripts/nutrition_facts.py ./SKILL.md -o ./out --name check
```

`--png` needs headless Chrome or Chromium (`google-chrome`, `chromium`, or `chromium-browser`). If none of those binaries is on `PATH`, the script still writes SVG and HTML and prints `PNG skipped`.

GitHub API calls send `GITHUB_TOKEN` or `GH_TOKEN` when either variable is set. Public repos work without a token; a token raises the unauthenticated rate limit.

## Supported targets

| Target | How to pass it | Headline metric |
| --- | --- | --- |
| npm package | `npm:express` or `npm:@scope/name` | Unpacked size |
| PyPI package | `pypi:requests` | Wheel size, or sdist size if no wheel is published |
| GitHub repository | `owner/repo` or a `https://github.com/owner/repo` URL | Repository size from the GitHub API |
| Local project | Path to a directory | Source footprint of scanned files |
| Agent skill | Path to `SKILL.md`, or a folder that contains `SKILL.md` and no `package.json` / `pyproject.toml` | Estimated context load (`characters / 4`) |

A local path is used when it exists. Otherwise the argument must be `npm:…`, `pypi:…`, or a GitHub `owner/repo` value.

## What the label measures

### npm packages

Read from `https://registry.npmjs.org/<package>` for the `latest` dist-tag:

- Unpacked size and package file count
- Direct dependencies, plus peer and optional counts
- Install lifecycle hooks: `preinstall`, `install`, `postinstall`, `prepare`
- External hosts and env/secret-like names found in `scripts`
- License and latest release date
- Ingredient list of direct dependency names

`HEAVY` appears at 20 or more direct dependencies. `ZERO` appears when there are none. Install hooks are marked `RISK`; a package with none is marked `CLEAN`.

### PyPI packages

Read from `https://pypi.org/pypi/<package>/json`:

- Distribution size
- Core dependencies and optional/extra requirements
- Whether a wheel is published (`CLEAN`) or the install is sdist-only (`CHECK`)
- `requires_python`, license, and latest release date
- Ingredient list of core dependency names

If no wheel is published, the card adds a notice that `pip install` will execute the source build.

### GitHub repositories

Read from the GitHub API, then from a small set of files on the default branch:

- Repo size, license SPDX id, last push date, and star count in the evidence table
- `package.json` dependencies, dev dependencies, and install hooks when that file exists
- `requirements.txt` packages when that file exists
- Env names from `.env.example`
- Estimated `SKILL.md` context load when that file exists
- External hosts and env/secret-like names from those fetched manifests

If `package.json` and `requirements.txt` are both absent, dependency counts stay `Not specified`.

### Local projects

Walks the directory, skipping `.git`, `node_modules`, virtualenvs, build output, caches, `vendor`, and `examples`:

- Source footprint and file count
- Direct and dev dependencies from `package.json` and/or `requirements.txt`
- Install hooks from `package.json`
- External hosts, env/secret-like names, and shell/install command patterns in scanned text files
- License from `package.json` or a `LICENSE*` file
- Last commit date when the directory is a git checkout

### `SKILL.md` agent skills

Reads the skill markdown and the files next to it:

- Estimated context load, line count, and byte length of `SKILL.md`
- Bundled file count and total size
- Executable scripts (`.py`, `.sh`, `.js`, `.ts`, `.rb`)
- Shell/install command patterns, including `curl|sh`, `wget|bash`, `npx`, and `pip install`
- External hosts and env/secret-like names
- License from frontmatter, or from the first line of `LICENSE`

A skill with `curl` or `wget` piped to a shell gets a `RISK` badge and a notice to inspect the command before running it. A `SKILL.md` over about 3,000 estimated tokens gets a heavy-context notice.

## How to read the card

The layout follows a food label on purpose:

1. **Title and kind** — package, repo, local project, or `SKILL.md`
2. **Serving size** — one install, one clone, or one skill load
3. **Headline metric** — size, repo footprint, or estimated tokens
4. **Rows** — dependencies, hooks, hosts, secrets, license, dates
5. **Right-side badges** — `ZERO`, `HEAVY`, `CLEAN`, `RISK`, `CHECK`, or a count
6. **NOTICE** — only when the scanner has a concrete warning
7. **INGREDIENTS** — dependency names, or the scripts/hosts/env names found in a skill
8. **Footer** — scan timestamp and the `Not specified` rule

Badges are labels for the measured value. They are not a security score and they do not replace reading the install scripts.

## Command-line options

```text
python3 scripts/nutrition_facts.py [-h] [-o OUT_DIR] [--name NAME] [--png] [--json] target
```

| Option | Meaning |
| --- | --- |
| `target` | Local path, `SKILL.md` path, GitHub `owner/repo` or URL, `npm:<pkg>`, or `pypi:<pkg>` |
| `-o`, `--out-dir` | Output directory. Default: current directory. Created if missing. |
| `--name` | Base filename without extension. Default: `nutrition-facts` |
| `--png` | Also write a 2x PNG through headless Chrome/Chromium when available |
| `--json` | Print structured metrics and output paths to stdout |
| `-h`, `--help` | Show usage |

On success the script prints the generated paths, or JSON when `--json` is set. On failure it prints `Error: …` to stderr and exits `1`.

Example JSON fields: `title`, `target_kind`, `serving_size`, `headline`, `rows`, `ingredients`, `warnings`, `svg`, `html`, and `png`.

## Output files

For `--name check -o ./out`:

| File | Use |
| --- | --- |
| `out/check.svg` | Fixed-width black-and-white card for a GitHub README or docs page |
| `out/check.html` | Self-contained preview with the card and a **Verified Sources** table |
| `out/check.png` | 2x image for chat, pull requests, or social posts, when `--png` succeeds |

The SVG is plain markup with Helvetica/Arial text, so it embeds cleanly in Markdown.

## Use as an agent skill

Copy this folder into an agent skills directory, for example:

- `.claude/skills/nutrition-facts`
- `.cursor/skills/nutrition-facts`
- `.agents/skills/nutrition-facts`

Or install it with:

```bash
npx skills add 4etherieem/nutrition-facts
```

The skill tells the agent to run `scripts/nutrition_facts.py`, keep unverified fields as `Not specified`, and summarize notable flags after the files are written. Useful prompts:

> Generate a nutrition facts label for `npm:express`

> Print the nutrition facts card for this `SKILL.md` before I install it

> Scan `pypi:requests` and show me the HTML report

Agent instructions live in [`SKILL.md`](SKILL.md).

## Requirements

- Python 3.9 or newer
- Network access for `npm:`, `pypi:`, and GitHub targets
- Optional: Chrome or Chromium for `--png`
- Optional: `GITHUB_TOKEN` or `GH_TOKEN` for GitHub API requests

No `pip install` step is required.

## Limits

This is an install-time fact sheet. It does not replace a full security review.

- It does not query vulnerability databases or compute a risk score.
- GitHub scans read repository metadata plus root `package.json`, `requirements.txt`, `.env.example`, and `SKILL.md`. They do not clone the full tree.
- Local scans skip large binary-looking files above 250 KB when searching text, and they skip the directories listed above.
- Host, env, and command detection is pattern-based. A match means “inspect this,” and a miss is not a proof of absence.
- Example cards in `examples/` are snapshots from 2026-12-19. Re-run the scanner for current registry values.
- npm, PyPI, and GitHub numbers change when those services publish a new version or the API is unreachable. A failed fetch exits with an error instead of inventing values.

## Repository layout

```text
.
├── README.md
├── SKILL.md
├── LICENSE
├── assets/
│   ├── logo.png
│   └── banner.png
├── scripts/
│   └── nutrition_facts.py
└── examples/
    ├── showcase.png
    ├── express-npm.{svg,html,png}
    ├── requests-pypi.{svg,html,png}
    └── nutrition-facts-skill.{svg,html,png}
```

<p align="center">
  <img src="assets/logo.png" alt="nutrition-facts logo" width="56" height="56" /><br />
  <a href="LICENSE">MIT</a> © 2026 4etherieem
</p>
