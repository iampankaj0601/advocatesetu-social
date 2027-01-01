#!/usr/bin/env python3
"""AdvocateSetu Happy New Year greeting in the logo's colours (royal blue, sky blue, golden yellow,
orange): feed (1080x1350) and Story (1080x1920) images, with the brand line "India's Legal Bridge".
Usage: python3 tools/make_newyear.py YEAR OUTDIR"""
import sys, os, math, random
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_art import F, LOGO

YEAR = sys.argv[1] if len(sys.argv) > 1 else "2027"
OUT = sys.argv[2] if len(sys.argv) > 2 else "."

# Logo palette (sampled from brand/logo_1024.png)
ROYAL = (10, 60, 200)
DEEP = (6, 28, 120)
SKY = (0, 160, 235)
YELLOW = (255, 204, 0)
ORANGE = (245, 140, 10)
WHITE = (255, 255, 255)
PUNCH = "India's Legal Bridge"

def lerp(a, b, k):
    return tuple(int(x * (1 - k) + y * k) for x, y in zip(a, b))

def bg(w, h):
    import numpy as np
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    k = np.clip(0.55 * yy / h + 0.45 * (1 - xx / w), 0, 1)[..., None]
    a = np.array(SKY, np.float32); b = np.array(ROYAL, np.float32)
    img = Image.fromarray((a * (1 - k) + b * k).astype(np.uint8), "RGB").convert("RGBA")
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    r = int(w * 0.5)
    cy = int(h * 0.3)
    g.ellipse([w // 2 - r, cy - r, w // 2 + r, cy + r], fill=(255, 255, 255, 70))
    r2 = int(w * 0.45)
    g.ellipse([-r2 // 2, h - r2, r2, h + r2 // 2], fill=YELLOW + (60,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(w // 7)))
    # diagonal light rays
    rays = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    cx = w // 2
    for i in range(14):
        a0 = 2 * math.pi * i / 14
        a1 = a0 + 0.12
        L = h * 1.2
        rd.polygon([(cx, cy), (cx + L * math.cos(a0), cy + L * math.sin(a0)),
                    (cx + L * math.cos(a1), cy + L * math.sin(a1))], fill=(255, 255, 255, 18))
    img.alpha_composite(rays)
    return img

def confetti(img, rng, n, avoid):
    d = ImageDraw.Draw(img)
    w, h = img.size
    cols = [YELLOW, ORANGE, WHITE, (255, 230, 120), (120, 210, 255)]
    placed = 0
    while placed < n:
        x, y = rng.randint(10, w - 10), rng.randint(10, h - 10)
        if any(x0 < x < x1 and y0 < y < y1 for x0, y0, x1, y1 in avoid):
            continue
        placed += 1
        c = rng.choice(cols)
        t = rng.random()
        if t < 0.45:
            s = rng.randint(6, 12); a = rng.random() * math.pi
            pts = [(x + s * math.cos(a + q), y + s * 0.45 * math.sin(a + q)) for q in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
            ln = rng.randint(14, 26)
            d.line([(x - ln * math.cos(a) / 2, y - ln * math.sin(a) / 2), (x + ln * math.cos(a) / 2, y + ln * math.sin(a) / 2)], fill=c, width=8)
        elif t < 0.75:
            r = rng.randint(4, 9); d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        else:
            s = rng.choice([5, 7, 10])
            d.polygon([(x, y - s * 2), (x + s // 2, y - s // 2), (x + s * 2, y), (x + s // 2, y + s // 2),
                       (x, y - s * -2), (x - s // 2, y + s // 2), (x - s * 2, y), (x - s // 2, y - s // 2)], fill=c)

def firework(img, cx, cy, r, col, rng, n=20):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(n):
        a = 2 * math.pi * i / n
        r0, r1 = r * 0.3, r * (0.85 + rng.random() * 0.15)
        d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))], fill=col + (255,), width=max(4, r // 24))
        x1, y1 = cx + r1 * math.cos(a), cy + r1 * math.sin(a)
        d.ellipse([x1 - r // 16, y1 - r // 16, x1 + r // 16, y1 + r // 16], fill=col + (255,))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(r // 9)))
    img.alpha_composite(lay)

def tw(d, t, f):
    return d.textlength(t, font=f)

def center(img, y, text, font, fill, shadow=True):
    w = img.size[0]
    d = ImageDraw.Draw(img)
    x = (w - tw(d, text, font)) / 2
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x + 3, y + 5), text, font=font, fill=DEEP + (140,))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
    ImageDraw.Draw(img).text((x, y), text, font=font, fill=fill)
    return font.getbbox(text)[3]

def gradient_text(img, y, text, font, top, bot, outline=WHITE):
    w = img.size[0]
    d = ImageDraw.Draw(img)
    x = (w - tw(d, text, font)) / 2
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x + 8, y + 14), text, font=font, fill=DEEP + (150,))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    ol = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ol).text((x, y), text, font=font, fill=outline, stroke_width=10, stroke_fill=outline)
    img.alpha_composite(ol)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text((x, y), text, font=font, fill=255)
    grad = Image.new("RGBA", img.size)
    gd = ImageDraw.Draw(grad)
    bb = font.getbbox(text)
    for yy in range(int(y + bb[1]), int(y + bb[3]) + 1):
        k = (yy - y - bb[1]) / max(1, bb[3] - bb[1])
        gd.line([(0, yy), (w, yy)], fill=lerp(top, bot, k) + (255,))
    img.paste(grad, (0, 0), mask)

def logo_badge(img, x, y, h):
    """White pill with the full-colour shield and 'AdvocateSetu' in logo blue + orange."""
    d = ImageDraw.Draw(img)
    f = F("bold", int(h * 0.44))
    wA = tw(d, "Advocate", f); wS = tw(d, "Setu", f)
    w = int(h * 1.0 + wA + wS + h * 0.45)
    if x is None:
        x = (img.size[0] - w) // 2
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x + 4, y + 8, x + w + 4, y + h + 8], radius=h // 2, fill=DEEP + (90,))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=WHITE)
    s = Image.open(LOGO).convert("RGBA").crop((260, 200, 790, 730)).resize((int(h * 0.8), int(h * 0.8)), Image.LANCZOS)
    img.alpha_composite(s, (x + int(h * 0.15), y + int(h * 0.1)))
    tx, ty = x + int(h * 1.0), y + int(h * 0.2)
    d.text((tx, ty), "Advocate", font=f, fill=ROYAL)
    d.text((tx + wA, ty), "Setu", font=f, fill=ORANGE)
    return x, w

def ribbon(img, y, text, font):
    """Golden ribbon banner carrying the punch line."""
    w = img.size[0]
    d = ImageDraw.Draw(img)
    t = tw(d, text, font)
    bw, bh = int(t + 120), 92
    x0 = (w - bw) // 2
    fold = 44
    # tails
    for sx in (-1, 1):
        ex = x0 - 20 if sx < 0 else x0 + bw + 20
        ix = x0 + 30 if sx < 0 else x0 + bw - 30
        d.polygon([(ex, y + 18), (ix, y + 18), (ix, y + bh + 18), (ex, y + bh + 18), (ex + (fold if sx < 0 else -fold), y + 18 + bh / 2)], fill=ORANGE)
    grad = Image.new("RGBA", (bw, bh))
    gd = ImageDraw.Draw(grad)
    for yy in range(bh):
        gd.line([(0, yy), (bw, yy)], fill=lerp((255, 222, 60), (255, 170, 0), yy / bh) + (255,))
    m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=16, fill=255)
    img.paste(grad, (x0, y), m)
    d = ImageDraw.Draw(img)
    d.text(((w - t) / 2, y + (bh - font.getbbox(text)[3]) / 2 - 4), text, font=font, fill=DEEP)
    return bh + 18

def chip(img, y, num, text, font):
    w = img.size[0]
    d = ImageDraw.Draw(img)
    cw = int(tw(d, text, font) + 140); x = (w - cw) // 2; h = 80
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x + 3, y + 6, x + cw + 3, y + h + 6], radius=h // 2, fill=DEEP + (90,))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x, y, x + cw, y + h], radius=h // 2, fill=WHITE)
    d.ellipse([x + 12, y + 11, x + 70, y + 69], fill=ORANGE)
    fn = F("bold", 32)
    d.text((x + 41 - tw(d, num, fn) / 2, y + 16), num, font=fn, fill=WHITE)
    d.text((x + 92, y + 15), text, font=font, fill=DEEP)
    return h

def render(w, h, story):
    rng = random.Random(2027)
    img = bg(w, h)
    S = story
    # fireworks in logo colours
    spots = [(0.07, 0.30, 80, YELLOW), (0.92, 0.27, 90, ORANGE), (0.93, 0.50, 65, WHITE), (0.07, 0.53, 65, (255, 230, 120))]
    if S:
        spots = [(0.12, 0.19, 115, YELLOW), (0.88, 0.16, 130, ORANGE), (0.92, 0.38, 90, WHITE), (0.08, 0.40, 95, (255, 230, 120))]
    for fx, fy, r, c in spots:
        firework(img, int(w * fx), int(h * fy), r, c, rng)
    top = 150 if S else 46
    y = top
    _, _ = logo_badge(img, None, y, 92 if S else 84)
    y += (92 if S else 84) + (70 if S else 34)
    text_top = y
    y += center(img, y, "Happy New Year", F("bold", 92 if S else 84), WHITE) + 4
    ys = 300 if S else 228
    gradient_text(img, y - 36, YEAR, F("bold", ys), (255, 236, 110), ORANGE)
    y += ys - 6
    y += center(img, y, "नया साल मुबारक!", F("bold", 60 if S else 54), (255, 236, 110)) + (34 if S else 16)
    y += ribbon(img, y, PUNCH, F("bold", 50 if S else 46)) + (40 if S else 18)
    f = F("med", 36)
    y += center(img, y, "Wishing you a year of peace,", f, WHITE) + 6
    y += center(img, y, "progress and justice.", f, WHITE) + (60 if S else 22)
    y += center(img, y, "Legal resolutions for " + YEAR + ":", F("bold", 40 if S else 36), (255, 236, 110)) + (26 if S else 18)
    text_bot = y
    fc = F("bold", 36 if S else 34)
    for i, t in enumerate(["Know your rights", "Read before you sign", "Keep your documents safe"]):
        y += chip(img, y, str(i + 1), t, fc) + (22 if S else 12)
    y += 24 if S else 6
    d = ImageDraw.Draw(img)
    fu = F("bold", 46 if S else 42)
    t = tw(d, "advocatesetu.com", fu)
    bh = 90 if S else 82
    x0 = (w - t) / 2 - 46
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 4, y + 8, x0 + t + 96, y + bh + 8], radius=bh // 2, fill=DEEP + (110,))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0, y, x0 + t + 92, y + bh], radius=bh // 2, fill=YELLOW)
    d.text(((w - t) / 2, y + (bh - fu.getbbox("a")[3]) / 2 - 6), "advocatesetu.com", font=fu, fill=DEEP)
    confetti(img, rng, 70 if S else 55, [(150, text_top - 20, w - 150, y + bh + 20), (0, 0, w, top + 100), (0, h - 140, w, h)])
    d = ImageDraw.Draw(img)
    fs = F("imed", 23)
    line = "For general awareness only. Not legal advice."
    d.text(((w - tw(d, line, fs)) / 2, h - (120 if S else 44)), line, font=fs, fill=(225, 238, 255))
    return img.convert("RGB")

render(1080, 1350, False).save(os.path.join(OUT, "newyear_post.jpg"), quality=93)
render(1080, 1920, True).save(os.path.join(OUT, "newyear_story.jpg"), quality=93)
print("ok")
