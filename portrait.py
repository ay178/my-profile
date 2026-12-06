"""Portrait segmentation, hex-grid dot rendering with bloom & rim glow, face crop, and intro dots."""

from __future__ import annotations

import math
from collections import deque
from pathlib import Path
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _largest_component(mask: np.ndarray) -> np.ndarray:
    """Keep only the largest 4-connected foreground component (removes specks & corner logos)."""
    h, w = mask.shape
    visited = np.zeros((h, w), dtype=bool)
    best_pixels: list[tuple[int, int]] = []

    ys, xs = np.where(mask)
    if len(ys) == 0:
        return mask

    # Seed from center-bottom area first, or scan all unvisited True pixels
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        q = deque([(sy, sx)])
        visited[sy, sx] = True
        comp: list[tuple[int, int]] = []
        while q:
            cy, cx = q.popleft()
            comp.append((cy, cx))
            if cy > 0 and mask[cy - 1, cx] and not visited[cy - 1, cx]:
                visited[cy - 1, cx] = True
                q.append((cy - 1, cx))
            if cy + 1 < h and mask[cy + 1, cx] and not visited[cy + 1, cx]:
                visited[cy + 1, cx] = True
                q.append((cy + 1, cx))
            if cx > 0 and mask[cy, cx - 1] and not visited[cy, cx - 1]:
                visited[cy, cx - 1] = True
                q.append((cy, cx - 1))
            if cx + 1 < w and mask[cy, cx + 1] and not visited[cy, cx + 1]:
                visited[cy, cx + 1] = True
                q.append((cy, cx + 1))
        if len(comp) > len(best_pixels):
            best_pixels = comp

    out = np.zeros((h, w), dtype=bool)
    if best_pixels:
        by, bx = zip(*best_pixels)
        out[np.array(by), np.array(bx)] = True
    return out


def _fill_holes(mask: np.ndarray) -> np.ndarray:
    """Fill interior holes (e.g. teeth, eyes, shirt text) by floodfilling background from borders."""
    h, w = mask.shape
    bg = ~mask
    outside = np.zeros((h, w), dtype=bool)
    q = deque()

    for x in range(w):
        if bg[0, x]:
            outside[0, x] = True
            q.append((0, x))
        if bg[h - 1, x] and not outside[h - 1, x]:
            outside[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg[y, 0] and not outside[y, 0]:
            outside[y, 0] = True
            q.append((y, 0))
        if bg[y, w - 1] and not outside[y, w - 1]:
            outside[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        if cy > 0 and bg[cy - 1, cx] and not outside[cy - 1, cx]:
            outside[cy - 1, cx] = True
            q.append((cy - 1, cx))
        if cy + 1 < h and bg[cy + 1, cx] and not outside[cy + 1, cx]:
            outside[cy + 1, cx] = True
            q.append((cy + 1, cx))
        if cx > 0 and bg[cy, cx - 1] and not outside[cy, cx - 1]:
            outside[cy, cx - 1] = True
            q.append((cy, cx - 1))
        if cx + 1 < w and bg[cy, cx + 1] and not outside[cy, cx + 1]:
            outside[cy, cx + 1] = True
            q.append((cy, cx + 1))

    return ~outside


def _morph_smooth(mask: np.ndarray, radius: int = 3) -> np.ndarray:
    """Morphological close then open using Pillow MinFilter/MaxFilter."""
    img = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    k = radius * 2 + 1
    # Close (dilate -> erode) then open (erode -> dilate)
    img = img.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
    img = img.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k))
    return np.array(img) > 127


def segment_portrait(image_path: Path) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Cut subject out of plain/bokeh background, clean mask, smooth edges, and return RGBA image + face box."""
    src = Image.open(image_path).convert("RGB")
    w0, h0 = src.size

    # Work at ~360px width for crisp & fast segmentation
    work_w = 360
    work_h = max(1, int(round(h0 * work_w / w0)))
    small = src.resize((work_w, work_h), Image.Resampling.LANCZOS)
    arr = np.array(small, dtype=np.float32) / 255.0

    # Sample border patches across top, left, and right margins to build multi-tone background palette
    top_strip = arr[: int(work_h * 0.08), :, :].reshape(-1, 3)
    left_strip = arr[: int(work_h * 0.72), : int(work_w * 0.07), :].reshape(-1, 3)
    right_strip = arr[: int(work_h * 0.72), -int(work_w * 0.07) :, :].reshape(-1, 3)
    bg_all = np.concatenate([top_strip, left_strip, right_strip], axis=0)
    # Subsample up to 48 representative border colors via quantiles / uniform stride
    stride = max(1, len(bg_all) // 48)
    bg_palette = bg_all[::stride][:48]  # (K, 3)
    bg_green_mean = float((bg_all[:, 1] - 0.5 * (bg_all[:, 0] + bg_all[:, 2])).mean())

    # Nearest-neighbor color distance to any sampled border color
    diff = arr[:, :, None, :] - bg_palette[None, None, :, :]
    min_dist_bg = np.sqrt((diff ** 2).sum(axis=3)).min(axis=2)

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    warmth = r - g  # positive for skin & warm brown clothing; negative/zero for green/sage foliage
    green_excess = g - 0.5 * (r + b)

    yy, xx = np.mgrid[0:work_h, 0:work_w]
    nx = (xx - work_w * 0.5) / (work_w * 0.5)
    ny = (yy - work_h * 0.62) / (work_h * 0.50)

    # Strong foreground evidence: warm skin/shirt OR dark/neutral hair near center
    warm_fg = np.clip((warmth - 0.008) * 9.0, 0.0, 1.0)
    neutral_hair = np.clip((0.43 - lum) * 3.6, 0.0, 0.95) * np.clip(1.0 - np.clip((green_excess - 0.015) * 35.0, 0.0, 1.0), 0.0, 1.0)
    dark_fg = neutral_hair * np.exp(-(nx ** 2) / 0.65)
    dist_fg = np.clip((min_dist_bg - 0.04) * 4.5, 0.0, 0.85)

    fg_score = 0.60 * warm_fg + 0.52 * dark_fg + 0.34 * dist_fg

    # Apply foliage penalty only where pixels genuinely have green cast (avoids eating neutral hair highlights)
    if bg_green_mean > 0.02:
        foliage_penalty = np.clip((green_excess - 0.020) * 11.0, 0.0, 1.1)
        fg_score -= foliage_penalty

    # Suppress extreme top corners (watermarks) and gently anchor lower-center torso
    center_prior = 0.16 * np.exp(-((nx / 0.85) ** 2 + (ny / 0.95) ** 2))
    corner_penalty = np.where((yy < work_h * 0.14) & ((xx < work_w * 0.26) | (xx > work_w * 0.74)), 0.65, 0.0)
    fg_score = fg_score + center_prior - corner_penalty

    raw_mask = fg_score > 0.27
    clean_mask = _largest_component(raw_mask)
    clean_mask = _morph_smooth(clean_mask, radius=3)
    clean_mask = _fill_holes(clean_mask)
    clean_mask = _largest_component(clean_mask)

    # Upscale mask smoothly to working portrait resolution (720px wide)
    out_w = 720
    out_h = max(1, int(round(h0 * out_w / w0)))
    full_rgb = src.resize((out_w, out_h), Image.Resampling.LANCZOS)

    mask_img = Image.fromarray((clean_mask.astype(np.uint8) * 255), mode="L").resize(
        (out_w, out_h), Image.Resampling.BILINEAR
    )
    mask_blur = mask_img.filter(ImageFilter.GaussianBlur(radius=3.0))
    alpha_arr = np.array(mask_blur, dtype=np.float32) / 255.0
    alpha_arr = np.clip((alpha_arr - 0.22) / 0.62, 0.0, 1.0)
    alpha_u8 = (alpha_arr * 255.0).astype(np.uint8)

    # Crop tightly around foreground silhouette (with headroom)
    fg_ys, fg_xs = np.where(alpha_u8 > 25)
    y0 = max(0, int(fg_ys.min()) - int(out_h * 0.04))
    y1 = min(out_h, int(fg_ys.max()) + 1)
    x0 = max(0, int(fg_xs.min()) - int(out_w * 0.04))
    x1 = min(out_w, int(fg_xs.max()) + int(out_w * 0.04))

    rgba = full_rgb.convert("RGBA")
    rgba.putalpha(Image.fromarray(alpha_u8, mode="L"))
    cropped = rgba.crop((x0, y0, x1, y1))

    # Estimate face bounding box in cropped coordinates (upper ~44% of foreground)
    cw, ch = cropped.size
    c_alpha = np.array(cropped.split()[3])
    head_band = c_alpha[: int(ch * 0.48), :]
    hys, hxs = np.where(head_band > 128)
    if len(hxs) > 0:
        cx = int(np.median(hxs))
        top_y = int(hys.min())
        face_h = int(ch * 0.39)
        side = max(130, int(face_h * 1.20))
        fx0 = max(0, cx - side // 2)
        fy0 = max(0, top_y - int(side * 0.11))
        fx1 = min(cw, fx0 + side)
        fy1 = min(ch, fy0 + side)
        sq = min(fx1 - fx0, fy1 - fy0)
        face_box = (fx0, fy0, fx0 + sq, fy0 + sq)
    else:
        sq = min(cw, ch // 2)
        face_box = ((cw - sq) // 2, 0, (cw - sq) // 2 + sq, sq)

    return cropped, face_box


def _lavender_tint(rgb: np.ndarray, lum: np.ndarray) -> np.ndarray:
    """Blend photo RGB with soft lavender theme palette while preserving facial clarity."""
    shadow = np.array([42.0, 25.0, 74.0], dtype=np.float32)
    mid = np.array([182.0, 148.0, 246.0], dtype=np.float32)
    hi = np.array([244.0, 232.0, 255.0], dtype=np.float32)

    t = np.clip(lum, 0.0, 1.0)[..., None]
    theme_rgb = np.where(
        t < 0.5,
        shadow * (1.0 - t * 2.0) + mid * (t * 2.0),
        mid * (1.0 - (t - 0.5) * 2.0) + hi * ((t - 0.5) * 2.0),
    )
    blended = rgb * 0.68 + theme_rgb * 0.32
    blended = np.clip(blended * 1.07 + np.array([10.0, 7.0, 18.0]), 0, 255)
    return blended


def build_portrait_assets(
    photo_path: Path,
    assets_dir: Path,
    hero_box: Tuple[int, int, int, int] = (590, 22, 976, 478),
    target_intro_dots: int = 7400,
) -> dict:
    """Generate RGBA hex-dot portrait WebP, ID card face crop WebP, and 6k-9k intro dots."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    cutout, face_box = segment_portrait(photo_path)

    hx0, hy0, hx1, hy1 = hero_box
    pw = hx1 - hx0
    ph = hy1 - hy0

    # Keep 14px horizontal padding so rim glow never touches image boundary
    pad_x = 14
    cw, ch = cutout.size
    scale = min((pw - pad_x * 2) / cw, (ph - 10) / ch)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    fitted = cutout.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas_src = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    ox = (pw - nw) // 2
    oy = ph - nh
    canvas_src.paste(fitted, (ox, oy), fitted)

    src_arr = np.array(canvas_src, dtype=np.float32)
    rgb_arr = src_arr[:, :, :3]
    alpha_arr = src_arr[:, :, 3] / 255.0
    lum_arr = (0.299 * rgb_arr[:, :, 0] + 0.587 * rgb_arr[:, :, 1] + 0.114 * rgb_arr[:, :, 2]) / 255.0
    tinted_arr = _lavender_tint(rgb_arr, lum_arr)

    # Dense fine hex-grid dots at 2x supersampling for crisp facial detail + dreamy dot look
    ss = 2
    dot_layer = Image.new("RGBA", (pw * ss, ph * ss), (0, 0, 0, 0))
    draw = ImageDraw.Draw(dot_layer)

    pitch = 3.25
    row_dy = pitch * math.sqrt(3.0) / 2.0
    row_idx = 0
    y = 2.0
    while y < ph - 1:
        x_offset = (pitch * 0.5) if (row_idx % 2 == 1) else 0.0
        x = 2.0 + x_offset
        while x < pw - 1:
            ix = min(pw - 1, max(0, int(round(x))))
            iy = min(ph - 1, max(0, int(round(y))))
            a = float(alpha_arr[iy, ix])
            if a > 0.10:
                l_val = float(lum_arr[iy, ix])
                col = tinted_arr[iy, ix]
                r_dot = pitch * (0.33 + 0.23 * (l_val ** 0.72)) * (0.48 + 0.52 * a)
                dot_a = int(np.clip(a * (215 + 40 * l_val), 0, 255))
                cx_s, cy_s, r_s = x * ss, y * ss, r_dot * ss
                draw.ellipse(
                    (cx_s - r_s, cy_s - r_s, cx_s + r_s, cy_s + r_s),
                    fill=(int(col[0]), int(col[1]), int(col[2]), dot_a),
                )
            x += pitch
        y += row_dy
        row_idx += 1

    dots_img = dot_layer.resize((pw, ph), Image.Resampling.LANCZOS)

    # Rim glow from silhouette edge, tapered at bottom so shoulders melt smoothly
    alpha_mask_img = Image.fromarray((alpha_arr * 255.0).astype(np.uint8), mode="L")
    outer_blur = np.array(alpha_mask_img.filter(ImageFilter.GaussianBlur(radius=12)), dtype=np.float32) / 255.0
    inner_erode = np.array(
        alpha_mask_img.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(radius=3.5)),
        dtype=np.float32,
    ) / 255.0
    rim = np.clip((outer_blur - inner_erode * 0.85) * 1.35, 0.0, 1.0)
    bottom_fade = np.ones((ph, pw), dtype=np.float32)
    fade_start = int(ph * 0.72)
    bottom_fade[fade_start:, :] = np.linspace(1.0, 0.0, ph - fade_start, dtype=np.float32)[:, None]
    rim *= bottom_fade

    rim_rgba = np.zeros((ph, pw, 4), dtype=np.uint8)
    rim_rgba[:, :, 0] = 216
    rim_rgba[:, :, 1] = 180
    rim_rgba[:, :, 2] = 254
    rim_rgba[:, :, 3] = (rim * 155.0).astype(np.uint8)
    rim_img = Image.fromarray(rim_rgba, mode="RGBA")

    # Soft bloom from bright dots
    dots_np = np.array(dots_img, dtype=np.float32)
    dots_lum = (0.299 * dots_np[:, :, 0] + 0.587 * dots_np[:, :, 1] + 0.114 * dots_np[:, :, 2]) / 255.0
    bloom_mask = np.clip((dots_lum - 0.36) / 0.64, 0.0, 1.0) * (dots_np[:, :, 3] / 255.0)
    bloom_src = np.zeros_like(dots_np, dtype=np.uint8)
    bloom_src[:, :, :3] = np.clip(dots_np[:, :, :3] * 0.78 + np.array([45, 28, 68]), 0, 255).astype(np.uint8)
    bloom_src[:, :, 3] = (bloom_mask * 165.0).astype(np.uint8)
    bloom_img = Image.fromarray(bloom_src, mode="RGBA").filter(ImageFilter.GaussianBlur(radius=6.5))

    final_portrait = Image.alpha_composite(rim_img, dots_img)
    final_portrait = Image.alpha_composite(final_portrait, bloom_img)

    # Smooth bottom dissolve (28px)
    fp_arr = np.array(final_portrait, dtype=np.float32)
    fade_rows = 28
    fade_curve = np.linspace(1.0, 0.0, fade_rows, dtype=np.float32)[:, None]
    fp_arr[-fade_rows:, :, 3] *= fade_curve
    final_portrait = Image.fromarray(fp_arr.astype(np.uint8), mode="RGBA")

    portrait_webp = assets_dir / "portrait_dots.webp"
    final_portrait.save(portrait_webp, format="WEBP", quality=91, method=6)

    # Face crop for ID card (square 200x200 WebP over soft lavender radial backdrop)
    face_cut = cutout.crop(face_box).resize((200, 200), Image.Resampling.LANCZOS)
    face_arr = np.array(face_cut, dtype=np.float32)
    f_rgb = face_arr[:, :, :3]
    f_alpha = face_arr[:, :, 3:4] / 255.0
    f_rgb_harm = np.clip(f_rgb * 0.86 + np.array([204.0, 180.0, 248.0]) * 0.14, 0, 255)

    gy, gx = np.mgrid[0:200, 0:200]
    rad = np.sqrt(((gx - 100.0) / 100.0) ** 2 + ((gy - 92.0) / 100.0) ** 2)
    t_bg = np.clip(rad, 0.0, 1.0)[..., None]
    bg_grad = np.array([58.0, 38.0, 98.0]) * (1.0 - t_bg) + np.array([20.0, 14.0, 38.0]) * t_bg

    comp_face = f_rgb_harm * f_alpha + bg_grad * (1.0 - f_alpha)
    face_img = Image.fromarray(comp_face.astype(np.uint8), mode="RGB")
    avatar_webp = assets_dir / "avatar_crop.webp"
    face_img.save(avatar_webp, format="WEBP", quality=91, method=6)

    # 4. Generate 6,000-9,000 coarser hex dots (x, y, radius, colour) in Hero coordinates
    def sample_intro_dots(step: float) -> list[tuple[float, float, float, str]]:
        pts: list[tuple[float, float, float, str]] = []
        dy_s = step * math.sqrt(3.0) / 2.0
        r_idx = 0
        yy = 2.0
        while yy < ph - 2:
            x_off = (step * 0.5) if (r_idx % 2 == 1) else 0.0
            xx = 2.0 + x_off
            while xx < pw - 2:
                ix = min(pw - 1, max(0, int(round(xx))))
                iy = min(ph - 1, max(0, int(round(yy))))
                a = float(alpha_arr[iy, ix])
                if a > 0.15:
                    l_val = float(lum_arr[iy, ix])
                    col = tinted_arr[iy, ix]
                    rad_pt = step * (0.28 + 0.24 * (l_val ** 0.75)) * (0.55 + 0.45 * a)
                    hex_col = f"#{int(col[0]):02x}{int(col[1]):02x}{int(col[2]):02x}"
                    pts.append((round(hx0 + xx, 1), round(hy0 + yy, 1), round(rad_pt, 2), hex_col))
                xx += step
            yy += dy_s
            r_idx += 1
        return pts

    # Binary search pitch so dot count sits cleanly in [6000, 9000]
    lo, hi = 2.5, 6.5
    intro_dots: list[tuple[float, float, float, str]] = []
    for _ in range(18):
        mid_step = 0.5 * (lo + hi)
        cand = sample_intro_dots(mid_step)
        if len(cand) > target_intro_dots:
            lo = mid_step
        else:
            hi = mid_step
        intro_dots = cand
        if 6500 <= len(intro_dots) <= 8500:
            break

    return {
        "portrait_webp": portrait_webp,
        "avatar_webp": avatar_webp,
        "portrait_box": hero_box,
        "intro_dots": intro_dots,
    }
