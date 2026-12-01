"""生成 iOS 风格 TabBar 图标（未选中线框 / 选中实心）。用法：python make_tab_icons.py <输出目录>"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

S = 4  # 超采样倍数，缩小后边缘更平滑
N = 81 * S
GRAY, TINT = (142, 142, 147, 255), (255, 149, 0, 255)
W = int(5.5 * S)  # 线宽


def canvas():
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def u(v):
    return int(v * S)


def home(filled, c):
    img, d = canvas()
    # 四宫格
    for x, y in ((14, 14), (44, 14), (14, 44), (44, 44)):
        box = (u(x), u(y), u(x + 23), u(y + 23))
        if filled:
            d.rounded_rectangle(box, u(7), fill=c)
        else:
            d.rounded_rectangle(box, u(7), outline=c, width=W)
    return img


def cart(filled, c):
    img, d = canvas()
    # 购物袋
    body = (u(14), u(26), u(67), u(70))
    d.arc((u(27), u(10), u(54), u(40)), 180, 360, fill=c, width=W)
    if filled:
        d.rounded_rectangle(body, u(9), fill=c)
        d.arc((u(29), u(32), u(52), u(52)), 0, 180, fill=(255, 255, 255, 255), width=W)
    else:
        d.rounded_rectangle(body, u(9), outline=c, width=W)
        d.arc((u(29), u(32), u(52), u(52)), 0, 180, fill=c, width=W)
    return img


def order(filled, c):
    img, d = canvas()
    box = (u(17), u(11), u(64), u(70))
    line = (255, 255, 255, 255) if filled else c
    if filled:
        d.rounded_rectangle(box, u(9), fill=c)
    else:
        d.rounded_rectangle(box, u(9), outline=c, width=W)
    for i, y in enumerate((27, 39, 51)):
        d.rounded_rectangle((u(28), u(y) - W // 2, u(53 if i < 2 else 43), u(y) + W // 2), W // 2, fill=line)
    return img


def mine(filled, c):
    img, d = canvas()
    head = (u(27), u(10), u(54), u(37))
    body = (u(13), u(44), u(68), u(96))
    if filled:
        d.ellipse(head, fill=c)
        d.pieslice(body, 180, 360, fill=c)
    else:
        d.ellipse(head, outline=c, width=W)
        d.arc(body, 180, 360, fill=c, width=W)
        d.line((u(13) + W // 2, u(70), u(68) - W // 2, u(70)), fill=c, width=W)
    return img


out = Path(sys.argv[1])
for name, fn in (("home", home), ("cart", cart), ("order", order), ("mine", mine)):
    fn(False, GRAY).resize((81, 81), Image.LANCZOS).save(out / f"{name}.png")
    fn(True, TINT).resize((81, 81), Image.LANCZOS).save(out / f"{name}-active.png")
print("done")
