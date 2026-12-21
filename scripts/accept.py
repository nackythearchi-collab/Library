"""Pull verified sticker submissions from Netlify Forms into inbox/<pack>/.

Used by the "Accept submissions" GitHub Action. Review happens in Netlify:
delete or mark as spam what you don't want, then run the Action. Every
submission still listed is downloaded with a sidecar (.json) holding its name,
handle and tags, so scripts/process.py can turn it into a library asset.

Env:
  NETLIFY_TOKEN    personal access token (repo secret)
  NETLIFY_SITE_ID  the library site's ID (repo secret)
  PACK             pack folder to file the stickers under (default: community)
  FORM_NAME        Netlify form name (default: sticker-submit)

Writes accepted submission IDs to accepted_ids.txt so the Action can delete
them from Netlify after the library commit is pushed.
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.netlify.com/api/v1"
TOKEN = os.environ.get("NETLIFY_TOKEN", "")
SITE = os.environ.get("NETLIFY_SITE_ID", "")
PACK = re.sub(r"[^a-z0-9-]+", "-", os.environ.get("PACK", "community").strip().lower()).strip("-") or "community"
FORM = os.environ.get("FORM_NAME", "sticker-submit")
EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def call(url, method="GET"):
    req = urllib.request.Request(url, method=method, headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "collage-bot"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    return json.loads(body) if body else None


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "sticker"


def image_of(data):
    """Netlify gives file fields as {url, filename, ...} or as a bare URL."""
    v = data.get("image")
    if isinstance(v, dict):
        return v.get("url"), v.get("filename") or ""
    if isinstance(v, str) and v.startswith("http"):
        return v, v.rsplit("/", 1)[-1]
    return None, ""


def main():
    if not TOKEN or not SITE:
        sys.exit("Set the NETLIFY_TOKEN and NETLIFY_SITE_ID repository secrets first.")
    forms = call(f"{API}/sites/{SITE}/forms") or []
    form = next((f for f in forms if f.get("name") == FORM), None)
    if not form:
        sys.exit(f"No form called '{FORM}' on this site. Is form detection turned on?")
    subs, page = [], 1
    while True:
        batch = call(f"{API}/forms/{form['id']}/submissions?per_page=100&page={page}") or []
        subs += batch
        if len(batch) < 100:
            break
        page += 1
    if not subs:
        print("No submissions waiting.")
        return

    inbox = ROOT / "inbox" / PACK
    inbox.mkdir(parents=True, exist_ok=True)
    taken = {p.name for p in (ROOT / "library" / PACK).glob("*")} if (ROOT / "library" / PACK).exists() else set()
    accepted = []
    for s in subs:
        d = s.get("data") or {}
        url, fname = image_of(d)
        if not url:
            print(f"  skip {s.get('id')}: no image attached")
            continue
        ext = Path(fname).suffix.lower()
        ext = ext if ext in EXTS else ".png"
        name = (d.get("name") or Path(fname).stem or "Sticker").strip()
        handle = "@" + re.sub(r"[^A-Za-z0-9_.]", "", (d.get("handle") or "anonymous").lstrip("@"))[:40]
        tags = [t.strip().lower() for t in re.split(r"[,#]", d.get("tags") or "") if t.strip()][:8]
        slug, n = slugify(name), 2
        while slug in taken:
            slug, n = f"{slugify(name)}-{n}", n + 1
        taken.add(slug)
        target = inbox / f"{slug}{ext}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "collage-bot"}), timeout=120) as r:
            target.write_bytes(r.read())
        meta = {"name": name, "slug": slug, "author": handle, "tags": tags}
        target.with_suffix(".json").write_text(json.dumps(meta, indent=2))
        accepted.append(s["id"])
        print(f"  got  {PACK}/{slug}{ext}  by {handle}  {tags}")
    (ROOT / "accepted_ids.txt").write_text("\n".join(accepted))
    print(f"{len(accepted)} submission(s) pulled into inbox/{PACK}/")


if __name__ == "__main__":
    main()
