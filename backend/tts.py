"""Free, keyless text-to-speech.

1. Kokoro-82M (Apache-2.0) through kokoro-onnx. Natural voice, runs on CPU, no API key.
   Model files are downloaded once into backend/models (the Dockerfile does it at build time).
2. espeak-ng, if Kokoro can't load (for example not enough memory). Robotic but always works.
"""
import os
import re
import shutil
import subprocess
import threading
import urllib.request
import wave
from pathlib import Path

MODEL_DIR = Path(os.getenv("KOKORO_DIR", Path(__file__).parent / "models"))
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILE = os.getenv("KOKORO_MODEL", "kokoro-v1.0.int8.onnx")
VOICES_FILE = "voices-v1.0.bin"
VOICE = os.getenv("KOKORO_VOICE", "af_heart")
MAX_CHARS = int(os.getenv("TTS_MAX_CHARS", "1500"))

_kokoro = None
_kokoro_error = None
_load_lock = threading.Lock()
_run_lock = threading.Semaphore(int(os.getenv("TTS_CONCURRENCY", "1")))   # keep memory flat


def download_models():
    """Fetch the model files once. Each download is checked against Content-Length, so a
    cut-off transfer is retried instead of leaving a broken file behind."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name in (MODEL_FILE, VOICES_FILE):
        dest = MODEL_DIR / name
        if dest.exists():
            continue
        for attempt in range(4):
            print(f"Downloading {name} (attempt {attempt + 1}) ...")
            tmp = dest.with_suffix(".part")
            try:
                with urllib.request.urlopen(MODEL_URL + name, timeout=120) as r, open(tmp, "wb") as f:
                    expected = int(r.headers.get("Content-Length") or 0)
                    shutil.copyfileobj(r, f, 1 << 20)
                if expected and tmp.stat().st_size != expected:
                    raise IOError(f"got {tmp.stat().st_size} of {expected} bytes")
                tmp.rename(dest)
                break
            except Exception as e:  # noqa: BLE001
                print(f"  failed: {e}")
                tmp.unlink(missing_ok=True)
        else:
            raise RuntimeError(f"Could not download {name}")


def _load():
    global _kokoro, _kokoro_error
    with _load_lock:
        if _kokoro is not None or _kokoro_error is not None:
            return _kokoro
        try:
            if os.getenv("TTS_ENGINE", "kokoro") != "kokoro":
                raise RuntimeError("Kokoro disabled by TTS_ENGINE")
            download_models()
            import onnxruntime as ort
            from kokoro_onnx import Kokoro
            # Small, flat memory for a 512 MB instance: one thread, no arena, no pattern cache.
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = int(os.getenv("TTS_THREADS", "1"))
            opts.inter_op_num_threads = 1
            opts.enable_cpu_mem_arena = False
            opts.enable_mem_pattern = False
            sess = ort.InferenceSession(str(MODEL_DIR / MODEL_FILE), sess_options=opts,
                                        providers=["CPUExecutionProvider"])
            _kokoro = Kokoro.from_session(sess, str(MODEL_DIR / VOICES_FILE))
        except Exception as e:  # noqa: BLE001 - fall back to espeak-ng
            _kokoro_error = f"{type(e).__name__}: {e}"
            print("Kokoro unavailable, using espeak-ng:", _kokoro_error)
        return _kokoro


def engine_name():
    _load()
    if _kokoro is not None:
        return f"kokoro ({VOICE})"
    return "espeak-ng" if shutil.which("espeak-ng") else "none"


def to_plain_text(script: str) -> str:
    """Scripts may still contain SSML from older projects: keep only the words."""
    text = re.sub(r"<[^>]+>", " ", script or "")
    text = re.sub(r"&(amp|lt|gt|quot|apos);", lambda m: {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}[m.group(1)], text)
    return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]


def synthesize(script: str, out_path: str) -> str:
    """Write a WAV file and return the engine used."""
    text = to_plain_text(script)
    if not text:
        raise ValueError("There is no text to read.")
    with _run_lock:
        k = _load()
        if k is not None:
            import numpy as np
            samples, rate = k.create(text, voice=VOICE, speed=1.0, lang="en-us")
            pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
            with wave.open(out_path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(pcm)
            return "kokoro"
        exe = shutil.which("espeak-ng") or shutil.which("espeak")
        if not exe:
            raise RuntimeError(f"No speech engine available ({_kokoro_error})")
        subprocess.run([exe, "-v", "en-us", "-s", "165", "-w", out_path, text], check=True, timeout=120)
        return "espeak-ng"


if __name__ == "__main__":   # used by the Dockerfile to bake the model into the image
    download_models()
