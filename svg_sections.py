"""Generate all 1000px-wide animated lavender SVGs using CSS @keyframes only."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

from svg_theme import (
    PALETTE,
    b64_webp,
    esc,
    fit_font_size,
    render_dreamy_shell,
    wrap_lines,
)

CHART_COLORS = PALETTE["chart"]  # ['#c084fc', '#38bdf8', '#fbbf24']


def _typing_tspans(
    text: str,
    start_delay: float,
    char_step: float,
    x: float,
    y: float,
    font_size: float,
    fill: str,
    cls: str = "font-sans",
    weight: str = "600",
    letter_spacing: str = "0",
    filter_attr: str = "",
) -> tuple[str, float]:
    """Emit <text> with one animated <tspan> per character (fill-opacity 0 -> 1)."""
    tspans = []
    t = start_delay
    for ch in text:
        safe_ch = "&#160;" if ch == " " else esc(ch)
        tspans.append(
            f'<tspan style="fill-opacity:0;animation:charIn 0.09s ease-out {t:.3f}s forwards">{safe_ch}</tspan>'
        )
        t += char_step
    f_attr = f' filter="{filter_attr}"' if filter_attr else ""
    ls_attr = f' letter-spacing="{letter_spacing}"' if letter_spacing != "0" else ""
    svg = (
        f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{font_size:.1f}" '
        f'font-weight="{weight}" fill="{fill}"{ls_attr}{f_attr}>{"".join(tspans)}</text>'
    )
    return svg, t


def build_hero_svg(profile: dict[str, Any], portrait_res: dict[str, Any]) -> str:
    """Build 1000x480 Hero SVG with scatter-to-portrait dots, light sweep, typing intro, and looping phrases."""
    uid = "hero"
    hx0, hy0, hx1, hy1 = portrait_res["portrait_box"]
    pw = hx1 - hx0
    ph = hy1 - hy0
    portrait_uri = b64_webp(portrait_res["portrait_webp"])

    # Left column safe text bounds (portrait begins at hx0=590 -> keep text <= 562)
    text_x = 50.0
    max_text_w = 506.0

    name = profile["name"]
    role = profile["role"]
    extra = profile["extra"]
    tagline = profile["tagline"]
    phrases = profile["phrases"][:3]

    elems: list[str] = []
    t_cur = 0.15

    # 1. "HI, I'M"
    hi_svg, t_cur = _typing_tspans(
        "HI, I'M",
        start_delay=t_cur,
        char_step=0.045,
        x=text_x,
        y=82.0,
        font_size=13.5,
        fill=PALETTE["lilac"],
        cls="font-mono",
        weight="700",
        letter_spacing="3.2",
    )
    elems.append(hi_svg)

    # 2. Name (auto-wrap to 2 lines if super long, auto-fit font size so never reaches portrait)
    y_cursor = 136.0
    name_size = fit_font_size(name, max_text_w, base_size=46.0, min_size=26.0, char_factor=0.58)
    if name_size < 31.0:
        name_lines = wrap_lines(name, max_text_w, 32.0, max_lines=2, char_factor=0.58)
        name_size = min(32.0, min(fit_font_size(ln, max_text_w, 32.0, 22.0, 0.58) for ln in name_lines))
    else:
        name_lines = [name]

    for ln in name_lines:
        ln_svg, t_cur = _typing_tspans(
            ln,
            start_delay=t_cur + 0.05,
            char_step=0.042,
            x=text_x,
            y=y_cursor,
            font_size=name_size,
            fill=PALETTE["soft_white"],
            cls="font-sans",
            weight="800",
            filter_attr=f"url(#{uid}_textGlow)",
        )
        elems.append(ln_svg)
        y_cursor += name_size * 1.15

    # 3. Role line (auto-fit / wrap up to 2 lines)
    y_cursor += 6.0
    role_lines = wrap_lines(role, max_text_w, 21.0, max_lines=2, char_factor=0.55)
    role_size = min(21.0, min(fit_font_size(ln, max_text_w, 21.0, 14.5, 0.56) for ln in role_lines))
    for ln in role_lines:
        ln_svg, t_cur = _typing_tspans(
            ln,
            start_delay=t_cur + 0.04,
            char_step=0.025,
            x=text_x,
            y=y_cursor,
            font_size=role_size,
            fill=PALETTE["lavender"],
            cls="font-sans",
            weight="600",
        )
        elems.append(ln_svg)
        y_cursor += role_size * 1.28

    # 4. Extra line (school / company)
    y_cursor += 4.0
    extra_lines = wrap_lines(extra, max_text_w, 15.0, max_lines=2, char_factor=0.54)
    extra_size = min(15.0, min(fit_font_size(ln, max_text_w, 15.0, 12.0, 0.54) for ln in extra_lines))
    for ln in extra_lines:
        ln_svg, t_cur = _typing_tspans(
            ln,
            start_delay=t_cur + 0.03,
            char_step=0.014,
            x=text_x,
            y=y_cursor,
            font_size=extra_size,
            fill=PALETTE["muted"],
            cls="font-sans",
            weight="500",
        )
        elems.append(ln_svg)
        y_cursor += extra_size * 1.32

    # 5. Tagline
    y_cursor += 6.0
    tag_lines = wrap_lines(tagline, max_text_w, 14.0, max_lines=2, char_factor=0.53)
    tag_size = min(14.0, min(fit_font_size(ln, max_text_w, 14.0, 11.5, 0.53) for ln in tag_lines))
    for ln in tag_lines:
        ln_svg, t_cur = _typing_tspans(
            ln,
            start_delay=t_cur + 0.03,
            char_step=0.012,
            x=text_x,
            y=y_cursor,
            font_size=tag_size,
            fill="#ddd6fe",
            cls="font-sans",
            weight="400",
        )
        elems.append(ln_svg)
        y_cursor += tag_size * 1.34

    # 6. Looping "> phrase" terminal pill at bottom-left
    pill_y = max(348.0, min(408.0, y_cursor + 44.0))
    pill_w = 486.0
    phrase_start = max(2.7, min(3.4, t_cur + 0.15))

    phrase_nodes = []
    for idx, ph_text in enumerate(phrases):
        ph_fit = fit_font_size(f"> {ph_text} _", pill_w - 34.0, 14.0, 11.0, char_factor=0.60)
        # Each phrase occupies 1/3 of a 12s loop (offset so at t=9s phrase 2 is clearly active)
        phrase_nodes.append(
            f'<text x="{text_x + 16:.1f}" y="{pill_y + 24:.1f}" class="font-mono ph ph{idx}" '
            f'font-size="{ph_fit:.1f}" fill="#e9d5ff">'
            f'<tspan fill="#c084fc" font-weight="700">&gt;</tspan> {esc(ph_text)} '
            f'<tspan class="cursor" fill="#d8b4fe">_</tspan></text>'
        )

    terminal_pill = (
        f'<g style="opacity:0;animation:fadeIn 0.5s ease-out {phrase_start - 0.2:.2f}s forwards">'
        f'<rect x="{text_x:.1f}" y="{pill_y:.1f}" width="{pill_w:.1f}" height="38" rx="11" '
        f'fill="rgba(26, 17, 48, 0.78)" stroke="#c4b5fd" stroke-opacity="0.28" stroke-width="1"/>'
        f'{"".join(phrase_nodes)}'
        f'</g>'
    )

    # 7. Intro dots (6,000 - 9,000 circles scattered across card, flying into portrait)
    rng = random.Random(42)
    dot_circles = []
    for x, y, r, col in portrait_res["intro_dots"]:
        sx = rng.uniform(30.0, 970.0)
        sy = rng.uniform(20.0, 460.0)
        dx = sx - x
        dy = sy - y
        # Radial wave delay from center of face outward for organic assembly (~0.0s to 0.58s)
        dist = math.hypot(x - (hx0 + pw * 0.5), y - (hy0 + ph * 0.36))
        delay = min(0.58, dist / 620.0 + rng.uniform(0.0, 0.14))
        dot_circles.append(
            f'<circle class="d" cx="{x}" cy="{y}" r="{r}" fill="{col}" '
            f'style="--dx:{dx:.1f}px;--dy:{dy:.1f}px;--d:{delay:.2f}s"/>'
        )

    portrait_aura = (
        f'<ellipse cx="{hx0 + pw * 0.5:.1f}" cy="{hy0 + ph * 0.45:.1f}" rx="175" ry="200" '
        f'fill="url(#{uid}_pAura)"/>'
    )

    portrait_group = (
        f'<g class="portrait-wrap">'
        f'  <g class="dots-layer">{"".join(dot_circles)}</g>'
        f'  <image class="portrait-img" href="{portrait_uri}" x="{hx0}" y="{hy0}" width="{pw}" height="{ph}" preserveAspectRatio="xMidYMid meet"/>'
        f'  <g clip-path="url(#{uid}_pClip)">'
        f'    <rect class="light-sweep" x="{hx0 - 160}" y="{hy0 - 40}" width="130" height="{ph + 120}" '
        f'fill="url(#{uid}_sweepGrad)" transform="rotate(20 {hx0 + pw * 0.5} {hy0 + ph * 0.5})"/>'
        f'  </g>'
        f'</g>'
    )

    extra_defs = f"""    <radialGradient id="{uid}_pAura" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#c084fc" stop-opacity="0.26"/>
      <stop offset="55%" stop-color="#8b5cf6" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#8b5cf6" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{uid}_sweepGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#f5f0ff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#f5f0ff" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#f5f0ff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="{uid}_pClip">
      <rect x="{hx0}" y="{hy0}" width="{pw}" height="{ph}" rx="12"/>
    </clipPath>"""

    extra_css = f"""    @keyframes charIn {{
      from {{ fill-opacity: 0; }}
      to {{ fill-opacity: 1; }}
    }}
    @keyframes fadeIn {{
      from {{ opacity: 0; transform: translateY(6px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes flyIn {{
      0% {{ transform: translate(var(--dx), var(--dy)) scale(0.35); opacity: 0; }}
      18% {{ opacity: 0.96; }}
      100% {{ transform: translate(0px, 0px) scale(1); opacity: 0.94; }}
    }}
    @keyframes dotsSettle {{
      0%, 72% {{ opacity: 1; }}
      100% {{ opacity: 0.14; }}
    }}
    @keyframes portraitIn {{
      0% {{ opacity: 0; }}
      100% {{ opacity: 1; }}
    }}
    @keyframes sweepMove {{
      0% {{ transform: translateX(-180px) rotate(20deg); opacity: 0; }}
      20% {{ opacity: 0.9; }}
      80% {{ opacity: 0.9; }}
      100% {{ transform: translateX(520px) rotate(20deg); opacity: 0; }}
    }}
    @keyframes phrase0 {{
      0%, 28% {{ opacity: 1; }}
      33%, 100% {{ opacity: 0; }}
    }}
    @keyframes phrase1 {{
      0%, 31% {{ opacity: 0; }}
      35%, 62% {{ opacity: 1; }}
      67%, 100% {{ opacity: 0; }}
    }}
    @keyframes phrase2 {{
      0%, 64% {{ opacity: 0; }}
      68%, 95% {{ opacity: 1; }}
      100% {{ opacity: 0; }}
    }}
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    .d {{ animation: flyIn 2.45s cubic-bezier(0.22, 1, 0.36, 1) var(--d) both; }}
    .dots-layer {{ animation: dotsSettle 3.8s ease-out 0s forwards; }}
    .portrait-img {{ opacity: 0; animation: portraitIn 1.05s ease-out 2.65s forwards; }}
    .light-sweep {{ opacity: 0; animation: sweepMove 1.35s ease-in-out 2.85s both; }}
    .ph {{ opacity: 0; }}
    .ph0 {{ animation: phrase0 12s ease-in-out {phrase_start:.2f}s infinite; }}
    .ph1 {{ animation: phrase1 12s ease-in-out {phrase_start:.2f}s infinite; }}
    .ph2 {{ animation: phrase2 12s ease-in-out {phrase_start:.2f}s infinite; }}
    .cursor {{ animation: blink 0.9s steps(2, start) infinite; }}"""

    body = "\n".join([portrait_aura, portrait_group, *elems, terminal_pill])
    return render_dreamy_shell(
        1000, 480, seed=101, title=f"{name} — Interactive Developer Profile",
        body_svg=body, extra_defs=extra_defs, extra_css=extra_css, uid=uid,
        bokeh_count=16, star_count=28,
    )


def build_header_svg(uid: str, seed: int, eyebrow: str, heading: str) -> str:
    """Build 1000x76 dreamy lavender section header."""
    # Decorative glowing dot cluster on left
    dots = []
    for i, (dx, dy, r, op) in enumerate([
        (36, 38, 4.2, 0.95), (48, 30, 2.6, 0.7), (48, 46, 2.6, 0.7),
        (59, 38, 2.0, 0.55), (27, 29, 1.8, 0.5), (27, 47, 1.8, 0.5),
    ]):
        dots.append(
            f'<circle cx="{dx}" cy="{dy}" r="{r}" fill="#d8b4fe" opacity="{op}" '
            f'style="animation:twinkle {3.0 + i * 0.4:.1f}s ease-in-out {-i * 0.5:.1f}s infinite"/>'
        )
    # Dotted horizon accent line on right
    trail = []
    for i in range(28):
        tx = 420 + i * 19.5
        op = max(0.06, 0.55 - i * 0.018)
        rad = 1.8 if i % 4 == 0 else 1.1
        trail.append(f'<circle cx="{tx:.1f}" cy="44" r="{rad}" fill="#c4b5fd" opacity="{op:.2f}"/>')

    body = (
        f'{"".join(dots)}'
        f'<text x="76" y="30" class="font-mono" font-size="11" font-weight="700" letter-spacing="2.6" fill="#c4b5fd">{esc(eyebrow)}</text>'
        f'<text x="76" y="53" class="font-sans" font-size="22" font-weight="700" fill="#f5f0ff" filter="url(#{uid}_textGlow)">{esc(heading)}</text>'
        f'{"".join(trail)}'
    )
    return render_dreamy_shell(
        1000, 76, seed=seed, title=heading, body_svg=body, uid=uid, bokeh_count=6, star_count=10,
    )


def build_divider_svg() -> str:
    """Build 1000x44 soft dotted wave divider."""
    uid = "div"
    dots = []
    for i in range(47):
        x = 34 + i * 20.2
        y = 22 + 7.5 * math.sin(i * 0.36)
        r = 1.3 + 1.1 * (0.5 + 0.5 * math.cos(i * 0.5))
        op = 0.25 + 0.60 * math.sin(math.pi * i / 46.0)
        delay = (i * 0.11) % 3.0
        col = "#e9d5ff" if i % 5 == 0 else "#c4b5fd"
        dots.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{col}" opacity="{op:.2f}" '
            f'style="animation:twinkle 3.4s ease-in-out -{delay:.2f}s infinite"/>'
        )
    return render_dreamy_shell(
        1000, 44, seed=303, title="Section Divider", body_svg="".join(dots),
        uid=uid, bokeh_count=4, star_count=8,
    )


def _barcode_svg(seed_str: str, x0: float, y0: float, w: float, h: float) -> str:
    """Generate deterministic decorative barcode bars from username."""
    rng = random.Random(seed_str)
    bars = []
    cx = x0
    while cx < x0 + w - 3:
        bw = rng.choice([1.6, 2.2, 3.2, 4.0])
        gap = rng.choice([1.8, 2.4, 3.4])
        if cx + bw > x0 + w:
            break
        op = rng.uniform(0.50, 0.90)
        bars.append(f'<rect x="{cx:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="0.7" fill="#d8b4fe" opacity="{op:.2f}"/>')
        cx += bw + gap
    return "".join(bars)


def build_about_svg(profile: dict[str, Any], gh: dict[str, Any], avatar_webp: Path) -> str:
    """Build 1000x540 About SVG: swinging ID card on lanyard (left) + max 4 repo cards (right)."""
    uid = "about"
    avatar_uri = b64_webp(avatar_webp)
    name = profile["name"]
    role = profile["role"]
    extra = profile["extra"]
    username = profile["username"]
    since_year = (gh.get("user", {}).get("created_at") or "2025")[:4]

    # --- Left: Swinging ID Card on Lanyard ---
    card_x, card_y, card_w, card_h = 54.0, 76.0, 268.0, 434.0
    card_cx = card_x + card_w * 0.5  # 188.0

    # Fit Name / Role / Extra inside ID card width (234px)
    id_max_w = 234.0
    name_lines = wrap_lines(name, id_max_w, 20.0, max_lines=2, char_factor=0.57)
    name_fs = min(20.0, min(fit_font_size(ln, id_max_w, 20.0, 14.0, 0.57) for ln in name_lines))

    role_lines = wrap_lines(role, id_max_w, 13.5, max_lines=2, char_factor=0.55)
    role_fs = min(13.5, min(fit_font_size(ln, id_max_w, 13.5, 11.0, 0.55) for ln in role_lines))

    extra_lines = wrap_lines(extra, id_max_w, 11.5, max_lines=2, char_factor=0.54)
    extra_fs = min(11.5, min(fit_font_size(ln, id_max_w, 11.5, 9.8, 0.54) for ln in extra_lines))

    id_text_elems = []
    ty = 304.0
    for ln in name_lines:
        id_text_elems.append(
            f'<text x="{card_cx:.1f}" y="{ty:.1f}" text-anchor="middle" class="font-sans" '
            f'font-size="{name_fs:.1f}" font-weight="700" fill="#f5f0ff" filter="url(#{uid}_textGlow)">{esc(ln)}</text>'
        )
        ty += name_fs * 1.22

    ty += 4.0
    for ln in role_lines:
        id_text_elems.append(
            f'<text x="{card_cx:.1f}" y="{ty:.1f}" text-anchor="middle" class="font-sans" '
            f'font-size="{role_fs:.1f}" font-weight="600" fill="#d8b4fe">{esc(ln)}</text>'
        )
        ty += role_fs * 1.28

    ty += 5.0
    for ln in extra_lines:
        id_text_elems.append(
            f'<text x="{card_cx:.1f}" y="{ty:.1f}" text-anchor="middle" class="font-sans" '
            f'font-size="{extra_fs:.1f}" font-weight="400" fill="#b8a9d9">{esc(ln)}</text>'
        )
        ty += extra_fs * 1.30

    barcode_y = 434.0
    barcode_svg = _barcode_svg(username, card_x + 28, barcode_y, card_w - 56, 28)

    id_card_group = f"""  <g class="lanyard-card">
    <!-- Lanyard strap & metal clasp -->
    <path d="M {card_cx - 12:.1f},0 L {card_cx - 7:.1f},64 L {card_cx + 7:.1f},64 L {card_cx + 12:.1f},0 Z" fill="url(#{uid}_strap)"/>
    <rect x="{card_cx - 11:.1f}" y="58" width="22" height="16" rx="4" fill="#c4b5fd" fill-opacity="0.45" stroke="#e9d5ff" stroke-opacity="0.65" stroke-width="1"/>
    <circle cx="{card_cx:.1f}" cy="66" r="3" fill="#f5f0ff"/>
    <!-- ID Card Body -->
    <rect x="{card_x:.1f}" y="{card_y:.1f}" width="{card_w:.1f}" height="{card_h:.1f}" rx="18" fill="rgba(26, 17, 48, 0.84)" stroke="#d8b4fe" stroke-opacity="0.32" stroke-width="1.2"/>
    <rect x="{card_x + 8:.1f}" y="{card_y + 8:.1f}" width="{card_w - 16:.1f}" height="{card_h - 16:.1f}" rx="13" fill="none" stroke="#c4b5fd" stroke-opacity="0.12" stroke-width="1"/>
    <!-- Punch slot -->
    <rect x="{card_cx - 22:.1f}" y="{card_y + 14:.1f}" width="44" height="8" rx="4" fill="#0b0716" stroke="#d8b4fe" stroke-opacity="0.35" stroke-width="1"/>
    <!-- Top pass label -->
    <text x="{card_cx:.1f}" y="{card_y + 42:.1f}" text-anchor="middle" class="font-mono" font-size="10.5" font-weight="700" letter-spacing="1.8" fill="#c4b5fd">DEV PASS // @{esc(username)}</text>
    <!-- Headshot -->
    <circle cx="{card_cx:.1f}" cy="202" r="64" fill="none" stroke="#d8b4fe" stroke-opacity="0.45" stroke-width="2" filter="url(#{uid}_softGlow)"/>
    <image href="{avatar_uri}" x="{card_cx - 60:.1f}" y="142" width="120" height="120" clip-path="url(#{uid}_avatarClip)" preserveAspectRatio="xMidYMid slice"/>
    {"".join(id_text_elems)}
    <!-- Divider & barcode -->
    <line x1="{card_x + 24:.1f}" y1="418" x2="{card_x + card_w - 24:.1f}" y2="418" stroke="#c4b5fd" stroke-opacity="0.18" stroke-width="1" stroke-dasharray="2 4"/>
    {barcode_svg}
    <text x="{card_cx:.1f}" y="482" text-anchor="middle" class="font-mono" font-size="10" letter-spacing="2.2" fill="#8b7aa8">GITHUB MEMBER SINCE {esc(since_year)}</text>
  </g>"""

    # --- Right: Up to 4 Top Public Non-Fork Repos (2x2 Grid) ---
    repos = gh.get("top_repos", [])[:4]
    repo_cards: list[str] = []
    grid_x0, grid_y0 = 354.0, 48.0
    cw, ch = 290.0, 212.0
    gap_x, gap_y = 20.0, 20.0

    for idx, r in enumerate(repos):
        col_i = idx % 2
        row_i = idx // 2
        rx = grid_x0 + col_i * (cw + gap_x)
        ry = grid_y0 + row_i * (ch + gap_y)
        delay = 0.25 + idx * 0.18

        rname = r["name"]
        rname_fs = fit_font_size(rname, cw - 68.0, 16.5, 12.5, char_factor=0.58)
        summary = r.get("summary") or f"Public repository {rname}"
        desc_lines = wrap_lines(summary, cw - 36.0, 12.2, max_lines=3, char_factor=0.53)
        lang = r.get("language") or "Multi"
        stars = int(r.get("stargazers_count", 0))
        forks = int(r.get("forks_count", 0))
        pushed = (r.get("pushed_at") or "")[:10] or "N/A"
        accent = CHART_COLORS[idx % len(CHART_COLORS)]

        desc_svg = "".join(
            f'<text x="{rx + 18:.1f}" y="{ry + 74 + li * 18:.1f}" class="font-sans" font-size="12.2" fill="#cfc2e8">{esc(dl)}</text>'
            for li, dl in enumerate(desc_lines)
        )

        # Clean vector repo icon + star icon + fork icon
        repo_icon = (
            f'<g transform="translate({rx + 18:.1f}, {ry + 22:.1f})" fill="none" stroke="{accent}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="M3 2.5A1.5 1.5 0 0 1 4.5 1h9.5v13H4.5A1.5 1.5 0 0 1 3 12.5v-10z"/>'
            f'<path d="M3 11.5h11"/></g>'
        )
        star_icon = (
            f'<path d="M{rx + 18 + 6:.1f},{ry + 165:.1f} l1.7,3.5 3.8,.5 -2.8,2.7 .7,3.8 -3.4,-1.8 -3.4,1.8 .7,-3.8 -2.8,-2.7 3.8,-0.5 z" '
            f'fill="#fbbf24" opacity="0.9"/>'
        )
        fork_icon = (
            f'<g transform="translate({rx + 78:.1f}, {ry + 164:.1f})" fill="none" stroke="#c4b5fd" stroke-width="1.4">'
            f'<circle cx="3" cy="2" r="1.5"/><circle cx="9" cy="2" r="1.5"/><circle cx="6" cy="10" r="1.5"/>'
            f'<path d="M3 3.5v2.5c0 1.2 3 1.2 3 2.5M9 3.5v2.5c0 1.2-3 1.2-3 2.5"/></g>'
        )

        repo_cards.append(
            f'  <g style="opacity:0;animation:cardIn 0.65s ease-out {delay:.2f}s forwards">'
            f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="15" '
            f'fill="rgba(26, 17, 48, 0.78)" stroke="#d8b4fe" stroke-opacity="0.22" stroke-width="1.1"/>'
            f'<circle cx="{rx + cw - 18:.1f}" cy="{ry + 29:.1f}" r="4.2" fill="{accent}" opacity="0.85" filter="url(#{uid}_softGlow)"/>'
            f'{repo_icon}'
            f'<text x="{rx + 40:.1f}" y="{ry + 34:.1f}" class="font-sans" font-size="{rname_fs:.1f}" font-weight="700" fill="#f5f0ff">{esc(rname)}</text>'
            f'{desc_svg}'
            f'<line x1="{rx + 18:.1f}" y1="{ry + 148:.1f}" x2="{rx + cw - 18:.1f}" y2="{ry + 148:.1f}" stroke="#c4b5fd" stroke-opacity="0.14" stroke-width="1"/>'
            f'{star_icon}<text x="{rx + 36:.1f}" y="{ry + 175:.1f}" class="font-mono" font-size="11.5" fill="#e9d5ff">{stars}</text>'
            f'{fork_icon}<text x="{rx + 94:.1f}" y="{ry + 175:.1f}" class="font-mono" font-size="11.5" fill="#e9d5ff">{forks}</text>'
            f'<circle cx="{rx + 23:.1f}" cy="{ry + 194:.1f}" r="4" fill="{accent}"/>'
            f'<text x="{rx + 33:.1f}" y="{ry + 198:.1f}" class="font-sans" font-size="11.5" font-weight="600" fill="#ddd6fe">{esc(lang)}</text>'
            f'<text x="{rx + cw - 18:.1f}" y="{ry + 198:.1f}" text-anchor="end" class="font-mono" font-size="10.5" fill="#9f8ec0">upd {esc(pushed)}</text>'
            f'</g>'
        )

    extra_defs = f"""    <linearGradient id="{uid}_strap" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#8b5cf6" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#c4b5fd" stop-opacity="0.85"/>
    </linearGradient>
    <clipPath id="{uid}_avatarClip">
      <circle cx="{card_cx:.1f}" cy="202" r="60"/>
    </clipPath>"""

    extra_css = f"""    @keyframes lanyardSwing {{
      0%, 100% {{ transform: rotate(-1.8deg); }}
      50% {{ transform: rotate(1.8deg); }}
    }}
    @keyframes cardIn {{
      from {{ opacity: 0; transform: translateY(10px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    .lanyard-card {{
      transform-origin: {card_cx:.1f}px 4px;
      animation: lanyardSwing 6.4s ease-in-out infinite;
    }}"""

    body = id_card_group + "\n" + "\n".join(repo_cards)
    return render_dreamy_shell(
        1000, 540, seed=202, title=f"About {name} and Top Repositories",
        body_svg=body, extra_defs=extra_defs, extra_css=extra_css, uid=uid,
        bokeh_count=12, star_count=20,
    )


def _format_bytes(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.1f} MB"
    if num_bytes >= 1_000:
        return f"{num_bytes / 1_000:.1f} KB"
    return f"{num_bytes} B"


def _build_line_chart(
    uid: str,
    chart_id: str,
    title: str,
    series: list[tuple[str, int]],
    x: float,
    y: float,
    w: float,
    h: float,
    color: str,
    delay: float,
    total_label: str,
) -> tuple[str, str]:
    """Render an animated draw-in 30-day line chart panel and return (svg, extra_defs)."""
    pad_l, pad_r, pad_t, pad_b = 46.0, 22.0, 52.0, 34.0
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    px0, py0 = x + pad_l, y + pad_t

    vals = [v for _, v in series]
    dates = [d for d, _ in series]
    max_v = max(vals) if vals else 0
    if max_v <= 0:
        y_ceil = 2
    elif max_v == 1:
        y_ceil = 2
    else:
        y_ceil = max_v if max_v % 2 == 0 else max_v + 1

    pts: list[tuple[float, float]] = []
    n = max(1, len(series) - 1)
    for idx, (_, val) in enumerate(series):
        cx = px0 + (idx / n) * plot_w
        cy = py0 + plot_h - (val / y_ceil) * plot_h
        pts.append((cx, cy))

    path_d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area_d = f"M {pts[0][0]:.1f},{py0 + plot_h:.1f} " + " ".join(
        f"L {px:.1f},{py:.1f}" for px, py in pts
    ) + f" L {pts[-1][0]:.1f},{py0 + plot_h:.1f} Z"

    # Compute exact polyline length for stroke-dasharray draw-in animation
    path_len = 0.0
    for i in range(1, len(pts)):
        path_len += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
    path_len = max(10.0, math.ceil(path_len) + 4.0)

    # Horizontal dashed gridlines (0, mid, max)
    grid_svg = []
    for frac, label_v in [(0.0, "0"), (0.5, str(y_ceil // 2) if y_ceil >= 2 else ""), (1.0, str(y_ceil))]:
        gy = py0 + plot_h * (1.0 - frac)
        grid_svg.append(
            f'<line x1="{px0:.1f}" y1="{gy:.1f}" x2="{px0 + plot_w:.1f}" y2="{gy:.1f}" '
            f'stroke="#c4b5fd" stroke-opacity="0.14" stroke-dasharray="3 4"/>'
        )
        if label_v:
            grid_svg.append(
                f'<text x="{px0 - 8:.1f}" y="{gy + 3.5:.1f}" text-anchor="end" class="font-mono" '
                f'font-size="10" fill="#8b7aa8">{label_v}</text>'
            )

    # Start, mid, end date ticks
    date_labels = []
    if dates:
        for frac, d_idx in [(0.0, 0), (0.5, len(dates) // 2), (1.0, len(dates) - 1)]:
            tx = px0 + frac * plot_w
            anchor = "start" if frac == 0.0 else ("end" if frac == 1.0 else "middle")
            date_labels.append(
                f'<text x="{tx:.1f}" y="{py0 + plot_h + 18:.1f}" text-anchor="{anchor}" '
                f'class="font-mono" font-size="9.5" fill="#8b7aa8">{esc(dates[d_idx][5:])}</text>'
            )

    # Subtle dots on non-zero peaks
    peak_dots = []
    for px, py in pts:
        peak_dots.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.2" fill="{color}" opacity="0.75"/>'
        )
    end_x, end_y = pts[-1]

    grad_id = f"{uid}_area_{chart_id}"
    extra_def = f"""    <linearGradient id="{grad_id}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{color}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="{color}" stop-opacity="0.02"/>
    </linearGradient>"""

    svg = (
        f'<g>'
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="15" '
        f'fill="rgba(26, 17, 48, 0.78)" stroke="#d8b4fe" stroke-opacity="0.22" stroke-width="1.1"/>'
        f'<text x="{x + 18:.1f}" y="{y + 28:.1f}" class="font-sans" font-size="14" font-weight="700" fill="#f5f0ff">{esc(title)}</text>'
        f'<text x="{x + w - 18:.1f}" y="{y + 28:.1f}" text-anchor="end" class="font-mono" font-size="11.5" font-weight="600" fill="{color}">{esc(total_label)}</text>'
        f'{"".join(grid_svg)}'
        f'<path d="{area_d}" fill="url(#{grad_id})" style="opacity:0;animation:fadeIn 0.8s ease-out {delay + 0.8:.2f}s forwards"/>'
        f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" '
        f'filter="url(#{uid}_softGlow)" stroke-dasharray="{path_len:.1f}" stroke-dashoffset="{path_len:.1f}" '
        f'style="animation:drawLine_{chart_id} 2.0s ease-out {delay:.2f}s forwards"/>'
        f'<g style="opacity:0;animation:fadeIn 0.6s ease-out {delay + 1.5:.2f}s forwards">{"".join(peak_dots)}'
        f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="4.5" fill="#f5f0ff" stroke="{color}" stroke-width="2" filter="url(#{uid}_softGlow)"/></g>'
        f'{"".join(date_labels)}'
        f'</g>'
    )
    css = (
        f"@keyframes drawLine_{chart_id} {{ "
        f"from {{ stroke-dashoffset: {path_len:.1f}; }} to {{ stroke-dashoffset: 0; }} }}"
    )
    return svg, extra_def, css


def _build_donut_chart(
    uid: str,
    title: str,
    items: list[tuple[str, int, str]],
    x: float,
    y: float,
    w: float,
    h: float,
    center_value: str,
    center_label: str,
    delay: float,
) -> str:
    """Render an animated donut chart using strictly the 3 colour-blind-safe chart colours."""
    total = sum(v for _, v, _ in items)
    cx = x + 108.0
    cy = y + 132.0
    radius = 62.0
    circ = 2.0 * math.pi * radius

    arcs = []
    legend = []
    offset = 0.0

    if total <= 0:
        arcs.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="none" '
            f'stroke="#c4b5fd" stroke-opacity="0.22" stroke-width="18"/>'
        )
        legend.append(
            f'<text x="{x + 210:.1f}" y="{y + 125:.1f}" class="font-sans" font-size="12.5" fill="#b8a9d9">No data recorded yet</text>'
        )
    else:
        for idx, (label, val, detail) in enumerate(items):
            col = CHART_COLORS[idx % 3]
            frac = val / total
            seg_len = max(0.0, frac * circ - (2.0 if len(items) > 1 else 0.0))
            dash_off = -offset
            arcs.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="none" stroke="{col}" '
                f'stroke-width="18" stroke-linecap="butt" '
                f'stroke-dasharray="{seg_len:.2f} {circ:.2f}" stroke-dashoffset="{dash_off:.2f}" '
                f'transform="rotate(-90 {cx:.1f} {cy:.1f})" '
                f'style="opacity:0;animation:fadeIn 0.7s ease-out {delay + idx * 0.22:.2f}s forwards"/>'
            )
            offset += frac * circ

            ly = y + 84.0 + idx * 44.0
            lbl_fit = fit_font_size(label, w - 245.0, 13.0, 10.5, char_factor=0.56)
            pct = frac * 100.0
            legend.append(
                f'<g style="opacity:0;animation:fadeIn 0.6s ease-out {delay + 0.25 + idx * 0.15:.2f}s forwards">'
                f'<circle cx="{x + 214:.1f}" cy="{ly - 4:.1f}" r="5.5" fill="{col}"/>'
                f'<text x="{x + 228:.1f}" y="{ly:.1f}" class="font-sans" font-size="{lbl_fit:.1f}" font-weight="600" fill="#f5f0ff">{esc(label)}</text>'
                f'<text x="{x + 228:.1f}" y="{ly + 16:.1f}" class="font-mono" font-size="11" fill="#b8a9d9">{pct:.1f}% · {esc(detail)}</text>'
                f'</g>'
            )

    return (
        f'<g>'
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="15" '
        f'fill="rgba(26, 17, 48, 0.78)" stroke="#d8b4fe" stroke-opacity="0.22" stroke-width="1.1"/>'
        f'<text x="{x + 18:.1f}" y="{y + 28:.1f}" class="font-sans" font-size="14" font-weight="700" fill="#f5f0ff">{esc(title)}</text>'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="none" stroke="#c4b5fd" stroke-opacity="0.10" stroke-width="18"/>'
        f'{"".join(arcs)}'
        f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" class="font-sans" font-size="18" font-weight="800" fill="#f5f0ff">{esc(center_value)}</text>'
        f'<text x="{cx:.1f}" y="{cy + 20:.1f}" text-anchor="middle" class="font-mono" font-size="9.5" fill="#b8a9d9">{esc(center_label)}</text>'
        f'{"".join(legend)}'
        f'</g>'
    )


def build_stats_svg(gh: dict[str, Any]) -> str:
    """Build 1000x680 GitHub Stats SVG: 5 metric tiles, 2 draw-in 30d line charts, 2 donuts."""
    uid = "stats"
    st = gh["stats"]

    # Row 1: 5 Metric Tiles
    tiles_data = [
        ("STARS", str(st["stars"]), CHART_COLORS[2]),
        ("FORKS", str(st["forks"]), CHART_COLORS[1]),
        ("FOLLOWERS", str(st["followers"]), CHART_COLORS[0]),
        ("CONTRIBUTIONS (1Y)", str(st["contributions_last_year"]), CHART_COLORS[0]),
        ("PUBLIC REPOS", str(st["repos"]), CHART_COLORS[1]),
    ]
    tile_w, tile_h, gap = 174.0, 98.0, 14.5
    tx0, ty0 = 36.0, 32.0
    tiles_svg = []
    for idx, (label, val, col) in enumerate(tiles_data):
        tx = tx0 + idx * (tile_w + gap)
        val_fs = fit_font_size(val, tile_w - 28, 30.0, 20.0, char_factor=0.62)
        tiles_svg.append(
            f'<g style="opacity:0;animation:fadeIn 0.55s ease-out {0.1 + idx * 0.1:.2f}s forwards">'
            f'<rect x="{tx:.1f}" y="{ty0:.1f}" width="{tile_w:.1f}" height="{tile_h:.1f}" rx="14" '
            f'fill="rgba(26, 17, 48, 0.78)" stroke="#d8b4fe" stroke-opacity="0.22" stroke-width="1.1"/>'
            f'<circle cx="{tx + 20:.1f}" cy="{ty0 + 23:.1f}" r="4.5" fill="{col}" filter="url(#{uid}_softGlow)"/>'
            f'<text x="{tx + 32:.1f}" y="{ty0 + 27:.1f}" class="font-mono" font-size="10" font-weight="700" letter-spacing="0.8" fill="#b8a9d9">{esc(label)}</text>'
            f'<text x="{tx + 18:.1f}" y="{ty0 + 73:.1f}" class="font-sans" font-size="{val_fs:.1f}" font-weight="800" fill="#f5f0ff" filter="url(#{uid}_textGlow)">{esc(val)}</text>'
            f'</g>'
        )

    # Row 2: Two 30-day Line Charts
    contrib_30 = st["daily_contributions_30d"]
    contrib_30_sum = sum(v for _, v in contrib_30)
    forks_30 = st["cumulative_forks_30d"]
    forks_end = forks_30[-1][1] if forks_30 else 0

    lc1_svg, lc1_def, lc1_css = _build_line_chart(
        uid, "contrib", "Daily Contributions (Last 30 Days)", contrib_30,
        x=36.0, y=152.0, w=454.0, h=232.0, color=CHART_COLORS[0], delay=0.35,
        total_label=f"{contrib_30_sum} in 30d",
    )
    lc2_svg, lc2_def, lc2_css = _build_line_chart(
        uid, "forks", "Cumulative Forks (Last 30 Days)", forks_30,
        x=510.0, y=152.0, w=454.0, h=232.0, color=CHART_COLORS[1], delay=0.55,
        total_label=f"{forks_end} total",
    )

    # Row 3: Two Donuts (strictly max 3 slices using the 3 colour-blind-safe colours)
    langs_items_raw = list(st.get("languages_by_bytes", {}).items())
    if len(langs_items_raw) > 3:
        top2 = langs_items_raw[:2]
        other_bytes = sum(b for _, b in langs_items_raw[2:])
        lang_slices = [(k, v, _format_bytes(v)) for k, v in top2] + [
            ("Other", other_bytes, _format_bytes(other_bytes))
        ]
    else:
        lang_slices = [(k, v, _format_bytes(v)) for k, v in langs_items_raw]

    total_lang_bytes = sum(v for _, v, _ in lang_slices)
    donut1_svg = _build_donut_chart(
        uid, "Languages by Bytes", lang_slices,
        x=36.0, y=406.0, w=454.0, h=238.0,
        center_value=str(len(langs_items_raw)),
        center_label="LANGUAGES",
        delay=0.75,
    )

    stars_raw = st.get("stars_by_repo", [])
    if len(stars_raw) > 3:
        top2_s = stars_raw[:2]
        other_s = sum(s for _, s in stars_raw[2:])
        star_slices = [(k, v, f"{v} star" + ("s" if v != 1 else "")) for k, v in top2_s] + [
            ("Other repos", other_s, f"{other_s} stars")
        ]
    else:
        star_slices = [(k, v, f"{v} star" + ("s" if v != 1 else "")) for k, v in stars_raw]

    donut2_svg = _build_donut_chart(
        uid, "Stars by Repository", star_slices,
        x=510.0, y=406.0, w=454.0, h=238.0,
        center_value=str(st["stars"]),
        center_label="TOTAL STARS",
        delay=0.95,
    )

    extra_defs = f"{lc1_def}\n{lc2_def}"
    extra_css = f"""    @keyframes fadeIn {{
      from {{ opacity: 0; transform: translateY(6px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    {lc1_css}
    {lc2_css}"""

    body = "\n".join([*tiles_svg, lc1_svg, lc2_svg, donut1_svg, donut2_svg])
    return render_dreamy_shell(
        1000, 680, seed=404, title=f"GitHub Statistics for @{gh['user']['login']}",
        body_svg=body, extra_defs=extra_defs, extra_css=extra_css, uid=uid,
        bokeh_count=14, star_count=22,
    )


def build_footer_svg(profile: dict[str, Any], fetched_at: str) -> str:
    """Build 1000x110 dreamy lavender footer SVG."""
    uid = "footer"
    dots = []
    for i in range(15):
        dx = 360 + i * 20.0
        op = 0.25 + 0.65 * math.sin(math.pi * i / 14.0)
        dots.append(f'<circle cx="{dx:.1f}" cy="30" r="1.5" fill="#d8b4fe" opacity="{op:.2f}"/>')

    body = (
        f'{"".join(dots)}'
        f'<text x="500" y="58" text-anchor="middle" class="font-sans" font-size="14" font-weight="600" fill="#f5f0ff" filter="url(#{uid}_textGlow)">'
        f'{esc(profile["name"])} · @{esc(profile["username"])}</text>'
        f'<text x="500" y="80" text-anchor="middle" class="font-mono" font-size="11" fill="#b8a9d9">'
        f'Auto-refreshed daily from GitHub API · Last build {esc(fetched_at)}</text>'
    )
    return render_dreamy_shell(
        1000, 110, seed=505, title=f"Footer — {profile['name']}",
        body_svg=body, uid=uid, bokeh_count=8, star_count=14,
    )
