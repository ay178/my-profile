"""Regenerate portrait assets, animated lavender SVGs, and README.md in one command."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def _ensure_venv() -> None:
    """If PIL/numpy are missing in current interpreter, re-run using local .venv if present."""
    try:
        import PIL  # noqa: F401
        import numpy  # noqa: F401
        return
    except ImportError:
        import subprocess
        root = Path(__file__).resolve().parent
        for cand in (
            root / ".venv" / "Scripts" / "python.exe",
            root / ".venv" / "bin" / "python3",
            root / ".venv" / "bin" / "python",
        ):
            if cand.exists() and Path(sys.executable).resolve() != cand.resolve():
                rc = subprocess.call([str(cand), *sys.argv])
                sys.exit(rc)
        raise


_ensure_venv()

from github_data import fetch_github_profile  # noqa: E402
from portrait import build_portrait_assets  # noqa: E402
from svg_sections import (  # noqa: E402
    build_about_svg,
    build_divider_svg,
    build_footer_svg,
    build_header_svg,
    build_hero_svg,
    build_stats_svg,
)

DEFAULT_PROFILE = {
    "photo": "me.jpg",
    "name": "Ayush Verma",
    "username": "ay178",
    "role": "Software Engineer",
    "extra": "Raj Kumar Goel Institute of Technology",
    "tagline": "Building full-stack web apps & AI systems in Python and JavaScript.",
    "phrases": [
        "full-stack web & AI engineering",
        "multi-agent & federated systems",
        "crafting with Python & JavaScript",
    ],
}


def find_photo(root: Path, configured: str) -> Path:
    p = root / configured
    if p.exists():
        return p
    for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
        matches = sorted(root.glob(ext))
        if matches:
            return matches[0]
    raise FileNotFoundError(f"Portrait photo not found: {p}")


def build_readme(profile: dict, gh: dict) -> str:
    username = profile["username"]
    name = profile["name"]
    st = gh["stats"]

    # Real shields.io badges using verified GitHub profile & fetched stats
    badges = [
        f'  <a href="https://github.com/{username}"><img src="https://img.shields.io/badge/GitHub-%40{username}-b794f4?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;labelColor=160f2d" alt="GitHub @{username}"/></a>',
        f'  <a href="https://github.com/{username}?tab=followers"><img src="https://img.shields.io/badge/Followers-{st["followers"]}-c084fc?style=for-the-badge&amp;labelColor=160f2d" alt="Followers: {st["followers"]}"/></a>',
        f'  <a href="https://github.com/{username}?tab=repositories"><img src="https://img.shields.io/badge/Public%20Repos-{st["repos"]}-38bdf8?style=for-the-badge&amp;labelColor=160f2d" alt="Public Repos: {st["repos"]}"/></a>',
        f'  <a href="https://github.com/{username}?tab=stars"><img src="https://img.shields.io/badge/Total%20Stars-{st["stars"]}-fbbf24?style=for-the-badge&amp;labelColor=160f2d" alt="Total Stars: {st["stars"]}"/></a>',
    ]

    return f"""<div align="center">

<img src="assets/hero.svg" width="100%" alt="{name} — {profile['role']} hero banner"/>

<p align="center">
{chr(10).join(badges)}
</p>

<img src="assets/header_about.svg" width="100%" alt="About and featured repositories section header"/>

<img src="assets/about.svg" width="100%" alt="Developer ID card and top public repositories for @{username}"/>

<img src="assets/divider.svg" width="100%" alt="Section divider"/>

<img src="assets/header_stats.svg" width="100%" alt="GitHub analytics section header"/>

<img src="assets/stats.svg" width="100%" alt="GitHub statistics, 30-day charts, and language breakdown for @{username}"/>

<img src="assets/footer.svg" width="100%" alt="Profile footer for {name}"/>

</div>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build animated lavender GitHub profile SVGs and README.")
    parser.add_argument("--name", default=DEFAULT_PROFILE["name"])
    parser.add_argument("--role", default=DEFAULT_PROFILE["role"])
    parser.add_argument("--extra", default=DEFAULT_PROFILE["extra"])
    parser.add_argument("--tagline", default=DEFAULT_PROFILE["tagline"])
    parser.add_argument("--offline", action="store_true", help="Use cached GitHub JSON if available.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    cache_path = root / "cache" / "github_data.json"

    profile = dict(DEFAULT_PROFILE)
    profile["name"] = args.name
    profile["role"] = args.role
    profile["extra"] = args.extra
    profile["tagline"] = args.tagline

    photo_path = find_photo(root, profile["photo"])
    print(f"[build] Processing portrait from {photo_path.name}...")
    portrait_res = build_portrait_assets(photo_path, assets_dir)
    print(f"[build] Generated {len(portrait_res['intro_dots'])} intro hex dots.")

    if args.offline and cache_path.exists():
        import json
        gh = json.loads(cache_path.read_text(encoding="utf-8"))
        print(f"[build] Loaded cached GitHub data ({gh.get('fetched_at')}).")
    else:
        print(f"[build] Fetching GitHub data for @{profile['username']}...")
        gh = fetch_github_profile(profile["username"], cache_path=cache_path)
        print(f"[build] Fetched via {gh['source']} ({len(gh['top_repos'])} top repos).")

    outputs = {
        "hero.svg": build_hero_svg(profile, portrait_res),
        "header_about.svg": build_header_svg("hdrA", 601, "IDENTITY & PROJECTS", "About & Featured Repositories"),
        "about.svg": build_about_svg(profile, gh, portrait_res["avatar_webp"]),
        "divider.svg": build_divider_svg(),
        "header_stats.svg": build_header_svg("hdrS", 602, "LIVE TELEMETRY", "GitHub Activity & Breakdown"),
        "stats.svg": build_stats_svg(gh),
        "footer.svg": build_footer_svg(profile, gh["fetched_at"]),
    }

    for fname, content in outputs.items():
        out_file = assets_dir / fname
        out_file.write_text(content, encoding="utf-8")
        size_kb = out_file.stat().st_size / 1024.0
        print(f"[build] Wrote assets/{fname} ({size_kb:.1f} KB)")

    readme_path = root / "README.md"
    readme_path.write_text(build_readme(profile, gh), encoding="utf-8")
    print("[build] Wrote README.md")


if __name__ == "__main__":
    main()
