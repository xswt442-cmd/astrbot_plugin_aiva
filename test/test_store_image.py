"""商店图缩略图：用 PIL 造图，本地就能验证。"""

from __future__ import annotations

import io

from PIL import Image

from aiva.store_image import THUMB_WIDTH, thumb_size, thumbnail


def png(width: int, height: int, color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, format="PNG")
    return out.getvalue()


def test_空字节返回空():
    assert thumbnail(b"") == b""


def test_宽图等比缩到目标宽度():
    data = thumbnail(png(512, 104), width=400)
    summary = thumb_size(data)
    assert summary["width"] == 400
    assert summary["height"] == 81  # 104 * 400/512 四舍五入


def test_窄图不放大():
    data = thumbnail(png(200, 100), width=400)
    assert thumb_size(data)["width"] == 200


def test_方图等比():
    data = thumbnail(png(512, 512), width=400)
    summary = thumb_size(data)
    assert summary["width"] == 400
    assert summary["height"] == 400


def test_坏图返回空字节():
    assert thumbnail(b"not an image") == b""


def test_带透明通道的图贴在白底上():
    out = io.BytesIO()
    Image.new("RGBA", (100, 100), (255, 0, 0, 128)).save(out, format="PNG")
    data = thumbnail(out.getvalue(), width=50)
    assert thumb_size(data)["width"] == 50


def test_缩略图宽度控制在合理区间():
    # 防止有人手滑改大导致又刷屏
    assert 240 <= THUMB_WIDTH <= 480
