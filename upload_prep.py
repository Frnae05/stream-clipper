"""Makes copies of clips under ~9.5 MB (size limit of some upload tools) in an output folder.

  python upload_prep.py upload/ clip1.mp4 clip2.mp4@720     # @720 = also scale to 720p
"""
import os
import subprocess
import sys

import clipper
import editor

LIMIT_MB = 9.3


def prep(src, out_dir, height=None):
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, os.path.basename(src))
    size = os.path.getsize(src) / 2**20
    if size <= LIMIT_MB and height is None:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-c", "copy", out], check=True)
        return out
    dur = clipper.duration(src)
    for factor in (1.0, 0.85, 0.7):
        kbps = int((LIMIT_MB * 8 * 1024 / dur - 160) * factor)
        vf = ["-vf", f"scale=-2:{height}"] if height else []
        enc = editor.video_codec()
        enc = [x for x in enc if x not in ("-cq", "21", "-crf", "20", "-b:v", "0")]
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, *vf, *enc,
                        "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.2)}k", "-bufsize", f"{kbps * 2}k",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out],
                       check=True)
        if os.path.getsize(out) / 2**20 <= 9.8:
            return out
    return out


if __name__ == "__main__":
    out_dir = sys.argv[1]
    for p in sys.argv[2:]:
        h = None
        if p.endswith("@720"):
            p, h = p[:-4], 1280
        o = prep(p, out_dir, h)
        print(f"{os.path.basename(o)}: {os.path.getsize(o) / 2**20:.1f} MB")
