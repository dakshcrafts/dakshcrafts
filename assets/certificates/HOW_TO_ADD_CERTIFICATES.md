# How to Add a New Certificate to the Gallery

Your certificates power **both**:
1. The **Interactive 3D Horizontal Gallery** ([`certificates.html`](../../certificates.html) on GitHub Pages)
2. The **README Preview Cards** in [`README.md`](../../README.md) (automatically updated via GitHub Actions)

## Folder Layout

```text
assets/certificates/
├── certificates.json            # Metadata list (edit this when adding a certificate)
├── HOW_TO_ADD_CERTIFICATES.md   # This guide
├── <your-certificate>.jpg/.png  # Your uploaded certificate images
└── cards/                       # Auto-generated portrait 3D SVG preview cards
```

---

## Step-by-Step Upload Workflow

### Step 1: Upload Your Certificate Image

Place your certificate image (`.jpg`, `.jpeg`, `.png`, or `.webp`) directly inside `assets/certificates/` using a descriptive kebab-case filename:

```text
assets/certificates/sih-2026-finals.jpg
```

### Step 2: Add Its Entry to `assets/certificates/certificates.json`

Open `assets/certificates/certificates.json` and append or prepend one JSON object:

```json
{
  "id": "sih-2026-finals",
  "image": "sih-2026-finals.jpg",
  "title": "Smart India Hackathon 2026 — Grand Finale",
  "organization": "Ministry of Education Innovation Cell",
  "event": "Smart India Hackathon 2026",
  "category": "HACKATHON",
  "year": "2026",
  "date": "Dec 2026",
  "url": "https://verification-url-if-available"
}
```

#### Field Reference

| Field | Required | Description |
| --- | --- | --- |
| `id` | Yes | Unique slug (letters, numbers, hyphens) used for `cards/<id>.svg` |
| `image` | Yes | Image filename inside `assets/certificates/` (e.g. `my-cert.jpg`) |
| `title` | Yes | Certificate title shown on the card |
| `organization` | Yes | Issuing college or organization |
| `event` | Optional | Event or program name (shown below or with organization) |
| `category` | Yes | Short pill label (`HACKATHON`, `ACHIEVEMENT`, `WORKSHOP`, `TECH TALK`, `PARTICIPATION`, `CLOUD`) |
| `year` | Optional | Completion year (e.g. `"2026"`) |
| `date` | Optional | Specific date or month (`"11–12 Sep 2026"`); falls back to `year` |
| `url` | Optional | Verification URL if available; leave `""` to open the full uploaded image directly |

---

### Step 3: Commit & Push to `main`

Once pushed to `main`:
- Your live GitHub Pages gallery (`certificates.html`) loads the new entry immediately from `certificates.json` — **no HTML/CSS edits needed**.
- GitHub Actions workflow [`.github/workflows/update-certificates.yml`](../../.github/workflows/update-certificates.yml) automatically builds the matching `assets/certificates/cards/<id>.svg` preview card and updates `README.md` (`<!-- CERTIFICATES:START --> ... <!-- CERTIFICATES:END -->`).
