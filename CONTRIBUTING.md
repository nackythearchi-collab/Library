# Contributing a cut-out

Thanks for adding to the library. Every submission is reviewed by hand before it goes public.

## Image requirements

- **One subject** per image (or a sheet of the same kind of object; mark it `"split": true`).
- **Transparent PNG**, or a **flat, solid bright green background** (about `#00FF00`): no gradients, floor shadows or green on the subject itself. Finished stickers with a white border are kept as they are.
- **Longest side 700px or more.** PNG, JPG or WebP, up to 8 MB.
- **Nothing from a real brand.** Remove logos, wordmarks and badges (cars, scooters, clothing, packaging).
- **No real, identifiable people** (no celebrities, no photos of someone who hasn't agreed). Generated people are fine.
- **Nothing NSFW, hateful or violent.**

A prompt that works well with most image generators:

```
[subject], side view, photographic, isolated on a flat solid bright green background, no shadows
```

## Rights

By submitting, you confirm that:

1. You made the image yourself, or the tool you made it with allows you to redistribute it.
2. You release it under **CC0 1.0**, so anyone can use it for anything.

Your handle is stored in `manifest.json` and shown on the asset on the website.

## Option A: website form (no GitHub needed)

Upload through the "Submit a cut-out" form on the niko_builds assets page.

## Option B: pull request

1. Fork the repo and add your image to `inbox/<pack>/`. Use an existing pack name, or propose a new one in the pull request.
2. Name it `subject-name--yourhandle.png`, or add a sidecar `.json` (see the README).
3. Open the pull request. The **Process inbox** check runs the script and attaches the previews. If the check fails, its summary tells you why (usually the background isn't a clean green).
4. Once it's reviewed and merged, the bot processes it on `main` and it appears on the website.

---

## For the maintainer: form fields (Tally / Typeform)

| Field | Type | Required |
|---|---|---|
| Image (transparent or green background, longest side ≥ 700px) | File upload, PNG/JPG/WebP, max 8 MB | yes |
| What is it? | Short text (becomes the asset name) | yes |
| Tags | Short text, comma separated | no |
| Your handle (for credit) | Short text, e.g. @yourname | yes |
| I can share this, it has no logos, real people or NSFW, and I release it under CC0 | Checkbox | yes |

Review each submission, pick its pack, then save the image as `inbox/<pack>/<name>--<handle>.png` and push. The Action does the rest.
