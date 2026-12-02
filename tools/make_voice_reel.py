#!/usr/bin/env python3
"""AdvocateSetu VOICE reel: an illustrated narrator explains a legal-awareness topic or a recent
judgment aloud (offline Kokoro TTS), with word-by-word captions, point cards and soft original music.

Usage: python3 tools/make_voice_reel.py daily/YYYY-MM-DD/content.json
Reads content["voice_reel"] and writes next to content.json: voice_reel.mp4 (1080x1920, ~30-45 s)
and voice_cover.jpg.

voice_reel = {
  "lang": "hi|en|mix"            (optional; default rotates by date: hi, en, mix),
  "gender": "female|male",        (narrator voice; match the narrator's look) "voice": optional Kokoro voice id,
  "speed": 1.0,
  "narrator": {skin, hair, hair_color, outfit, glasses, beard, earrings, bindi, collar}  (fictional host, never an advocate),
  OR, for a 2-character conversation (preferred):
  "characters": {"A": {"name", "gender": "female|male", look keys..., optional "voice"},
                 "B": {...}}   (fictional ordinary people, never an advocate/lawyer/judge)
     and each script segment gets "who": "A"|"B". Each character gets its own voice
     (two characters of the same gender get the two different voices of that gender).
  "kicker": "Supreme Court judgment" | "Know your rights" | "Did you know?",
  "title": "on-screen headline (<= 12 words)", "title_highlight": "2-3 words of title",
  "source": "small source line, e.g. 'Supreme Court · Amardeep Singh v. Harveen Kaur (2017)'" (optional),
  "script": [                     (5-8 segments, total ~70-110 spoken words)
     {"say": "what the narrator speaks (Devanagari for hi/mix; write numbers/sections as they should be read)",
      "show": "on-screen caption (optional, default = say; e.g. Roman Hinglish or English for mix)",
      "card": {"text": "point shown big on screen (<= 12 words)", "highlight": "key phrase"} (optional),
      "emoji": "one emoji (optional)", "who": "A"|"B" (with characters)} ...
  ],
  "cta": "on-screen closing line (<= 8 words)"
}
The last script segment is the closing line (e.g. "Follow AdvocateSetu for daily legal awareness").
"""
import json, os, sys, math, subprocess, shutil, tempfile, zlib, datetime, wave
import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_art import (F, emoji, ease, back, avatar, wrap_words, fit_rich, draw_rich, text_w, sticker,
                       paste_scaled, brand_pill, background, PALETTES, NAVY, GOLD, WHITE)
import story_music, voice_tts

FPS = 30
RW, RH = 1080, 1920
DISC = "Illustrative · For general awareness only. Not legal advice."
LANGS = ["hi", "en", "mix"]

def clamp(v, a, b):
    return max(a, min(b, v))

def lang_for(c):
    v = c["voice_reel"]
    if v.get("lang") in LANGS:
        return v["lang"]
    return LANGS[datetime.date.fromisoformat(c["date"]).toordinal() % 3]

def rr(img, box, radius, fill):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(box, radius=radius, fill=fill)
    img.alpha_composite(ov)

class VoiceReel:
    def __init__(self, c):
        self.c = c
        self.v = c["voice_reel"]
        self.lang = lang_for(c)
        # palette: different from the story reel's palette today
        names = list(PALETTES)
        sp = c.get("story", {}).get("palette")
        d = datetime.date.fromisoformat(c["date"]).toordinal()
        self.pname = self.v.get("palette") or names[(d + 2) % len(names)]
        if self.pname == sp:
            self.pname = names[(names.index(sp) + 1) % len(names)]
        self.p = PALETTES[self.pname]
        if self.v.get("characters"):
            self.chars = self.v["characters"]
        else:
            look = dict(self.v.get("narrator") or {"skin": "medium", "hair": "long", "hair_color": "black", "outfit": "#3A86FF", "earrings": True})
            look["gender"] = self.v.get("gender", "female")
            if self.v.get("voice"):
                look["voice"] = self.v["voice"]
            self.chars = {"A": look}
        self.voices, used = {}, set()
        for k in sorted(self.chars):
            ch = self.chars[k]
            vo = voice_tts.pick_voice(self.lang, ch.get("gender", "female"), ch.get("voice"))
            if vo in used and not ch.get("voice"):
                vo = voice_tts.pick_voice(self.lang, ch.get("gender", "female"), alt=True)
            used.add(vo); self.voices[k] = vo
        self.voice = ",".join(self.voices[k] for k in sorted(self.voices))
        self.duo = len(self.chars) > 1
        self.bgs = {}

    # ------------------------------------------------------------ audio + timeline
    def synth(self):
        segs, t = [], 0.45
        audio = []
        lead = np.zeros(int(0.45 * voice_tts.SR), np.float32)
        audio.append(lead)
        for i, s in enumerate(self.v["script"]):
            who = s.get("who", "A") if s.get("who") in self.chars else sorted(self.chars)[0]
            a = voice_tts.say(s["say"], self.lang, self.voices[who], float(self.v.get("speed", 1.0)))
            dur = len(a) / voice_tts.SR
            gap = 0.32 if i < len(self.v["script"]) - 1 else 0.2
            segs.append(dict(i=i, t0=t, t1=t + dur, seg=s, who=who))
            audio.append(a); audio.append(np.zeros(int(gap * voice_tts.SR), np.float32))
            t += dur + gap
        self.tail = 2.2
        audio.append(np.zeros(int(self.tail * voice_tts.SR), np.float32))
        self.voice_audio = np.concatenate(audio)
        self.segs = segs
        self.dur = len(self.voice_audio) / voice_tts.SR
        # loudness envelope per frame (for lip-sync and the wave bars)
        hop = voice_tts.SR // FPS
        n = len(self.voice_audio) // hop + 1
        env = np.array([np.sqrt(np.mean(self.voice_audio[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n)])
        self.env = env / (np.percentile(env, 95) or 1)
        # word timings per segment (proportional to characters)
        for sg in self.segs:
            words = (sg["seg"].get("show") or sg["seg"]["say"]).split()
            w = np.array([len(x) + 2 for x in words], float)
            cum = np.concatenate([[0], np.cumsum(w)]) / w.sum()
            span = sg["t1"] - sg["t0"]
            sg["words"] = words
            sg["wt"] = [sg["t0"] + span * k for k in cum[:-1]]
        # card list: each card persists until the next card
        self.cards = [(sg["t0"], sg["seg"]["card"], k) for k, sg in enumerate([s for s in self.segs if s["seg"].get("card")])]

    def level(self, t):
        i = int(t * FPS)
        return float(self.env[i]) if 0 <= i < len(self.env) else 0.0

    # ------------------------------------------------------------ drawing
    def bg(self, t):
        key = int(t * 4)
        if key not in self.bgs:
            if len(self.bgs) > 4:
                self.bgs.clear()
            self.bgs[key] = background(RW, RH, self.p, t=t * 0.4)
        return self.bgs[key].copy()

    def chrome(self, img, t):
        brand_pill(img, 60, 112, 84)
        rr(img, [60, 60, RW - 60, 70], 5, (255, 255, 255, 70))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([60, 60, 60 + int((RW - 120) * clamp(t / self.dur, 0, 1)), 70], radius=5, fill=self.p["hl"])
        # language chip
        lab = {"hi": "हिंदी", "en": "English", "mix": "Hinglish"}[self.lang]
        f = F("bold", 30)
        w = d.textlength("🔊 ", font=f) if False else 0
        tw = d.textlength(lab, font=f)
        x1 = RW - 60; x0 = x1 - tw - 96
        rr(img, [x0, 124, x1, 184], 30, (0, 0, 0, 120))
        ic = emoji("🔊", 34)
        img.alpha_composite(ic, (int(x0 + 18), 137))
        ImageDraw.Draw(img).text((x0 + 64, 130), lab, font=f, fill=WHITE)
        f2 = F("imed", 25)
        d = ImageDraw.Draw(img)
        w = d.textlength(DISC, font=f2)
        rr(img, [(RW - w) / 2 - 18, RH - 96, (RW + w) / 2 + 18, RH - 52], 22, (0, 0, 0, 110))
        ImageDraw.Draw(img).text(((RW - w) / 2, RH - 90), DISC, font=f2, fill=(235, 238, 248))

    def header(self, img, t):
        v = self.v
        k = ease(t / 0.5)
        st = sticker(v.get("kicker", "Know your rights").upper(), F("bold", 34), self.p["hl"], NAVY, angle=-3)
        paste_scaled(img, st, 60 + st.width / 2 - (1 - k) * 300, 262, 1.0, k)
        d = ImageDraw.Draw(img)
        f, lines = fit_rich(d, v["title"], v.get("title_highlight", ""), "bold", 66, RW - 140, 3, minsize=48)
        y = draw_rich(img, 64, 322, lines, f, WHITE, self.p["hl"], NAVY, t=t, stagger=0.06)
        if v.get("source"):
            fs = F("imed", 28)
            ImageDraw.Draw(img).text((66, y + 8), v["source"], font=fs, fill=self.p["soft"] + (int(255 * ease((t - 0.8) / 0.5)),))
            y += 48
        return y

    def card(self, img, t, top):
        cur = [c for c in self.cards if c[0] <= t]
        if not cur:
            # hook visual until the first card: big pulsing emoji + "SOUND ON" tag
            em = self.v.get("hook_emoji") or self.v["script"][0].get("emoji") or "🤔"
            k = back(t / 0.6)
            pulse = 1 + 0.05 * math.sin(t * 5)
            paste_scaled(img, emoji(em, 300), RW / 2, 860, k * pulse)
            tag = sticker("SOUND ON", F("bold", 34), self.p["a1"], WHITE, angle=4)
            paste_scaled(img, tag, RW / 2 + 190, 1040, back((t - 0.5) / 0.5))
            return
        t0, cd, n = cur[-1]
        k = back((t - t0) / 0.45)
        y0 = max(top + 40, 700)
        box_h = 400
        pc = Image.new("RGBA", (RW - 120, box_h), (0, 0, 0, 0))
        dd = ImageDraw.Draw(pc)
        dd.rounded_rectangle([0, 0, RW - 120, box_h], radius=40, fill=(255, 255, 255, 236))
        dd.rounded_rectangle([0, 0, 22, box_h], radius=11, fill=self.p["a1"])
        nf = F("bold", 54)
        dd.ellipse([48, 40, 140, 132], fill=self.p["a1"])
        num = str(n + 1)
        dd.text((94 - dd.textlength(num, font=nf) / 2, 46), num, font=nf, fill=WHITE)
        f, lines = fit_rich(dd, cd["text"], cd.get("highlight", ""), "bold", 58, RW - 120 - 110, 4, minsize=40)
        lh = int(f.size * 1.28)
        ty = 160 if len(lines) <= 3 else 150
        ty = min(ty, box_h - 30 - lh * len(lines))
        ty = max(ty, 145) if len(lines) <= 3 else 140
        draw_rich(pc, 56, ty, lines, f, NAVY, self.p["hl"], NAVY, sweep=clamp((t - t0 - 0.3) / 0.5, 0, 1))
        paste_scaled(img, pc, RW / 2, y0 + box_h / 2, 0.85 + 0.15 * k, clamp((t - t0) / 0.2, 0, 1))

    def captions(self, img, t):
        cur = [s for s in self.segs if s["t0"] - 0.05 <= t <= s["t1"] + 0.25]
        if not cur:
            return
        sg = cur[-1]
        words, wt = sg["words"], sg["wt"]
        # show a window of <= 2 lines around the current word
        d = ImageDraw.Draw(img)
        f = F("bold", 56)
        lines = wrap_words(d, words, f, RW - 180)
        # group lines into pages of 2
        idx = max(0, sum(1 for x in wt if x <= t) - 1)
        acc, page, start = 0, [], 0
        pages = [lines[i:i + 2] for i in range(0, len(lines), 2)]
        for pg in pages:
            n = sum(len(l) for l in pg)
            if idx < acc + n:
                page, start = pg, acc
                break
            acc += n
        if not page:
            page, start = pages[-1], acc - sum(len(l) for l in pages[-1])
        lh = int(f.size * 1.3)
        y0 = 1190
        box_h = lh * len(page) + 44
        rr(img, [60, y0 - 22, RW - 60, y0 - 22 + box_h], 34, (0, 0, 0, 150))
        if self.duo:
            ch = self.chars[sg["who"]]
            nm = ch.get("name", sg["who"])
            fn = F("bold", 30)
            col = self.p["a1"] if sg["who"] == sorted(self.chars)[0] else self.p["a2"]
            tw_ = text_w(nm, fn)
            nx = 84 if sg["who"] == sorted(self.chars)[0] else RW - 84 - tw_ - 40
            rr(img, [nx, y0 - 62, nx + tw_ + 40, y0 - 14], 24, col + (255,))
            ImageDraw.Draw(img).text((nx + 20, y0 - 58), nm, font=fn, fill=NAVY)
        d = ImageDraw.Draw(img)
        sp = d.textlength(" ", font=f)
        k = start
        for li, ln in enumerate(page):
            tw = sum(d.textlength(w, font=f) for w in ln) + sp * (len(ln) - 1)
            x = (RW - tw) / 2
            for w in ln:
                ww = d.textlength(w, font=f)
                if k == idx and t <= sg["t1"] + 0.05:
                    d.rounded_rectangle([x - 8, y0 + li * lh + 2, x + ww + 8, y0 + li * lh + f.size * 1.22], radius=12, fill=self.p["hl"])
                    col = NAVY
                elif k < idx:
                    col = WHITE
                else:
                    col = (205, 210, 228)
                d.text((x, y0 + li * lh), w, font=f, fill=col)
                x += ww + sp; k += 1

    def speaker(self, t):
        cur = [s for s in self.segs if s["t0"] - 0.1 <= t <= s["t1"] + 0.3]
        return cur[-1]["who"] if cur else None

    def duo_cast(self, img, t):
        lv = self.level(t)
        spk = self.speaker(t)
        end = t > self.segs[-1]["t1"]
        keys = sorted(self.chars)[:2]
        for j, k in enumerate(keys):
            ch = {kk: vv for kk, vv in self.chars[k].items() if kk not in ("name", "gender", "voice")}
            talking = (spk == k) and lv > 0.18 and not end
            mouth = 1 if talking and (int(t * 14) % 2 == 0 or lv > 0.7) else 0
            blink = int(t * 10 + j * 13) % 37 == 0
            other_listening = spk is not None and spk != k
            seg = [s for s in self.segs if s["who"] == spk and s["t0"] - 0.1 <= t <= s["t1"] + 0.3]
            expr = "happy" if end else (self.chars[k].get("expr", "neutral") if not other_listening else
                                        (seg[-1]["seg"].get("react", "neutral") if seg else "neutral"))
            if (spk == k) and seg and seg[-1]["seg"].get("expr"):
                expr = seg[-1]["seg"]["expr"]
            cx = 280 if j == 0 else RW - 280
            bob = math.sin(t * 2.2 + j * 1.7) * 6
            cy = 1650 + bob
            active = spk == k and not end
            if active:
                r = 190 + int(14 * min(1.0, lv))
                col = self.p["a1"] if j == 0 else self.p["a2"]
                rr(img, [cx - r, cy - r - 40, cx + r, cy + r - 40], r, col + (75,))
            av = avatar(ch, expr, mouth=mouth, blink=blink, height=400)
            sc = 1.0 if active or end or spk is None else 0.92
            paste_scaled(img, av, cx, cy - 40 + (1 - sc) * 200, sc, 1.0 if sc == 1.0 else 0.85)
        cur = [s for s in self.segs if s["t0"] <= t <= s["t1"] + 0.3 and s["seg"].get("emoji")]
        if cur and self.cards and t >= self.cards[0][0]:
            s = cur[-1]
            k = back((t - s["t0"]) / 0.4)
            ex = 480 if s["who"] == keys[0] else RW - 480
            paste_scaled(img, emoji(s["seg"]["emoji"], 100), ex, 1450, k)

    def narrator(self, img, t):
        if self.duo:
            return self.duo_cast(img, t)
        lv = self.level(t)
        speaking = lv > 0.18
        mouth = 1 if speaking and (int(t * 14) % 2 == 0 or lv > 0.7) else 0
        blink = int(t * 10) % 37 == 0
        end = t > self.segs[-1]["t1"]
        expr = "happy" if end else "neutral"
        bob = math.sin(t * 2.2) * 6
        look = {kk: vv for kk, vv in self.chars["A"].items() if kk not in ("name", "gender", "voice")}
        av = avatar(look, expr, mouth=mouth, blink=blink, height=420)
        cx, cy = 290, 1655 + bob
        # glow ring
        r = 200 + int(16 * min(1.0, lv))
        rr(img, [cx - r, cy - r - 30, cx + r, cy + r - 30], r, self.p["a1"] + (60,))
        paste_scaled(img, av, cx, cy - 40, 1.0)
        # voice wave bars
        d = ImageDraw.Draw(img)
        bx = 540
        for i in range(9):
            ph = math.sin(t * 13 + i * 1.3) * 0.5 + 0.5
            h = 18 + int((40 + 120 * ph) * min(1.2, lv)) if speaking else 14
            x = bx + i * 46
            d.rounded_rectangle([x, 1600 - h / 2, x + 24, 1600 + h / 2], radius=12, fill=self.p["hl"] if i % 2 == 0 else self.p["a2"])
        # current segment emoji
        cur = [s for s in self.segs if s["t0"] <= t <= s["t1"] + 0.3 and s["seg"].get("emoji")]
        if cur and self.cards and t >= self.cards[0][0]:
            s = cur[-1]
            k = back((t - s["t0"]) / 0.4)
            paste_scaled(img, emoji(s["seg"]["emoji"], 110), 470, 1440, k)

    def ending(self, img, t):
        te = self.segs[-1]["t0"]
        if t < te:
            return False
        k = back((t - te) / 0.5)
        d = ImageDraw.Draw(img)
        f, lines = fit_rich(d, self.v.get("cta", "Know your rights"), self.v.get("cta_highlight", ""), "bold", 68, RW - 160, 3)
        pc = Image.new("RGBA", (RW, 520), (0, 0, 0, 0))
        y = draw_rich(pc, 80, 40, lines, f, WHITE, self.p["hl"], NAVY, center_w=RW - 160)
        pf = F("bold", 52)
        url = "advocatesetu.com"
        w = text_w(url, pf)
        ImageDraw.Draw(pc).rounded_rectangle([(RW - w) / 2 - 40, y + 40, (RW + w) / 2 + 40, y + 40 + 96], radius=48, fill=self.p["hl"])
        ImageDraw.Draw(pc).text(((RW - w) / 2, y + 52), url, font=pf, fill=NAVY)
        ff = F("med", 34)
        fl = "Follow for daily legal awareness"
        ImageDraw.Draw(pc).text(((RW - text_w(fl, ff)) / 2, y + 160), fl, font=ff, fill=WHITE)
        paste_scaled(img, pc, RW / 2, 700 + 260, 0.8 + 0.2 * k, clamp((t - te) / 0.25, 0, 1))
        return True

    def frame(self, t):
        img = self.bg(t)
        top = self.header(img, t)
        if not self.ending(img, t):
            self.card(img, t, top)
        self.captions(img, t)
        self.narrator(img, t)
        self.chrome(img, t)
        if t < 0.2:
            img.alpha_composite(Image.new("RGBA", img.size, self.p["bg"] + (int(255 * (1 - t / 0.2)),)))
        if t > self.dur - 0.4:
            img.alpha_composite(Image.new("RGBA", img.size, self.p["bg"] + (int(255 * clamp((t - self.dur + 0.4) / 0.4, 0, 1)),)))
        return img.convert("RGB")

    # ------------------------------------------------------------ output
    def mix_audio(self, path, work):
        mus = os.path.join(work, "m.wav")
        events = [(0.3, "whoosh")] + [(c[0], "pop") for c in self.cards] + [(self.segs[-1]["t0"], "ding")]
        info = story_music.make(self.dur, zlib.crc32((self.c["date"] + "voice").encode()), [], mus)
        with wave.open(mus) as w:
            m = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(np.float32) / 32767
        vo = resample_poly(self.voice_audio, 2, 1).astype(np.float32)  # 24k -> 48k
        vo = vo / (np.max(np.abs(vo)) or 1) * 0.92
        n = max(len(m), len(vo))
        out = np.zeros((n, 2), np.float32)
        # music: low under speech (sidechain-style ducking), louder in the tail
        env = np.repeat(np.clip(self.env, 0, 1), 48000 // FPS)[:n]
        env = np.convolve(env, np.ones(4800) / 4800, mode="same") if len(env) > 4800 else env
        duck = 0.16 - 0.08 * np.clip(env * 2, 0, 1)
        duck = np.pad(duck, (0, max(0, n - len(duck))), constant_values=0.3)
        out[:len(m)] += m * duck[:len(m), None]
        # SFX
        for t, kind in events:
            x = {"pop": lambda: 0.25 * story_music.pop(), "whoosh": lambda: 0.3 * story_music.whoosh(np.random.default_rng(1)),
                 "ding": lambda: 0.25 * story_music.ding()}[kind]()
            i = int(t * 48000); j = min(n, i + len(x))
            if i < n:
                out[i:j] += x[:j - i, None]
        out[:len(vo)] += vo[:, None]
        out = np.tanh(out * 1.05) / np.tanh(1.05)
        out = out / (np.max(np.abs(out)) or 1) * 0.95
        with wave.open(path, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
            w.writeframes((out * 32767).astype("<i2").tobytes())
        return info

    def render(self, outdir):
        self.synth()
        work = tempfile.mkdtemp(prefix="vreel_")
        vid = os.path.join(work, "v.mp4")
        pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}",
                               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                               "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
        for i in range(int(self.dur * FPS)):
            pr.stdin.write(self.frame(i / FPS).tobytes())
        pr.stdin.close()
        if pr.wait() != 0:
            raise SystemExit("ffmpeg video failed")
        wav = os.path.join(work, "a.wav")
        self.mix_audio(wav, work)
        final = os.path.join(outdir, "voice_reel.mp4")
        tmp = final[:-4] + ".part.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-preset", "veryfast", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS * 2), "-keyint_min", str(FPS * 2),
                        "-sc_threshold", "0", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "160k", "-shortest",
                        "-movflags", "+faststart", tmp], check=True)
        os.replace(tmp, final)
        ct = self.cards[0][0] + 1.0 if self.cards else 2.0
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ct:.2f}", "-i", final, "-frames:v", "1", "-q:v", "3",
                        os.path.join(outdir, "voice_cover.jpg")], check=True)
        shutil.rmtree(work, ignore_errors=True)
        return dict(duration=round(self.dur, 1), lang=self.lang, voice=self.voice, palette=self.pname,
                    thumb_offset_ms=int(ct * 1000))

def main():
    path = sys.argv[1]
    c = json.load(open(path))
    if "voice_reel" not in c:
        raise SystemExit("content.json has no voice_reel section")
    info = VoiceReel(c).render(os.path.dirname(os.path.abspath(path)))
    print("ok", json.dumps(info, ensure_ascii=False))

if __name__ == "__main__":
    main()
