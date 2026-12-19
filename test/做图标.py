"""生成根目录的 logo.png。

用 Pillow 将 1024×1024 定稿缩放为 256×256 RGB 图标。
人物暗部与背景亮度重叠，保留原背景以免丢失细节。

    python test/做图标.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_PATH = REPO_ROOT / "logo" / "artwork" / "aiva-logo-1024.png"
OUTPUT_PATH = REPO_ROOT / "logo.png"

SIZE = 256

BG_BRIGHTNESS_MAX = 100


def main() -> None:
    source = Image.open(SOURCE_PATH).convert("RGB")
    width, height = source.size
    if (width, height) != (1024, 1024):
        sys.exit(f"源图 {width}×{height} 不是 1024×1024 定稿")

    image = source.resize((SIZE, SIZE), Image.LANCZOS)
    self_check(image)

    # optimize 让 PNG 用最省的压缩方式
    image.save(OUTPUT_PATH, format="PNG", optimize=True)
    print(f"{OUTPUT_PATH.relative_to(REPO_ROOT)}：{image.size[0]}×{image.size[1]} {image.mode}")
    print(f"{OUTPUT_PATH.stat().st_size} 字节")


def self_check(image: Image.Image) -> None:
    """确认圆形裁切安全：图案最外沿到画布边的距离要够。

    逐行找第一个非背景像素。图案离画布边太近的话，圆形头像裁切时
    会把徽章切掉一角——那种问题肉眼看缩略图注意不到，发出去才发现。
    """
    pixels = image.load()

    def is_bg(x: int, y: int) -> bool:
        r, g, b = pixels[x, y]
        return r + g + b <= BG_BRIGHTNESS_MAX

    # 从四条边往里扫，取图案最先出现的位置
    margin = []
    for x in range(SIZE):
        column = [y for y in range(SIZE) if not is_bg(x, y)]
        if column:
            margin.append(min(column, key=lambda y: min(y, SIZE - 1 - y)))
    if not margin:
        sys.exit("整张图都被判成背景，自检阈值可能不对")
    nearest = min(
        min(margin),
        min(
            min(x for x in range(SIZE) if not is_bg(x, y))
            for y in range(0, SIZE, 4)
            if any(not is_bg(x, y) for x in range(SIZE))
        ),
    )
    # 圆形裁切半径 128，图案必须在半径内：离边至少留 12px 余量
    if nearest < 12:
        sys.exit(f"图案最外沿离画布边只有 {nearest}px，圆形裁切会切到它；把源图缩小些再放进来")


if __name__ == "__main__":
    main()
