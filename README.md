# niko_builds collage library

Free cut-out PNGs for collage-style motion work: stickers with a white paper border, clean transparent versions, and full-frame wipes for transitions. They're the same assets used in the niko_builds reels.

**License: CC0 1.0.** Use them for anything, commercial included, with no credit required. A tag (@niko_builds or the contributor) is always appreciated.

## What's inside

Every asset has three files:

| File | Use |
|---|---|
| `clean.png` | Transparent cut-out, no border. For compositing, grading or adding your own outline. |
| `sticker.png` | Same cut-out with a white paper border, for the collage / sticker look. |
| `preview.webp` | Small preview used by the website. |

Assets are grouped into packs under `library/<pack>/<asset>/`. Everything is listed in `manifest.json` (name, pack, tags, author, size and file paths), which the website reads.

Current packs: **sky**, **mediterranean**, **old-hollywood**, **memes**, **vintage-print**.

**Animated GIFs:** drop a looping `.gif` into `inbox/<pack>/` and the script keeps the loop (`anim.gif`, longest side up to 720px, 12 MB max), saves its first frame as `sticker.png` and builds a preview. They show under the GIFs tab.

## Contributing

Anyone can add cut-outs. See [CONTRIBUTING.md](CONTRIBUTING.md). In short:

1. Make a **transparent PNG** cut-out, or one subject on a **flat, solid bright green background** (longest side 700px or more).
2. Submit it through the form on the website, or open a pull request that adds it to `inbox/<pack>/`.
3. A bot keys out the green, adds the white border, builds the preview and updates the manifest. Every submission is reviewed before it goes live.

## Running it yourself

```bash
pip install -r requirements.txt
# put images in inbox/<pack>/ (optionally with a .json sidecar, see below)
python scripts/process.py            # processes, updates manifest.json, moves originals to inbox/_done
python scripts/process.py --check    # quality check only, writes nothing
```

Optional sidecar `inbox/<pack>/<file>.json`:

```json
{ "name": "Seagull", "tags": ["bird", "sky"], "author": "@yourhandle", "split": false, "neutral": false }
```

- `split: true` cuts a sheet of several objects (e.g. three clouds) into separate assets.
- `neutral: true` removes the cyan fringe on white or grey subjects such as clouds and smoke.
- With no sidecar, the file name is used: `seagull--yourhandle.png` gives the name "Seagull" and the author "@yourhandle".

## Repo layout

```
inbox/<pack>/          drop zone (processed originals move to inbox/_done, which is not committed)
library/<pack>/<id>/   clean.png · sticker.png · preview.webp
manifest.json          index the website reads
scripts/process.py     keying + sticker + preview + manifest
index.html · site.css · site.js   the library page (browse + upload), deployed on Netlify
netlify.toml           CORS headers so the main website can read manifest.json
.github/workflows/     runs the script on pull requests and on main
```

## Scaling note

GitHub is fine for a few hundred assets. If the library grows past roughly 1 GB, move `library/` to object storage (e.g. Cloudflare R2), keep `manifest.json` in the repo and point the file paths at the storage URL.

## Hosting and the main website

This repo is its own site. Deploy it on Netlify (Import from GitHub, no build command) and it lives on GitHub Pages at https://nackythearchi-collab.github.io/Library/ (Netlify only receives the upload form).

- **Browse + upload** live here, in `index.html`. Uploads use Netlify Forms (`sticker-submit`), so turn Forms on for this site. Submissions appear in Netlify → Forms; nothing goes live until you move an image into `inbox/<pack>/` and push.
- **The main website** stays in its own repo. Its nav links to this subdomain, and its home page can read `https://nackythearchi-collab.github.io/Library/manifest.json` (CORS is open in `netlify.toml`) to show counts or featured stickers.
- **Updating:** push to `inbox/` → the Action processes it and commits `library/` + `manifest.json` → Netlify redeploys. No HTML changes needed.
- Links back to the main website go to https://nackythearchi-collab.github.io/Website.

## Accepting submissions (one button)

1. Review in Netlify → Forms → sticker-submit. Delete or mark as spam anything you don't want.
2. On GitHub: Actions → **Accept submissions** → Run workflow → type the pack (e.g. `memes`) → Run.
3. Everything still listed is downloaded, processed, committed, and cleared from Netlify. Netlify redeploys and it's live.

Needs two repository secrets (Settings → Secrets and variables → Actions):
- `NETLIFY_TOKEN`: Netlify → User settings → Applications → Personal access tokens → New access token.
- `NETLIFY_SITE_ID`: Netlify → your library site → Site configuration → Site details → Site ID.
