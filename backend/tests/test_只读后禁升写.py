"""只读后禁升写：升写闸负例（与禁可写灌分文件）。

覆盖：声明成功可核钉证、只读后升写红、先抽钉再升写必红（固定错码只读钉空）、
解钉清态后升写许新水位、邻环钉证禁串、只钉号禁运营手填。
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


def 抽钉(环号="环-节甲"):
    """绕过声明服务，直接抽掉钉证（模拟钉被摘）。"""
    c = 连接()
    try:
        c.execute("DELETE FROM 只钉表 WHERE 环号=?", (环号,))
        c.commit()
    finally:
        c.close()


def test_声明成功可核钉证(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    # 运营手填钉号必须被忽略，钉号只能服务端生成
    r = client.post("/api/声明只读", json={"钉号": "只钉-手填"})
    assert r.status_code == 200
    回执 = r.json()["回执"]
    assert 回执["环号"] == "环-节甲"
    assert 回执["只读徽"] == 1
    assert 回执["钉时"]
    assert 回执["钉号"].startswith("只钉-")
    assert 回执["钉号"] != "只钉-手填"
    # 钉证钉在声明回执（只钉表）一处，缓环仓行只持只读徽
    rows = client.get("/api/列表/只钉表").json()
    assert len(rows) == 1
    assert rows[0]["钉号"] == 回执["钉号"]
    assert rows[0]["环号"] == "环-节甲"
    仓 = client.get("/api/列表/缓环仓").json()
    assert "钉号" not in 仓[0] and 仓[0]["只读徽"] == 1
    情 = client.get("/api/情览").json()
    assert 情["只读徽"] == "亮" and 情["只读钉"] == "有"


def test_只读后禁升写(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/声明只读", json={})
    r = client.post("/api/升写水位", json={})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读环禁升"
    账 = client.get("/api/列表/升写账").json()
    assert 账 and 账[-1]["结果"] == "拒" and 账[-1]["错码"] == "只读环禁升"
    k = client.get("/api/缓核对").json()
    assert k["升写结果"] == "拒" and k["只读钉有无"] is True


def test_先抽钉再升写必红(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/声明只读", json={})
    抽钉()
    r = client.post("/api/升写水位", json={})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读钉空"
    k = client.get("/api/缓核对").json()
    assert k["只读钉有无"] is False
    assert k["徽钉齐"] is False
    assert k["核对位"] == "未过"


def test_解钉清态后升写许新水位(client):
    清场(client)
    client.post("/api/灌一撮帧", json={"条数": 3})
    client.post("/api/声明只读", json={})
    r = client.post("/api/解除只读", json={})
    assert r.status_code == 200
    # 只读态与钉证同时清
    assert client.get("/api/列表/只钉表").json() == []
    情 = client.get("/api/情览").json()
    assert 情["只读徽"] == "灭" and 情["只读钉"] == "无"
    # 之后才许升写，且升出新水位
    r = client.post("/api/升写水位", json={})
    assert r.status_code == 200
    assert r.json()["到序"] == 3
    情 = client.get("/api/情览").json()
    assert 情["已确认序"] == 3
    k = client.get("/api/缓核对").json()
    assert k["升写结果"] == "许" and k["核对位"] == "通过"


def test_邻环钉证禁串(client):
    清场(client)
    # 造邻环 环-节乙（节乙拉在线）
    c = 连接()
    try:
        c.execute("UPDATE 边节点 SET 态='在线' WHERE 节点号='节乙'")
        c.execute(
            "INSERT INTO 缓环仓(环号,节点号,容量,已用,头序,尾序,只读徽,建时) "
            "VALUES('环-节乙','节乙',8,0,0,0,0,'2026-01-01T00:00:00Z')"
        )
        c.execute(
            "INSERT INTO 水位钉(环号,已确认序,悬空序,钉时) "
            "VALUES('环-节乙',0,0,'2026-01-01T00:00:00Z')"
        )
        c.commit()
    finally:
        c.close()
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/声明只读", json={"环号": "环-节甲"})
    # 甲的钉证不串到乙：乙升写绿、可写灌绿
    r = client.post("/api/升写水位", json={"环号": "环-节乙"})
    assert r.status_code == 200
    r = client.post("/api/灌一撮帧", json={"条数": 1, "环号": "环-节乙"})
    assert r.status_code == 200
    # 甲仍锁死
    r = client.post("/api/升写水位", json={"环号": "环-节甲"})
    assert r.status_code == 400
    assert r.json()["detail"] == "只读环禁升"
    rows = client.get("/api/列表/只钉表").json()
    assert len(rows) == 1 and rows[0]["环号"] == "环-节甲"
