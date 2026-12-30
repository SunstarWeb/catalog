# catalog
catalog

## Product videos (catalog.html)

Put one video per item in `assets/videos/`, named by item number:

```
assets/videos/67105.mp4              the video
assets/videos/67105_vid_poster.jpg   poster frame shown as the thumbnail (optional)
```

When the site builds, `catalog.html` checks this folder. Items that have
`{item}.mp4` get a small ▶ thumbnail in the corner of the product image;
clicking it plays the video in a pop-up. Items without a video look the same
as before. No change to `_data/products.csv` is needed. If there is no poster
jpg, the thumbnail falls back to the video's own first frame.

The file name must match the `Item` column exactly, including letters
(for example `25367G.mp4`), and the extension must be lowercase `.mp4`.

### Preparing videos

`tools/make_videos.py` compresses the originals and makes the posters
(needs Python 3 and ffmpeg; Windows: `winget install Gyan.FFmpeg`,
macOS: `brew install ffmpeg`). Run it from the repository root:

```
python tools/make_videos.py "D:/Prod Videos"
```

The item number is read from the start of each file name, so
`67105 (FL26188S).mov` becomes `assets/videos/67105.mp4` and `67105_vid_poster.jpg`.
Output is 720p H.264 with `+faststart`, so playback starts before the whole
file downloads. Already-converted items are skipped; add `--force` to redo
them, or `--crf 28` for smaller files.

### Size limits

- GitHub rejects any single file over 100 MB. A 15–30 second product clip
  at 720p is usually 2–5 MB.
- GitHub Pages sites should stay under about 1 GB in total. If videos grow
  past a few hundred MB, consider hosting them elsewhere (Cloudflare R2,
  YouTube unlisted) and linking to them instead.
