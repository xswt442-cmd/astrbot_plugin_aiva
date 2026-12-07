"""每日商店的解析与请求形态。

真接口要登录态，本地跑不了；这里把 `MvalClient._request` 替换成假方法，
只验证「请求打到了哪个端点、body 长什么样、返回怎么折成展示字段」。

图片下载与失败降级在 `main.py` 里，由 `test_main_wiring.py` 的源码断言
钉住——那段依赖 astrbot，本地没这个包，只能查源码。
"""

from __future__ import annotations

import asyncio

from aiva.transport import STORE_URL, MvalClient, parse_store_items


def test_data_为空列表时没有商品():
    assert parse_store_items({"result": 0, "data": []}) == []


def test_data_不是列表时没有商品():
    assert parse_store_items({"result": 0, "data": {"list": []}}) == []
    assert parse_store_items({"result": 0, "data": None}) == []
    assert parse_store_items({}) == []


def test_正常商品折成展示字段():
    raw = {
        "result": 0,
        "data": [
            {
                "list": [
                    {
                        "goods_name": "  狂徒·紫阙  ",
                        "rmb_price": "1290",
                        "goods_pic": "https://img.example/skin.png",
                        "bg_image": "https://img.example/bg.jpg",
                        "无关字段": "不该透传",
                    }
                ]
            }
        ],
    }
    assert parse_store_items(raw) == [
        {
            "name": "狂徒·紫阙",
            "price": "1290",
            "image": "https://img.example/skin.png",
            "background": "https://img.example/bg.jpg",
        }
    ]


def test_缺字段时留空而不是丢掉商品():
    raw = {"data": [{"list": [{"goods_name": "幻影"}, {}, {"goods_name": "  "}]}]}
    items = parse_store_items(raw)
    assert len(items) == 1
    assert items[0]["name"] == "幻影"
    assert items[0]["price"] == ""
    assert items[0]["image"] == ""


def test_接口没有图片字段时照样能汇报文本():
    raw = {"data": [{"list": [{"goods_name": "冥驹", "rmb_price": "890"}]}]}
    items = parse_store_items(raw)
    assert len(items) == 1
    assert items[0]["image"] == ""
    assert items[0]["background"] == ""


def test_daily_store_打的是商店端点而且只带_t():
    client = MvalClient()
    calls: list[tuple] = []

    async def fake_request(method, path, credential=None, *, json_body=None, **kwargs):
        calls.append((method, path, credential, json_body))
        return {
            "data": [
                {
                    "list": [
                        {"goods_name": "狂徒", "goods_pic": "https://img/x.png"}
                    ]
                }
            ]
        }

    client._request = fake_request
    credential = {"userId": "U", "tid": "T"}
    items = asyncio.run(client.daily_store(credential))

    assert len(calls) == 1
    method, path, got_credential, body = calls[0]
    assert method == "POST"
    assert path == STORE_URL == "/go/mlol_store/agame/user_store"
    assert got_credential is credential
    # 战绩接口要 scene / game_role_id，商店接口只要时间戳。
    assert list(body) == ["_t"]
    assert isinstance(body["_t"], int)
    assert items[0]["name"] == "狂徒"
