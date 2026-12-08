"""把每日商店的商品拼成一张带文字的图。

**为什么必须是一张图。** QQ 官方适配器的 `_split_message_chain_by_media`
规定一条消息只能带一个媒体组件：碰到第二个 `Image` 就切一条新消息。
所以「一条消息里四张图」在这条通道上物理上做不到——四张图必然变成四条。

要一条消息说完，只能把四张图和它们的名字价格合进一张图：2 列网格，
每格上方是皮肤图、下方是「名字 / 价格」。这样一条消息、一张图，
信息一个不少。

这个模块刻意不 import astrbot——本地 pytest 可以直接跑。Pillow 是显式
依赖（见 requirements.txt）。
"""

from __future__ import annotations

import io
from typing import Any

__all__ = ["compose_store_board", "CELL_WIDTH", "IMAGE_HEIGHT", "TEXT_HEIGHT", "GAP"]

CELL_WIDTH = 400
IMAGE_HEIGHT = 210
TEXT_HEIGHT = 44
GAP = 10
COLUMNS = 2
MARGIN = 12

# 中文字体候选。优先容器里的 Noto Sans CJK，其次常见发行版与 Windows/macOS
# 自带字体。全都找不到时退回 Pillow 内置字体——中文会变成方框，但不会崩，
# 也不会让整条指令失败。
_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
)


def _load_font(size: int):
    """找一个能显示中文的字体；一个都找不到就用内置默认字体。"""
    from PIL import ImageFont

    for path in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def compose_store_board(items: list[dict[str, Any]], images: list[bytes | None]) -> bytes:
    """把商品图与名字价格拼成一张 2 列网格 PNG。

    `items` 与 `images` 等长且一一对应；`images` 里的 `None` 用灰色占位格
    代替，保证文字仍然落在自己那件商品下面。打不开的图同理。

    返回 PNG 字节；一件都画不出来时返回 `b""`。
    """
    if not items:
        return b""

    from PIL import Image, ImageDraw, ImageOps

    font = _load_font(18)
    price_font = _load_font(16)

    cell_height = IMAGE_HEIGHT + TEXT_HEIGHT
    rows = (len(items) + COLUMNS - 1) // COLUMNS
    width = MARGIN * 2 + COLUMNS * CELL_WIDTH + (COLUMNS - 1) * GAP
    height = MARGIN * 2 + rows * cell_height + (rows - 1) * GAP

    board = Image.new("RGB", (width, height), (250, 250, 250))
    draw = ImageDraw.Draw(board)

    drawn = 0
    for index, item in enumerate(items):
        row, col = divmod(index, COLUMNS)
        left = MARGIN + col * (CELL_WIDTH + GAP)
        top = MARGIN + row * (cell_height + GAP)

        # 图区：等比缩放后居中贴在白底上，不裁切不拉伸。
        image_box = Image.new("RGB", (CELL_WIDTH, IMAGE_HEIGHT), (255, 255, 255))
        raw = images[index] if index < len(images) else None
        if raw:
            try:
                picture = Image.open(io.BytesIO(raw))
                picture = ImageOps.exif_transpose(picture)
                if picture.mode in {"RGBA", "LA", "P"}:
                    rgba = picture.convert("RGBA")
                    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    bg.alpha_composite(rgba)
                    picture = bg.convert("RGB")
                else:
                    picture = picture.convert("RGB")

                if picture.width > 0 and picture.height > 0:
                    scale = min(
                        CELL_WIDTH / picture.width,
                        IMAGE_HEIGHT / picture.height,
                        1.0,
                    )
                    size = (
                        max(1, round(picture.width * scale)),
                        max(1, round(picture.height * scale)),
                    )
                    picture = picture.resize(size, Image.Resampling.LANCZOS)
                    image_box.paste(
                        picture,
                        ((CELL_WIDTH - size[0]) // 2, (IMAGE_HEIGHT - size[1]) // 2),
                    )
                    drawn += 1
            except Exception:  # noqa: BLE001 - 坏图留白，别拖垮整张
                pass
        board.paste(image_box, (left, top))

        # 文字区：左边名字，右边价格。
        text_top = top + IMAGE_HEIGHT + 8
        name = str(item.get("name") or "").strip()
        price = str(item.get("price") or "").strip()
        if price:
            price = f"{price} VP"
        draw.text((left, text_top), name, fill=(30, 30, 30), font=font)

        if price:
            try:
                box = draw.textbbox((0, 0), price, font=price_font)
                price_width = box[2] - box[0]
            except Exception:  # noqa: BLE001
                price_width = len(price) * 10
            draw.text(
                (left + CELL_WIDTH - price_width, text_top + 2),
                price,
                fill=(120, 120, 120),
                font=price_font,
            )

    if drawn == 0:
        return b""

    out = io.BytesIO()
    board.save(out, format="PNG", optimize=True)
    return out.getvalue()


def board_size(data: bytes) -> dict[str, Any]:
    """给测试用的轻量摘要：只读 PNG 头，不解码像素。"""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {}
    return {
        "width": int.from_bytes(data[16:20], "big"),
        "height": int.from_bytes(data[20:24], "big"),
        "bytes": len(data),
    }
