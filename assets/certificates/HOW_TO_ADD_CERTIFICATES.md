# How to Add a New Certificate to the Gallery

This folder powers the horizontally scrollable **Certifications & Achievements** 3D gallery in `README.md`.

## Folder Layout

```text
assets/certificates/
├── certificates.json            # Metadata list (edit this when adding a certificate)
├── HOW_TO_ADD_CERTIFICATES.md   # This guide
├── <your-certificate>.jpg/.png  # Your uploaded certificate images
├── badges/                      # Optional square skill/arcade badge artwork
└── cards/                       # Auto-generated 3D SVG cards rendered in README.md
```

---

## Step-by-Step Upload Workflow

### Step 1: Upload Your Certificate Image

Place your certificate image (`.jpg`, `.jpeg`, `.png`, or `.webp`) directly inside `assets/certificates/` using a descriptive kebab-case filename:

```text
assets/certificates/aws-cloud-practitioner-2026.jpg
```

### Step 2: Add Its Entry to `assets/certificates/certificates.json`

Open `assets/certificates/certificates.json` and add one object at the top (or wherever you want it to appear in the horizontal scroll order):

```json
{
  "id": "aws-cloud-practitioner-2026",
  "image": "aws-cloud-practitioner-2026.jpg",
  "title": "AWS Certified Cloud Practitioner",
  "organization": "Amazon Web Services",
  "category": "CERTIFICATION",
  "date": "2026",
  "mode": "certificate",
  "url": "https://www.credly.com/badges/your-verification-id"
}
```

#### Field Reference

| Field | Required | Description |
| --- | --- | --- |
| `id` | Yes | Unique slug (letters, numbers, hyphens) used for `cards/<id>.svg` |
| `image` | Yes | Filename relative to `assets/certificates/` (e.g. `my-cert.jpg`) |
| `title` | Yes | Certificate title displayed on the 3D card |
| `organization` | Yes | Event, college, or issuing organization |
| `category` | Yes | Short pill label such as `HACKATHON`, `ACHIEVEMENT`, `WORKSHOP`, `PARTICIPATION`, `CERTIFICATION`, or `SKILL BADGE` |
| `date` | Optional | Completion date or year (leave `""` if unknown) |
| `mode` | Optional | Use `"certificate"` for landscape certificates (default) or `"badge"` for square digital badges |
| `url` | Optional | Official verification link; leave `""` to open the full uploaded image on click |

---

### Step 3: Automatic Card & README Generation

Once you commit and push `assets/certificates/` changes to `main`:

1. The GitHub Action workflow [`.github/workflows/update-certificates.yml`](../../.github/workflows/update-certificates.yml) runs automatically.
2. [`.github/scripts/generate_certificates.py`](../../.github/scripts/generate_certificates.py) reads `assets/certificates/certificates.json`, builds each 3D glassmorphism SVG card inside `assets/certificates/cards/`, and updates **only** the `<!-- CERTIFICATES:START --> ... <!-- CERTIFICATES:END -->` block in `README.md`.
3. Every other section in `README.md` (including `## Featured Projects`) stays untouched.

To run it locally before pushing (requires Python 3.10+ and optional `pillow`):

```bash
python .github/scripts/generate_certificates.py
```
