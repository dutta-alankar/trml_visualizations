#!/usr/bin/env python3
"""Fill examples/ with the movies shown in README.md, and an animated preview of each.

Each movie is copied unchanged from the production output; in the repository the copies
are stored with Git LFS (see .gitattributes), whose limit per file is 2 GB.  Without LFS,
GitHub refuses files over 100 MB: --max-mb 48 then re-encodes the bigger movies (H.264,
the same frames, a higher CRF) instead of copying them; the production file is never touched.  The previews in
examples/previews/ are animated WebP files (the whole movie, sped up), because a README
on GitHub shows images but does not play videos from the repository.

    python make_examples.py              # make what is missing or older than its source
    python make_examples.py --overwrite  # make everything again
"""
import argparse
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "examples")
PREV = os.path.join(OUT, "previews")

# (source relative to this directory, name in examples/, preview speed-up)
EXAMPLES = []
for theme in ("dark", "light"):
    EXAMPLES += [
        (f"movies3d/pairs/da_k0_N256/da_k0_N256_cycle_T_{theme}.mp4",
         f"3d_pair_da_k0_N256_cycle_T_{theme}.mp4", 5),
        (f"movies3d/single/k0_Da1465_N256/k0_Da1465_N256_cycle_T_{theme}.mp4",
         f"3d_single_k0_Da1465_N256_cycle_T_{theme}.mp4", 5),
        (f"runs/resolution/k0_Da1465_N256_M0.665/slices_zoom_{theme}.mp4",
         f"slices_k0_Da1465_N256_zoom_{theme}.mp4", 2),
        (f"compare/da/da_k5.411/slices_T_zoom_{theme}.mp4",
         f"compare_da_k5.411_T_zoom_{theme}.mp4", 2),
        (f"compare/kappa/kappa_Da1465/slices_T_zoom_{theme}.mp4",
         f"compare_kappa_Da1465_T_zoom_{theme}.mp4", 2),
        (f"compare/kappa/kappa_Da14.65/slices_T_zoom_{theme}.mp4",
         f"compare_kappa_Da14.65_T_zoom_{theme}.mp4", 2),
    ]

FF = imageio_ffmpeg.get_ffmpeg_exe()


def stale(dst, src, overwrite):
    return overwrite or not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src)


def run(cmd):
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y"] + cmd, check=True)


def movie(src, dst, max_mb, crf, threads):
    if os.path.getsize(src) <= max_mb * 1e6:
        shutil.copy2(src, dst)
        return "copied"
    tmp = dst[:-4] + ".part.mp4"
    while True:
        run(["-i", src, "-c:v", "libx264", "-preset", "slower", "-crf", str(crf),
             "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "60", "-threads", str(threads),
             "-movflags", "+faststart", "-an", tmp])
        if os.path.getsize(tmp) <= max_mb * 1e6 or crf >= 30:
            break
        crf += 2
    os.replace(tmp, dst)
    return f"re-encoded at CRF {crf}"


def preview(src, dst, speed, width, fps, quality):
    tmp = dst[:-5] + ".part.webp"
    run(["-i", src, "-vf", f"setpts=PTS/{speed},fps={fps},scale={width}:-2:flags=lanczos",
         "-c:v", "libwebp_anim", "-lossless", "0", "-quality", str(quality),
         "-compression_level", "6", "-loop", "0", "-an", "-f", "webp", tmp])
    os.replace(tmp, dst)


def one(item, a):
    src, name, speed = item
    src = os.path.join(HERE, src)
    dst = os.path.join(OUT, name)
    pv = os.path.join(PREV, name[:-4] + ".webp")
    done = []
    if stale(dst, src, a.overwrite):
        done.append(movie(src, dst, a.max_mb, a.crf, a.threads))
    if stale(pv, src, a.overwrite):
        preview(src, pv, speed, a.width, a.fps, a.quality)
        done.append("preview")
    sizes = f"{os.path.getsize(dst) / 1e6:6.1f} MB, preview {os.path.getsize(pv) / 1e6:4.1f} MB"
    return f"{name:50s} {sizes}  {', '.join(done) or 'up to date'}"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--overwrite", action="store_true", help="make everything again")
    p.add_argument("--max-mb", type=float, default=2000.0,
                   help="re-encode movies above this size (48 for a repository without LFS)")
    p.add_argument("--crf", type=int, default=20, help="first CRF tried when re-encoding")
    p.add_argument("--width", type=int, default=640, help="preview width in pixels")
    p.add_argument("--fps", type=int, default=12, help="preview frame rate")
    p.add_argument("--quality", type=int, default=70, help="WebP quality of the previews")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--threads", type=int, default=8, help="ffmpeg threads per re-encode")
    a = p.parse_args()
    os.makedirs(PREV, exist_ok=True)
    missing = [s for s, _, _ in EXAMPLES if not os.path.exists(os.path.join(HERE, s))]
    if missing:
        raise SystemExit("missing source movies:\n  " + "\n  ".join(missing))
    with ThreadPoolExecutor(a.workers) as ex:
        for line in ex.map(lambda it: one(it, a), EXAMPLES):
            print(line, flush=True)


if __name__ == "__main__":
    main()
