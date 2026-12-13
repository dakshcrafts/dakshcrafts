#!/usr/bin/env python3
"""Build 3D dark-glassmorphism SVG certificate cards from certificates.json
and update ONLY the <!-- CERTIFICATES:START --> ... <!-- CERTIFICATES:END --> block in README.md.
"""

from __future__ import annotations

import base64
import html
import io
import json
import mimetypes
import re
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # Graceful fallback without Pillow
    Image = None

ROOT = Path(__file__).resolve().parents[2]
CERTS_DIR = ROOT / "assets" / "certificates"
CARDS_DIR = CERTS_DIR / "cards"
DATA_FILE = CERTS_DIR / "certificates.json"
README_FILE = ROOT / "README.md"

START_MARKER = "<!-- CERTIFICATES:START -->"
END_MARKER = "<!-- CERTIFICATES:END -->"

CATEGORY_COLORS = {
    "HACKATHON": "#FF5722",
    "ACHIEVEMENT": "#FF8A3D",
    "CERTIFICATION": "#FF5722",
    "WORKSHOP": "#FB923C",
    "TECH TALK": "#FF8A3D",
    "PARTICIPATION": "#F97316",
    "SKILL BADGE": "#FF8A3D",
    "ARCADE BADGE": "#FF5722",
}


def wrap_title(title: str, max_chars: int = 34) -> tuple[str, str]:
    words = title.strip().split()
    line1: list[str] = []
    line2: list[str] = []
    for word in words:
        candidate = " ".join(line1 + [word])
        if not line2 and len(candidate) <= max_chars:
            line1.append(word)
        else:
            line2.append(word)
    l1 = " ".join(line1) or title[:max_chars]
    l2 = " ".join(line2)
    if len(l2) > max_chars + 2:
        l2 = l2[: max_chars - 1].rstrip() + "…"
    return l1, l2


def encode_image(img_path: Path, mode: str) -> tuple[str, str]:
    suffix = img_path.suffix.lower()
    if Image is not None:
        with Image.open(img_path) as im:
            if mode == "badge":
                im = im.convert("RGBA")
                im.thumbnail((180, 180), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="PNG", optimize=True)
                return "image/png", base64.b64encode(buf.getvalue()).decode("ascii")
            im = im.convert("RGB")
            im.thumbnail((520, 380), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=84, optimize=True)
            return "image/jpeg", base64.b64encode(buf.getvalue()).decode("ascii")

    mime, _ = mimetypes.guess_type(img_path.name)
    if not mime:
        mime = "image/png" if suffix == ".png" else "image/jpeg"
    raw = img_path.read_bytes()
    return mime, base64.b64encode(raw).decode("ascii")


def build_svg_card(entry: dict[str, str]) -> str:
    title = entry["title"].strip()
    org = entry["organization"].strip()
    category = entry.get("category", "CERTIFICATE").strip().upper()
    date = entry.get("date", "").strip()
    mode = entry.get("mode", "certificate").strip().lower()
    has_url = bool(entry.get("url", "").strip())

    img_path = CERTS_DIR / entry["image"]
    mime, b64 = encode_image(img_path, mode)
    cat_color = CATEGORY_COLORS.get(category, "#FF5722")

    l1, l2 = wrap_title(title)
    if len(org) > 40:
        org = org[:39].rstrip() + "…"

    e_cat = html.escape(category)
    e_date = html.escape(date)
    e_l1 = html.escape(l1)
    e_l2 = html.escape(l2)
    e_org = html.escape(org)
    e_aria = html.escape(f"{title} - {entry['organization']}" + (f" ({date})" if date else ""))

    pill_w = max(84, min(148, 28 + len(category) * 6))
    footer_cta = "VERIFY &#8599;" if has_url else "VIEW FULL &#8599;"
    footer_label = "VERIFIED CREDENTIAL" if mode == "badge" else "UPLOADED CERTIFICATE"

    if mode == "badge":
        visual_block = f"""
    <!-- Square Badge Glass Pedestal -->
    <rect x="14" y="42" width="268" height="148" rx="10" fill="#0B0B0F" stroke="#FF5722" stroke-opacity="0.28" stroke-width="1"/>
    <circle cx="148" cy="116" r="56" fill="url(#badgeHalo)"/>
    <image x="88" y="56" width="120" height="120" href="data:{mime};base64,{b64}" preserveAspectRatio="xMidYMid meet"/>"""
    else:
        visual_block = f"""
    <!-- Certificate Image Showcase Frame -->
    <rect x="14" y="42" width="268" height="148" rx="10" fill="#0A0A0D" stroke="#FF5722" stroke-opacity="0.34" stroke-width="1"/>
    <image x="18" y="46" width="260" height="140" clip-path="url(#certFrameClip)" href="data:{mime};base64,{b64}" preserveAspectRatio="xMidYMid meet"/>
    <rect x="18" y="46" width="260" height="140" rx="7" fill="none" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="0.9"/>"""

    title_block = (
        f'<text x="15" y="210" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif" font-size="12.4" font-weight="700">{e_l1}</text>\n'
        f'    <text x="15" y="226" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif" font-size="12.4" font-weight="700">{e_l2}</text>'
        if l2
        else f'<text x="15" y="216" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif" font-size="12.8" font-weight="700">{e_l1}</text>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="330" height="312" viewBox="0 0 330 312" role="img" aria-label="{e_aria}">
  <defs>
    <radialGradient id="ambientGlow" cx="25%" cy="20%" r="70%">
      <stop offset="0%" stop-color="#FF5722" stop-opacity="0.22"/>
      <stop offset="55%" stop-color="#FF8A3D" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#0D0D0F" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="badgeHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FF5722" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="#0B0B0F" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="glassSurface" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1E1E25"/>
      <stop offset="52%" stop-color="#15151A"/>
      <stop offset="100%" stop-color="#0F0F13"/>
    </linearGradient>
    <linearGradient id="accentRim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FF8A3D" stop-opacity="0.9"/>
      <stop offset="48%" stop-color="#FF5722" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="#FF5722" stop-opacity="0.16"/>
    </linearGradient>
    <linearGradient id="topHighlight" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FF5722"/>
      <stop offset="62%" stop-color="#FF8A3D"/>
      <stop offset="100%" stop-color="#FF5722" stop-opacity="0.12"/>
    </linearGradient>
    <linearGradient id="glassSheen" x1="0%" y1="0%" x2="85%" y2="75%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.09"/>
      <stop offset="40%" stop-color="#FFFFFF" stop-opacity="0.02"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="backplateDepth" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#2D1610"/>
      <stop offset="100%" stop-color="#110E11"/>
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="0" y="0" width="296" height="278" rx="14"/>
    </clipPath>
    <clipPath id="certFrameClip">
      <rect x="18" y="46" width="260" height="140" rx="7"/>
    </clipPath>
  </defs>

  <rect width="330" height="312" rx="16" fill="#0D0D0F"/>
  <rect width="330" height="312" rx="16" fill="url(#ambientGlow)"/>

  <!-- Soft 3D Ground Shadow -->
  <g transform="translate(23, 21) skewY(-1.6)">
    <rect x="3" y="6" width="294" height="276" rx="15" fill="#000000" opacity="0.65"/>
  </g>

  <!-- 3D Rear Perspective Bevel -->
  <g transform="translate(18, 16) skewY(-1.6)">
    <rect x="0" y="0" width="296" height="278" rx="14" fill="url(#backplateDepth)" stroke="#FF5722" stroke-opacity="0.32" stroke-width="1"/>
  </g>

  <!-- Front Floating 3D Glass Card -->
  <g transform="translate(11, 11) skewY(-1.6)">
    <rect x="0" y="0" width="296" height="278" rx="14" fill="url(#glassSurface)" stroke="url(#accentRim)" stroke-width="1.25"/>

    <g clip-path="url(#cardClip)">
      <polygon points="0,0 218,0 105,278 0,278" fill="url(#glassSheen)"/>
      <rect x="0" y="0" width="296" height="3" fill="url(#topHighlight)"/>
      <line x1="14" y1="1.2" x2="282" y2="1.2" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="0.75"/>
    </g>

    <!-- Header: Category Pill + Date -->
    <rect x="14" y="13" width="{pill_w}" height="19" rx="9.5" fill="{cat_color}" fill-opacity="0.14" stroke="{cat_color}" stroke-opacity="0.52" stroke-width="0.9"/>
    <circle cx="24" cy="22.5" r="2.5" fill="{cat_color}">
      <animate attributeName="opacity" values="1;0.38;1" dur="2.8s" repeatCount="indefinite"/>
    </circle>
    <text x="31" y="25.8" fill="{cat_color}" font-family="Consolas, 'Courier New', monospace" font-size="8.6" font-weight="700" letter-spacing="0.5">{e_cat}</text>
    <text x="281" y="26" text-anchor="end" fill="#A0A0A0" font-family="Consolas, 'Courier New', monospace" font-size="9.5">{e_date}</text>
{visual_block}

    <!-- Card Typography -->
    {title_block}
    <text x="15" y="242" fill="#A0A0A0" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="10.2" font-weight="500">{e_org}</text>

    <!-- Footer Bar -->
    <line x1="14" y1="251" x2="282" y2="251" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1"/>
    <circle cx="20" cy="264" r="2.8" fill="#38F29B"/>
    <text x="28" y="267" fill="#A0A0A0" font-family="Consolas, 'Courier New', monospace" font-size="8.6">{footer_label}</text>
    <text x="281" y="267" text-anchor="end" fill="#FF8A3D" font-family="Consolas, 'Courier New', monospace" font-size="8.8" font-weight="700">{footer_cta}</text>
  </g>
</svg>
"""


def render_gallery_html(entries: list[dict[str, str]]) -> str:
    cells: list[str] = []
    for entry in entries:
        cid = entry["id"].strip()
        href = entry.get("url", "").strip() or f"assets/certificates/{entry['image']}"
        alt_parts = [entry["title"].strip(), entry["organization"].strip()]
        if entry.get("date", "").strip():
            alt_parts.append(entry["date"].strip())
        alt = html.escape(" — ".join(alt_parts))
        cells.append(
            f'    <td align="center" width="322">\n'
            f'      <a href="{html.escape(href)}">\n'
            f'        <img src="assets/certificates/cards/{cid}.svg" width="310" alt="{alt}"/>\n'
            f'      </a>\n'
            f'    </td>'
        )
    count = len(entries)
    rows = "\n".join(cells)
    return (
        f"{START_MARKER}\n"
        f'<sub>Horizontal gallery of <strong>{count}</strong> uploaded certificates — scroll left to right and click any card to view the full certificate.</sub>\n\n'
        f"<br/>\n\n"
        f"<table>\n"
        f"  <tr>\n"
        f"{rows}\n"
        f"  </tr>\n"
        f"</table>\n\n"
        f'<div align="center">\n'
        f'<sub>&#8592; Scroll horizontally to browse all {count} certificates &nbsp;&middot;&nbsp; <a href="assets/certificates/HOW_TO_ADD_CERTIFICATES.md"><strong>Add / Manage Certificates</strong></a></sub>\n'
        f"</div>\n"
        f"{END_MARKER}"
    )


def main() -> None:
    entries = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        card_svg = build_svg_card(entry)
        (CARDS_DIR / f"{entry['id'].strip()}.svg").write_text(card_svg, encoding="utf-8")

    readme = README_FILE.read_text(encoding="utf-8")
    block = render_gallery_html(entries)
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        flags=re.DOTALL,
    )
    if not pattern.search(readme):
        raise SystemExit(f"Markers {START_MARKER} / {END_MARKER} not found in README.md")
    updated = pattern.sub(lambda _: block, readme, count=1)
    README_FILE.write_text(updated, encoding="utf-8")
    print(f"Generated {len(entries)} certificate SVG cards and updated README.md.")


if __name__ == "__main__":
    main()
