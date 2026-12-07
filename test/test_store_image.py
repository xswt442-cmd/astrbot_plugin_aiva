"""商店图拼接：用 PIL 造图，本地就能验证。"""

from __future__ import annotations

import io

from PIL import Image

from aiva.store_image import (
    CELL_HEIGHT,
    CELL_WIDTH,
    COLUMNS,
    GAP,
    compose_store_grid,
    grid_summary,
)


def png(width: int, height: int, color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, format="PNG")
    return out.getvalue()


def test_空列表返回空字节():
    assert compose_store_grid([]) == b""


def test_单张也是固定格子尺寸():
    data = compose_store_grid([png(640, 320)])
    summary = grid_summary(data)
    assert summary["width"] == COLUMNS * CELL_WIDTH + GAP
    assert summary["height"] == CELL_HEIGHT


def test_四张拼成二乘二():
    data = compose_store_grid([png(512, 104), png(512, 124), png(512, 360), png(512, 168)])
    summary = grid_summary(data)
    assert summary["width"] == COLUMNS * CELL_WIDTH + GAP
    assert summary["height"] == 2 * CELL_HEIGHT + GAP


def test_奇数张最后一行只有一格():
    data = compose_store_grid([png(100, 100) for _ in range(3)])
    summary = grid_summary(data)
    assert summary["width"] == COLUMNS * CELL_WIDTH + GAP
    assert summary["height"] == 2 * CELL_HEIGHT + GAP


def test_超宽图缩到格子内不被裁切():
    # 宽高比 5:1，按原比例缩会宽到 1600——现在必须压进 400 宽的格子
    data = compose_store_grid([png(1000, 200)])
    summary = grid_summary(data)
    assert summary["width"] == COLUMNS * CELL_WIDTH + GAP
    assert summary["height"] == CELL_HEIGHT


def test_坏图跳过剩下照拼():
    data = compose_store_grid([b"not an image", png(200, 100)])
    summary = grid_summary(data)
    assert summary["width"] == COLUMNS * CELL_WIDTH + GAP
    assert summary["height"] == CELL_HEIGHT


def test_全是坏图返回空字节():
    assert compose_store_grid([b"bad", b"also bad"]) == b""


def test_带透明通道的图贴在白底上():
    out = io.BytesIO()
    Image.new("RGBA", (100, 100), (255, 0, 0, 128)).save(out, format="PNG")
    data = compose_store_grid([out.getvalue()])
    summary = grid_summary(data)
    assert summary["height"] == CELL_HEIGHT


def test_格子尺寸控制在手机一屏内():
    # 防止有人手滑改大导致发一张巨图刷屏
    assert 300 <= CELL_WIDTH <= 600
    assert 180 <= CELL_HEIGHT <= 400
    assert COLUMNS == 2
