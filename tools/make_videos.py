#!/usr/bin/env python3
"""
Compress product videos for the catalog and make a poster image for each.

For every video in SOURCE_DIR this writes:
    assets/videos/{item}.mp4   720p H.264 + AAC, +faststart (plays while downloading)
    assets/videos/{item}_vid_poster.jpg  small poster frame used as the thumbnail on catalog.html

The item number is taken from the start of the file name, so all of these work:
    67105.mov
    67105 (FL26188S).mp4
    67105_final.MP4

Usage (Windows, macOS or Linux; needs Python 3 and ffmpeg on PATH):
    python tools/make_videos.py "D:/Prod Videos"
    python tools/make_videos.py ~/Downloads/videos --force
    python tools/make_videos.py SOURCE_DIR --crf 28        # smaller files

Run it from the repository root, or pass --out to point at assets/videos.
"""

import argparse
import csv
import re
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".wmv", ".webm", ".mts", ".3gp"}
ITEM_RE = re.compile(r"^([A-Za-z0-9-]+)")
WARN_MB = 50      # big for a product clip; consider a higher --crf or a shorter clip
LIMIT_MB = 95     # GitHub refuses any single file over 100 MB

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_catalog_items(csv_path):
    """Return {lowercase item: item as written in products.csv}."""
    if not csv_path.exists():
        return {}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        return {row["Item"].strip().lower(): row["Item"].strip()
                for row in csv.DictReader(f) if row.get("Item")}


def run(cmd):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-8:])
        raise RuntimeError(tail or "ffmpeg failed")


def compress(src, dst, crf, preset):
    # Long side of landscape video -> height 720; portrait -> width 720. Never upscale.
    scale = ("scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)'")
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(src),
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", scale,
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "96k", "-ac", "2",
        "-movflags", "+faststart",
        str(tmp),
    ])
    tmp.replace(dst)


def make_poster(video, poster, at_seconds):
    for ss in (at_seconds, 0):  # very short clips may not reach at_seconds
        try:
            run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-ss", str(ss), "-i", str(video),
                "-frames:v", "1", "-vf", "scale=320:-2", "-q:v", "5",
                str(poster),
            ])
            if poster.exists() and poster.stat().st_size > 0:
                return
        except RuntimeError:
            pass
    raise RuntimeError("could not grab a poster frame")


def main():
    ap = argparse.ArgumentParser(description="Compress product videos and make posters for catalog.html")
    ap.add_argument("source", type=Path, help="folder with the original videos")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "assets" / "videos",
                    help="output folder (default: assets/videos in this repo)")
    ap.add_argument("--crf", type=int, default=26,
                    help="quality, 18 = best/biggest, 28 = smaller (default 26)")
    ap.add_argument("--preset", default="slow", help="x264 preset (default slow)")
    ap.add_argument("--poster-at", type=float, default=1.0,
                    help="second of the video to use as the poster (default 1.0)")
    ap.add_argument("--force", action="store_true",
                    help="redo items whose output already exists")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found on PATH.\n"
                 "  Windows: winget install Gyan.FFmpeg   (then open a new terminal)\n"
                 "  macOS:   brew install ffmpeg")
    if not args.source.is_dir():
        sys.exit(f"Source folder not found: {args.source}")

    args.out.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog_items(REPO_ROOT / "_data" / "products.csv")

    sources = sorted(p for p in args.source.iterdir()
                     if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
    if not sources:
        sys.exit(f"No video files in {args.source}")

    seen = {}
    done = skipped = failed = 0
    for src in sources:
        m = ITEM_RE.match(src.stem)
        if not m:
            print(f"SKIP  {src.name}: file name does not start with an item number")
            skipped += 1
            continue
        item = m.group(1)
        if catalog:
            if item.lower() not in catalog:
                print(f"NOTE  {src.name}: item {item} is not in _data/products.csv "
                      f"(it will not show until the item is added)")
            else:
                item = catalog[item.lower()]  # match the CSV's exact spelling/case
        if item.lower() in seen:
            print(f"SKIP  {src.name}: item {item} already comes from {seen[item.lower()]} "
                  f"(only one video per item)")
            skipped += 1
            continue
        seen[item.lower()] = src.name

        dst = args.out / f"{item}.mp4"
        poster = args.out / f"{item}_vid_poster.jpg"
        if dst.exists() and poster.exists() and not args.force \
                and dst.stat().st_mtime >= src.stat().st_mtime:
            print(f"OK    {item}: already done (use --force to redo)")
            skipped += 1
            continue

        print(f"...   {item}: {src.name}", flush=True)
        try:
            compress(src, dst, args.crf, args.preset)
            make_poster(dst, poster, args.poster_at)
        except RuntimeError as e:
            print(f"FAIL  {item}: {e}")
            failed += 1
            continue

        mb = dst.stat().st_size / 1_048_576
        src_mb = src.stat().st_size / 1_048_576
        flag = ""
        if mb > LIMIT_MB:
            flag = "  <-- TOO BIG for GitHub (100 MB limit); try --crf 30 or trim the clip"
        elif mb > WARN_MB:
            flag = "  <-- large; consider --crf 28-30 or a shorter clip"
        print(f"DONE  {item}: {src_mb:.1f} MB -> {mb:.1f} MB{flag}")
        done += 1

    total = sum(p.stat().st_size for p in args.out.iterdir() if p.is_file()) / 1_048_576
    print(f"\n{done} done, {skipped} skipped, {failed} failed. "
          f"{args.out} now holds {total:.0f} MB (keep the whole site under ~1 GB).")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
