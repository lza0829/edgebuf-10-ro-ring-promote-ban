"""只读后禁可写灌：可写灌闸负例（与禁升写分文件）。

覆盖：只读后灌帧红、先抽钉再灌也红（固定错码只读钉空）、解钉清态后灌帧恢复。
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


def test_只读后禁可写灌(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/声明只读", json={})
    r = client.post("/api/灌一撮帧", json={"条数": 1})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读环禁灌"
    # 可写帧没灌进：在环帧仍是 2
    情 = client.get("/api/情览").json()
    assert 情["在环帧"] == 2


def test_先抽钉再可写灌也红(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/声明只读", json={})
    c = 连接()
    try:
        c.execute("DELETE FROM 只钉表 WHERE 环号='环-节甲'")
        c.commit()
    finally:
        c.close()
    r = client.post("/api/灌一撮帧", json={"条数": 1})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读钉空"
    情 = client.get("/api/情览").json()
    assert 情["在环帧"] == 2


def test_解钉清态后可写灌恢复(client):
    清场(client)
    client.post("/api/声明只读", json={})
    client.post("/api/解除只读", json={})
    r = client.post("/api/灌一撮帧", json={"条数": 2})
    assert r.status_code == 200
    情 = client.get("/api/情览").json()
    assert 情["在环帧"] == 2
