"""半截钉禁假只读：钉证半写拉起后不得假绿。

覆盖：半截钉（徽亮钉空）升写必红带固定错码只读钉空、缓核对未过、
拉起核钉后徽与升写均回未声明态、反向半截（钉在徽灭）同样失败闭、
正常声明不被拉起误清。
"""
from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["数据目录"] = str(ROOT / "data-smoke")


from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.db import 连接  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def 清场(client):
    r = client.post("/api/清场归零")
    assert r.status_code == 200


def test_半截钉禁假只读绿(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    r = client.post("/api/半截只读钉", json={})
    assert r.status_code == 200
    assert r.json()["半截钉"] is True
    # 徽亮钉空：升写必红，固定错码只读钉空
    r = client.post("/api/升写水位", json={})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读钉空"
    # 可写灌同样失败闭
    r = client.post("/api/灌一撮帧", json={"条数": 1})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读钉空"
    # 缓核对未过：钉无、徽钉不齐
    k = client.get("/api/缓核对").json()
    assert k["核对位"] == "未过"
    assert k["只读钉有无"] is False
    assert k["徽钉齐"] is False
    assert k["核对点"] == "只读环禁升"


def test_半截钉拉起后回未声明态(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/半截只读钉", json={})
    r = client.post("/api/拉起核钉", json={})
    assert r.status_code == 200
    assert "环-节甲" in r.json()["拉起修复"]
    # 只读徽与升写均回未声明态
    情 = client.get("/api/情览").json()
    assert 情["只读徽"] == "灭" and 情["只读钉"] == "无"
    k = client.get("/api/缓核对").json()
    assert k["核对位"] == "通过" and k["徽钉齐"] is True
    r = client.post("/api/升写水位", json={})
    assert r.status_code == 200


def test_反向半截钉在徽灭也失败闭(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    # 直接落钉证但不点亮徽（反向半截）
    c = 连接()
    try:
        c.execute(
            "INSERT INTO 只钉表(钉号,环号,只读徽,钉时) "
            "VALUES('只钉-反向半截','环-节甲',1,'2026-01-01T00:00:00Z')"
        )
        c.commit()
    finally:
        c.close()
    r = client.post("/api/升写水位", json={})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读环禁升"
    r = client.post("/api/灌一撮帧", json={"条数": 1})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读环禁灌"
    # 拉起同样清回未声明态
    r = client.post("/api/拉起核钉", json={})
    assert "环-节甲" in r.json()["拉起修复"]
    情 = client.get("/api/情览").json()
    assert 情["只读徽"] == "灭" and 情["只读钉"] == "无"


def test_正常声明不被拉起误清(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 1})
    client.post("/api/声明只读", json={})
    r = client.post("/api/拉起核钉", json={})
    assert r.status_code == 200
    assert r.json()["拉起修复"] == []
    情 = client.get("/api/情览").json()
    assert 情["只读徽"] == "亮" and 情["只读钉"] == "有"
