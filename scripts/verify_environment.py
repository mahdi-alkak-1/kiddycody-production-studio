"""Phase 0 smoke tests; uses only Python's standard library and local tools."""
import hashlib
import json
import pathlib
import shutil
import ssl
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ARTIFACTS = pathlib.Path(tempfile.mkdtemp(prefix="smoke-", dir=ROOT / ".setup"))
results = []


def run(*args):
    completed = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    results.append({"command": list(args), "exit_code": completed.returncode,
                    "stdout": completed.stdout, "stderr": completed.stderr})
    if completed.returncode:
        raise RuntimeError(f"Command failed: {args!r}\n{completed.stderr}")
    return completed.stdout


try:
    assert sys.prefix != sys.base_prefix, "Run using the project virtual environment"
    assert sys.version_info[:2] == (3, 13), sys.version
    ssl.create_default_context()
    run(sys.executable, "-m", "pip", "--version")
    run(sys.executable, "-m", "pip", "check")
    git, ffmpeg, ffprobe = (shutil.which(name) for name in ("git", "ffmpeg", "ffprobe"))
    assert all((git, ffmpeg, ffprobe)), "Missing PATH prerequisite"
    run(git, "--version")
    assert pathlib.Path(run(git, "rev-parse", "--show-toplevel").strip()).resolve() == ROOT
    assert not run(git, "remote").strip(), "Expected a local-only repository"
    payload = b"KiddyCody Phase 0 Git smoke test\n"
    sample = ARTIFACTS / "git-smoke.txt"
    sample.write_bytes(payload)
    expected = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
    assert run(git, "hash-object", str(sample)).strip() == expected
    run(ffmpeg, "-version")
    run(ffprobe, "-version")
    clip = ARTIFACTS / "smoke.mp4"
    run(ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
        "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=24",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-movflags", "+faststart", str(clip))
    metadata = json.loads(run(ffprobe, "-v", "error", "-show_streams",
                              "-show_format", "-of", "json", str(clip)))
    video = next(s for s in metadata["streams"] if s["codec_type"] == "video")
    audio = next(s for s in metadata["streams"] if s["codec_type"] == "audio")
    assert (video["codec_name"], video["width"], video["height"]) == ("h264", 320, 240)
    assert audio["codec_name"] == "aac"
    assert 0.9 <= float(metadata["format"]["duration"]) <= 1.2
    run(ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(clip),
        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-")
    print(f"PASS: virtual environment, SSL, pip, Git, H.264/AAC encode, probe and decode.\nArtifacts: {ARTIFACTS}")
finally:
    (ARTIFACTS / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
