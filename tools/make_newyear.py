#!/usr/bin/env python3
"""AdvocateSetu Happy New Year greeting: feed (1080x1350) and Story (1080x1920) images.
Usage: python3 tools/make_newyear.py YEAR OUTDIR"""
import sys, os, math, random
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_art import F, brand_pill, NAVY, GOLD, WHITE

YEAR = sys.argv[1] if len(sys.argv) > 1 else "2027"
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
GOLD2 = (255, 214, 102)
ACC = [(255, 61, 127), (0, 214, 255), (120, 255, 170), GOLD2, (255, 120, 20)]

def bg(w, h):
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        c = tuple(int(a * (1 - k) + b * k) for a, b in zip((8, 18, 44), (20, 36, 86)))
        d.line([(0, y), (w, y)], fill=c)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    r = int(w * 0.55)
    g.ellipse([w // 2 - r, int(h * 0.42) - r, w // 2 + r, int(h * 0.42) + r], fill=GOLD + (55,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(w // 6)))
    return img

def firework(img, cx, cy, r, col, rng, n=22):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.random() * 0.1
        r0, r1 = r * 0.28, r * (0.85 + rng.random() * 0.15)
        x0, y0 = cx + r0 * math.cos(a), cy + r0 * math.sin(a)
        x1, y1 = cx + r1 * math.cos(a), cy + r1 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=col + (230,), width=max(3, r // 28))
        d.ellipse([x1 - r // 18, y1 - r // 18, x1 + r // 18, y1 + r // 18], fill=col + (255,))
    soft = lay.filter(ImageFilter.GaussianBlur(r // 10))
    img.alpha_composite(soft); img.alpha_composite(lay)

def sparkles(img, rng, n, box):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    for _ in range(n):
        x, y = rng.randint(x0, x1), rng.randint(y0, y1)
        s = rng.choice([3, 4, 6, 9])
        col = rng.choice([GOLD2, WHITE, GOLD])
        d.polygon([(x, y - s * 2), (x + s // 2, y - s // 2), (x + s * 2, y), (x + s // 2, y + s // 2),
                   (x, y + s * 2), (x - s // 2, y + s // 2), (x - s * 2, y), (x - s // 2, y - s // 2)], fill=col)

def center(d, y, text, font, fill, w):
    tw = d.textlength(text, font=font)
    d.text(((w - tw) / 2, y), text, font=font, fill=fill)
    return font.getbbox(text)[3]

def gold_text(img, y, text, font):
    w = img.size[0]
    d = ImageDraw.Draw(img)
    tw = d.textlength(text, font=font)
    x = (w - tw) / 2
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text((x, y), text, font=font, fill=255)
    grad = Image.new("RGBA", img.size)
    gd = ImageDraw.Draw(grad)
    bb = font.getbbox(text)
    for yy in range(int(y + bb[1]), int(y + bb[3]) + 1):
        k = (yy - y - bb[1]) / max(1, bb[3] - bb[1])
        c = tuple(int(a * (1 - k) + b * k) for a, b in zip((255, 232, 150), (232, 150, 20)))
        gd.line([(0, yy), (w, yy)], fill=c + (255,))
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((x + 6, y + 10), text, font=font, fill=(0, 0, 0, 120))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(8)))
    img.paste(grad, (0, 0), mask)

def chip(img, y, num, text, w):
    d = ImageDraw.Draw(img)
    f = F("bold", 38)
    tw = d.textlength(text, font=f)
    cw = int(tw + 150); x = (w - cw) // 2
    d.rounded_rectangle([x, y, x + cw, y + 84], radius=42, fill=(255, 255, 255, 235))
    d.ellipse([x + 14, y + 12, x + 74, y + 72], fill=GOLD)
    fn = F("bold", 34)
    nw = d.textlength(num, font=fn)
    d.text((x + 44 - nw / 2, y + 17), num, font=fn, fill=NAVY)
    d.text((x + 98, y + 16), text, font=f, fill=NAVY)

def render(w, h, story):
    rng = random.Random(2027)
    img = bg(w, h)
    top = 150 if story else 40
    # fireworks
    spots = [(0.10, 0.17, 110), (0.89, 0.055, 125), (0.93, 0.33, 95), (0.07, 0.36, 95)] if not story else \
            [(0.16, 0.14, 160), (0.84, 0.11, 200), (0.90, 0.33, 120), (0.10, 0.36, 130)]
    for i, (fx, fy, r) in enumerate(spots):
        firework(img, int(w * fx), int(h * fy), r, ACC[i % len(ACC)], rng)
    sparkles(img, rng, 18, (30, 60, w - 30, int(h * 0.12)))
    sparkles(img, rng, 10, (20, int(h * 0.12), 140, int(h * 0.5)))
    sparkles(img, rng, 10, (w - 140, int(h * 0.12), w - 20, int(h * 0.5)))
    d = ImageDraw.Draw(img)
    brand_pill(img, 48, top, 76)
    y = int(h * (0.12 if not story else 0.2))
    ys = 240 if not story else 300
    d = ImageDraw.Draw(img)
    y += center(d, y, "Happy New Year", F("bold", 88), WHITE, w) + 6
    gold_text(img, y - 34, YEAR, F("bold", ys))
    y += ys
    d = ImageDraw.Draw(img)
    y += center(d, y, "नया साल मुबारक!", F("bold", 60), GOLD2, w) + (26 if not story else 40)
    f = F("med", 38)
    y += center(d, y, "May the new year bring you peace,", f, WHITE, w) + 8
    y += center(d, y, "progress and justice.", f, WHITE, w) + (36 if not story else 90)
    y += center(d, y, "Legal resolutions for " + YEAR + ":", F("bold", 40), GOLD2, w) + (22 if not story else 30)
    for i, t in enumerate(["Know your rights", "Read before you sign", "Keep your documents safe"]):
        chip(img, y, str(i + 1), t, w); y += 98 if not story else 104
    y += 14 if not story else 60
    d = ImageDraw.Draw(img)
    fu = F("bold", 44)
    tw = d.textlength("advocatesetu.com", font=fu)
    d.rounded_rectangle([(w - tw) / 2 - 40, y, (w + tw) / 2 + 40, y + 84], radius=42, fill=GOLD)
    d.text(((w - tw) / 2, y + 12), "advocatesetu.com", font=fu, fill=NAVY)
    fs = F("imed", 24)
    center(d, h - (46 if not story else 130), "Legal awareness for everyone · For general awareness only. Not legal advice.", fs, (200, 210, 235), w)
    return img.convert("RGB")

render(1080, 1350, False).save(os.path.join(OUT, "newyear_post.jpg"), quality=92)
render(1080, 1920, True).save(os.path.join(OUT, "newyear_story.jpg"), quality=92)
print("ok")
