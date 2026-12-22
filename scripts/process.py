#!/usr/bin/env python3
"""
niko_builds collage library — processor.

Drop green-screen images into inbox/<pack>/ and run:
    python scripts/process.py

For every image it writes, under library/<pack>/<slug>/:
    clean.png     transparent cut-out, green removed
    sticker.png   same cut-out with a white paper border (collage look)
    preview.webp  small sticker preview for the website
and adds / updates the entry in manifest.json.

Optional sidecar: inbox/<pack>/<file>.json
    {"name": "Seagull", "tags": ["bird", "sky"], "author": "@handle", "split": false}
Filename fallback: "seagull--handle.png" -> name "Seagull", author "@handle".
Add "split": true (or "__split" in the filename) to cut a sheet of several
objects (e.g. three clouds) into separate assets.
Add "neutral": true for white/grey subjects (clouds, smoke) to remove the
cyan fringe the green screen leaves on soft edges.

Animated GIFs (a looping clip of one subject) are copied as they are, resized
to at most 720px and re-optimised, under library/<pack>/<slug>/:
    anim.gif      the loop
    sticker.png   its first frame, so there is always a still
    preview.webp  small still for previews and shares

Exit code 1 if any image fails the quality check (used by the GitHub Action).
"""
import argparse, json, re, shutil, sys
from datetime import date
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
INBOX, LIB, MANIFEST = ROOT / "inbox", ROOT / "library", ROOT / "manifest.json"
EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
GIF_SIDE = 720         # px, longest side kept for animated GIFs
GIF_MAX_MB = 12        # refuse GIFs larger than this after optimising
MIN_SIDE = 700          # px, longest side of the source
MAX_SIDE = 2400         # px, longest side kept in clean/sticker
PREVIEW = 640           # px, longest side of preview.webp
LICENSE = "CC0-1.0"


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "asset"


def key_green(img):
    """Return (rgb, alpha) with the green screen removed and spill suppressed."""
    f = img.astype(np.float32)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    d = g - np.maximum(r, b)                       # how "green" each pixel is
    alpha = np.clip(1 - (d - 25) / 70, 0, 1)
    g2 = np.minimum(g, np.maximum(r, b) * 1.02)    # despill
    f[..., 1] = np.where(d > 0, g2, g)
    return f.astype(np.uint8), (alpha * 255).astype(np.uint8)


def read_input(path):
    """Return (bgr, alpha, mode). mode is 'trans' for a transparent PNG/WebP, else 'green'."""
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None:
        return None, None, None
    if raw.ndim == 2:
        raw = cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR)
    if raw.shape[2] == 4:
        a = raw[..., 3]
        edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
        if (edge < 40).mean() > 0.8:                 # already cut out
            return raw[..., :3].copy(), a.copy(), "trans"
        raw = raw[..., :3]
    rgb, alpha = key_green(raw)
    return rgb, alpha, "green"


def has_white_rim(rgb, alpha):
    """True when a transparent cut-out already has a white sticker border."""
    m = (alpha > 200).astype(np.uint8)
    rim = (m - cv2.erode(m, np.ones((7, 7), np.uint8))).astype(bool)
    if rim.sum() == 0:
        return False
    return (rgb[rim].min(axis=1) > 225).mean() > 0.7


def quality_check(img, alpha, mode="green"):
    h, w = img.shape[:2]
    if max(h, w) < MIN_SIDE:
        return f"too small ({w}x{h}); longest side must be at least {MIN_SIDE}px"
    border = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
    if (border < 40).mean() < 0.6:
        return "background is not transparent or a clean solid green (edges did not key out)"
    cover = (alpha > 128).mean()
    if cover < 0.02:
        return "almost nothing left after keying — is the subject green?"
    if cover > 0.97:
        return "nothing was keyed out — no green background found"
    return None


def clean_mask(alpha):
    m = (alpha > 110).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n <= 1:
        return m, lab, st
    big = st[1:, 4].max()
    keep = np.zeros_like(m)
    for i in range(1, n):
        if st[i, 4] > big * 0.02:                  # drop specks
            keep[lab == i] = 255
    return keep, lab, st


def build(rgb, alpha, keep):
    """Return clean RGBA and sticker RGBA, both cropped to content."""
    a = np.minimum(alpha, cv2.dilate(keep, np.ones((5, 5), np.uint8)))
    clean = np.dstack([rgb, a])
    st = max(6, int(max(rgb.shape[:2]) * 0.012))   # border thickness
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (st * 2 + 1, st * 2 + 1))
    s = cv2.morphologyEx(cv2.dilate(keep, k), cv2.MORPH_CLOSE, k)
    af = a[..., None] / 255.0
    col = (rgb * af + 255 * (1 - af)).astype(np.uint8)
    sticker = np.dstack([col, np.maximum(a, cv2.GaussianBlur(s, (3, 3), 0))])
    ys, xs = np.where(sticker[..., 3] > 0)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return clean[y0:y1, x0:x1], sticker[y0:y1, x0:x1]


def fit(im, side):
    h, w = im.shape[:2]
    s = min(1.0, side / max(h, w))
    return im if s == 1.0 else cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)


def meta_for(path):
    side = path.with_suffix(".json")
    meta = json.loads(side.read_text()) if side.exists() else {}
    stem = path.stem.replace("__split", "")
    name_part, _, author = stem.partition("--")
    meta.setdefault("name", name_part.replace("-", " ").replace("_", " ").strip().title())
    if author and "author" not in meta:
        meta["author"] = "@" + author.lstrip("@")
    meta.setdefault("author", "@niko_builds")
    meta.setdefault("tags", [])
    meta.setdefault("split", "__split" in path.stem)
    return meta


def write_asset(pack, slug, meta, clean, sticker, manifest):
    out = LIB / pack / slug
    out.mkdir(parents=True, exist_ok=True)
    clean, sticker = fit(clean, MAX_SIDE), fit(sticker, MAX_SIDE)
    cv2.imwrite(str(out / "clean.png"), clean, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    cv2.imwrite(str(out / "sticker.png"), sticker, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    cv2.imwrite(str(out / "preview.webp"), fit(sticker, PREVIEW), [cv2.IMWRITE_WEBP_QUALITY, 82])
    h, w = clean.shape[:2]
    rel = lambda f: f"library/{pack}/{slug}/{f}"
    entry = {
        "id": f"{pack}/{slug}", "pack": pack, "name": meta["name"], "tags": meta["tags"],
        "author": meta["author"], "license": meta.get("license", LICENSE),
        "width": w, "height": h, "added": meta.get("added", date.today().isoformat()),
        "files": {"clean": rel("clean.png"), "sticker": rel("sticker.png"), "preview": rel("preview.webp")},
    }
    manifest["assets"] = [a for a in manifest["assets"] if a["id"] != entry["id"]] + [entry]
    print(f"  ok   {entry['id']}  ({w}x{h})")


def process_gif(path, pack, manifest):
    """Animated GIF: keep the loop, cap its size, write a still and a preview."""
    from PIL import Image, ImageSequence
    try:
        src = Image.open(path)
    except Exception:
        return f"{path.name}: could not read GIF"
    frames, durations = [], []
    for fr in ImageSequence.Iterator(src):
        frames.append(fr.convert("RGBA"))
        durations.append(fr.info.get("duration", src.info.get("duration", 80)))
    if len(frames) < 2:
        return f"{path.name}: not animated — submit it as a PNG instead"
    w, h = frames[0].size
    if max(w, h) < 240:
        return f"{path.name}: too small ({w}x{h}); longest side must be at least 240px"
    k = min(1.0, GIF_SIDE / max(w, h))
    if k < 1:
        frames = [f.resize((round(w * k), round(h * k)), Image.LANCZOS) for f in frames]
    meta = meta_for(path)
    slug = slugify(meta.get("slug") or meta["name"])
    out = LIB / pack / slug
    out.mkdir(parents=True, exist_ok=True)
    frames[0].save(out / "anim.gif", save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, optimize=True, disposal=2)
    if (out / "anim.gif").stat().st_size > GIF_MAX_MB * 1024 * 1024:
        shutil.rmtree(out)
        return f"{path.name}: larger than {GIF_MAX_MB} MB after optimising — trim or shorten it"
    still = frames[0]
    still.save(out / "sticker.png", optimize=True)
    pv = still.copy(); pv.thumbnail((PREVIEW, PREVIEW)); pv.save(out / "preview.webp", quality=82)
    fw, fh = frames[0].size
    rel = lambda f: f"library/{pack}/{slug}/{f}"
    entry = {
        "id": f"{pack}/{slug}", "pack": pack, "type": "gif", "name": meta["name"], "tags": meta["tags"],
        "author": meta["author"], "license": meta.get("license", LICENSE),
        "width": fw, "height": fh, "frames": len(frames), "added": meta.get("added", date.today().isoformat()),
        "files": {"gif": rel("anim.gif"), "sticker": rel("sticker.png"), "preview": rel("preview.webp")},
    }
    manifest["assets"] = [a for a in manifest["assets"] if a["id"] != entry["id"]] + [entry]
    print(f"  ok   {entry['id']}  ({fw}x{fh}, {len(frames)} frames, GIF)")
    return None


def process(path, pack, manifest):
    if path.suffix.lower() == ".gif":
        return process_gif(path, pack, manifest)
    rgb, alpha, mode = read_input(path)
    if rgb is None:
        return f"{path.name}: could not read image"
    err = quality_check(rgb, alpha, mode)
    if err:
        return f"{path.name}: {err}"
    meta = meta_for(path)
    if mode == "trans" and not meta["split"] and (meta.get("bordered") or has_white_rim(rgb, alpha)):
        # finished sticker: keep it as-is (no second border); clean == sticker
        rgba = np.dstack([rgb, alpha])
        ys, xs = np.where(alpha > 0)
        rgba = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        write_asset(pack, slugify(meta.get("slug") or meta["name"]), meta, rgba, rgba, manifest)
        return None
    if meta.get("neutral"):
        g = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY).astype(np.float32)
        rgb = np.dstack([g + 6, g + 3, g]).clip(0, 255).astype(np.uint8)
    pad = 40
    rgb = cv2.copyMakeBorder(rgb, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    alpha = cv2.copyMakeBorder(alpha, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    base = slugify(meta.get("slug") or meta["name"])
    if not meta["split"]:
        keep, _, _ = clean_mask(alpha)
        write_asset(pack, base, meta, *build(rgb, alpha, keep), manifest)
        return None
    # split a sheet into separate objects, ordered top-to-bottom, left-to-right
    m = (alpha > 110).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, np.ones((15, 15), np.uint8)))
    parts = sorted([i for i in range(1, n) if st[i, 4] > m.size * 0.004], key=lambda i: (st[i, 1] // 200, st[i, 0]))
    for j, i in enumerate(parts, 1):
        x, y, w, h = st[i, :4]
        P = 30
        sl = (slice(max(0, y - P), y + h + P), slice(max(0, x - P), x + w + P))
        a_part = (alpha * (lab == i))[sl].astype(np.uint8)
        keep, _, _ = clean_mask(a_part)
        sub = dict(meta, name=f"{meta['name']} {j:02d}")
        write_asset(pack, f"{base}-{j:02d}", sub, *build(rgb[sl], a_part, keep), manifest)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep-inbox", action="store_true", help="don't move processed files to inbox/_done")
    ap.add_argument("--check", action="store_true", help="quality-check only, write nothing")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"assets": []}
    files = sorted(p for p in INBOX.glob("*/*") if p.suffix.lower() in EXTS and p.parent.name != "_done")
    if not files:
        print("inbox is empty — nothing to do")
        return 0
    errors = []
    for p in files:
        pack = slugify(p.parent.name)
        print(f"{pack}/{p.name}")
        if args.check:
            if p.suffix.lower() == ".gif":
                print("  ok   GIF (checked when processed)"); continue
            rgb, alpha, mode = read_input(p)
            err = f"{p.name}: could not read image" if rgb is None else quality_check(rgb, alpha, mode)
            if err: errors.append(f"{pack}/{p.name}: {err}" if not err.startswith(p.name) else f"{pack}/{err}")
            else: print("  ok   passes quality check")
            continue
        err = process(p, pack, manifest)
        if err:
            errors.append(f"{pack}/{err}")
            print(f"  FAIL {err}")
            continue
        if not args.keep_inbox:
            done = INBOX / "_done" / pack
            done.mkdir(parents=True, exist_ok=True)
            for f in [p, p.with_suffix(".json")]:
                if f.exists():
                    shutil.move(str(f), done / f.name)
    if not args.check:
        manifest["assets"].sort(key=lambda a: (a["pack"], a["id"]))
        manifest["packs"] = sorted({a["pack"] for a in manifest["assets"]})
        manifest["updated"] = date.today().isoformat()
        manifest["license"] = LICENSE
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        print(f"manifest.json: {len(manifest['assets'])} assets in {len(manifest['packs'])} packs")
    if errors:
        print("\nProblems:\n  " + "\n  ".join(errors))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
