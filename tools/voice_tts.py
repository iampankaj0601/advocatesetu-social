"""Offline text-to-speech for AdvocateSetu voice reels (Kokoro-82M, Apache-2.0, via kokoro-onnx).

Model files (~120 MB) are downloaded once from the kokoro-onnx GitHub release into
~/.cache/advocatesetu-tts (GitHub is reachable from the cloud sandbox; Hugging Face is not).
Needs: pip install --break-system-packages kokoro-onnx soundfile

Voices: Hindi female hf_alpha, hf_beta; Hindi male hm_omega, hm_psi (these also read English with an
Indian accent when lang="en-us"); English: af_heart, bf_emma (female), bm_george, am_michael (male).
"""
import os, subprocess
import numpy as np

CACHE = os.path.expanduser("~/.cache/advocatesetu-tts")
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"model": "kokoro-v1.0.int8.onnx", "voices": "voices-v1.0.bin"}
SR = 24000

# default voice per language: (female, male)
DEFAULT_VOICES = {"hi": ("hf_alpha", "hm_omega"), "mix": ("hf_beta", "hm_psi"), "en": ("hf_alpha", "hm_omega")}
LANG_CODE = {"hi": "hi", "mix": "hi", "en": "en-us"}

def _ensure():
    os.makedirs(CACHE, exist_ok=True)
    paths = {}
    for k, f in FILES.items():
        p = os.path.join(CACHE, f)
        if not os.path.exists(p) or os.path.getsize(p) < 1_000_000:
            subprocess.run(["curl", "-sSL", "--retry", "3", "-o", p + ".part", BASE + f], check=True)
            os.replace(p + ".part", p)
        paths[k] = p
    return paths

_k = None
def engine():
    global _k
    if _k is None:
        try:
            from kokoro_onnx import Kokoro
        except ImportError:
            subprocess.run(["pip", "install", "-q", "--break-system-packages", "kokoro-onnx", "soundfile"], check=True)
            from kokoro_onnx import Kokoro
        p = _ensure()
        _k = Kokoro(p["model"], p["voices"])
    return _k

ALT = {"hf_alpha": "hf_beta", "hf_beta": "hf_alpha", "hm_omega": "hm_psi", "hm_psi": "hm_omega"}

def pick_voice(lang, gender="female", voice=None, alt=False):
    """alt=True gives the other voice of the same gender (for a second character of that gender)."""
    if voice:
        return voice
    f, m = DEFAULT_VOICES.get(lang, DEFAULT_VOICES["en"])
    v = m if gender == "male" else f
    return ALT.get(v, v) if alt else v

def say(text, lang="en", voice="hf_alpha", speed=1.0):
    """Return mono float32 audio at 24 kHz."""
    a, sr = engine().create(text, voice=voice, speed=speed, lang=LANG_CODE.get(lang, lang))
    a = np.asarray(a, np.float32)
    # trim leading/trailing silence
    thr = 0.01 * (np.max(np.abs(a)) or 1)
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx):
        a = a[max(0, idx[0] - int(0.03 * SR)): idx[-1] + int(0.08 * SR)]
    return a
