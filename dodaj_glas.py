"""Doda tvoj glasovni hook na već gotov clip (video se samo kopira, mijenja se zvuk).

  python dodaj_glas.py snimke\\kaicenat\\clips\\kaicenat_20261119_03-09-35.mp4 [izlaz.mp4]
Hook tekst se uzme iz .json pokraj clipa. Bez izlaza → <ime>_glas.mp4.
"""
import json, os, subprocess, sys, tempfile
import editor


def add_voice(clip, out=None):
    meta = json.load(open(os.path.splitext(clip)[0] + ".json", encoding="utf-8-sig"))
    hook = (meta.get("hook") or "").strip('"')
    if not hook or "·" in hook:
        print("  nema AI hooka:", clip); return None
    tmp = tempfile.mkdtemp(prefix="glas_")
    hv = editor.voice_line(hook, os.path.join(tmp, "hook.wav"))
    if not hv:
        print("  glas nije uspio:", clip); return None
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", hv],
                             capture_output=True, text=True).stdout)
    out = out or os.path.splitext(clip)[0] + "_glas.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-i", hv, "-filter_complex",
                    f"[0:a]volume='if(lt(t,{d + 0.35:.2f}),0.3,1)':eval=frame[a0];"
                    f"[1:a]adelay=150|150,volume=1.1[h];[a0][h]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-movflags", "+faststart", out], check=True)
    print("  ✓", out, "–", hook)
    return out


if __name__ == "__main__":
    add_voice(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
