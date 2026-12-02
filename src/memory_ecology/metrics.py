"""metrics —— Prometheus 端点的指标采集与文本渲染（蓝图 ㉖ · M8-G3-3）。

蓝图㉖目标原文（等级 B）：「观测舱 v5：…+Prometheus 端点（可选）」；机制行：
「指标全部出自账本既有表（C2）」；证明口径：「指标契约测试；故障注入看板必红
e2e；端点格式校验」。本模块交付其中「可选端点」的**数据面单源**（采样+渲染），
挂载在 serve 的 HTTP 传输上（serve.py `--metrics`，见该模块 do_GET）——CLI/
GUI 不感知，观测舱看板批消费同一个 exposition。

设计取舍：
  - **C2 单源，不建新账**：指标只从既有账表聚合（ledger_events 统一账 /
    inject_event 注入账 / hit·hit_agg 命中账 / circle_hit 跨圈账 / route_cost
    路由成本账，routes.COST_TABLE 名单源）——collect() 全程只读连接（ro），
    sqlite_master 前后不变（tests/test_metrics.py 钉住「不建新账」契约）。
  - **计数器只收 append-only 事件账**：ledger_events/inject_event/hit/
    circle_hit/route_cost 的每行都是一次事件，跨行求和是严格单调的真计数。
    cost 表**不进**本端点：它落的是会话级快照（measure.py 逐会话重落），
    跨行求和会重复计同一个会话——把快照伪装成 counter 是造假，等 ㉔ token
    总账批给它单独的口径（如实留账，不硬凑）。
  - **fail-open 降级 = 家族缺席**：单表查询失败（老库缺列/缺表——route_cost
    随写路径惰性补建）该家族整体缺席，不冒充 0；唯一恒在的是 `eco_ledger_up`
    gauge（账本不可读=0）——看板的必红通道：抓取仍 200、up=0 让告警规则
    自己翻红，绝不把「抓不到」伪装成「一切为零的正常抓取」。不可读的判定面
    含**损坏账本**（文件在场但非 SQLite 库——sqlite3.connect 惰性、错误在
    首次 execute 才炸，collect 开头探活归一；2026-12-02 实测修复，此前该
    形态 up 谎报 1 且 gate_status 吞错默认四门全 dead=1 假告警）。
  - **门红位复用 gate_status**：`eco_gate_dead{gate}` 直接取 ledger.gate_status
    的逐门判定（dead/idle-spin/stale/starved 的完整判据都在那边，本模块只做
    判定到 0/1 的投影，不复制第二份判据）；旧形态库（needs_migrate）账行还在
    旧表、统一账读侧全零——那不是门真死，整族缺席不误报。
  - **渲染即文本 exposition v0.0.4**：# HELP/# TYPE 前置于样本、family 顺序
    固定、标签按名排序——同一账本同一毫秒两次抓取逐字节一致（看板 diff/
    测试断言都吃这个确定性）；标签值转义 `\\ " \n` 三字符（Prometheus 文本
    规范），HELP 转义 `\\ \n`。

纯 stdlib；只读（collect 不写任何文件、不建任何表），唯一出口是返回的文本。
"""
from __future__ import annotations

import sqlite3

from . import ledger, routes

CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"

# 指标来源表（C2 契约面：tests/test_metrics.py 钉「collect 前后 sqlite_master
# 不变」＋「本清单 ⊆ 库内实存表」——新指标必须显式进本清单并出自既有表）。
SOURCES = ("ledger_events", "inject_event", "hit", "hit_agg", "circle_hit",
           routes.COST_TABLE)


def _esc_label(v: str) -> str:
    """标签值转义：反斜杠、双引号、换行（exposition v0.0.4 转义面全集）+
    剥回车——\\r 转义序列不在规范转义面里（Go expfmt 同拒），裸 \\r 在按
    CRLF 分行的解析器上会拆行造假序列，渲染前直接剥掉（单行文本格式里
    CR 无语义；2026-11-26 评审批必改，_esc_help 同口径）。"""
    return (v.replace("\\", "\\\\").replace("\n", "\\n")
             .replace("\r", "").replace('"', '\\"'))


def _esc_help(s: str) -> str:
    """HELP 文本转义：同 _esc_label 的转义面 + 剥回车（CR 无单行语义）。"""
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "")


def _fmt(v) -> str:
    """样本值格式化：int 直书；float 用最短往返 repr（NaN/±Inf 用规范字面量）。"""
    if isinstance(v, int):
        return str(v)
    if v != v:            # NaN
        return "NaN"
    if v == float("inf"):
        return "+Inf"
    if v == float("-inf"):
        return "-Inf"
    return repr(v)


def _fam(name: str, help_: str, type_: str, samples: list) -> dict:
    return {"name": name, "help": help_, "type": type_, "samples": samples}


def _q(conn, sql: str):
    """单查询容错：失败（老库缺列/缺表等）返回 None = 家族缺席，不猜 0。"""
    try:
        return conn.execute(sql).fetchall()
    except sqlite3.Error:
        return None


def _readable(conn) -> bool:
    """只读探活（最便宜的真读）：损坏账本（文件在场、内容非 SQLite 库）上
    sqlite3.connect 是**惰性**的——connect 本身成功、首次 execute 才抛
    DatabaseError，connect_ro 会交回一个「活」连接。不探活则 up 谎报 1、
    gate_status 吞错默认四门全 dead=1（2026-12-02 实测）——「账本不可读=0」
    的必红承诺漏报。只读不写，与「不建新账」契约同面。"""
    try:
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchall()
        return True
    except sqlite3.Error:
        return False


def collect(conn) -> list:
    """只读连接 → 指标家族清单（exposition 的数据面，与渲染分离可测）。

    conn=None（账本打不开）或探活失败（损坏账本，_readable）→ 只回
    eco_ledger_up=0（必红通道，见模块 docstring；归一成 None 而不 close——
    连接归调用方收）；每个家族内部的查询失败 = 该家族缺席（fail-open 如实
    少报，同 slo._rows 口径：实测缺证据 ≠ 造零）。样本按标签序排定，输出
    确定。
    """
    if conn is not None and not _readable(conn):
        conn = None
    fams = [_fam("eco_ledger_up", "账本是否可读（0=不可读：看板必红位）", "gauge",
                 [{"labels": {}, "value": 1 if conn is not None else 0}])]
    if conn is None:
        return fams
    # 统一事件账（C2）：gate×action 计数——四门的全部动作分布都在这一族里。
    rows = _q(conn, "SELECT gate, action, count(*) FROM ledger_events "
                    "GROUP BY gate, action")
    if rows:
        samples = [{"labels": {"gate": str(g), "action": str(a)}, "value": int(n)}
                   for g, a, n in rows]
        samples.sort(key=lambda s: (s["labels"]["gate"], s["labels"]["action"]))
        fams.append(_fam("eco_ledger_events_total", "统一账 ledger_events 事件计数",
                         "counter", samples))
    # 门红位：gate_status 的逐门判定投影成 0/1（判据单源在 ledger，不复制）；
    # 旧形态库整族缺席（迁移窗口里统一账读侧全零，报 dead 是误报）。
    try:
        gs = ledger.gate_status(conn)
    except Exception:   # noqa: BLE001 - 坏库上红位缺席，不炸抓取
        gs = None
    if gs and not ledger.needs_migrate(conn):
        samples = [{"labels": {"gate": g["gate"]}, "value": 1 if g["dead"] else 0}
                   for g in gs["gates"]]
        fams.append(_fam("eco_gate_dead", "四门死位（ledger.gate_status 判定投影）",
                         "gauge", samples))
    # 注入账：按 source 聚合条数/字符/token（token 下钻的常驻面口径）。
    rows = _q(conn, "SELECT source, count(*), coalesce(sum(chars),0), "
                    "coalesce(sum(tokens),0) FROM inject_event GROUP BY source")
    if rows:
        by = {"eco_inject_events_total": "注入请求计数",
              "eco_inject_chars_total": "注入字符累计",
              "eco_inject_tokens_total": "注入 token 累计"}
        for name, help_ in by.items():
            idx = {"eco_inject_events_total": 1,
                   "eco_inject_chars_total": 2,
                   "eco_inject_tokens_total": 3}[name]
            samples = [{"labels": {"source": str(r[0] or "unknown")},
                        "value": int(r[idx] or 0)} for r in rows]
            # 确定性契约（头注「同一账本同一毫秒两次抓取逐字节一致」）：
            # GROUP BY source 的返回序是 SQLite 临时 b-tree 的实现细节，不依赖
            # 查询计划——与 eco_ledger_events_total/eco_route_runs_total 同款
            # 显式 sort（2026-11-26 评审批必改）。
            samples.sort(key=lambda s: s["labels"]["source"])
            fams.append(_fam(name, help_ + "（按 source）", "counter", samples))
    # 命中账：走汇总表（O(条目数)），汇总不在场回退全表计数（同 inject_summary
    # 的降级口径）；两处都不可读 = 家族缺席。
    row = _q(conn, "SELECT coalesce(sum(hits),0) FROM hit_agg")
    if row is None:
        row = _q(conn, "SELECT count(*) FROM hit")
    if row:
        fams.append(_fam("eco_hit_total", "命中账 hit 事件累计", "counter",
                         [{"labels": {}, "value": int(row[0][0] or 0)}]))
    row = _q(conn, "SELECT count(*) FROM circle_hit")
    if row:
        fams.append(_fam("eco_circle_hits_total", "跨圈命中账累计", "counter",
                         [{"labels": {}, "value": int(row[0][0] or 0)}]))
    # 路由成本账（㉜ 专表，routes.COST_TABLE 名单源）：按子任务/终态计数——
    # rejected 也计数（「拒绝留账」的看板半边）。表随写路径惰性补建，缺席=
    # 家族缺席（老库从未跑过路由的常态）。
    rows = _q(conn, "SELECT task, state, count(*), coalesce(sum(tokens),0), "
                    "coalesce(sum(chars),0) FROM %s GROUP BY task, state"
              % routes.COST_TABLE)
    if rows:
        samples = [{"labels": {"task": str(t), "state": str(s)}, "value": int(n)}
                   for t, s, n, _tk, _ch in rows]
        samples.sort(key=lambda s: (s["labels"]["task"], s["labels"]["state"]))
        fams.append(_fam("eco_route_runs_total", "路由 run 计数（按子任务/终态）",
                         "counter", samples))
        # 按子任务聚合（一 task 一个 state 集合——跨 state 求和后**每标签集
        # 至多一个样本**，重复时间序列是非法 exposition）。
        by_task: dict = {}
        for t, _s, n, tk, ch in rows:
            agg = by_task.setdefault(str(t), [0, 0, 0])
            agg[0] += int(n or 0); agg[1] += int(tk or 0); agg[2] += int(ch or 0)
        for name, help_, idx in (("eco_route_tokens_total",
                                  "路由 token 累计（按子任务）", 1),
                                 ("eco_route_chars_total",
                                  "路由产出字符累计（按子任务）", 2)):
            fams.append(_fam(name, help_, "counter",
                             [{"labels": {"task": t}, "value": agg[idx]}
                              for t, agg in sorted(by_task.items())]))
    return fams


def render(families: list) -> str:
    """家族清单 → Prometheus 文本 exposition（v0.0.4）。纯函数、确定性：
    family 顺序即 collect 的构造序，标签按名排序。"""
    lines: list[str] = []
    for fam in families:
        lines.append("# HELP %s %s" % (fam["name"], _esc_help(fam["help"])))
        lines.append("# TYPE %s %s" % (fam["name"], fam["type"]))
        for s in fam["samples"]:
            labels = ",".join('%s="%s"' % (k, _esc_label(str(v)))
                              for k, v in sorted(s["labels"].items()))
            lines.append("%s{%s} %s" % (fam["name"], labels, _fmt(s["value"]))
                         if labels else
                         "%s %s" % (fam["name"], _fmt(s["value"])))
    return "\n".join(lines) + "\n"


def exposition(root) -> str:
    """root → 本次抓取的 exposition 文本（serve do_GET 的唯一调用点）。

    只读连接每抓取开一次（connect_ro mode=ro，GUI/体检同口径，绝不升级写
    锁）；库不可读降级成 eco_ledger_up=0 的有效输出（必红通道，见模块
    docstring）。**sqlite3.Error 面绝不抛**（connect_ro/_q/close 全捕）——
    常驻壳不因指标面的库故障收线；契约外异常不在本函数捕，由 serve 的
    500 兜底（固定文案不回显异常，细节落日志）。
    """
    try:
        conn = root.connect_ro()
    except sqlite3.Error:
        conn = None
    try:
        return render(collect(conn))
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
