"""把每日商店的几张皮肤图拼成一张缩略图。

QQ 官方适配器会把消息链里的多个 `Image` 拆成独立消息：四张图就是四条，
刷屏且占地方。拼成一张网格图后只发一条。

这个模块刻意不 import astrbot——本地 pytest 可以直接跑，用 PIL 造几张
测试图就能验证拼接结果。Pillow 是显式依赖（见 requirements.txt）。
"""

from __future__ import annotations

import io
from typing import Any

__all__ = ["compose_store_grid", "CELL_WIDTH", "CELL_HEIGHT", "GAP", "COLUMNS"]

# 每格固定尺寸。皮肤原图宽高比从 1.4 到 4.9 都有，按高度齐平会让整图
# 宽到 4000+ 像素、手机上缩得什么都看不清。固定格子 + 等比缩放居中，
# 四张图拼出来是 808×528，一屏能看完。
CELL_WIDTH = 400
CELL_HEIGHT = 260
GAP = 8
COLUMNS = 2


def compose_store_grid(images: list[bytes]) -> bytes:
    """把多张图片拼成 2 列网格 PNG，返回 PNG 字节。

    每张等比缩放后放进 `CELL_WIDTH × CELL_HEIGHT` 的白底格子里居中，
    不裁切、不拉伸。打不开的图跳过，一张都不剩时返回 `b""`。
    """
    if not images:
        return b""

    from PIL import Image, ImageOps

    cells: list[Image.Image] = []
    for raw in images:
        try:
            image = Image.open(io.BytesIO(raw))
            image = ImageOps.exif_transpose(image)
            # 带 alpha 的 PNG 贴白底，深色主题下才不会露方角。
            if image.mode in {"RGBA", "LA", "P"}:
                rgba = image.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                bg.alpha_composite(rgba)
                image = bg.convert("RGB")
            else:
                image = image.convert("RGB")

            if image.width <= 0 or image.height <= 0:
                continue
            # 等比缩到刚好放进格子（不超过边界，不放大）。
            scale = min(CELL_WIDTH / image.width, CELL_HEIGHT / image.height, 1.0)
            size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
            image = image.resize(size, Image.Resampling.LANCZOS)

            cell = Image.new("RGB", (CELL_WIDTH, CELL_HEIGHT), (255, 255, 255))
            cell.paste(image, ((CELL_WIDTH - size[0]) // 2, (CELL_HEIGHT - size[1]) // 2))
            cells.append(cell)
        except Exception:  # noqa: BLE001 - 坏图不能拖垮整条指令
            continue

    if not cells:
        return b""

    rows = (len(cells) + COLUMNS - 1) // COLUMNS
    total_width = COLUMNS * CELL_WIDTH + GAP * (COLUMNS - 1)
    total_height = rows * CELL_HEIGHT + GAP * (rows - 1)
    grid = Image.new("RGB", (total_width, total_height), (255, 255, 255))

    for i, cell in enumerate(cells):
        row, col = divmod(i, COLUMNS)
        grid.paste(cell, (col * (CELL_WIDTH + GAP), row * (CELL_HEIGHT + GAP)))

    out = io.BytesIO()
    grid.save(out, format="PNG", optimize=True)
    return out.getvalue()


def grid_summary(data: bytes) -> dict[str, Any]:
    """给测试用的轻量摘要：不解码像素内容，只读 PNG 头。"""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {}
    return {
        "width": int.from_bytes(data[16:20], "big"),
        "height": int.from_bytes(data[20:24], "big"),
        "bytes": len(data),
    }
