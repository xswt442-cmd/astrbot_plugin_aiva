"""把每日商店的几张皮肤图拼成一张缩略图。

QQ 官方适配器会把消息链里的多个 `Image` 拆成独立消息：四张图就是四条，
刷屏且占地方。拼成一张横图后只发一条，视觉上也更像「今日商店」的柜台。

这个模块刻意不 import astrbot——本地 pytest 可以直接跑，用 PIL 造几张
测试图就能验证拼接结果。Pillow 是显式依赖（见 requirements.txt）。
"""

from __future__ import annotations

import io
from typing import Any

__all__ = ["compose_store_strip", "THUMB_HEIGHT", "GAP"]

# 每张缩略图的高度。原图高度参差，统一到这个高度再按原比例缩放，
# 横排出来才不会高低不齐。320 在手机上四张并排仍能看清枪的轮廓。
THUMB_HEIGHT = 320

# 图与图之间的白边，像素。
GAP = 8


def compose_store_strip(images: list[bytes], *, thumb_height: int = THUMB_HEIGHT) -> bytes:
    """把多张图片横向拼成一张 PNG，返回 PNG 字节。

    - 每张按原比例缩放到 `thumb_height` 高；
    - 从左到右依次排开，中间留 `GAP` 像素白边；
    - 单张图也走同一条路径（还是拼一次，行为一致，省一个分支）；
    - 打不开的图直接跳过，剩下的照拼；一张都不剩时返回 `b""`。

    不用 Pillow 的 `thumbnail()`：它会修改传入的 Image 对象，而且在
    我们这里要的是「按高定宽」，`resize()` 更直白。
    """
    if not images:
        return b""

    from PIL import Image, ImageOps

    prepared: list[Image.Image] = []
    for raw in images:
        try:
            image = Image.open(io.BytesIO(raw))
            image = ImageOps.exif_transpose(image)
            # 统一成 RGB：带 alpha 的 PNG 贴到白底上会在深色主题里露方角。
            if image.mode in {"RGBA", "LA", "P"}:
                rgba = image.convert("RGBA")
                background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                background.alpha_composite(rgba)
                image = background.convert("RGB")
            else:
                image = image.convert("RGB")

            if image.height <= 0 or image.width <= 0:
                continue
            width = max(1, round(image.width * thumb_height / image.height))
            prepared.append(image.resize((width, thumb_height), Image.Resampling.LANCZOS))
        except Exception:  # noqa: BLE001 - 坏图不能拖垮整条指令
            continue

    if not prepared:
        return b""

    total_width = sum(image.width for image in prepared) + GAP * (len(prepared) - 1)
    strip = Image.new("RGB", (total_width, thumb_height), (255, 255, 255))
    x = 0
    for image in prepared:
        strip.paste(image, (x, 0))
        x += image.width + GAP

    out = io.BytesIO()
    strip.save(out, format="PNG", optimize=True)
    return out.getvalue()


def strip_summary(data: bytes) -> dict[str, Any]:
    """给测试用的轻量摘要：不解码像素内容，只读 PNG 头。"""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {}
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return {"width": width, "height": height, "bytes": len(data)}
