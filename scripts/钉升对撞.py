#!/usr/bin/env python3
"""钉升对撞：只读钉证与升写闸的交错对撞演练。

料袋（fixtures/ 下，料名不复用文件系统挂卷类口令）：
  ro_ring_ok        声明只读后，升写与可写灌皆拒
  ro_ring_promote   解钉清态后，升写许新水位

对撞面：
  1) 先抽钉再升写 → 固定错码「只读钉空」（红）
  2) 半截钉拉起 → 徽钉双清回未声明态，禁假只读绿
  3) 邻环钉证禁串

退出码：全绿 0，见红 1。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

根 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(根 / "backend"))
os.environ["数据目录"] = tempfile.mkdtemp(prefix="钉升对撞-")

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.db import 连接  # noqa: E402

料袋目录 = 根 / "fixtures"

路由 = {
    "清场归零": "/api/清场归零",
    "灌一撮帧": "/api/灌一撮帧",
    "声明只读": "/api/声明只读",
    "解除只读": "/api/解除只读",
    "升写水位": "/api/升写水位",
}

结果们: list[tuple[str, bool, str]] = []


def 记(名: str, ok: bool, 详情: str = "") -> None:
    结果们.append((名, ok, 详情))
    print(("✓" if ok else "✗"), 名, ("— " + 详情) if 详情 else "")


def 跑(client, 动作: str, 参数: dict):
    return client.post(路由[动作], json=参数)


def 跑料袋(client, 料名: str) -> None:
    料单 = json.loads((料袋目录 / 料名 / "料单.json").read_text(encoding="utf-8"))
    环号 = 料单["环号"]
    for 动作, 参数 in 料单["步骤"]:
        r = 跑(client, 动作, 参数)
        if r.status_code != 200:
            记(f"料袋 {料名} 步骤 {动作}", False, f"HTTP {r.status_code}: {r.text}")
            return
    期望 = 料单["期望"]
    情 = client.get("/api/情览").json()
    记(f"料袋 {料名} 只读徽={期望['只读徽']}", 情["只读徽"] == 期望["只读徽"], f"实得 {情['只读徽']}")
    记(f"料袋 {料名} 只读钉={期望['只读钉']}", 情["只读钉"] == 期望["只读钉"], f"实得 {情['只读钉']}")
    if "钉证前缀" in 期望:
        rows = client.get("/api/列表/只钉表").json()
        ok = len(rows) == 1 and rows[0]["钉号"].startswith(期望["钉证前缀"] + "-")
        记(f"料袋 {料名} 钉证前缀「{期望['钉证前缀']}」", ok, rows[0]["钉号"] if rows else "无钉")
    升 = 期望.get("升写闸")
    if 升:
        r = client.post("/api/升写水位", json={"环号": 环号})
        ok = r.status_code == 升["码"]
        if ok and "错码" in 升:
            ok = r.json().get("detail") == 升["错码"]
        if ok and "新水位" in 升:
            ok = r.json().get("到序") == 升["新水位"]
            ok = ok and client.get("/api/情览").json()["已确认序"] == 升["新水位"]
        记(f"料袋 {料名} 升写闸 {升}", ok, f"HTTP {r.status_code} {r.text[:80]}")
    灌 = 期望.get("可写灌")
    if 灌:
        r = client.post("/api/灌一撮帧", json={"条数": 1, "环号": 环号})
        ok = r.status_code == 灌["码"] and r.json().get("detail") == 灌["错码"]
        记(f"料袋 {料名} 可写灌 {灌}", ok, f"HTTP {r.status_code} {r.text[:80]}")


def 对撞_抽钉再升写(client) -> None:
    client.post("/api/清场归零", json={})
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/声明只读", json={})
    c = 连接()
    try:
        c.execute("DELETE FROM 只钉表 WHERE 环号='环-节甲'")
        c.commit()
    finally:
        c.close()
    r = client.post("/api/升写水位", json={})
    记(
        "对撞 先抽钉再升写必红",
        r.status_code == 400 and r.json().get("detail") == "只读钉空",
        f"HTTP {r.status_code} {r.text[:80]}",
    )


def 对撞_半截钉拉起(client) -> None:
    client.post("/api/清场归零", json={})
    client.post("/api/灌一撮帧", json={"条数": 2})
    client.post("/api/半截只读钉", json={})
    r = client.post("/api/升写水位", json={})
    前红 = r.status_code == 400 and r.json().get("detail") == "只读钉空"
    r = client.post("/api/拉起核钉", json={})
    修 = r.json().get("拉起修复", [])
    情 = client.get("/api/情览").json()
    r2 = client.post("/api/升写水位", json={})
    记(
        "对撞 半截钉拉起禁假只读绿",
        前红 and "环-节甲" in 修 and 情["只读徽"] == "灭" and 情["只读钉"] == "无" and r2.status_code == 200,
        f"修={修} 徽={情['只读徽']} 钉={情['只读钉']} 升写HTTP {r2.status_code}",
    )


def 对撞_邻环禁串(client) -> None:
    client.post("/api/清场归零", json={})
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
    client.post("/api/声明只读", json={"环号": "环-节甲"})
    r乙 = client.post("/api/升写水位", json={"环号": "环-节乙"})
    r甲 = client.post("/api/升写水位", json={"环号": "环-节甲"})
    记(
        "对撞 邻环钉证禁串",
        r乙.status_code == 200 and r甲.status_code == 400,
        f"乙升写HTTP {r乙.status_code} 甲升写HTTP {r甲.status_code}",
    )


def main() -> int:
    with TestClient(app) as client:
        跑料袋(client, "ro_ring_ok")
        跑料袋(client, "ro_ring_promote")
        对撞_抽钉再升写(client)
        对撞_半截钉拉起(client)
        对撞_邻环禁串(client)
    红 = [n for n, ok, _ in 结果们 if not ok]
    print(f"\n钉升对撞：{len(结果们) - len(红)}/{len(结果们)} 绿")
    if 红:
        print("见红：", "、".join(红))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
