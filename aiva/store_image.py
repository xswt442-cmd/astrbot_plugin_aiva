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

__all__ = [
    "compose_store_board",
    "board_size",
    "CELL_WIDTH",
    "IMAGE_HEIGHT",
    "TEXT_HEIGHT",
    "GAP",
]

CELL_WIDTH = 400
IMAGE_HEIGHT = 210
# 文字区要够高才放得下 28px 的字。QQ 会把 834 宽的图缩到约 400 显示，
# 字号不放大到 28 的话，缩放后只剩 8~9px——笔画糊成一团，细笔画直接
# 看不见，用户会以为是「字被切了一半」。
TEXT_HEIGHT = 80
GAP = 10
COLUMNS = 2
MARGIN = 12
TEXT_PAD = 10

# 名字与价格的字号。名字单独占一行、价格另起一行，名字就不必给价格让位，
# 可以用到 30px。按「QQ 显示宽约 400 / 本图 834 ≈ 0.48」折算，缩完还有
# 14px 左右，手机上能认——挤在同一行只能到 28px 且互相顶撞。
NAME_SIZE = 30
PRICE_SIZE = 18

# 中文字体候选。优先容器里的 Noto Sans CJK，其次常见发行版与 Windows/macOS
# 自带字体。全都找不到时退回 Pillow 内置字体——中文会变成方框，但不会崩，
# 也不会让整条指令失败。
_FONT_CANDIDATES_BOLD = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
)

_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
)


def _load_font(size: int, *, bold: bool = False):
    """找一个能显示中文的字体；一个都找不到就用内置默认字体。

    `bold=True` 时优先粗体：粗笔画在 QQ 缩图后仍能分辨，细体缩完会糊。
    粗体整个找不到时退回常规体，不影响功能。
    """
    from PIL import ImageFont

    groups = (_FONT_CANDIDATES_BOLD, _FONT_CANDIDATES) if bold else (_FONT_CANDIDATES,)
    for group in groups:
        for path in group:
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _clip_text(draw, text: str, font, max_width: int) -> str:
    """把 `text` 裁到不超过 `max_width` 像素宽，超出部分用省略号。

    直接按字符数截是不行的：中英文混排时「神罚」和「Revival」宽度差一倍，
    按字符数截，英文会留一大片空白，中文又照样撞出去。
    """
    try:
        if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
            return text
    except Exception:  # noqa: BLE001
        return text

    ellipsis = "…"
    for cut in range(len(text) - 1, 0, -1):
        candidate = text[:cut] + ellipsis
        try:
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                return candidate
        except Exception:  # noqa: BLE001
            break
    return ellipsis


def compose_store_board(items: list[dict[str, Any]], images: list[bytes | None]) -> bytes:
    """把商品图与名字价格拼成一张 2 列网格 PNG。

    `items` 与 `images` 等长且一一对应；`images` 里的 `None` 用灰色占位格
    代替，保证文字仍然落在自己那件商品下面。打不开的图同理。

    返回 PNG 字节；一件都画不出来时返回 `b""`。
    """
    if not items:
        return b""

    from PIL import Image, ImageDraw, ImageOps

    font = _load_font(NAME_SIZE, bold=True)
    price_font = _load_font(PRICE_SIZE)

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

        # 文字区两行：第一行名字（粗、大），第二行价格（细、小、右对齐）。
        # 两行布局让名字不必给价格让位，字号能上到 30px；同一行挤着画的话
        # 「奇点//2.0 狂徒」这种长名会被截，缩到手机宽度还糊。
        text_top = top + IMAGE_HEIGHT + 8
        name = str(item.get("name") or "").strip()
        price = str(item.get("price") or "").strip()
        if price:
            price = f"{price} VP"

        name_budget = CELL_WIDTH - TEXT_PAD * 2
        name = _clip_text(draw, name, font, name_budget)
        draw.text((left + TEXT_PAD, text_top), name, fill=(25, 25, 25), font=font)

        if price:
            try:
                box = draw.textbbox((0, 0), price, font=price_font)
                price_width = box[2] - box[0]
            except Exception:  # noqa: BLE001
                price_width = len(price) * 10
            draw.text(
                (left + CELL_WIDTH - TEXT_PAD - price_width, text_top + 38),
                price,
                fill=(130, 130, 130),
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
