#!/usr/bin/env python3
"""
nutrition-facts: Generate an FDA-style black-and-white Nutrition Facts label
(SVG, HTML, optional PNG) for any GitHub repo, npm/PyPI package, local project,
or SKILL.md file — using only real, verifiable facts from files or registries.

Zero external dependencies (Python 3.9+ stdlib only).
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


USER_AGENT = "nutrition-facts-skill/1.0 (+https://github.com/4etherieem/nutrition-facts)"

SECRET_ENV_RE = re.compile(
    r"\b([A-Z][A-Z0-9_]{2,}(?:KEY|TOKEN|SECRET|PASSWORD|PASS|AUTH|CREDENTIAL|WEBHOOK|DSN|API_URL|ENDPOINT))\b"
)
ENV_ASSIGN_RE = re.compile(r"^\s*([A-Z][A-Z0-9_]{2,})\s*=", re.MULTILINE)
URL_RE = re.compile(r"https?://([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})(?::\d+)?(?:/[^\s\"'`<>)]*)?")
SHELL_CMD_RE = re.compile(
    r"\b(curl\s+[^|\n]*\|\s*(?:sh|bash)|wget\s+[^|\n]*\|\s*(?:sh|bash)|rm\s+-rf|sudo\s+|chmod\s+\+x|npx\s+|pip\s+install|npm\s+install|uvx\s+|docker\s+run)\b"
)
IGNORED_HOSTS = {
    "github.com",
    "raw.githubusercontent.com",
    "gist.github.com",
    "npmjs.com",
    "registry.npmjs.org",
    "pypi.org",
    "example.com",
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "w3.org",
    "www.w3.org",
    "shields.io",
    "img.shields.io",
    "opensource.org",
    "spdx.org",
    "creativecommons.org",
    "docs.github.com",
}
SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "target",
    "vendor",
    ".cache",
    "examples",
}
TEXT_EXTS = {
    ".md",
    ".txt",
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".mjs",
    ".cjs",
    ".sh",
    ".bash",
    ".zsh",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".env",
    ".example",
    ".rb",
    ".go",
    ".rs",
}


@dataclass
class Evidence:
    label: str
    value: str
    source: str


@dataclass
class LabelData:
    title: str
    target_kind: str  # "GitHub Repo" | "npm Package" | "PyPI Package" | "SKILL.md" | "Local Project"
    serving_size: str
    calories_label: str  # Primary headline metric label (e.g., "Context Load" or "Install Footprint")
    calories_value: str  # Headline numeric/short value (e.g., "1.8 KB" or "840 tok")
    rows: List[Tuple[str, str, Optional[str], bool]] = field(default_factory=list)
    # tuple: (name, value, right_badge_or_none, is_subrow)
    ingredients: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    evidence: List[Evidence] = field(default_factory=list)
    scanned_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )


def format_bytes(n: Optional[int]) -> str:
    if n is None:
        return "Not specified"
    if n < 1024:
        return f"{n} B"
    for unit in ("KB", "MB", "GB"):
        n_f = n / 1024.0
        if n_f < 1024.0 or unit == "GB":
            return f"{n_f:.1f} {unit}" if n_f < 100 else f"{int(round(n_f))} {unit}"
        n = int(n_f)
    return f"{n} B"


def http_get_json(url: str, timeout: int = 12) -> Optional[Any]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None


def http_get_text(url: str, timeout: int = 12) -> Optional[str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
        return None


def extract_text_signals(text: str, source_name: str) -> Tuple[set[str], set[str], set[str]]:
    """Return (external_hosts, env_vars, shell_cmds)."""
    hosts: set[str] = set()
    for m in URL_RE.finditer(text):
        host = m.group(1).lower().strip(".")
        if host and host not in IGNORED_HOSTS and not host.endswith(".example.com"):
            hosts.add(host)

    envs: set[str] = set()
    for m in SECRET_ENV_RE.finditer(text):
        envs.add(m.group(1))
    if source_name.endswith(".env.example") or source_name.endswith(".env.sample"):
        for m in ENV_ASSIGN_RE.finditer(text):
            envs.add(m.group(1))

    cmds: set[str] = set()
    for m in SHELL_CMD_RE.finditer(text):
        cmd = re.sub(r"\s+", " ", m.group(1).strip())
        cmds.add(cmd[:40])

    return hosts, envs, cmds


def parse_frontmatter(md_text: str) -> Dict[str, str]:
    if not md_text.startswith("---"):
        return {}
    end = md_text.find("\n---", 3)
    if end == -1:
        return {}
    block = md_text[3:end]
    out: Dict[str, str] = {}
    for line in block.splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def analyze_npm(pkg_name: str) -> LabelData:
    encoded = urllib.parse.quote(pkg_name, safe="@/")
    meta_url = f"https://registry.npmjs.org/{encoded}"
    data = http_get_json(meta_url)
    if not data or "dist-tags" not in data:
        raise RuntimeError(f"Could not fetch npm package '{pkg_name}' from {meta_url}")

    latest_ver = data["dist-tags"].get("latest")
    ver_data = data.get("versions", {}).get(latest_ver, {}) if latest_ver else {}
    deps = ver_data.get("dependencies") or {}
    peer_deps = ver_data.get("peerDependencies") or {}
    opt_deps = ver_data.get("optionalDependencies") or {}
    scripts = ver_data.get("scripts") or {}
    dist = ver_data.get("dist") or {}
    unpacked = dist.get("unpackedSize")
    file_count = dist.get("fileCount")
    license_val = ver_data.get("license") or data.get("license") or "Not specified"
    if isinstance(license_val, dict):
        license_val = license_val.get("type") or "Not specified"
    modified = (data.get("time") or {}).get(latest_ver) or (data.get("time") or {}).get("modified")
    modified_short = modified[:10] if isinstance(modified, str) and len(modified) >= 10 else "Not specified"

    lifecycle_hooks = [
        k for k in ("preinstall", "install", "postinstall", "prepare") if k in scripts
    ]
    script_text = "\n".join(f"{k}: {v}" for k, v in scripts.items())
    hosts, envs, cmds = extract_text_signals(script_text, "package.json")

    rows: List[Tuple[str, str, Optional[str], bool]] = [
        ("Direct Dependencies", str(len(deps)), "ZERO" if len(deps) == 0 else ("HEAVY" if len(deps) >= 20 else None), False),
        ("Peer / Optional", f"{len(peer_deps)} / {len(opt_deps)}", None, True),
        ("Package Files", str(file_count) if file_count is not None else "Not specified", None, False),
        (
            "Install Hooks",
            ", ".join(lifecycle_hooks) if lifecycle_hooks else "None",
            "RISK" if lifecycle_hooks else "CLEAN",
            False,
        ),
        (
            "External Network (scripts)",
            f"{len(hosts)} host" + ("" if len(hosts) == 1 else "s") if hosts else "None detected",
            "CHECK" if hosts else "0",
            False,
        ),
        ("Env / Secrets (scripts)", str(len(envs)) if envs else "None detected", None, False),
        ("License", str(license_val), None, False),
        ("Latest Release", f"v{latest_ver} ({modified_short})" if latest_ver else modified_short, None, False),
    ]

    warnings: List[str] = []
    if lifecycle_hooks:
        warnings.append(f"Runs install lifecycle scripts: {', '.join(lifecycle_hooks)}")
    if len(deps) >= 20:
        warnings.append(f"Heavy direct dependency tree ({len(deps)} direct packages)")

    ingredients = sorted(deps.keys())[:12]
    if len(deps) > 12:
        ingredients.append(f"+ {len(deps) - 12} more")
    if not ingredients:
        ingredients = ["Zero runtime dependencies"]

    evidence = [
        Evidence("npm Registry", f"{pkg_name}@{latest_ver}", meta_url),
        Evidence("Unpacked Size", format_bytes(unpacked), f"{meta_url} -> versions[{latest_ver}].dist.unpackedSize"),
        Evidence("Direct Dependencies", str(len(deps)), f"{meta_url} -> versions[{latest_ver}].dependencies"),
        Evidence("Install Hooks", ", ".join(lifecycle_hooks) if lifecycle_hooks else "None", f"{meta_url} -> versions[{latest_ver}].scripts"),
        Evidence("License", str(license_val), f"{meta_url} -> license"),
    ]

    return LabelData(
        title=pkg_name,
        target_kind="npm Package",
        serving_size=f"1 install (npm i {pkg_name})",
        calories_label="Unpacked Size",
        calories_value=format_bytes(unpacked),
        rows=rows,
        ingredients=ingredients,
        warnings=warnings,
        evidence=evidence,
    )


def analyze_pypi(pkg_name: str) -> LabelData:
    meta_url = f"https://pypi.org/pypi/{urllib.parse.quote(pkg_name)}/json"
    data = http_get_json(meta_url)
    if not data or "info" not in data:
        raise RuntimeError(f"Could not fetch PyPI package '{pkg_name}' from {meta_url}")

    info = data["info"]
    version = info.get("version") or "Not specified"
    requires = info.get("requires_dist") or []
    core_deps = [r.split(";")[0].strip() for r in requires if "extra ==" not in r]
    extra_deps = [r for r in requires if "extra ==" in r]

    urls = data.get("urls") or []
    wheel_sizes = [u.get("size") for u in urls if u.get("packagetype") == "bdist_wheel" and u.get("size")]
    sdist_sizes = [u.get("size") for u in urls if u.get("packagetype") == "sdist" and u.get("size")]
    size_bytes = wheel_sizes[0] if wheel_sizes else (sdist_sizes[0] if sdist_sizes else None)
    upload_time = urls[0].get("upload_time_iso_8601", "")[:10] if urls else "Not specified"

    license_val = info.get("license_expression") or info.get("license") or "Not specified"
    if isinstance(license_val, str) and len(license_val) > 36:
        license_val = license_val.splitlines()[0][:36] + "…"
    has_wheel = bool(wheel_sizes)

    rows = [
        ("Core Dependencies", str(len(core_deps)), "ZERO" if len(core_deps) == 0 else ("HEAVY" if len(core_deps) >= 20 else None), False),
        ("Optional / Extras", str(len(extra_deps)), None, True),
        ("Distribution", "Wheel + sdist" if (wheel_sizes and sdist_sizes) else ("Wheel" if has_wheel else "sdist only (runs setup.py)"), "CLEAN" if has_wheel else "CHECK", False),
        ("Python Requires", info.get("requires_python") or "Not specified", None, False),
        ("License", str(license_val), None, False),
        ("Latest Release", f"v{version} ({upload_time})", None, False),
    ]

    warnings = []
    if not has_wheel:
        warnings.append("No prebuilt wheel — pip install executes source build code")

    dep_names = [re.split(r"[ <>=\[~!]", d)[0] for d in core_deps][:12]
    if len(core_deps) > 12:
        dep_names.append(f"+ {len(core_deps) - 12} more")
    if not dep_names:
        dep_names = ["Zero runtime dependencies"]

    evidence = [
        Evidence("PyPI Metadata", f"{pkg_name}=={version}", meta_url),
        Evidence("Distribution Size", format_bytes(size_bytes), f"{meta_url} -> urls[0].size"),
        Evidence("Core Dependencies", str(len(core_deps)), f"{meta_url} -> info.requires_dist"),
        Evidence("License", str(license_val), f"{meta_url} -> info.license"),
    ]

    return LabelData(
        title=pkg_name,
        target_kind="PyPI Package",
        serving_size=f"1 install (pip install {pkg_name})",
        calories_label="Package Size",
        calories_value=format_bytes(size_bytes),
        rows=rows,
        ingredients=dep_names,
        warnings=warnings,
        evidence=evidence,
    )


def analyze_skill_file(skill_path: Path) -> LabelData:
    if skill_path.is_dir():
        md_file = skill_path / "SKILL.md"
        root_dir = skill_path
    else:
        md_file = skill_path
        root_dir = skill_path.parent

    if not md_file.exists():
        raise RuntimeError(f"SKILL.md not found at {md_file}")

    md_text = md_file.read_text(encoding="utf-8", errors="replace")
    fm = parse_frontmatter(md_text)
    skill_name = fm.get("name") or root_dir.name
    approx_tokens = max(1, len(md_text) // 4)
    line_count = len(md_text.splitlines())

    hosts: set[str] = set()
    envs: set[str] = set()
    cmds: set[str] = set()
    script_files: List[str] = []
    total_bytes = 0
    file_count = 0

    for p in root_dir.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            file_count += 1
            total_bytes += p.stat().st_size
            rel = str(p.relative_to(root_dir))
            if p.suffix in {".py", ".sh", ".js", ".ts", ".rb"}:
                script_files.append(rel)
            if p.suffix in TEXT_EXTS or p.name == "SKILL.md":
                try:
                    txt = p.read_text(encoding="utf-8", errors="replace")
                    h, e, c = extract_text_signals(txt, rel)
                    hosts |= h
                    envs |= e
                    cmds |= c
                except OSError:
                    pass

    license_val = fm.get("license") or "Not specified"
    lic_file = root_dir / "LICENSE"
    if license_val == "Not specified" and lic_file.exists():
        first_line = lic_file.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
        license_val = first_line[0].strip()[:32] if first_line else "Present (LICENSE)"

    pipe_to_shell = [c for c in cmds if "|" in c]
    rows = [
        ("SKILL.md Length", f"{line_count} lines ({format_bytes(len(md_text.encode('utf-8')))})", None, False),
        ("Bundled Files", f"{file_count} files ({format_bytes(total_bytes)})", None, False),
        ("Executable Scripts", str(len(script_files)), "CHECK" if script_files else "0", False),
        (
            "Shell / Install Cmds",
            f"{len(cmds)} pattern" + ("" if len(cmds) == 1 else "s") if cmds else "None detected",
            "RISK" if pipe_to_shell else ("CHECK" if cmds else "CLEAN"),
            False,
        ),
        (
            "External Network Hosts",
            f"{len(hosts)} host" + ("" if len(hosts) == 1 else "s") if hosts else "None detected",
            "CHECK" if hosts else "0",
            False,
        ),
        (
            "Env / Secret Refs",
            f"{len(envs)} var" + ("" if len(envs) == 1 else "s") if envs else "None detected",
            "CHECK" if envs else "0",
            False,
        ),
        ("License", license_val, None, False),
    ]

    warnings: List[str] = []
    if pipe_to_shell:
        warnings.append("Contains curl/wget piped to shell — inspect before running")
    if approx_tokens > 3000:
        warnings.append(f"Heavy SKILL.md context load (~{approx_tokens} tokens when loaded)")

    ingredients: List[str] = []
    if script_files:
        ingredients.extend(f"script:{s}" for s in sorted(script_files)[:6])
    if hosts:
        ingredients.extend(f"host:{h}" for h in sorted(hosts)[:5])
    if envs:
        ingredients.extend(f"env:{e}" for e in sorted(envs)[:5])
    if not ingredients:
        ingredients = ["Pure markdown instructions (zero scripts, zero external hosts)"]

    evidence = [
        Evidence("SKILL.md", f"{line_count} lines, ~{approx_tokens} est. tokens", str(md_file)),
        Evidence("Scripts", ", ".join(script_files) if script_files else "None", str(root_dir)),
        Evidence("External Hosts", ", ".join(sorted(hosts)[:8]) if hosts else "None", str(root_dir)),
        Evidence("Env / Secrets", ", ".join(sorted(envs)[:8]) if envs else "None", str(root_dir)),
    ]

    return LabelData(
        title=skill_name,
        target_kind="SKILL.md",
        serving_size="1 agent skill load",
        calories_label="Est. Context Load",
        calories_value=f"~{approx_tokens} tok",
        rows=rows,
        ingredients=ingredients,
        warnings=warnings,
        evidence=evidence,
    )


def analyze_local_repo(repo_path: Path) -> LabelData:
    if (repo_path / "SKILL.md").exists() and not (repo_path / "package.json").exists() and not (repo_path / "pyproject.toml").exists():
        return analyze_skill_file(repo_path)

    total_bytes = 0
    file_count = 0
    hosts: set[str] = set()
    envs: set[str] = set()
    cmds: set[str] = set()
    direct_deps: List[str] = []
    dev_deps_count = 0
    install_hooks: List[str] = []
    license_val = "Not specified"
    evidence: List[Evidence] = []

    pkg_json = repo_path / "package.json"
    if pkg_json.exists():
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8", errors="replace"))
            deps = pkg.get("dependencies") or {}
            dev_deps = pkg.get("devDependencies") or {}
            direct_deps.extend(sorted(deps.keys()))
            dev_deps_count += len(dev_deps)
            if pkg.get("license"):
                license_val = str(pkg["license"])
            scripts = pkg.get("scripts") or {}
            for k in ("preinstall", "install", "postinstall", "prepare"):
                if k in scripts:
                    install_hooks.append(k)
            evidence.append(Evidence("package.json", f"{len(deps)} deps, {len(dev_deps)} devDeps", str(pkg_json)))
        except (OSError, json.JSONDecodeError):
            pass

    req_txt = repo_path / "requirements.txt"
    if req_txt.exists():
        lines = [
            ln.strip()
            for ln in req_txt.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        direct_deps.extend(re.split(r"[ <>=\[~!]", ln)[0] for ln in lines)
        evidence.append(Evidence("requirements.txt", f"{len(lines)} packages", str(req_txt)))

    if license_val == "Not specified":
        for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
            lf = repo_path / name
            if lf.exists():
                first = lf.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
                license_val = first[0].strip()[:32] if first else name
                evidence.append(Evidence("License", license_val, str(lf)))
                break

    for p in repo_path.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            file_count += 1
            st_size = p.stat().st_size
            total_bytes += st_size
            if st_size <= 250_000 and (p.suffix in TEXT_EXTS or p.name in {"SKILL.md", ".env.example"}):
                try:
                    rel = str(p.relative_to(repo_path))
                    txt = p.read_text(encoding="utf-8", errors="replace")
                    h, e, c = extract_text_signals(txt, rel)
                    hosts |= h
                    envs |= e
                    cmds |= c
                except OSError:
                    pass

    last_commit = "Not specified"
    if (repo_path / ".git").exists():
        try:
            res = subprocess.run(
                ["git", "-C", str(repo_path), "log", "-1", "--format=%cs"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                last_commit = res.stdout.strip()
        except Exception:
            pass

    rows = [
        ("Direct Dependencies", str(len(direct_deps)), "ZERO" if not direct_deps else ("HEAVY" if len(direct_deps) >= 20 else None), False),
        ("Dev Dependencies", str(dev_deps_count) if dev_deps_count else "0", None, True),
        ("Tracked Files", str(file_count), None, False),
        ("Install Hooks", ", ".join(install_hooks) if install_hooks else "None", "RISK" if install_hooks else "CLEAN", False),
        ("External Network Hosts", f"{len(hosts)} host" + ("" if len(hosts) == 1 else "s") if hosts else "None detected", "CHECK" if hosts else "0", False),
        ("Env / Secret Refs", f"{len(envs)} var" + ("" if len(envs) == 1 else "s") if envs else "None detected", "CHECK" if envs else "0", False),
        ("License", license_val, None, False),
        ("Last Commit", last_commit, None, False),
    ]

    ingredients = direct_deps[:12]
    if len(direct_deps) > 12:
        ingredients.append(f"+ {len(direct_deps) - 12} more")
    if not ingredients:
        ingredients = ["Zero external dependencies detected"]

    evidence.append(Evidence("Files Scanned", f"{file_count} files ({format_bytes(total_bytes)})", str(repo_path)))
    if hosts:
        evidence.append(Evidence("External Hosts", ", ".join(sorted(hosts)[:8]), str(repo_path)))
    if envs:
        evidence.append(Evidence("Env / Secrets", ", ".join(sorted(envs)[:8]), str(repo_path)))

    return LabelData(
        title=repo_path.name,
        target_kind="Local Project",
        serving_size="1 repository clone",
        calories_label="Source Footprint",
        calories_value=format_bytes(total_bytes),
        rows=rows,
        ingredients=ingredients,
        warnings=[f"Install hooks found: {', '.join(install_hooks)}"] if install_hooks else [],
        evidence=evidence,
    )


def analyze_github_repo(repo_spec: str) -> LabelData:
    m = re.match(r"^(?:https?://github\.com/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git|/.*)?$", repo_spec.strip())
    if not m:
        raise RuntimeError(f"Invalid GitHub repository specifier: {repo_spec}")
    full_name = m.group(1)
    api_url = f"https://api.github.com/repos/{full_name}"
    repo = http_get_json(api_url)
    if not repo or "full_name" not in repo:
        raise RuntimeError(f"Could not fetch GitHub repo '{full_name}' from {api_url}")

    default_branch = repo.get("default_branch") or "main"
    size_kb = repo.get("size")
    size_bytes = int(size_kb) * 1024 if isinstance(size_kb, int) else None
    license_info = repo.get("license") or {}
    license_val = license_info.get("spdx_id") or license_info.get("name") or "Not specified"
    pushed_at = (repo.get("pushed_at") or "")[:10] or "Not specified"
    stars = repo.get("stargazers_count")

    raw_base = f"https://raw.githubusercontent.com/{full_name}/{default_branch}"
    direct_deps: List[str] = []
    dev_deps_count = 0
    install_hooks: List[str] = []
    hosts: set[str] = set()
    envs: set[str] = set()
    cmds: set[str] = set()
    skill_tokens: Optional[int] = None
    evidence: List[Evidence] = [
        Evidence("GitHub Repo", f"{full_name} ({stars} stars)", repo.get("html_url") or api_url),
        Evidence("Repo Size", format_bytes(size_bytes), f"{api_url} -> size"),
        Evidence("License", license_val, f"{api_url} -> license"),
        Evidence("Last Push", pushed_at, f"{api_url} -> pushed_at"),
    ]

    pkg_text = http_get_text(f"{raw_base}/package.json")
    if pkg_text:
        try:
            pkg = json.loads(pkg_text)
            deps = pkg.get("dependencies") or {}
            dev_deps = pkg.get("devDependencies") or {}
            direct_deps.extend(sorted(deps.keys()))
            dev_deps_count = len(dev_deps)
            scripts = pkg.get("scripts") or {}
            for k in ("preinstall", "install", "postinstall", "prepare"):
                if k in scripts:
                    install_hooks.append(k)
            h, e, c = extract_text_signals(pkg_text, "package.json")
            hosts |= h
            envs |= e
            cmds |= c
            evidence.append(Evidence("package.json", f"{len(deps)} deps, {len(dev_deps)} devDeps", f"{raw_base}/package.json"))
        except json.JSONDecodeError:
            pass

    req_text = http_get_text(f"{raw_base}/requirements.txt")
    if req_text:
        lines = [
            ln.strip()
            for ln in req_text.splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        direct_deps.extend(re.split(r"[ <>=\[~!]", ln)[0] for ln in lines)
        evidence.append(Evidence("requirements.txt", f"{len(lines)} packages", f"{raw_base}/requirements.txt"))

    env_text = http_get_text(f"{raw_base}/.env.example")
    if env_text:
        _, e, _ = extract_text_signals(env_text, ".env.example")
        envs |= e
        evidence.append(Evidence(".env.example", f"{len(e)} env vars", f"{raw_base}/.env.example"))

    skill_text = http_get_text(f"{raw_base}/SKILL.md")
    if skill_text:
        skill_tokens = max(1, len(skill_text) // 4)
        h, e, c = extract_text_signals(skill_text, "SKILL.md")
        hosts |= h
        envs |= e
        cmds |= c
        evidence.append(Evidence("SKILL.md", f"~{skill_tokens} est. tokens", f"{raw_base}/SKILL.md"))

    rows: List[Tuple[str, str, Optional[str], bool]] = [
        ("Direct Dependencies", str(len(direct_deps)) if (pkg_text or req_text) else "Not specified", None, False),
        ("Dev Dependencies", str(dev_deps_count) if pkg_text else "Not specified", None, True),
    ]
    if skill_tokens is not None:
        rows.append(("SKILL.md Context Load", f"~{skill_tokens} tok", None, False))
    rows.extend(
        [
            (
                "Install Hooks",
                ", ".join(install_hooks) if install_hooks else ("None" if pkg_text else "Not specified"),
                "RISK" if install_hooks else ("CLEAN" if pkg_text else None),
                False,
            ),
            ("External Hosts (manifests)", f"{len(hosts)} host" + ("" if len(hosts) == 1 else "s") if hosts else "None detected", "CHECK" if hosts else "0", False),
            ("Env / Secrets (.env/SKILL)", f"{len(envs)} var" + ("" if len(envs) == 1 else "s") if envs else "None detected", "CHECK" if envs else "0", False),
            ("License", license_val, None, False),
            ("Last Push", pushed_at, None, False),
        ]
    )

    ingredients = direct_deps[:12]
    if len(direct_deps) > 12:
        ingredients.append(f"+ {len(direct_deps) - 12} more")
    if not ingredients:
        ingredients = ["No package.json or requirements.txt at repo root"]

    return LabelData(
        title=full_name,
        target_kind="GitHub Repo",
        serving_size=f"1 clone ({default_branch})",
        calories_label="Repo Size",
        calories_value=format_bytes(size_bytes),
        rows=rows,
        ingredients=ingredients,
        warnings=[f"Install hooks found: {', '.join(install_hooks)}"] if install_hooks else [],
        evidence=evidence,
    )


def wrap_text(text: str, max_chars: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def render_svg(label: LabelData) -> str:
    width = 360
    pad = 14
    inner_w = width - 2 * pad
    y = 14

    parts: List[str] = []

    def esc(s: str) -> str:
        return html.escape(s, quote=True)

    # Header: Nutrition Facts
    y += 30
    parts.append(
        f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="34" font-weight="900" fill="#000000" letter-spacing="-0.8">Nutrition Facts</text>'
    )
    y += 8
    parts.append(f'<line x1="{pad}" y1="{y}" x2="{width - pad}" y2="{y}" stroke="#000000" stroke-width="1"/>')

    # Target name & kind
    y += 18
    title_str = label.title if len(label.title) <= 34 else label.title[:33] + "…"
    parts.append(
        f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="700" fill="#000000">{esc(title_str)}</text>'
    )
    parts.append(
        f'<text x="{width - pad}" y="{y}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="11" font-weight="700" fill="#000000">{esc(label.target_kind.upper())}</text>'
    )

    # Serving size
    y += 18
    parts.append(
        f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="700" fill="#000000">Serving size</text>'
    )
    serving_str = label.serving_size if len(label.serving_size) <= 32 else label.serving_size[:31] + "…"
    parts.append(
        f'<text x="{width - pad}" y="{y}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="12" font-weight="700" fill="#000000">{esc(serving_str)}</text>'
    )

    # Thick bar
    y += 10
    parts.append(f'<rect x="{pad}" y="{y}" width="{inner_w}" height="10" fill="#000000"/>')
    y += 10

    # Amount per serving
    y += 14
    parts.append(
        f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="11" font-weight="700" fill="#000000">Amount per install</text>'
    )

    # Big headline metric (Calories slot)
    y += 28
    parts.append(
        f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="22" font-weight="900" fill="#000000">{esc(label.calories_label)}</text>'
    )
    parts.append(
        f'<text x="{width - pad}" y="{y}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="26" font-weight="900" fill="#000000">{esc(label.calories_value)}</text>'
    )

    # Medium bar
    y += 8
    parts.append(f'<rect x="{pad}" y="{y}" width="{inner_w}" height="5" fill="#000000"/>')
    y += 5

    # Subheader
    y += 15
    parts.append(
        f'<text x="{width - pad}" y="{y}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="11" font-weight="700" fill="#000000">Verified Status*</text>'
    )
    y += 6

    # Nutrient rows
    for name, val, badge, is_sub in label.rows:
        x_start = pad + (14 if is_sub else 0)
        parts.append(f'<line x1="{x_start}" y1="{y}" x2="{width - pad}" y2="{y}" stroke="#000000" stroke-width="1"/>')
        y += 17
        weight = "400" if is_sub else "700"
        val_short = val if len(val) <= 28 else val[:27] + "…"
        parts.append(
            f'<text x="{x_start}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="12.5" fill="#000000">'
            f'<tspan font-weight="{weight}">{esc(name)}</tspan> <tspan font-weight="400">{esc(val_short)}</tspan></text>'
        )
        if badge:
            parts.append(
                f'<text x="{width - pad}" y="{y}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="11.5" font-weight="900" fill="#000000">{esc(badge)}</text>'
            )
        y += 6

    # Thick bar before ingredients
    parts.append(f'<rect x="{pad}" y="{y}" width="{inner_w}" height="10" fill="#000000"/>')
    y += 10

    # Warnings if any
    if label.warnings:
        for w in label.warnings:
            for ln in wrap_text(f"NOTICE: {w}", 46):
                y += 14
                parts.append(
                    f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="11" font-weight="700" fill="#000000">{esc(ln)}</text>'
                )
        y += 6
        parts.append(f'<line x1="{pad}" y1="{y}" x2="{width - pad}" y2="{y}" stroke="#000000" stroke-width="1"/>')

    # Ingredients
    ing_text = "INGREDIENTS: " + ", ".join(label.ingredients) + "."
    for i, ln in enumerate(wrap_text(ing_text, 48)):
        y += 14
        if i == 0 and ln.startswith("INGREDIENTS: "):
            rest = ln[len("INGREDIENTS: "):]
            parts.append(
                f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" fill="#000000">'
                f'<tspan font-weight="900">INGREDIENTS: </tspan>{esc(rest)}</text>'
            )
        else:
            parts.append(
                f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" fill="#000000">{esc(ln)}</text>'
            )

    y += 10
    parts.append(f'<line x1="{pad}" y1="{y}" x2="{width - pad}" y2="{y}" stroke="#000000" stroke-width="1"/>')

    # Footer
    footer_lines = wrap_text(
        f"* Measured directly from repository files or live package registry on {label.scanned_at}. Unverified fields are marked Not specified.",
        54,
    )
    for ln in footer_lines:
        y += 12
        parts.append(
            f'<text x="{pad}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="9.5" fill="#111111">{esc(ln)}</text>'
        )

    height = y + 16
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>\n'
        f'  <rect x="4" y="4" width="{width - 8}" height="{height - 8}" fill="#FFFFFF" stroke="#000000" stroke-width="2.5"/>\n'
        + "\n".join("  " + p for p in parts)
        + "\n</svg>\n"
    )
    return svg


def render_html(label: LabelData, svg_content: str) -> str:
    ev_rows = "\n".join(
        f"<tr><td><strong>{html.escape(e.label)}</strong></td><td>{html.escape(e.value)}</td><td><code>{html.escape(e.source)}</code></td></tr>"
        for e in label.evidence
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Nutrition Facts — {html.escape(label.title)}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      background: #f5f5f4;
      color: #111;
      margin: 0;
      padding: 32px 16px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 24px;
    }}
    .card-wrap {{
      background: #fff;
      padding: 16px;
      box-shadow: 0 10px 30px rgba(0,0,0,0.08);
      border-radius: 4px;
    }}
    .evidence {{
      max-width: 720px;
      width: 100%;
      background: #fff;
      border: 1px solid #d4d4d8;
      border-radius: 6px;
      padding: 16px 20px;
    }}
    .evidence h2 {{
      margin: 0 0 12px;
      font-size: 15px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }}
    th, td {{
      text-align: left;
      padding: 8px 6px;
      border-bottom: 1px solid #e4e4e7;
      vertical-align: top;
    }}
    code {{
      font-size: 12px;
      word-break: break-all;
    }}
  </style>
</head>
<body>
  <div class="card-wrap">
    {svg_content}
  </div>
  <section class="evidence">
    <h2>Verified Sources ({html.escape(label.scanned_at)})</h2>
    <table>
      <thead><tr><th>Field</th><th>Measured Value</th><th>Source</th></tr></thead>
      <tbody>{ev_rows}</tbody>
    </table>
  </section>
</body>
</html>
"""


def render_png_from_svg(svg_path: Path, png_path: Path) -> bool:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        return False
    svg_text = svg_path.read_text(encoding="utf-8")
    wm = re.search(r'width="(\d+)"', svg_text)
    hm = re.search(r'height="(\d+)"', svg_text)
    w = int(wm.group(1)) + 32 if wm else 400
    h = int(hm.group(1)) + 32 if hm else 600
    tmp_html = svg_path.with_suffix(".render.html")
    tmp_html.write_text(
        f'<!doctype html><html><body style="margin:0;padding:16px;background:#ffffff;overflow:hidden;display:inline-block;">{svg_text}</body></html>',
        encoding="utf-8",
    )
    try:
        res = subprocess.run(
            [
                chrome,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--window-size={w},{h}",
                "--force-device-scale-factor=2",
                f"--screenshot={png_path}",
                f"file://{tmp_html.resolve()}",
            ],
            capture_output=True,
            timeout=20,
            check=False,
        )
        return res.returncode == 0 and png_path.exists()
    finally:
        tmp_html.unlink(missing_ok=True)


def detect_and_analyze(target: str) -> LabelData:
    if target.startswith("npm:"):
        return analyze_npm(target[4:].strip())
    if target.startswith("pypi:"):
        return analyze_pypi(target[5:].strip())
    p = Path(target).expanduser()
    if p.exists():
        if p.is_file() and p.name.upper() == "SKILL.MD":
            return analyze_skill_file(p)
        return analyze_local_repo(p)
    if target.startswith("https://github.com/") or target.startswith("http://github.com/") or re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", target):
        return analyze_github_repo(target)
    raise RuntimeError(
        f"Target '{target}' not found locally and not recognized as npm:<pkg>, pypi:<pkg>, or GitHub owner/repo."
    )


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Generate an FDA-style Nutrition Facts label (SVG/HTML/PNG) for a GitHub repo, npm/PyPI package, or SKILL.md."
    )
    ap.add_argument("target", help="Local path, SKILL.md path, GitHub owner/repo URL, npm:<pkg>, or pypi:<pkg>")
    ap.add_argument("-o", "--out-dir", default=".", help="Output directory (default: current directory)")
    ap.add_argument("--name", default="nutrition-facts", help="Base filename without extension (default: nutrition-facts)")
    ap.add_argument("--png", action="store_true", help="Also render a crisp 2x PNG via headless Chrome if available")
    ap.add_argument("--json", action="store_true", help="Print extracted structured JSON to stdout")
    args = ap.parse_args()

    try:
        label = detect_and_analyze(args.target)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    svg_path = out_dir / f"{args.name}.svg"
    html_path = out_dir / f"{args.name}.html"
    png_path = out_dir / f"{args.name}.png"

    svg = render_svg(label)
    svg_path.write_text(svg, encoding="utf-8")
    html_path.write_text(render_html(label, svg), encoding="utf-8")

    png_ok = False
    if args.png:
        png_ok = render_png_from_svg(svg_path, png_path)

    if args.json:
        print(
            json.dumps(
                {
                    "title": label.title,
                    "target_kind": label.target_kind,
                    "serving_size": label.serving_size,
                    "headline": {label.calories_label: label.calories_value},
                    "rows": [
                        {"name": r[0], "value": r[1], "badge": r[2], "subrow": r[3]}
                        for r in label.rows
                    ],
                    "ingredients": label.ingredients,
                    "warnings": label.warnings,
                    "svg": str(svg_path),
                    "html": str(html_path),
                    "png": str(png_path) if png_ok else None,
                },
                indent=2,
            )
        )
    else:
        print(f"Generated: {svg_path}")
        print(f"Generated: {html_path}")
        if args.png:
            print(f"Generated: {png_path}" if png_ok else "PNG skipped (headless Chrome not found)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
