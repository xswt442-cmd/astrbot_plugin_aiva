"""把每日商店的皮肤图缩成小图，逐张配文字发。

QQ 官方适配器会把消息链里的多个 `Image` 拆成独立消息，四张原图就是
四条，刷屏又占地方。缩成小图后图文交替放在同一条链里，一条消息说完。

这个模块刻意不 import astrbot——本地 pytest 可以直接跑，用 PIL 造几张
测试图就能验证缩放结果。Pillow 是显式依赖（见 requirements.txt）。
"""

from __future__ import annotations

import io
from typing import Any

__all__ = ["thumbnail", "THUMB_WIDTH"]

# 缩略图宽度。商店原图统一 512 宽，在 QQ 里显示过大；缩到 400 后
# 高度按比例落在 80~280 之间，一条消息里四图四文也不占地方。
THUMB_WIDTH = 400


def thumbnail(raw: bytes, *, width: int = THUMB_WIDTH) -> bytes:
    """把一张图等比缩到 `width` 宽，返回 PNG 字节。

    - 等比缩放，不裁切不拉伸；宽度本来就小于 `width` 的图不放大。
    - 带 alpha 的贴图白底，避免深色主题下露方角。
    - 打不开、尺寸异常的图返回 `b""`，调用方据此降级成纯文本。
    """
    if not raw or width <= 0:
        return b""

    from PIL import Image, ImageOps

    try:
        image = Image.open(io.BytesIO(raw))
        image = ImageOps.exif_transpose(image)
        if image.mode in {"RGBA", "LA", "P"}:
            rgba = image.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            bg.alpha_composite(rgba)
            image = bg.convert("RGB")
        else:
            image = image.convert("RGB")

        if image.width <= 0 or image.height <= 0:
            return b""
        if image.width > width:
            height = max(1, round(image.height * width / image.width))
            image = image.resize((width, height), Image.Resampling.LANCZOS)

        out = io.BytesIO()
        image.save(out, format="PNG", optimize=True)
        return out.getvalue()
    except Exception:  # noqa: BLE001 - 坏图不能拖垮整条指令
        return b""


def thumb_size(data: bytes) -> dict[str, Any]:
    """给测试用的轻量摘要：只读 PNG 头，不解码像素。"""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {}
    return {
        "width": int.from_bytes(data[16:20], "big"),
        "height": int.from_bytes(data[20:24], "big"),
        "bytes": len(data),
    }
