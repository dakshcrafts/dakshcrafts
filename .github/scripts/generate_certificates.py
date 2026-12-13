#!/usr/bin/env python3
"""Build portrait 3D dark-glassmorphism SVG certificate preview cards from certificates.json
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
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[2]
CERTS_DIR = ROOT / "assets" / "certificates"
CARDS_DIR = CERTS_DIR / "cards"
DATA_FILE = CERTS_DIR / "certificates.json"
README_FILE = ROOT / "README.md"

START_MARKER = "<!-- CERTIFICATES:START -->"
END_MARKER = "<!-- CERTIFICATES:END -->"
GALLERY_URL = "https://dakshcrafts.github.io/dakshcrafts/certificates.html"

CATEGORY_COLORS = {
    "HACKATHON": "#FF5722",
    "ACHIEVEMENT": "#FF8A3D",
    "CERTIFICATION": "#FF5722",
    "WORKSHOP": "#FB923C",
    "TECH TALK": "#FF8A3D",
    "PARTICIPATION": "#F97316",
    "CLOUD": "#FF8A3D",
}


def wrap_title(title: str, max_chars: int = 27) -> tuple[str, str]:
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


def encode_image(img_path: Path) -> tuple[str, str]:
    suffix = img_path.suffix.lower()
    if Image is not None:
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            im.thumbnail((560, 420), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=85, optimize=True)
            return "image/jpeg", base64.b64encode(buf.getvalue()).decode("ascii")

    mime, _ = mimetypes.guess_type(img_path.name)
    if not mime:
        mime = "image/png" if suffix == ".png" else "image/jpeg"
    return mime, base64.b64encode(img_path.read_bytes()).decode("ascii")


def build_svg_card(entry: dict[str, str]) -> str:
    title = entry["title"].strip()
    org = entry["organization"].strip()
    event = entry.get("event", "").strip()
    subtitle = f"{event} · {org}" if event and event.lower() not in org.lower() else org
    if len(subtitle) > 36:
        subtitle = subtitle[:35].rstrip() + "…"

    category = entry.get("category", "CERTIFICATE").strip().upper()
    date_label = entry.get("date", "").strip() or entry.get("year", "").strip()
    has_url = bool(entry.get("url", "").strip())

    img_path = CERTS_DIR / entry["image"]
    mime, b64 = encode_image(img_path)
    cat_color = CATEGORY_COLORS.get(category, "#FF5722")
    l1, l2 = wrap_title(title)

    e_cat = html.escape(category)
    e_date = html.escape(date_label)
    e_l1 = html.escape(l1)
    e_l2 = html.escape(l2)
    e_sub = html.escape(subtitle)
    e_aria = html.escape(f"{title} — {subtitle}" + (f" ({date_label})" if date_label else ""))
    pill_w = max(84, min(142, 24 + len(category) * 6))
    btn_label = "Verify Certificate &#8599;" if has_url else "View Certificate &#8599;"

    title_svg = (
        f'<text x="20" y="256" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif" font-size="14.2" font-weight="700">{e_l1}</text>\n'
        f'  <text x="20" y="274" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif" font-size="14.2" font-weight="700">{e_l2}</text>'
        if l2
        else f'<text x="20" y="264" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif" font-size="14.6" font-weight="700">{e_l1}</text>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="276" height="408" viewBox="0 0 276 408" role="img" aria-label="{e_aria}">
  <defs>
    <radialGradient id="outerAura" cx="50%" cy="46%" r="54%">
      <stop offset="52%" stop-color="#FF5722" stop-opacity="0.22"/>
      <stop offset="84%" stop-color="#FF5722" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#0D0D0F" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="lowerPanel" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1E1311"/>
      <stop offset="45%" stop-color="#141418"/>
      <stop offset="100%" stop-color="#0D0D11"/>
    </linearGradient>
    <linearGradient id="diagBeam" x1="15%" y1="0%" x2="85%" y2="100%">
      <stop offset="0%" stop-color="#FF8A3D" stop-opacity="0.24"/>
      <stop offset="50%" stop-color="#FF5722" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#0D0D11" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="cardRim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FF8A3D" stop-opacity="0.92"/>
      <stop offset="52%" stop-color="#FF5722" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="#FF5722" stop-opacity="0.22"/>
    </linearGradient>
    <clipPath id="cardBodyClip">
      <rect x="8" y="8" width="260" height="392" rx="14"/>
    </clipPath>
  </defs>

  <rect width="276" height="408" rx="18" fill="#0D0D0F"/>
  <rect width="276" height="408" rx="18" fill="url(#outerAura)"/>
  <rect x="10" y="12" width="258" height="390" rx="14" fill="#000000" opacity="0.60"/>

  <!-- Card Shell -->
  <g clip-path="url(#cardBodyClip)">
    <!-- Lower Diagonal Glassmorphism Panel -->
    <rect x="8" y="196" width="260" height="204" fill="url(#lowerPanel)"/>
    <polygon points="78,196 248,196 155,400 22,400" fill="url(#diagBeam)"/>

    <!-- Top Full-Width Uncropped Certificate Stage -->
    <rect x="8" y="8" width="260" height="190" fill="#F4F5F8"/>
    <image x="14" y="14" width="248" height="178" href="data:{mime};base64,{b64}" preserveAspectRatio="xMidYMid meet"/>
    <line x1="8" y1="198" x2="268" y2="198" stroke="#FF5722" stroke-opacity="0.45" stroke-width="1.2"/>
  </g>

  <!-- Crisp Red-Orange Border -->
  <rect x="8" y="8" width="260" height="392" rx="14" fill="none" stroke="url(#cardRim)" stroke-width="1.35"/>

  <!-- Category Badge -->
  <rect x="20" y="212" width="{pill_w}" height="19" rx="9.5" fill="{cat_color}" fill-opacity="0.16" stroke="{cat_color}" stroke-opacity="0.58" stroke-width="0.9"/>
  <text x="{20 + pill_w / 2:.1f}" y="224.8" text-anchor="middle" fill="{cat_color}" font-family="Consolas, 'Courier New', monospace" font-size="8.6" font-weight="700" letter-spacing="0.5">{e_cat}</text>

  <!-- Title & Organization -->
  {title_svg}
  <text x="20" y="294" fill="#A0A0A0" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="10.8" font-weight="500">{e_sub}</text>

  <!-- Action Button -->
  <rect x="20" y="314" width="236" height="34" rx="7" fill="#FF5722" fill-opacity="0.14" stroke="#FF8A3D" stroke-opacity="0.72" stroke-width="1"/>
  <text x="138" y="335" text-anchor="middle" fill="#F5F5F5" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="11.5" font-weight="600">{btn_label}</text>

  <!-- Bottom Date Footer -->
  <line x1="20" y1="364" x2="256" y2="364" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1"/>
  <circle cx="24" cy="381" r="2.8" fill="#38F29B"/>
  <text x="34" y="384.5" fill="#A0A0A0" font-family="Consolas, 'Courier New', monospace" font-size="10">{e_date}</text>
  <text x="256" y="384.5" text-anchor="end" fill="#FF8A3D" font-family="Consolas, 'Courier New', monospace" font-size="9">VERIFIED</text>
</svg>
"""


def render_gallery_html(entries: list[dict[str, str]]) -> str:
    links: list[str] = []
    for idx, entry in enumerate(entries):
        cid = entry["id"].strip()
        href = entry.get("url", "").strip() or f"assets/certificates/{entry['image']}"
        alt_parts = [entry["title"].strip(), entry["organization"].strip()]
        dt = entry.get("date", "").strip() or entry.get("year", "").strip()
        if dt:
            alt_parts.append(dt)
        alt = html.escape(" — ".join(alt_parts))
        sep = "<br/>\n" if (idx + 1) % 3 == 0 and idx + 1 < len(entries) else "&nbsp;&nbsp;\n"
        links.append(
            f'  <a href="{html.escape(href)}"><img src="assets/certificates/cards/{cid}.svg" width="268" alt="{alt}"/></a>{sep}'
        )

    count = len(entries)
    grid = "".join(links).rstrip()
    return (
        f"{START_MARKER}\n"
        f'<div align="center">\n\n'
        f'<p><sub>Previewing <strong>{count}</strong> uploaded certificates with full uncropped documents — open the interactive gallery for smooth horizontal 3D browsing, navigation controls, and full-screen zoom.</sub></p>\n\n'
        f'<p>\n'
        f'  <a href="{GALLERY_URL}">\n'
        f'    <img src="https://img.shields.io/badge/View_All_Certificates-Interactive_3D_Gallery-0D0D0F?style=for-the-badge&logo=googlechrome&logoColor=FF8A3D&labelColor=171719&color=FF5722" alt="View All Certificates — Interactive 3D Gallery"/>\n'
        f'  </a>\n'
        f'</p>\n\n'
        f'<p align="center">\n'
        f'{grid}\n'
        f'</p>\n\n'
        f'<sub><a href="assets/certificates/HOW_TO_ADD_CERTIFICATES.md"><strong>Add / Manage Certificates</strong></a> &nbsp;&middot;&nbsp; <a href="{GALLERY_URL}"><strong>Open Horizontal 3D Gallery &#8599;</strong></a></sub>\n\n'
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
    print(f"Generated {len(entries)} portrait certificate SVG cards and updated README.md.")


if __name__ == "__main__":
    main()
