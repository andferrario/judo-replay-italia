"""Draw the link-preview image (src/judo_replay_italia/og.png) shown by WhatsApp and others.

Run once when the design changes, on a Mac for its fonts:
    .tools/uv run --with pillow python scripts/og_image.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
NAVY, BLUE, YELLOW = (10, 42, 107), (15, 79, 196), (255, 210, 63)
COND = "/System/Library/Fonts/Avenir Next Condensed.ttc"
SANS = "/System/Library/Fonts/Avenir Next.ttc"
OUT = Path(__file__).resolve().parent.parent / "src" / "judo_replay_italia" / "og.png"

img = Image.new("RGB", (W, H))
px = img.load()
for x in range(W):  # diagonal navy → blue, as on the site
    for y in range(H):
        t = (x / W + y / H) / 2
        px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(NAVY, BLUE))
d = ImageDraw.Draw(img)
heavy = lambda size: ImageFont.truetype(COND, size, index=8)  # Heavy
regular = lambda size: ImageFont.truetype(SANS, size, index=7)  # Regular

tag = "JUDO · ITALIA"
f = heavy(30)
w = d.textlength(tag, font=f)
d.rounded_rectangle((80, 110, 80 + w + 32, 160), 8, fill=YELLOW)
d.text((96, 135), tag, font=f, fill=NAVY, anchor="lm")
d.text((76, 190), "JUDO REPLAY", font=heavy(150), fill="white")
d.text((76, 330), "ITALIA", font=heavy(150), fill=YELLOW)
d.text((80, 510), "Ogni incontro, dal momento giusto della diretta.", font=regular(38), fill=(220, 230, 250))
img.save(OUT, optimize=True)
print(OUT)
