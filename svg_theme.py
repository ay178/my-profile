"""Shared dreamy lavender theme primitives, typography fit helpers, and XML utilities."""

from __future__ import annotations

import base64
import random
from pathlib import Path


PALETTE = {
    "bg_top": "#0b0716",
    "bg_mid": "#160f2d",
    "bg_bot": "#1c1338",
    "surface": "rgba(28, 19, 54, 0.72)",
    "surface_border": "rgba(216, 180, 254, 0.22)",
    "lavender": "#d8b4fe",
    "lilac": "#c4b5fd",
    "soft_white": "#f5f0ff",
    "muted": "#b8a9d9",
    "dim": "#8b7aa8",
    "glow": "#a78bfa",
    # 3 colour-blind-safe chart colours harmonized for dark lavender backgrounds
    "chart": ["#c084fc", "#38bdf8", "#fbbf24"],
}


def esc(text: str) -> str:
    """Escape XML special characters including & as &amp;."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def b64_webp(path: Path) -> str:
    """Return data URI for a WebP image."""
    raw = path.read_bytes()
    return "data:image/webp;base64," + base64.b64encode(raw).decode("ascii")


def estimate_text_width(text: str, font_size: float, char_factor: float = 0.56) -> float:
    """Conservative pixel width estimate for sans/mono SVG text across renderers."""
    wide = sum(1 for ch in text if ch in "WMQG@%&mwm")
    narrow = sum(1 for ch in text if ch in "ilIjtf1.,:;!|' ")
    normal = len(text) - wide - narrow
    units = normal * char_factor + wide * (char_factor * 1.24) + narrow * (char_factor * 0.56)
    return units * font_size


def fit_font_size(
    text: str,
    max_width: float,
    base_size: float,
    min_size: float = 11.0,
    char_factor: float = 0.57,
) -> float:
    """Scale font size down smoothly when needed so text fits inside max_width."""
    if not text:
        return base_size
    est = estimate_text_width(text, base_size, char_factor=char_factor)
    if est <= max_width:
        return base_size
    scaled = base_size * (max_width / max(est, 1.0))
    return round(max(min_size, min(base_size, scaled)), 2)


def wrap_lines(
    text: str,
    max_width: float,
    font_size: float,
    max_lines: int = 2,
    char_factor: float = 0.55,
) -> list[str]:
    """Wrap text cleanly within max_width and max_lines, adding ellipsis if truncated."""
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if estimate_text_width(cand, font_size, char_factor) <= max_width:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines:
                    # Append ellipsis cleanly to the last kept line
                    last = lines[-1]
                    while last and estimate_text_width(last + "…", font_size, char_factor) > max_width:
                        last = last[:-1].rstrip()
                    lines[-1] = last + "…"
                    return lines
                cur = w
            else:
                # Single very long word: slice cleanly
                chunk = w
                while chunk and estimate_text_width(chunk + "…", font_size, char_factor) > max_width:
                    chunk = chunk[:-1]
                lines.append((chunk or w[:4]) + "…")
                if len(lines) >= max_lines:
                    return lines
                cur = ""
    if cur:
        if len(lines) < max_lines:
            lines.append(cur)
        else:
            last = lines[-1]
            while last and estimate_text_width(last + "…", font_size, char_factor) > max_width:
                last = last[:-1].rstrip()
            lines[-1] = last + "…"
    return lines


def render_dreamy_shell(
    width: int,
    height: int,
    seed: int,
    title: str,
    body_svg: str,
    extra_defs: str = "",
    extra_css: str = "",
    uid: str = "s",
    bokeh_count: int = 14,
    star_count: int = 24,
) -> str:
    """Wrap section content in a 1000px-wide dreamy lavender SVG with CSS @keyframes only."""
    rng = random.Random(seed)

    # Generate drifting aurora blobs (soft radial gradients, no hard rectangle clipping)
    auroras = [
        (width * 0.18, height * 0.28, max(width, height) * 0.34, "a1", "auroraA 18s ease-in-out infinite"),
        (width * 0.78, height * 0.24, max(width, height) * 0.32, "a2", "auroraB 22s ease-in-out infinite"),
        (width * 0.52, height * 0.85, max(width, height) * 0.30, "a3", "auroraC 25s ease-in-out infinite"),
    ]
    aurora_markup = "\n".join(
        f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#{uid}_{gid})" style="animation:{anim}"/>'
        for cx, cy, r, gid, anim in auroras
    )

    # Soft bokeh orbs
    bokeh_items = []
    for i in range(bokeh_count):
        bx = rng.uniform(24, width - 24)
        by = rng.uniform(18, height - 18)
        br = rng.uniform(8, 30)
        op = rng.uniform(0.05, 0.16)
        dur = rng.uniform(9.0, 17.0)
        del_s = rng.uniform(-8.0, 0.0)
        gid = f"{uid}_bk{i % 2}"
        bokeh_items.append(
            f'    <circle cx="{bx:.1f}" cy="{by:.1f}" r="{br:.1f}" fill="url(#{gid})" opacity="{op:.2f}" '
            f'style="animation:bokehFloat {dur:.1f}s ease-in-out {del_s:.1f}s infinite"/>'
        )

    # Twinkling stars (soft glowing dots + occasional subtle 4-point sparkle)
    star_items = []
    for i in range(star_count):
        sx = rng.uniform(18, width - 18)
        sy = rng.uniform(14, height - 14)
        sr = rng.uniform(0.7, 1.8)
        dur = rng.uniform(2.8, 6.2)
        del_s = rng.uniform(-5.0, 0.0)
        col = "#f5f0ff" if i % 3 == 0 else ("#d8b4fe" if i % 3 == 1 else "#c4b5fd")
        if i % 5 == 0:
            # Tiny soft 4-point sparkle
            sp = sr * 2.8
            star_items.append(
                f'    <g transform="translate({sx:.1f},{sy:.1f})" style="animation:twinkle {dur:.1f}s ease-in-out {del_s:.1f}s infinite">'
                f'<path d="M0,{-sp:.1f} Q0,0 {sp:.1f},0 Q0,0 0,{sp:.1f} Q0,0 {-sp:.1f},0 Q0,0 0,{-sp:.1f} Z" fill="{col}" opacity="0.85"/>'
                f'<circle cx="0" cy="0" r="{sr*0.7:.1f}" fill="#ffffff"/></g>'
            )
        else:
            star_items.append(
                f'    <circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.1f}" fill="{col}" '
                f'style="animation:twinkle {dur:.1f}s ease-in-out {del_s:.1f}s infinite"/>'
            )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{esc(title)}">
  <title>{esc(title)}</title>
  <defs>
    <linearGradient id="{uid}_bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0b0716"/>
      <stop offset="50%" stop-color="#150e2b"/>
      <stop offset="100%" stop-color="#1d1339"/>
    </linearGradient>
    <radialGradient id="{uid}_a1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#a855f7" stop-opacity="0.20"/>
      <stop offset="55%" stop-color="#7c3aed" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#7c3aed" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}_a2" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#c084fc" stop-opacity="0.18"/>
      <stop offset="55%" stop-color="#6d28d9" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#6d28d9" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}_a3" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#e879f9" stop-opacity="0.13"/>
      <stop offset="60%" stop-color="#7e22ce" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#7e22ce" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}_bk0" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#f3e8ff" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#c4b5fd" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="#c4b5fd" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}_bk1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ddd6fe" stop-opacity="0.9"/>
      <stop offset="55%" stop-color="#a78bfa" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#a78bfa" stop-opacity="0"/>
    </radialGradient>
    <pattern id="{uid}_dots" width="18" height="18" patternUnits="userSpaceOnUse">
      <circle cx="9" cy="9" r="0.85" fill="#c4b5fd" fill-opacity="0.13"/>
    </pattern>
    <filter id="{uid}_textGlow" x="-20%" y="-30%" width="140%" height="160%">
      <feGaussianBlur stdDeviation="3.2" result="blur"/>
      <feColorMatrix in="blur" type="matrix" values="0 0 0 0 0.78  0 0 0 0 0.65  0 0 0 0 0.99  0 0 0 0.55 0" result="lavBlur"/>
      <feMerge>
        <feMergeNode in="lavBlur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="{uid}_softGlow" filterUnits="userSpaceOnUse" x="-20" y="-20" width="{width + 40}" height="{height + 40}">
      <feGaussianBlur stdDeviation="2.4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="{uid}_cardClip">
      <rect x="0" y="0" width="{width}" height="{height}" rx="18"/>
    </clipPath>
{extra_defs}
  </defs>
  <style>
    .font-sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; }}
    .font-mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    @keyframes auroraA {{
      0%, 100% {{ transform: translate(0px, 0px) scale(1); }}
      50% {{ transform: translate(26px, -16px) scale(1.08); }}
    }}
    @keyframes auroraB {{
      0%, 100% {{ transform: translate(0px, 0px) scale(1); }}
      50% {{ transform: translate(-24px, 18px) scale(1.07); }}
    }}
    @keyframes auroraC {{
      0%, 100% {{ transform: translate(0px, 0px) scale(1); }}
      50% {{ transform: translate(18px, -14px) scale(1.06); }}
    }}
    @keyframes bokehFloat {{
      0%, 100% {{ transform: translateY(0px) scale(1); }}
      50% {{ transform: translateY(-10px) scale(1.06); }}
    }}
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.18; transform: scale(0.82); }}
      50% {{ opacity: 0.95; transform: scale(1.15); }}
    }}
{extra_css}
  </style>
  <g clip-path="url(#{uid}_cardClip)">
    <rect x="0" y="0" width="{width}" height="{height}" fill="url(#{uid}_bg)"/>
    <rect x="0" y="0" width="{width}" height="{height}" fill="url(#{uid}_dots)"/>
{aurora_markup}
{chr(10).join(bokeh_items)}
{chr(10).join(star_items)}
{body_svg}
    <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="17.5" fill="none" stroke="#d8b4fe" stroke-opacity="0.18" stroke-width="1.2"/>
  </g>
</svg>
"""
