"""Contribution-driven 2x2 pixel-art Wine-Blossom Bonsai hero card SVG renderer."""

import datetime
import math
import os
import re

from pixel_canvas import PixelCanvas, px_rect
from theme import CLAUDE_SANS_FONT, CLAUDE_SERIF_FONT, THEME


def read_existing_views(hero_path):
    """Preserve existing profile view count across daily contribution graph rebuilds."""
    for path in (hero_path, "assets/profile-views.svg"):
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
                m = re.search(r'id="profile-views-count"[^>]*>(.*?)</text>', content)
                if m:
                    digits = re.sub(r"<[^>]+>", "", m.group(1)).replace(",", "").strip()
                    if digits.isdigit() and 0 < int(digits) < 100_000_000:
                        return int(digits)
        except Exception:
            pass
    return 367


MAX_TREE_CONTRIBUTIONS = 100_000
TREE_GROWTH_SCALE = 50
MIN_TREE_SCALE = 0.10


def _growth_fraction(contributions):
    """Map lifetime contributions to gradual, saturating tree growth."""
    bounded_contributions = min(max(0, contributions), MAX_TREE_CONTRIBUTIONS)
    maximum_log = math.log1p(MAX_TREE_CONTRIBUTIONS / TREE_GROWTH_SCALE)
    return math.log1p(bounded_contributions / TREE_GROWTH_SCALE) / maximum_log


def _tree_scale(growth_fraction):
    return MIN_TREE_SCALE + (1.0 - MIN_TREE_SCALE) * growth_fraction


def _element_stage(growth_fraction):
    """Map continuous growth_fraction (0..1) into discrete stages 1..10."""
    return min(10, int(growth_fraction * 10) + 1)


_LANTERN_AURA_OPACITY = (0.00, 0.00, 0.03, 0.06, 0.09, 0.12, 0.17, 0.22, 0.27, 0.33, 0.40)
_REF_NEW_MOON = datetime.datetime(2000, 1, 6, 18, 14, tzinfo=datetime.timezone.utc)
_SYNODIC_MONTH = 29.530588853


def _lunar_cycle_fraction(now=None):
    """Return real-world lunar cycle fraction in [0, 1): 0=new, 0.25=1st quarter, 0.5=full, 0.75=last quarter."""
    if now is None:
        now = datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.timezone.utc)
    days_since = (now - _REF_NEW_MOON).total_seconds() / 86400.0
    return (days_since % _SYNODIC_MONTH) / _SYNODIC_MONTH


def _render_realistic_moon(cycle_fraction, cx=744.0, cy=52.0, r=15.0):
    """Build SVG <defs> and <g id='realistic-moon'> for a real-world lunar cycle fraction [0, 1)."""
    illumination = (1.0 - math.cos(2.0 * math.pi * cycle_fraction)) / 2.0
    waxing = cycle_fraction < 0.5
    theta = cycle_fraction * 2.0 * math.pi if waxing else (1.0 - cycle_fraction) * 2.0 * math.pi
    rx = r * abs(math.cos(theta))
    outer_sweep = 1 if waxing else 0
    inner_sweep = (0 if theta < math.pi / 2.0 else 1) if waxing else (1 if theta < math.pi / 2.0 else 0)

    if illumination < 0.01:
        mask_shape = ""
    elif illumination > 0.99:
        mask_shape = f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r + 1.0:.1f}" fill="#FFFFFF"/>'
    elif abs(rx) < 0.05:
        mask_shape = f'<path d="M {cx:.1f},{cy - r:.1f} A {r:.1f},{r:.1f} 0 0,{outer_sweep} {cx:.1f},{cy + r:.1f} Z" fill="#FFFFFF" filter="url(#moonPenumbra)"/>'
    else:
        mask_shape = (
            f'<path d="M {cx:.1f},{cy - r:.1f} '
            f'A {r:.1f},{r:.1f} 0 0,{outer_sweep} {cx:.1f},{cy + r:.1f} '
            f'A {rx:.2f},{r:.1f} 0 0,{inner_sweep} {cx:.1f},{cy - r:.1f} Z" '
            f'fill="#FFFFFF" filter="url(#moonPenumbra)"/>'
        )

    is_full = illumination >= 0.98
    rim_stroke = "#FFA3BF" if is_full else "#6E5F7D"
    rim_op = 0.36 if is_full else 0.12
    moon_op = 0.04 + 0.28 * illumination

    moon_defs = f"""    <clipPath id="moonClip">
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>
    </clipPath>
    <filter id="moonPenumbra" x="-35%" y="-35%" width="170%" height="170%">
      <feGaussianBlur stdDeviation="1.9"/>
    </filter>
    <radialGradient id="moonSurface" cx="46%" cy="40%" r="62%">
      <stop offset="0%" stop-color="#FAF6FC"/>
      <stop offset="50%" stop-color="#E2DBE8"/>
      <stop offset="82%" stop-color="#A69DB2"/>
      <stop offset="100%" stop-color="#6B617A"/>
    </radialGradient>
    <radialGradient id="moonEarthshine" cx="38%" cy="40%" r="65%">
      <stop offset="0%" stop-color="#2D2539"/>
      <stop offset="70%" stop-color="#1D1726"/>
      <stop offset="100%" stop-color="#14101B"/>
    </radialGradient>
    <radialGradient id="moonLimb" cx="50%" cy="50%" r="50%">
      <stop offset="66%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="90%" stop-color="#120E19" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#0A0710" stop-opacity="0.48"/>
    </radialGradient>
    <mask id="moonPhaseMask">
      <rect x="{cx - r - 8:.1f}" y="{cy - r - 8:.1f}" width="{(r + 8) * 2:.1f}" height="{(r + 8) * 2:.1f}" fill="#000000"/>
      {mask_shape}
    </mask>"""

    moon_markup = f"""  <g id="realistic-moon">
    <g clip-path="url(#moonClip)">
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#moonEarthshine)"/>
      <g mask="url(#moonPhaseMask)">
        <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#moonSurface)"/>
        <ellipse cx="{cx - 4.2:.1f}" cy="{cy - 3.6:.1f}" rx="4.8" ry="3.6" transform="rotate(-18 {cx - 4.2:.1f} {cy - 3.6:.1f})" fill="#7A7188" opacity="0.34"/>
        <ellipse cx="{cx + 2.2:.1f}" cy="{cy - 4.2:.1f}" rx="3.1" ry="2.6" fill="#726980" opacity="0.30"/>
        <ellipse cx="{cx + 5.2:.1f}" cy="{cy - 0.6:.1f}" rx="3.8" ry="3.1" transform="rotate(20 {cx + 5.2:.1f} {cy - 0.6:.1f})" fill="#6C637A" opacity="0.32"/>
        <ellipse cx="{cx - 7.6:.1f}" cy="{cy + 1.2:.1f}" rx="3.4" ry="5.2" transform="rotate(-12 {cx - 7.6:.1f} {cy + 1.2:.1f})" fill="#7E758C" opacity="0.28"/>
        <ellipse cx="{cx + 9.2:.1f}" cy="{cy - 2.4:.1f}" rx="1.8" ry="2.2" fill="#635A70" opacity="0.35"/>
        <ellipse cx="{cx + 1.8:.1f}" cy="{cy + 4.4:.1f}" rx="3.2" ry="2.0" transform="rotate(-10 {cx + 1.8:.1f} {cy + 4.4:.1f})" fill="#756C82" opacity="0.24"/>
        <circle cx="{cx - 1.5:.1f}" cy="{cy + 8.5:.1f}" r="1.4" fill="#6A6178" opacity="0.32"/>
        <circle cx="{cx - 1.1:.1f}" cy="{cy + 8.1:.1f}" r="1.0" fill="#FAF6FC" opacity="0.35"/>
        <circle cx="{cx - 5.0:.1f}" cy="{cy + 3.2:.1f}" r="1.1" fill="#6A6178" opacity="0.28"/>
        <circle cx="{cx - 4.7:.1f}" cy="{cy + 2.9:.1f}" r="0.7" fill="#FAF6FC" opacity="0.30"/>
        <circle cx="{cx + 4.0:.1f}" cy="{cy + 5.8:.1f}" r="1.0" fill="#635A70" opacity="0.30"/>
        <circle cx="{cx + 6.8:.1f}" cy="{cy - 5.8:.1f}" r="0.9" fill="#635A70" opacity="0.26"/>
        <circle cx="{cx - 2.4:.1f}" cy="{cy - 6.8:.1f}" r="0.8" fill="#FAF6FC" opacity="0.24"/>
        <circle cx="{cx + 0.8:.1f}" cy="{cy + 1.6:.1f}" r="0.7" fill="#5D556A" opacity="0.24"/>
      </g>
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#moonLimb)"/>
    </g>
    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{rim_stroke}" stroke-width="0.6" opacity="{rim_op:.2f}"/>
  </g>"""
    return moon_defs, moon_markup, moon_op


def _draw_sky_and_ground(base, stage, repos, this_week):
    for sx, sy, sc in [
        (248, 17, "#2A2230"), (272, 13, "#3D1624"), (304, 15, "#2A2230"),
        (378, 14, "#3D1624"), (258, 34, "#231B29"), (424, 42, "#2A2230"),
        (244, 48, "#2A2230"), (402, 58, "#231B29"), (292, 26, "#231B29"),
    ]:
        base.put(sx, sy, sc)

    for gx in range(244, 426):
        if gx % 3 != 0 or (295 <= gx <= 375):
            base.put(gx, 102, "#1C1722")
        if 302 <= gx <= 366:
            base.put(gx, 103, "#120F17")

    sprouts = min(5, max(1, repos // 3))
    for i, sx in enumerate([254, 268, 281, 291, 374][:sprouts]):
        base.hline(sx, sx + 4, 101, "#241E29")
        base.hline(sx + 1, sx + 3, 100, "#3D3445")
        base.put(sx + 1, 100, "#52465C")
        if i % 2 == 0:
            base.put(sx + 2, 99, "#5C1029")
            base.put(sx + 2, 98, "#8B1E3F")
            base.put(sx + 3, 97, "#B8325A")

    fallen = [
        (316, 86, "#FF5C8D"), (342, 87, "#B8325A"), (355, 86, "#FFA3BF"),
        (296, 101, "#B8325A"), (320, 102, "#FF5C8D"), (348, 101, "#D9366B"),
        (376, 101, "#FF5C8D"), (276, 101, "#8B1E3F"), (362, 89, "#FF5C8D"),
    ]
    for fx, fy, fc in fallen[:min(len(fallen), max(3, this_week // 4 + 3))]:
        base.put(fx, fy, fc)


def _draw_pot_and_lantern(base, growth_fraction):
    for gx in range(298, 371):
        col = "#9C254B" if 304 <= gx <= 324 else ("#7D1B3B" if gx < 354 else "#5C1029")
        base.put(gx, 89, col)
    base.hline(299, 369, 90, "#420B1D")

    for gy in range(91, 99):
        for gx in range(301, 368):
            if 310 <= gx <= 358 and 92 <= gy <= 97:
                if gy == 92 or gx == 310:
                    col = "#24050F"
                elif gy == 97 or gx == 358:
                    col = "#541026"
                else:
                    col = "#360817" if (gx + gy) % 4 else "#420B1D"
            else:
                col = "#5C1029" if gx >= 362 and gy <= 95 else ("#4A0D21" if gx < 312 else "#2D0713")
            base.put(gx, gy, col)
    base.hline(303, 365, 99, "#1A040B")

    for fx in (306, 307, 308, 359, 360, 361):
        base.put(fx, 100, "#360817")
    for fx in (307, 308, 359, 360):
        base.put(fx, 101, "#24050F")

    for gx in range(302, 367):
        base.put(gx, 88, "#231B2A" if gx % 2 == 0 else "#1B1521")
    for gx in range(308, 361):
        base.put(gx, 87, "#2F2438" if (gx * 3) % 5 else "#4A182D")
    for gx in range(316, 352):
        base.put(gx, 86, "#392A42" if gx % 3 else "#5C1029")
    for mx in (305, 313, 349, 359, 363):
        base.put(mx, 87, "#5C1029")
        base.put(mx, 86, "#8B1E3F")
        if mx in (313, 359):
            base.put(mx + 1, 85, "#B8325A")

    stage = _element_stage(growth_fraction)
    fx = []

    base.hline(386 if stage >= 7 else 387, 395 if stage >= 7 else 394, 101, "#2A2330")
    if stage == 1:
        return [px_rect(390 * 2, 100 * 2, "#5C1029")]

    base.hline(388, 393, 100, "#3D3445")
    for gy in (98, 99):
        base.put(390, gy, "#4E4359")
        base.put(391, gy, "#342C3D")
    if stage == 2:
        return [
            px_rect(390 * 2, 97 * 2, "#8B1E3F"),
            px_rect(391 * 2, 97 * 2, "#B8325A", "lantern-glow"),
        ]

    for gy in range(93, 98):
        base.put(390, gy, "#4E4359")
        base.put(391, gy, "#342C3D")
    base.hline(387, 394, 92, "#4E4359")
    if stage == 3:
        return [
            px_rect(389 * 2, 91 * 2, "#B8325A", "lantern-glow"),
            px_rect(390 * 2, 91 * 2, "#FF5C8D", "lantern-glow"),
            px_rect(391 * 2, 91 * 2, "#B8325A", "lantern-glow"),
        ]

    for gy in (89, 90, 91):
        base.put(387, gy, "#3D3445")
        base.put(394, gy, "#2D2536")
    base.hline(385, 396, 88, "#5E516B")
    if stage == 4:
        return [
            px_rect(389 * 2, 90 * 2, "#B8325A", "lantern-glow"),
            px_rect(390 * 2, 90 * 2, "#FFE0EA", "lantern-glow"),
            px_rect(391 * 2, 90 * 2, "#FF5C8D", "lantern-glow"),
            px_rect(392 * 2, 90 * 2, "#B8325A", "lantern-glow"),
            px_rect(390 * 2, 89 * 2, "#FFA3BF", "lantern-glow"),
        ]

    # Stage 5: exact classic toro lantern
    base.hline(384, 397, 88, "#5E516B")
    base.hline(386, 395, 87, "#4E4359")
    base.hline(388, 393, 86, "#6D5E7D")
    base.hline(390, 391, 85, "#8E8A90")
    base.put(390, 84, "#A8A2AC")

    fx.extend([
        px_rect(388 * 2, 90 * 2, "#B8325A", "lantern-glow"),
        px_rect(389 * 2, 90 * 2, "#FF5C8D", "lantern-glow"),
        px_rect(390 * 2, 90 * 2, "#FFE0EA", "lantern-glow"),
        px_rect(391 * 2, 90 * 2, "#FF5C8D", "lantern-glow"),
        px_rect(392 * 2, 90 * 2, "#B8325A", "lantern-glow"),
        px_rect(393 * 2, 90 * 2, "#8B1E3F", "lantern-glow"),
        px_rect(390 * 2, 89 * 2, "#FFA3BF", "lantern-glow"),
        px_rect(391 * 2, 89 * 2, "#FF5C8D", "lantern-glow"),
    ])
    if stage == 5:
        return fx

    # Stage 6+: flared upturned eaves + brighter finial + ground spill
    base.hline(383, 398, 88, "#5E516B")
    base.put(382, 87, "#8E8A90")
    base.put(383, 87, "#6D5E7D")
    base.put(398, 87, "#6D5E7D")
    base.put(399, 87, "#8E8A90")
    base.put(390, 84, "#D8D2DA")
    base.put(386, 101, "#5C1029")
    base.put(395, 101, "#5C1029")
    if stage == 6:
        return fx

    # Stage 7+: elevated base + dual brackets + richer firebox
    base.hline(387, 394, 100, "#3D3445")
    base.put(386, 92, "#4E4359")
    base.put(395, 92, "#3D3445")
    base.put(388, 93, "#3D3445")
    base.put(393, 93, "#2D2536")
    fx.extend([
        px_rect(389 * 2, 89 * 2, "#FF5C8D", "lantern-glow"),
        px_rect(392 * 2, 89 * 2, "#FF5C8D", "lantern-glow"),
        px_rect(390 * 2, 91 * 2, "#B8325A", "lantern-glow"),
        px_rect(391 * 2, 91 * 2, "#B8325A", "lantern-glow"),
    ])
    if stage == 7:
        return fx

    # Stage 8+: double-tiered pagoda cap + extended plinth spill
    base.hline(385, 396, 85, "#5E516B")
    base.put(384, 84, "#7D6C8F")
    base.put(397, 84, "#7D6C8F")
    base.hline(387, 394, 84, "#6D5E7D")
    base.hline(389, 392, 83, "#8E8A90")
    base.put(390, 82, "#D8D2DA")
    base.put(391, 82, "#A8A2AC")
    base.put(385, 101, "#8B1E3F")
    base.put(396, 101, "#8B1E3F")
    fx.extend([
        px_rect(388 * 2, 89 * 2, "#8B1E3F", "lantern-glow"),
        px_rect(393 * 2, 89 * 2, "#8B1E3F", "lantern-glow"),
    ])
    if stage == 8:
        return fx

    # Stage 9+: hanging corner glow drops + pillar trim
    base.put(382, 88, "#4E4359")
    base.put(399, 88, "#4E4359")
    base.put(390, 94, "#7D6C8F")
    base.put(390, 97, "#7D6C8F")
    base.put(384, 101, "#5C1029")
    base.put(397, 101, "#5C1029")
    fx.extend([
        px_rect(382 * 2, 89 * 2, "#FF5C8D", "lantern-glow"),
        px_rect(399 * 2, 89 * 2, "#FF5C8D", "lantern-glow"),
    ])
    if stage == 9:
        return fx

    # Stage 10: grand crowned shrine beacon
    base.put(390, 81, "#F4EDF7")
    base.put(390, 80, "#FFE0EA")
    base.put(382, 87, "#D8D2DA")
    base.put(399, 87, "#D8D2DA")
    base.put(384, 84, "#D8D2DA")
    base.put(397, 84, "#D8D2DA")
    fx.extend([
        px_rect(382 * 2, 90 * 2, "#B8325A", "lantern-glow"),
        px_rect(399 * 2, 90 * 2, "#B8325A", "lantern-glow"),
        px_rect(386 * 2, 100 * 2, "#8B1E3F", "lantern-glow"),
        px_rect(395 * 2, 100 * 2, "#8B1E3F", "lantern-glow"),
    ])
    return fx


def _draw_bonsai_wood(base, growth_fraction):
    b0, b1, b2, b3, b4 = "#19131F", "#2A2136", "#3E314F", "#56456B", "#715B8A"
    jin_d, jin_l = "#6E6875", "#A29BA8"
    anchor_x, anchor_y = 333, 87
    scale = _tree_scale(growth_fraction)

    def grown_point(x, y):
        return (
            round(anchor_x + (x - anchor_x) * scale),
            round(anchor_y + (y - anchor_y) * scale),
        )

    def draw_wood(x0, y0, x1, y1, w_start, w_end, jin=False):
        x0, y0 = grown_point(x0, y0)
        x1, y1 = grown_point(x1, y1)
        w_start = max(1, round(w_start * scale))
        w_end = max(1, round(w_end * scale))
        steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 2))
        for i in range(steps + 1):
            t = i / steps
            cx = round(x0 + (x1 - x0) * t)
            cy = round(y0 + (y1 - y0) * t)
            w = max(1, round(w_start + (w_end - w_start) * t))
            for ox in range(w):
                if jin and ox == w - 1 and i % 2 == 0:
                    col = jin_l if i % 4 == 0 else jin_d
                elif ox == 0:
                    col = b4 if (cx + cy) % 3 else b3
                elif ox == w - 1:
                    col = b0
                elif ox == 1 and w >= 4:
                    col = b3 if (cx * 3 + cy) % 5 else b2
                elif (cx + cy * 2 + ox) % 7 == 0:
                    col = b0
                else:
                    col = b2 if ox < w / 2 else b1
                base.put(cx + ox, cy, col)

    draw_wood(333, 87, 326, 88, 2, 1)
    draw_wood(333, 87, 341, 88, 2, 1)
    draw_wood(320, 87, 331, 84, 2, 3)
    draw_wood(326, 87, 333, 83, 2, 4)
    draw_wood(346, 87, 337, 84, 2, 3)
    draw_wood(341, 87, 335, 83, 2, 3)
    base.put(329, 85, "#5C1029")
    base.put(330, 84, "#8B1E3F")
    base.put(339, 85, "#5C1029")

    draw_wood(331, 85, 337, 76, 8, 6)
    draw_wood(337, 76, 321, 64, 6, 5)
    draw_wood(321, 64, 326, 52, 5, 3)
    draw_wood(326, 52, 334, 41, 3, 2)

    draw_wood(322, 65, 304, 62, 4, 3)
    draw_wood(304, 62, 286, 55, 3, 2)
    draw_wood(286, 55, 274, 52, 2, 1)
    draw_wood(300, 60, 294, 54, 2, 1)
    draw_wood(323, 55, 310, 49, 3, 2)
    draw_wood(310, 49, 302, 44, 2, 1)

    draw_wood(333, 73, 354, 63, 4, 3)
    draw_wood(354, 63, 372, 55, 3, 2)
    draw_wood(372, 55, 384, 50, 2, 1, jin=True)
    draw_wood(358, 61, 364, 53, 2, 1)
    draw_wood(331, 46, 344, 40, 2, 1)
    draw_wood(326, 49, 318, 43, 2, 1)
    draw_wood(345, 67, 348, 57, 2, 1)
    draw_wood(290, 58, 280, 62, 2, 1)
    draw_wood(382, 51, 394, 46, 2, 1)
    draw_wood(274, 52, 262, 48, 2, 1)


def _draw_canopy(canopy, growth_fraction, this_week):
    def add_lobe(cx, cy, rx, ry):
        for gy in range(cy - ry, cy + ry + 1):
            for gx in range(cx - rx, cx + rx + 1):
                nx = (gx - cx) / max(1, rx)
                ny = (gy - cy) / max(1, ry)
                dist = nx * nx + ny * ny
                bayer = ((gx & 1) << 1) | (gy & 1)
                if dist <= 0.86 or (dist <= 1.06 and bayer in (0, 3)):
                    if ny > 0.50:
                        col = "#2E0614"
                    elif ny > 0.22:
                        col = "#4A0D21"
                    elif ny > -0.08:
                        col = "#6E1833"
                    elif ny > -0.38:
                        col = "#962248"
                    elif ny > -0.64:
                        col = "#C42E5E"
                    elif ny > -0.84:
                        col = "#EB4B7D"
                    else:
                        col = "#FF7AA3"
                    canopy.put(gx, gy, col)

    def add_floret(cx, cy, bright=True):
        c_edge = "#FF85AB" if bright else "#D9366B"
        c_core = "#FFE0EA" if bright else "#FFC2D4"
        canopy.put(cx, cy - 1, c_edge)
        canopy.put(cx - 1, cy, c_edge)
        canopy.put(cx + 1, cy, c_edge)
        canopy.put(cx, cy + 1, c_edge)
        canopy.put(cx, cy, c_core)

    scale = _tree_scale(growth_fraction)
    anchor_x, anchor_y = 333, 87

    def grown_point(x, y):
        return (
            round(anchor_x + (x - anchor_x) * scale),
            round(anchor_y + (y - anchor_y) * scale),
        )

    pads = [
        (276, 52, 18, 7), (292, 50, 14, 6), (306, 42, 16, 7),
        (324, 34, 18, 8), (338, 32, 20, 8), (350, 37, 14, 6),
        (354, 48, 16, 7), (374, 52, 18, 7), (388, 50, 12, 5),
        (264, 55, 11, 5), (394, 46, 12, 5),
    ]
    for cx, cy, rx, ry in pads:
        grown_x, grown_y = grown_point(cx, cy)
        add_lobe(
            grown_x,
            grown_y,
            max(1, round(rx * scale)),
            max(1, round(ry * scale)),
        )

    tendrils = [(270, 59), (282, 59), (302, 49), (336, 40), (370, 59), (382, 57)]
    tendril_height = max(1, round(3 * scale))
    for tx, ty in tendrils:
        grown_x, grown_y = grown_point(tx, ty)
        for offset, color in enumerate(("#8B1E3F", "#D9366B", "#FF7AA3")[:tendril_height]):
            canopy.put(grown_x, grown_y + offset, color)

    floret_pts = [
        (334, 28, True), (322, 31, True), (346, 33, False), (276, 48, True),
        (304, 39, True), (374, 48, True), (354, 44, False), (290, 47, False),
        (386, 47, True), (330, 36, False),
    ]
    floret_count = min(len(floret_pts), max(4, this_week // 3 + 4))
    for fx, fy, bright in floret_pts[:floret_count]:
        grown_x, grown_y = grown_point(fx, fy)
        add_floret(grown_x, grown_y, bright)


def render_hero_svg(stats, views_count, username, now=None):
    """Render 900x236 Hero Card SVG with a high-detail 2x2 pixel-art Wine-Blossom Bonsai & minimal inline view count."""
    lifetime_contributions = stats.get(
        "lifetime_contributions", stats.get("commits", 0)
    )
    latest_day_contributions = stats.get("latest_day_contributions", 0)
    this_week = stats["this_week"]
    streak = stats["current_streak"]
    best_day = stats["best_day"]
    growth_fraction = _growth_fraction(lifetime_contributions)

    stage = _element_stage(growth_fraction)
    moon_defs, moon_markup, moon_op = _render_realistic_moon(_lunar_cycle_fraction(now))
    lantern_op = _LANTERN_AURA_OPACITY[stage]
    lantern_halo_rect = (
        '\n  <rect x="0" y="0" width="900" height="236" rx="10" fill="url(#lanternAura)"/>'
        if lantern_op > 0 else ""
    )

    base = PixelCanvas(size=2)
    canopy = PixelCanvas(size=2)

    _draw_sky_and_ground(base, stage, stats["repos"], this_week)
    lantern_fx = _draw_pot_and_lantern(base, growth_fraction)
    _draw_bonsai_wood(base, growth_fraction)
    _draw_canopy(canopy, growth_fraction, this_week)

    petals_markup = ""
    if streak > 0:
        petals = [
            (552, 118, "#FF5C8D", "p1"), (612, 98, "#B8325A", "p2"),
            (668, 84, "#FFE0EA", "p3"), (748, 114, "#FF5C8D", "p4"),
            (708, 102, "#B8325A", "p1"), (584, 122, "#FF7AA3", "p3"),
            (768, 110, "#B8325A", "p2"), (644, 92, "#FF5C8D", "p4"),
            (536, 116, "#B8325A", "p1"), (732, 96, "#FFE0EA", "p3"),
        ]
        petals_markup = "\n    ".join(px_rect(x, y, c, cls, size=2) for x, y, c, cls in petals)

    fireflies_markup = ""
    if streak >= 7 or best_day >= 20:
        flies = [
            (516, 92, "#FFE0EA", "ff1"), (640, 48, "#FFA3BF", "ff2"),
            (796, 86, "#FFE0EA", "ff1"), (716, 60, "#FFA3BF", "ff2"),
        ]
        fireflies_markup = "\n    ".join(px_rect(x, y, c, cls, size=2) for x, y, c, cls in flies)

    formatted_views = f"{views_count:06,d}"
    lead_zeros = len(formatted_views) - len(str(views_count))
    views_inner = f'<tspan fill="#8B1E3F">{formatted_views[:lead_zeros]}</tspan><tspan fill="#E8E6E8">{formatted_views[lead_zeros:]}</tspan>'
    canopy_cls = ' class="canopy-sway"' if streak > 0 else ""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 236" width="900" height="236" fill="none" role="img" aria-label="{username} — Hero Card &amp; Profile Telemetry">
  <title>{username} — Pixel Wine-Blossom Bonsai &amp; Profile Telemetry</title>
  <defs>
    <linearGradient id="heroBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{THEME['card_bg_start']}"/>
      <stop offset="55%" stop-color="{THEME['card_bg_mid']}"/>
      <stop offset="100%" stop-color="#141017"/>
    </linearGradient>
    <radialGradient id="bonsaiAura" cx="73%" cy="46%" r="36%">
      <stop offset="0%" stop-color="{THEME['wine_glow']}" stop-opacity="0.22"/>
      <stop offset="55%" stop-color="{THEME['wine_primary']}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{THEME['card_bg_start']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="moonlitHalo" gradientUnits="userSpaceOnUse" cx="744.0" cy="52.0" r="44">
      <stop offset="0%" stop-color="#ECE5F2" stop-opacity="{moon_op:.2f}"/>
      <stop offset="38%" stop-color="#9A8CA8" stop-opacity="{moon_op * 0.42:.3f}"/>
      <stop offset="72%" stop-color="#6E5F7D" stop-opacity="{moon_op * 0.14:.3f}"/>
      <stop offset="100%" stop-color="#6E5F7D" stop-opacity="0"/>
    </radialGradient>
{moon_defs}
    <radialGradient id="lanternAura" cx="86.8%" cy="75.5%" r="10%">
      <stop offset="0%" stop-color="#FF5C8D" stop-opacity="{lantern_op:.2f}"/>
      <stop offset="55%" stop-color="#B8325A" stop-opacity="{lantern_op * 0.35:.3f}"/>
      <stop offset="100%" stop-color="#B8325A" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="leftAura" cx="12%" cy="32%" r="38%">
      <stop offset="0%" stop-color="{THEME['wine_primary']}" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="{THEME['card_bg_start']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accentRule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{THEME['wine_bright']}" stop-opacity="0.9"/>
      <stop offset="55%" stop-color="{THEME['wine_glow']}" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="{THEME['card_border']}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="vDivider" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{THEME['panel_border']}" stop-opacity="0"/>
      <stop offset="25%" stop-color="{THEME['panel_border']}" stop-opacity="0.85"/>
      <stop offset="75%" stop-color="{THEME['panel_border']}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{THEME['panel_border']}" stop-opacity="0"/>
    </linearGradient>
    <style>
      .claude-serif {{ font-family: {CLAUDE_SERIF_FONT}; }}
      .claude-sans {{ font-family: {CLAUDE_SANS_FONT}; }}
      @keyframes liveBreath {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
      @keyframes canopySway {{ 0%, 100% {{ transform: translateX(0px); }} 50% {{ transform: translateX(2px); }} }}
      @keyframes lanternFlicker {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.55; }} }}
      @keyframes petalFall1 {{
        0% {{ transform: translate(0px, 0px); opacity: 0; }}
        15% {{ opacity: 0.95; }}
        85% {{ opacity: 0.75; }}
        100% {{ transform: translate(-22px, 68px); opacity: 0; }}
      }}
      @keyframes petalFall2 {{
        0% {{ transform: translate(0px, 0px); opacity: 0; }}
        15% {{ opacity: 0.9; }}
        85% {{ opacity: 0.7; }}
        100% {{ transform: translate(16px, 74px); opacity: 0; }}
      }}
      @keyframes fireflyBob {{
        0%, 100% {{ transform: translate(0px, 0px); opacity: 0.25; }}
        50% {{ transform: translate(3px, -5px); opacity: 0.95; }}
      }}
      .live-dot {{ animation: liveBreath 2.4s ease-in-out infinite; }}
      .canopy-sway {{ animation: canopySway 5.2s ease-in-out infinite; }}
      .lantern-glow {{ animation: lanternFlicker 2.6s ease-in-out infinite; }}
      .p1 {{ animation: petalFall1 4.6s ease-in-out infinite; }}
      .p2 {{ animation: petalFall2 5.4s ease-in-out 1.1s infinite; }}
      .p3 {{ animation: petalFall1 5.0s ease-in-out 2.3s infinite; }}
      .p4 {{ animation: petalFall2 5.8s ease-in-out 0.6s infinite; }}
      .ff1 {{ animation: fireflyBob 3.6s ease-in-out infinite; }}
      .ff2 {{ animation: fireflyBob 4.4s ease-in-out 1.4s infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .live-dot, .canopy-sway, .lantern-glow, .p1, .p2, .p3, .p4, .ff1, .ff2 {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <!-- Outer Card -->
  <rect x="0" y="0" width="900" height="236" rx="10" fill="url(#heroBg)"/>
  <rect x="0" y="0" width="900" height="236" rx="10" fill="url(#leftAura)"/>
  <rect x="0" y="0" width="900" height="236" rx="10" fill="url(#bonsaiAura)"/>
  <rect x="0" y="0" width="900" height="236" rx="10" fill="url(#moonlitHalo)"/>{lantern_halo_rect}
{moon_markup}

  <!-- Minimal Inline Profile Views Indicator (bottom-left) -->
  <g transform="translate(44, 218)">
    <circle cx="3" cy="-4.5" r="3.2" fill="{THEME['wine_glow']}" class="live-dot"/>
    <text id="profile-views-count" x="13" y="0" class="claude-serif" font-size="15.5" font-weight="700" font-variant-numeric="tabular-nums">{views_inner}</text>
    <text x="72" y="0" class="claude-sans" font-size="13" font-weight="500" fill="#C4BEC8">views</text>
  </g>

  <!-- Left Zone: Minimal Username & Contact -->
  <g transform="translate(44, 82)">
    <text x="0" y="28" class="claude-serif" font-size="44" font-weight="700" fill="{THEME['text_main']}">{username} <tspan class="claude-sans" font-size="14" font-weight="500" fill="{THEME['wine_glow']}">/ r41n</tspan></text>
    <line x1="0" y1="46" x2="260" y2="46" stroke="url(#accentRule)" stroke-width="1.5"/>
    <text x="0" y="74" class="claude-sans" font-size="12.5" fill="{THEME['text_muted']}">oxachlys@protonmail.com <tspan fill="#3D3545"> · </tspan> github.com/{username}</text>
  </g>

  <!-- Subtle Vertical Divider -->
  <line x1="458" y1="22" x2="458" y2="214" stroke="url(#vDivider)" stroke-width="1"/>

  <!-- Right Zone: High-Detail 2x2 Pixel-Art Bonsai -->
  <g shape-rendering="crispEdges">
    <path class="pot-shadow" d="M594 204h8v-2h8v-2h116v2h8v2h8v2h-6v2h-12v2H612v-2h-12v-2h-6z" fill="#100D16" opacity="0.34"/>
    {base.to_svg()}
    {"\n    ".join(lantern_fx)}
    <g{canopy_cls}>
      {canopy.to_svg()}
    </g>
    {petals_markup}
    {fireflies_markup}
  </g>

  <text x="868" y="220" text-anchor="end" class="claude-sans" font-size="12" font-weight="600" fill="#D8D2DA">+{latest_day_contributions:,} yesterday · {lifetime_contributions:,} contributions</text>
</svg>"""
