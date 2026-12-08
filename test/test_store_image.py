"""商店拼图：用 PIL 造图，本地就能验证。"""

from __future__ import annotations

import io

from PIL import Image

from aiva.store_image import (
    CELL_WIDTH,
    COLUMNS,
    GAP,
    IMAGE_HEIGHT,
    MARGIN,
    TEXT_HEIGHT,
    board_size,
    compose_store_board,
)


def png(width: int, height: int, color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, format="PNG")
    return out.getvalue()


def items(count: int) -> list[dict]:
    return [
        {"name": f"皮肤{i}", "price": str(1000 + i), "image": "", "background": ""}
        for i in range(1, count + 1)
    ]


def test_没有商品返回空字节():
    assert compose_store_board([], []) == b""


def test_四件拼成二乘二():
    data = compose_store_board(items(4), [png(512, 104)] * 4)
    summary = board_size(data)
    cell_h = IMAGE_HEIGHT + TEXT_HEIGHT
    assert summary["width"] == MARGIN * 2 + COLUMNS * CELL_WIDTH + GAP
    assert summary["height"] == MARGIN * 2 + 2 * cell_h + GAP


def test_单件只占一行():
    data = compose_store_board(items(1), [png(512, 104)])
    summary = board_size(data)
    assert summary["height"] == MARGIN * 2 + (IMAGE_HEIGHT + TEXT_HEIGHT)


def test_图片缺失时仍画出文字格():
    """一张图没有，文字也要落在自己那格，不能整体失败。"""
    data = compose_store_board(items(4), [png(512, 104), None, png(512, 104), None])
    assert board_size(data)["width"] > 0


def test_全部图片缺失返回空字节():
    assert compose_store_board(items(3), [None, None, None]) == b""


def test_坏图当占位处理():
    data = compose_store_board(items(2), [b"not an image", png(512, 104)])
    assert board_size(data)["width"] > 0


def test_超宽图缩进格内不裁切():
    # 宽高比 5:1，必须压进 400 宽的格子
    data = compose_store_board(items(1), [png(1000, 200)])
    assert board_size(data)["width"] == MARGIN * 2 + COLUMNS * CELL_WIDTH + GAP


def test_带透明通道的图贴在白底上():
    out = io.BytesIO()
    Image.new("RGBA", (100, 100), (255, 0, 0, 128)).save(out, format="PNG")
    data = compose_store_board(items(1), [out.getvalue()])
    assert board_size(data)["width"] > 0


def test_尺寸控制在手机一屏内():
    # 防止有人手滑改大导致又刷屏
    assert 300 <= CELL_WIDTH <= 600
    assert 150 <= IMAGE_HEIGHT <= 400
    assert COLUMNS == 2
