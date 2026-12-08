# THE GOVERNOR — Act 1 web prototype

## Run it for class (no setup)
Double-click `index.html`, or drag it into Chrome. Click **Board** (browsers only allow sound after a click).
Hover the top-right for **New visitor** (simulates a different address → a new edition) and **Next line**.

## What changes per visitor
Each visitor gets a seed. It decides:
- which of the 3 narrators leads, and the order of their lines
- how the voices hand off to each other
- which ambient track plays on each pass (a new pick every 3 loops)

Live online, the seed comes from a salted hash of the visitor's IP (`worker.js`); the raw IP is never stored.
Opened locally, it's a random id remembered in that browser.

## Swapping in real material
Edit `MANIFEST` at the top of the `<script>` in `index.html`:
- `film`: the loop video (currently the Blender blockout at `media/act1_loop.mp4`)
- `sets[].lines[]`: add `audio:"media/narration/xyz.mp3"` to any line to use a real recording instead of browser speech
- `tracks[].file`: point a track at an audio file to replace the built-in synth layer
The narration lines are placeholder drafts, not historical quotations.

## Put it online (Cloudflare, free tier)
```
npm i -g wrangler
wrangler login
wrangler secret put SALT        # any long random string
wrangler deploy
```
Optional visitor counter: `wrangler kv namespace create VISITS`, paste the id into `wrangler.toml`, deploy again.
