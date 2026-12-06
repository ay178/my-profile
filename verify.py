"""Comprehensive verification suite + headless Chrome screenshot harness (paused at 9s)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

PLACEHOLDER_PATTERNS = [
    r"\bTODO\b",
    r"\bFIXME\b",
    r"lorem ipsum",
    r"placeholder",
    r"example\.com",
    r"your name",
    r"project in IRON-LABS",
    r"project in collegeerp",
    r"project in erp-frontend",
    r"project in turstmesh",
]

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "google-chrome",
    "chromium",
    "chrome",
]


def find_browser() -> str | None:
    import shutil
    for cand in CHROME_CANDIDATES:
        if Path(cand).exists():
            return cand
        found = shutil.which(cand)
        if found:
            return found
    return None


def check_svgs(root: Path, expected_name: str, gh: dict) -> list[str]:
    errors: list[str] = []
    assets_dir = root / "assets"
    svg_files = sorted(assets_dir.glob("*.svg"))
    if not svg_files:
        return ["No SVG files found in assets/"]

    for svg_path in svg_files:
        size = svg_path.stat().st_size
        if size >= 2.5 * 1024 * 1024:
            errors.append(f"{svg_path.name}: exceeds 2.5 MB ({size} bytes)")

        raw = svg_path.read_text(encoding="utf-8")

        # 1. Valid XML
        try:
            tree = ET.fromstring(raw)
        except ET.ParseError as e:
            errors.append(f"{svg_path.name}: XML parse error: {e}")
            continue

        # 2. No SMIL <animate*>, no <script>
        for elem in tree.iter():
            tag = elem.tag.split("}")[-1].lower()
            if tag.startswith("animate") or tag == "set" or tag == "script":
                errors.append(f"{svg_path.name}: forbidden element <{tag}>")

        # 3. No external URLs (ignoring XML namespace xmlns="http://www.w3.org/2000/svg")
        cleaned_for_url = re.sub(r'xmlns(?::\w+)?="http://www\.w3\.org/[^"]*"', "", raw)
        if re.search(r"https?://", cleaned_for_url, re.I):
            errors.append(f"{svg_path.name}: contains external URL")

        # 4. Title present
        has_title = any(el.tag.split("}")[-1] == "title" and (el.text or "").strip() for el in tree.iter())
        if not has_title:
            errors.append(f"{svg_path.name}: missing <title>")

        # 5. No placeholder text
        for pat in PLACEHOLDER_PATTERNS:
            if re.search(pat, raw, re.I):
                errors.append(f"{svg_path.name}: matched placeholder pattern {pat!r}")

    # Hero-specific checks: >= 3,000 intro circles & 1 character <tspan> per letter of name
    hero_path = assets_dir / "hero.svg"
    if not hero_path.exists():
        errors.append("Missing assets/hero.svg")
    else:
        hero_tree = ET.fromstring(hero_path.read_text(encoding="utf-8"))
        intro_circles = [
            el for el in hero_tree.iter()
            if el.tag.split("}")[-1] == "circle" and el.attrib.get("class") == "d"
        ]
        if len(intro_circles) < 3000:
            errors.append(f"hero.svg: only {len(intro_circles)} intro circles (< 3000)")

        # Reconstruct character tspans across <text> elements
        matched_name_chars = 0
        text_reconstructed = []
        for el in hero_tree.iter():
            if el.tag.split("}")[-1] == "text":
                tspans = [c for c in el if c.tag.split("}")[-1] == "tspan"]
                if tspans:
                    txt = "".join((c.text or "").replace("\xa0", " ") for c in tspans)
                    text_reconstructed.append((txt, len(tspans)))

        # Check expected_name appears across one or wrapped lines with 1 tspan per char
        joined_texts = " ".join(t for t, _ in text_reconstructed)
        if expected_name not in joined_texts:
            errors.append(f"hero.svg: name {expected_name!r} not found in animated tspans")
        else:
            # Verify each line containing part of expected_name has len(tspans) == len(line)
            for txt, cnt in text_reconstructed:
                if txt and any(part in txt for part in expected_name.split()):
                    if cnt != len(txt):
                        errors.append(f"hero.svg: tspan count {cnt} != char count {len(txt)} for {txt!r}")

    # Stats & About data match checks
    stats_raw = (assets_dir / "stats.svg").read_text(encoding="utf-8")
    st = gh["stats"]
    for key in ("stars", "forks", "followers", "contributions_last_year", "repos"):
        val_str = str(st[key])
        if f">{val_str}<" not in stats_raw:
            errors.append(f"stats.svg: missing stat {key}={val_str}")

    about_raw = (assets_dir / "about.svg").read_text(encoding="utf-8")
    for r in gh["top_repos"][:4]:
        if r["name"] not in about_raw:
            errors.append(f"about.svg: missing top repo {r['name']!r}")
        if (r.get("pushed_at") or "")[:10] not in about_raw:
            errors.append(f"about.svg: missing pushed_at date for {r['name']!r}")

    # README image checks
    readme_text = (root / "README.md").read_text(encoding="utf-8")
    for m in re.finditer(r'<img\s+[^>]*src="([^"]+)"', readme_text):
        src = m.group(1)
        if not src.startswith("http") and not (root / src).exists():
            errors.append(f"README.md: missing local image {src}")

    return errors


def screenshot_sections(
    root: Path,
    out_dir: Path,
    tag: str = "default",
    only_sections: list[str] | None = None,
    include_full: bool = True,
) -> list[Path]:
    """Use headless Chrome with animations paused at 9s to screenshot each SVG and check overlaps."""
    browser = find_browser()
    if not browser:
        raise RuntimeError("No Chromium/Chrome/Edge browser found for screenshots.")

    out_dir.mkdir(parents=True, exist_ok=True)
    all_sections = [
        ("hero", 1000, 480),
        ("header_about", 1000, 76),
        ("about", 1000, 540),
        ("divider", 1000, 44),
        ("header_stats", 1000, 76),
        ("stats", 1000, 680),
        ("footer", 1000, 110),
    ]
    sections = [s for s in all_sections if not only_sections or s[0] in only_sections]

    captured: list[Path] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for name, w, h in sections:
            svg_text = (root / "assets" / f"{name}.svg").read_text(encoding="utf-8")
            html_path = tmp_dir / f"{name}.html"
            html_content = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  html, body {{ margin: 0; padding: 0; background: #0b0716; width: {w}px; height: {h}px; overflow: hidden; }}
  svg {{ display: block; width: {w}px; height: {h}px; }}
</style>
</head>
<body>
{svg_text}
<script>
  try {{
    const anims = document.getAnimations({{ subtree: true }});
    for (const a of anims) {{
      a.pause();
      a.currentTime = 9000;
    }}
  }} catch (e) {{}}
</script>
</body>
</html>"""
            html_path.write_text(html_content, encoding="utf-8")
            png_path = out_dir / f"{tag}_{name}.png"
            cmd = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--window-size={w},{h}",
                f"--screenshot={png_path}",
                html_path.resolve().as_uri(),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            captured.append(png_path)

        if include_full:
            stacked_svgs = "\n".join(
                f'<div style="margin-bottom:8px">{(root / "assets" / f"{n}.svg").read_text(encoding="utf-8")}</div>'
                for n, _, _ in all_sections
            )
            full_html = tmp_dir / "full.html"
            full_h = sum(h + 8 for _, _, h in all_sections) + 24
            full_html.write_text(
                f"""<!DOCTYPE html><html><head><meta charset="utf-8"/>
<style>html,body{{margin:0;padding:12px 0;background:#0d1117;width:1000px;}}</style></head>
<body>{stacked_svgs}
<script>
  try {{
    for (const a of document.getAnimations({{ subtree: true }})) {{
      a.pause();
      a.currentTime = 9000;
    }}
  }} catch (e) {{}}
</script></body></html>""",
                encoding="utf-8",
            )
            full_png = out_dir / f"{tag}_full.png"
            subprocess.run(
                [
                    browser,
                    "--headless=new",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    f"--window-size=1000,{full_h}",
                    f"--screenshot={full_png}",
                    full_html.resolve().as_uri(),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            captured.append(full_png)

        # Check text bounding boxes via --dump-dom
        layout_targets = [(n, w, h) for n, w, h in sections if n in ("hero", "about", "stats")]
        for check_name, cw, ch in layout_targets:
            svg_text = (root / "assets" / f"{check_name}.svg").read_text(encoding="utf-8")
            chk_html = tmp_dir / f"chk_{check_name}.html"
            chk_html.write_text(
                f"""<!DOCTYPE html><html><body style="margin:0;width:{cw}px;height:{ch}px;">
{svg_text}
<script>
  for (const a of document.getAnimations({{ subtree: true }})) {{ a.pause(); a.currentTime = 9000; }}
  const issues = [];
  const texts = document.querySelectorAll('svg text');
  for (const t of texts) {{
    const r = t.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right > {cw} - 4 || r.left < 0 || r.bottom > {ch} - 2 || r.top < 0) {{
      issues.push('CLIP:' + t.textContent.slice(0,30) + ' rect=' + JSON.stringify([r.left,r.top,r.right,r.bottom]));
    }}
    if ('{check_name}' === 'hero') {{
      const img = document.querySelector('image.portrait-img');
      if (img) {{
        const ir = img.getBoundingClientRect();
        if (r.right > ir.left - 8 && r.bottom > ir.top && r.top < ir.bottom) {{
          issues.push('PORTRAIT_OVERLAP:' + t.textContent.slice(0,30) + ' textRight=' + r.right.toFixed(1) + ' portraitLeft=' + ir.left.toFixed(1));
        }}
      }}
    }}
  }}
  document.title = issues.length ? 'ISSUES:' + issues.join('|') : 'OK';
</script></body></html>""",
                encoding="utf-8",
            )
            dom_out = subprocess.check_output(
                [
                    browser,
                    "--headless=new",
                    "--disable-gpu",
                    f"--window-size={cw},{ch}",
                    "--dump-dom",
                    chk_html.resolve().as_uri(),
                ],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            m = re.search(r"<title>(.*?)</title>", dom_out, re.S)
            status = m.group(1).strip() if m else "UNKNOWN"
            print(f"[verify:{tag}:{check_name}] layout check -> {status}")
            if status != "OK":
                raise AssertionError(f"Layout issue in {tag}/{check_name}: {status}")

    return captured


def main() -> None:
    root = Path(__file__).resolve().parent
    gh = json.loads((root / "cache" / "github_data.json").read_text(encoding="utf-8"))
    errs = check_svgs(root, "Ayush Verma", gh)
    if errs:
        for e in errs:
            print("ERROR:", e)
        sys.exit(1)
    print("[verify] All XML, SMIL, URL, size, circle-count, tspan, and data-match checks PASSED.")

    shots = screenshot_sections(root, root / "verify_screenshots", tag="ayush")
    print(f"[verify] Captured {len(shots)} screenshots for Ayush Verma in verify_screenshots/.")

    # Stress-test long name + long role, verify & screenshot, then restore real profile
    long_name = "Alexandrina Bartholomew-Vandenberg III"
    long_role = "Principal Distributed Systems & Machine Learning Infrastructure Architect"
    print(f"[verify] Running long-name + long-role layout test...")
    try:
        subprocess.run(
            [sys.executable, str(root / "build.py"), "--offline", "--name", long_name, "--role", long_role],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        long_errs = check_svgs(root, long_name, gh)
        if long_errs:
            for e in long_errs:
                print("LONG-TEST ERROR:", e)
            sys.exit(1)
        long_shots = screenshot_sections(
            root, root / "verify_screenshots", tag="longtest", only_sections=["hero", "about"], include_full=False
        )
        print(f"[verify] Captured {len(long_shots)} long-name/role screenshots in verify_screenshots/.")
    finally:
        print("[verify] Restoring Ayush Verma profile...")
        subprocess.run([sys.executable, str(root / "build.py"), "--offline"], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
