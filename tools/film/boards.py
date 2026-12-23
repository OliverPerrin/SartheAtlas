"""The boards along the barrier: the site's own name and the three classes.

  python boards.py <font.ttf> <boards.png>     (needs Pillow)
"""
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 2048, 292
RED, BLUE, ORANGE, DARK, PAPER = (228, 0, 43), (0, 105, 255), (255, 122, 0), (12, 15, 22), (236, 234, 228)
rows = [
    (DARK, PAPER, "SARTHE ATLAS", RED), (RED, PAPER, "SARTHE ATLAS", PAPER), (BLUE, PAPER, "SARTHE ATLAS", PAPER), (ORANGE, DARK, "SARTHE ATLAS", DARK),
    (PAPER, RED, "HYPERCAR", RED), (PAPER, BLUE, "LMP2", BLUE), (PAPER, ORANGE, "LMGT3", ORANGE), (PAPER, DARK, "SARTHE ATLAS", RED),
]
out = Image.new("RGB", (W, H * 8))
for k, (ground, ink, words, mark) in enumerate(rows):
    row = Image.new("RGB", (W, H), ground)
    d = ImageDraw.Draw(row)
    font = ImageFont.truetype(sys.argv[1], 215)
    try:
        font.set_variation_by_axes([800, 110] if len(font.get_variation_axes()) > 1 else [800])
    except Exception:
        pass
    x0, y0, x1, y1 = d.textbbox((0, 0), words, font=font)
    x = (W - (x1 - x0)) / 2 + 60
    d.text((x - x0, (H - (y1 - y0)) / 2 - y0), words, font=font, fill=ink)
    d.polygon([(x - 150, 70), (x - 60, 70), (x - 110, H - 70), (x - 200, H - 70)], fill=mark)
    d.rectangle([0, 0, W, 5], fill=tuple(int(c * 0.7) for c in ground))
    out.paste(row, (0, k * H))
out.save(sys.argv[2])
