"""商店图拼接：用 PIL 造图，本地就能验证。"""

from __future__ import annotations

import io

from PIL import Image

from aiva.store_image import GAP, THUMB_HEIGHT, compose_store_strip, strip_summary


def png(width: int, height: int, color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, format="PNG")
    return out.getvalue()


def test_空列表返回空字节():
    assert compose_store_strip([]) == b""


def test_单张也走拼接且高度统一():
    data = compose_store_strip([png(640, 320)], thumb_height=100)
    summary = strip_summary(data)
    assert summary["height"] == 100
    assert summary["width"] == 200  # 2:1 的原图，按比例缩到 100 高


def test_多张横向拼接并留白边():
    # 两张 2:1 的图，缩到 100 高各 200 宽，中间 GAP
    data = compose_store_strip([png(640, 320), png(800, 400)], thumb_height=100)
    summary = strip_summary(data)
    assert summary["height"] == 100
    assert summary["width"] == 200 + 200 + GAP


def test_不同宽高比的图各自按比例缩放():
    # 左边 1:1（缩后 100 宽），右边 4:1（缩后 400 宽）
    data = compose_store_strip([png(200, 200), png(800, 200)], thumb_height=100)
    summary = strip_summary(data)
    assert summary["width"] == 100 + 400 + GAP


def test_坏图跳过剩下照拼():
    data = compose_store_strip([b"not an image", png(200, 100)], thumb_height=50)
    summary = strip_summary(data)
    assert summary["height"] == 50
    assert summary["width"] == 100  # 只有那张好图


def test_全是坏图返回空字节():
    assert compose_store_strip([b"bad", b"also bad"]) == b""


def test_带透明通道的图贴在白底上():
    out = io.BytesIO()
    Image.new("RGBA", (100, 100), (255, 0, 0, 128)).save(out, format="PNG")
    data = compose_store_strip([out.getvalue()], thumb_height=50)
    summary = strip_summary(data)
    assert summary["height"] == 50
    assert summary["width"] == 50


def test_THUMB_HEIGHT_在合理区间():
    # 防止有人手滑改成 2000 导致发一张巨图刷屏
    assert 160 <= THUMB_HEIGHT <= 480
