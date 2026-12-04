"""只读环禁升：声明只读钉证、升写闸、可写灌闸、半截钉拉起。

钉证落法（自行定一种）：钉在声明回执 —— 只钉表一行即回执，
缓环仓行只持只读徽（只读态主改），两边不各钉一份。
只钉号服务端生成（前缀「只钉」），禁止运营手填。
"""
from __future__ import annotations

from app.modules import 边缓栈
from app.modules.边缓栈 import 边缓异常, 新号, 现在

错码钉空 = "只读钉空"
错码禁升 = "只读环禁升"
错码禁灌 = "只读环禁灌"


def 取环(c, 环号: str):
    环 = c.execute("SELECT * FROM 缓环仓 WHERE 环号=?", (环号,)).fetchone()
    if not 环:
        raise 边缓异常("缓环不存在")
    return 环


def 查钉(c, 环号: str):
    return c.execute("SELECT * FROM 只钉表 WHERE 环号=?", (环号,)).fetchone()


def 可写灌闸(c, 环号: str = "环-节甲") -> None:
    """入帧簿旁听可写灌：只读态主改在缓环仓，灌帧前过闸，交错失败闭。"""
    环 = 取环(c, 环号)
    钉 = 查钉(c, 环号)
    if 环["只读徽"] and not 钉:
        raise 边缓异常(错码钉空)
    if 环["只读徽"] or 钉:
        raise 边缓异常(错码禁灌)


def _记升写(c, 环号: str, 到序, 结果: str, 错码: str) -> None:
    c.execute(
        "INSERT INTO 升写账(账号,环号,到序,结果,错码,记时) VALUES(?,?,?,?,?,?)",
        (新号("升"), 环号, 到序, 结果, 错码, 现在()),
    )


def 声明只读(c, 环号: str = "环-节甲") -> dict:
    """声明入口（分键）：只钉表落回执 + 缓环仓点亮只读徽，同一事务。"""
    环 = 取环(c, 环号)
    节 = c.execute("SELECT * FROM 边节点 WHERE 节点号=?", (环["节点号"],)).fetchone()
    if not 节 or 节["态"] != "在线":
        raise 边缓异常("非活环拒声明")
    钉 = 查钉(c, 环号)
    徽 = bool(环["只读徽"])
    if 徽 and 钉:
        raise 边缓异常("已声明只读")
    if 徽 != bool(钉):
        raise 边缓异常("半截钉待拉起")
    ts = 现在()
    钉号 = 新号("只钉")  # 服务端生成，运营禁手填
    c.execute(
        "INSERT INTO 只钉表(钉号,环号,只读徽,钉时) VALUES(?,?,?,?)",
        (钉号, 环号, 1, ts),
    )
    c.execute("UPDATE 缓环仓 SET 只读徽=1 WHERE 环号=?", (环号,))
    c.commit()
    return {
        "回执": {"钉号": 钉号, "环号": 环号, "只读徽": 1, "钉时": ts},
        "情览": 边缓栈.情览(c),
    }


def 解除只读(c, 环号: str = "环-节甲") -> dict:
    """解除声明：同时清只读态与钉证（同一事务），之后才许升写。"""
    环 = 取环(c, 环号)
    钉 = 查钉(c, 环号)
    if not 环["只读徽"] and not 钉:
        raise 边缓异常("未声明只读")
    c.execute("DELETE FROM 只钉表 WHERE 环号=?", (环号,))
    c.execute("UPDATE 缓环仓 SET 只读徽=0 WHERE 环号=?", (环号,))
    c.commit()
    return {"解除": True, "环号": 环号, "情览": 边缓栈.情览(c)}


def 升写水位(c, 环号: str = "环-节甲", 到序: int | None = None) -> dict:
    """升写入口（分键）：只读钉与升写交错失败闭；缺钉固定错码只读钉空。"""
    环 = 取环(c, 环号)
    钉 = 查钉(c, 环号)
    徽 = bool(环["只读徽"])
    if 徽 and not 钉:
        _记升写(c, 环号, 到序, "拒", 错码钉空)
        c.commit()
        raise 边缓异常(错码钉空)
    if 徽 or 钉:
        _记升写(c, 环号, 到序, "拒", 错码禁升)
        c.commit()
        raise 边缓异常(错码禁升)
    水 = c.execute("SELECT * FROM 水位钉 WHERE 环号=?", (环号,)).fetchone()
    if not 水:
        raise 边缓异常("无水位钉")
    if 到序 is None:
        到序 = 环["尾序"]
    if 到序 < 水["已确认序"]:
        raise 边缓异常("水位不可回退")
    if 到序 > 环["尾序"]:
        raise 边缓异常("确认序超过尾序")
    ts = 现在()
    c.execute(
        "UPDATE 水位钉 SET 已确认序=?, 钉时=? WHERE 环号=?",
        (到序, ts, 环号),
    )
    _记升写(c, 环号, 到序, "许", "")
    c.commit()
    return {"升写": "许", "环号": 环号, "到序": 到序, "情览": 边缓栈.情览(c)}


def 半截只读钉(c, 环号: str = "环-节甲") -> dict:
    """半截钉演示键（与正常声明分键）：只点亮只读徽、故意不写钉证。"""
    环 = 取环(c, 环号)
    if 环["只读徽"] or 查钉(c, 环号):
        raise 边缓异常("已在只读态")
    c.execute("UPDATE 缓环仓 SET 只读徽=1 WHERE 环号=?", (环号,))
    c.commit()
    return {"半截钉": True, "环号": 环号, "情览": 边缓栈.情览(c)}


def 拉起核钉(c) -> dict:
    """拉起核对：徽钉不齐一律清成未声明态，钉证半写拉起禁假只读绿。"""
    修 = []
    for r in c.execute("SELECT 环号,只读徽 FROM 缓环仓").fetchall():
        钉 = 查钉(c, r["环号"])
        if bool(r["只读徽"]) != bool(钉):
            c.execute("UPDATE 缓环仓 SET 只读徽=0 WHERE 环号=?", (r["环号"],))
            c.execute("DELETE FROM 只钉表 WHERE 环号=?", (r["环号"],))
            修.append(r["环号"])
    c.commit()
    return {"拉起修复": 修, "情览": 边缓栈.情览(c)}


def 可声明环(c) -> list[dict]:
    """可声明只读的活环（在线节点的环），一行一环。"""
    rows = c.execute(
        "SELECT 缓环仓.* FROM 缓环仓 "
        "JOIN 边节点 ON 边节点.节点号=缓环仓.节点号 "
        "WHERE 边节点.态='在线' ORDER BY 缓环仓.环号"
    ).fetchall()
    出 = []
    for r in rows:
        钉 = 查钉(c, r["环号"])
        出.append(
            {
                "环号": r["环号"],
                "节点号": r["节点号"],
                "容量": r["容量"],
                "已用": r["已用"],
                "只读徽": "亮" if r["只读徽"] else "灭",
                "只读钉": "有" if 钉 else "无",
                "钉号": 钉["钉号"] if 钉 else "",
                "钉时": 钉["钉时"] if 钉 else "",
            }
        )
    return 出
