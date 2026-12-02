"""生成地图标记图标（司机位置 / 起点 / 配送点）。用法：python make_map_icons.py <输出目录>"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

S = 4  # 超采样倍数，缩小后边缘更平滑
WHITE = (255, 255, 255, 255)
BLUE, TINT, GREEN = (0, 122, 255, 255), (255, 149, 0, 255), (52, 199, 89, 255)


def dot(color, size=60):
    """圆点：白边 + 实心，带一圈浅色光晕。"""
    n = size * S
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, n - 1, n - 1), fill=color[:3] + (60,))
    m = n * 0.2
    d.ellipse((m, m, n - m, n - m), fill=WHITE)
    m = n * 0.29
    d.ellipse((m, m, n - m, n - m), fill=color)
    return img.resize((size, size), Image.LANCZOS)


def pin(color, w=54, h=72):
    """水滴形大头针，尖端在底部中点（marker anchor 设为 {x: 0.5, y: 1}）。"""
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = W / 2 - S
    cx, cy = W / 2, r + S
    d.polygon([(cx - r * 0.72, cy + r * 0.7), (cx + r * 0.72, cy + r * 0.7), (cx, H - S)], fill=color)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    ir = r * 0.38
    d.ellipse((cx - ir, cy - ir, cx + ir, cy + ir), fill=WHITE)
    return img.resize((w, h), Image.LANCZOS)


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    dot(BLUE).save(out / "driver.png")
    dot(GREEN, 40).save(out / "start.png")
    pin(TINT).save(out / "stop.png")
    pin(GREEN).save(out / "stop-done.png")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "src/static/map"))
