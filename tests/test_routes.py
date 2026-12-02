#!/usr/bin/env python3
"""routes 库内管线任务级路由注册表契约测试（M8-G1-3，蓝图 §4㉜ / 上限表·㉜）。

验收口径（上一轮反馈原文：「路由契约测试三态断言（LLM/规则/拒绝留账）+账本
按子任务计成本」；上限表·㉜判定面：「路由契约测试；三态断言；成本落账」）。

钉面（与验收口径一一对应）：
  三态断言  —— 一次 run 的终态 ∈ {llm, rules, rejected}，逐态各有一枚钉：
    · llm      LLM 档产出即停（降级链不空转，链后档不被调）；budget 压线
               （tokens==budget）照常成功——over-budget 判据是严格大于；
    · rules    llm 档缺席/抛错/空产出/形态非法/超预算/挂起超时任一 → 降级
               到 rules 档；降级与超限档**已花 token 照账不隐没**（账本按子
               任务计成本——降级不是免费票）；
    · rejected 链走完仍无产出 → 拒绝且**留账**：route_cost 落一行
               state='rejected'（拒绝不许是静默的）；拒绝行的成本口径与
               产出行同一本账（已花 token 在拒绝行照记）。
  成本落账  —— 每次 run 一行、按子任务可聚合对账（cost_by_task）；conn=None
    预演不落账；账行随调用方事务（不自带 commit）；落账失败 recorded=False
    如实回执不冒充已入账；治理账（ledger_events）零新增行——不扩 ACTIONS
    枚举的红线钉死。
  timeout 护栏 —— S_eff=91 评审硬义务①（登记义务「fn(…,deadline=…) 或管线
    侧超时中断」之后者）落地钉：挂起档到点弃档降级（verdict=timeout）且
    **弃档不吞掉后面档的机会**（降级链在挂起形态下仍然活着）、timeout<=0
    档不起跑（fail-closed，确定性判定）、宽裕 timeout 不误伤快档（线程路与
    直调路同判）；执行器契约不扩（fn(task,payload,budget=…) 原形——协作式
    fn(…,deadline=…) 是接线批可选增强位，非本护栏判定面）。
  prune_cost —— S_eff=91 评审硬义务②·原语半边落地钉：prune_inject_event
    同款口径（substr(ts,1,19) 本地水位 + keep_days，严格小于才删）；keep_days
    <=0/conn=None 零动作；新根表缺席=惰性补建 0 行 no-op；自带 commit。
    config 门控键与调度挂接属 maintain 接线批（登记见 routes 模块 docstring）。
  配置自解析 —— [llm_routes] 段由 routes 直接解析（config 扁平短名模型装不
    下段内子任务表，不改 config.py）；每子任务独立 chain+budget；坏条目逐条
    丢弃回默认链且**每条丢弃带 note**（死配置教训：静默丢弃=改配置没反应）；
    文件缺席/损坏 fail-open；注册表现读不缓存。
  核心零 LLM（V5）—— 未登记子任务默认链 ("rules",)；执行器全不注入时默认
    子任务终态=rejected（fail-closed）。

运行：python tests/test_routes.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import config, paths, routes                    # noqa: E402
from memory_ecology import root as rootmod                        # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-routes-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.conn = self.root.connect()

    def tearDown(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- helpers ----
    def write_toml(self, text: str) -> None:
        """写实例级 eco.toml（configs 目录 init_root 不懒建，路径口径走单源）。"""
        paths.write_atomic(config.toml_path(self.root.path), text)

    def rows(self, sql: str = "SELECT task, state, tokens, chars, chain, note "
                              "FROM route_cost ORDER BY rowid") -> list[tuple]:
        self.conn.commit()
        return self.conn.execute(sql).fetchall()


# ── 验收口径①：路由契约测试·三态断言（llm / rules / rejected 留账）────

class TestThreeStates(Base):
    """三态逐态钉：终态枚举面 + 每态的进出条件 + 拒绝留账。"""

    def setUp(self):
        super().setUp()
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 100\n")
        self.reg = routes.load_registry(self.root)

    @staticmethod
    def llm_ok(task, payload, budget=0):
        return {"text": "LLM:%s" % payload, "tokens": 10}

    # ---- 终态 llm ----

    def test_state_llm_produces_and_stops(self):
        called = []
        def rules(task, payload, budget=0):     # 哨兵：llm 成功则不许降级
            called.append(task)
            return {"text": "R", "tokens": 0}
        out = routes.run(self.reg, "trait", "p", llm=self.llm_ok, rules=rules,
                         conn=self.conn)
        self.assertTrue(out["ok"])
        self.assertEqual(out["state"], "llm")           # 三态之一：LLM
        self.assertEqual(out["text"], "LLM:p")
        self.assertEqual(out["tokens"], 10)
        self.assertEqual(out["steps"][0]["verdict"], "ok")
        self.assertEqual(called, [])                    # 链不空转：rules 档未调
        (task, state, tokens, chars, chain, _note), = self.rows()
        self.assertEqual((task, state, tokens, chars, chain),
                         ("trait", "llm", 10, len("LLM:p"), "llm→rules"))

    def test_state_llm_exact_budget_ok(self):
        # 预算护栏是上界不是误伤：tokens == budget 精确压线 → llm 档照常成功
        # （over-budget 判据是严格大于，与 run 的兜底复核同口径）
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "edge", "tokens": 100},
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "llm")
        self.assertEqual(out["tokens"], 100)

    # ---- 终态 rules（降级面：缺席/抛错/空产出/形态非法/超预算）----

    def test_state_rules_llm_not_injected(self):
        # 核心零 LLM（V5）的常态形态：不注入 llm，链自动降级
        out = routes.run(self.reg, "trait", "p",
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertTrue(out["ok"])
        self.assertEqual(out["state"], "rules")         # 三态之一：规则
        self.assertEqual(out["text"], "R")
        self.assertEqual(out["steps"][0], {"step": "llm", "verdict": "unavailable",
                                           "tokens": 0, "detail": "执行器未注入"})
        (task, state, tokens, _c, _ch, note), = self.rows()
        self.assertEqual((task, state, tokens, note),
                         ("trait", "rules", 0,
                          "llm:unavailable(执行器未注入),rules:ok"))

    def test_state_rules_llm_error(self):
        def llm_boom(task, payload, budget=0):
            raise RuntimeError("net down")
        out = routes.run(self.reg, "trait", "p", llm=llm_boom,
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "error")
        self.assertIn("net down", out["steps"][0]["detail"])

    def test_state_rules_llm_empty_output(self):
        # 空产出 = 无产出（降级链语义是「产出内容」不是「调用成功」），
        # 但执行器自报 token 照收——花费不因降级隐没
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "  ", "tokens": 3},
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "empty")
        self.assertEqual(out["tokens"], 3)

    def test_state_rules_llm_bad_shape(self):
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: "plain string",
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "bad-shape")

    def test_state_rules_over_budget_spent_tokens_kept(self):
        # 预算护栏兜底复核：超预算档的产出被丢弃，但**已花 token 照账**——
        # 账本按子任务计成本，降级不隐没花费
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "big", "tokens": 150},
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "over-budget")
        self.assertEqual(out["tokens"], 150)            # 已花 token 不隐没
        (_t, state, tokens, _c, _ch, _n), = self.rows()
        self.assertEqual((state, tokens), ("rules", 150))

    def test_llm_never_called_on_rules_only_chain(self):
        # 链外档位不越权执行：llm 执行器在场，但子任务链里没有 llm 档
        called = []
        def llm(task, payload, budget=0):
            called.append(task)
            return {"text": "L", "tokens": 1}
        out = routes.run(None, "trait", "p", llm=llm,
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0})
        self.assertEqual(out["state"], "rules")
        self.assertEqual(called, [])

    # ---- 终态 rejected（拒绝留账）----

    def test_state_rejected_chain_exhausted(self):
        # 只配 llm 档 + llm 爆炸 → 链尽 → 拒绝，且 route_cost 落
        # state='rejected' 行——拒绝不许是静默的（拒绝留账）
        self.write_toml("[llm_routes.scope]\nchain = \"llm\"\nbudget = 100\n")
        reg = routes.load_registry(self.root)
        def llm_boom(task, payload, budget=0):
            raise RuntimeError("boom")
        out = routes.run(reg, "scope", "p", llm=llm_boom, conn=self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "rejected")      # 三态之一：拒绝
        (task, state, tokens, _c, _ch, note), = self.rows()
        self.assertEqual((task, state, tokens, note),
                         ("scope", "rejected", 0, "llm:error(boom)"))

    def test_state_rejected_default_task_no_executors(self):
        # 未登记子任务 + 执行器全不注入（核心零 LLM 的裸形态）→ fail-closed
        out = routes.run(None, "mystery", "p", conn=self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "rejected")
        self.assertEqual(out["chain"], ["rules"])
        (_t, state, _tk, _c, _ch, _n), = self.rows()
        self.assertEqual(state, "rejected")

    def test_state_rejected_rules_error_too(self):
        def rules_boom(task, payload, budget=0):
            raise ValueError("no rule for this")
        out = routes.run(None, "mystery", "p", rules=rules_boom, conn=self.conn)
        self.assertEqual(out["state"], "rejected")
        (state, note), = self.rows("SELECT state, note FROM route_cost")
        # 逐档 detail 摘要进账（评审必改 2026-12-02）：异常文本可对账，
        # 审计不再只见 'rules:error' 裸裁定
        self.assertEqual(state, "rejected")
        self.assertEqual(note, "rules:error(no rule for this)")

    def test_state_rejected_spent_tokens_still_ledgered(self):
        # 「拒绝留账」×「已花 token 照账」的交集钉：llm 档空产出（token 已花）
        # + rules 档爆炸 → 链尽 rejected，账行 state='rejected' 且 tokens 照账
        # ——拒绝行的成本口径与产出行同一本账（账本按子任务计成本）。
        def rules_boom(task, payload, budget=0):
            raise RuntimeError("rules down")
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "  ", "tokens": 7},
                         rules=rules_boom, conn=self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "rejected")
        self.assertEqual(out["tokens"], 7)
        (_t, state, tokens, _c, _ch, note), = self.rows()
        self.assertEqual((state, tokens, note),
                         ("rejected", 7, "llm:empty,rules:error(rules down)"))


# ── timeout 挂起护栏（评审硬义务①·管线侧超时中断落地钉）─────────────

class TestTimeoutGuard(Base):
    """挂起不降级的边界收口：timeout 到点弃档，链继续走——「fn 不返回，
    run 就地等死」的原始病灶钉死在这里（登记段原文见 routes 模块 docstring；
    语义弃链级绝对 deadline 取每档 timeout——理由在该段「弃档不吞掉后面档
    的机会」）。"""

    def setUp(self):
        super().setUp()
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 100\n")
        self.reg = routes.load_registry(self.root)

    def test_hung_llm_abandoned_and_degrades(self):
        # llm 档挂起（Event.wait 不返回）+ timeout 0.2s → 到点弃档降 rules——
        # 弃档不吞掉后面档的机会（降级链在挂起形态下仍然活着）；
        # 弃档回执不可得：token 不可对账，按 0 记（如实登记的边界）
        release = threading.Event()
        self.addCleanup(release.set)     # 弃档线程终有出口（daemon 上界自断）
        def llm_hang(task, payload, budget=0):
            release.wait(5)
            return {"text": "L", "tokens": 1}
        out = routes.run(self.reg, "trait", "p", llm=llm_hang,
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn, timeout=0.2)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "timeout")
        self.assertEqual(out["tokens"], 0)
        (_t, state, _tk, _c, _ch, note), = self.rows()
        self.assertEqual(state, "rules")
        self.assertIn("timeout", note)
        self.assertIn("弃档", note)      # 账行可对出「为什么降级」

    def test_hung_rules_step_also_bounded(self):
        # 挂起护栏对每档生效：llm 缺席（unavailable 不耗时限），rules 挂起
        # 同判 timeout——链走尽 → rejected（拒绝留账面）
        release = threading.Event()
        self.addCleanup(release.set)
        def rules_hang(task, payload, budget=0):
            release.wait(5)
            return {"text": "R", "tokens": 0}
        out = routes.run(self.reg, "trait", "p", rules=rules_hang,
                         conn=self.conn, timeout=0.2)
        self.assertEqual(out["state"], "rejected")
        self.assertEqual([s["verdict"] for s in out["steps"]],
                         ["unavailable", "timeout"])

    def test_timeout_nonpositive_fails_closed(self):
        # timeout<=0 = 档不起跑（fail-closed，确定性判定，不赌线程起跑竞速）
        calls = []
        def sentinel(task, payload, budget=0):
            calls.append(task)
            return {"text": "x", "tokens": 0}
        out = routes.run(self.reg, "trait", "p", llm=sentinel, rules=sentinel,
                         conn=self.conn, timeout=0)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "rejected")
        self.assertEqual(calls, [])
        self.assertEqual([s["verdict"] for s in out["steps"]],
                         ["timeout", "timeout"])

    def test_generous_timeout_does_not_hurt_fast_llm(self):
        # timeout 是护栏不是误伤：宽裕时限下快档照常成功（线程路与直调路
        # 同判——终态/steps/budget 口径一致）
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "L", "tokens": 10},
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn, timeout=30)
        self.assertEqual(out["state"], "llm")
        self.assertEqual(out["tokens"], 10)
        self.assertEqual(out["steps"][0]["verdict"], "ok")

    def test_executor_error_still_degrades_with_timeout_set(self):
        # 线程化不因 timeout 改判：执行器抛错照旧走 error 降级（异常装盒
        # 带回主线程原样重抛——直调路与线程路同一收口）
        def llm_boom(task, payload, budget=0):
            raise RuntimeError("net down")
        out = routes.run(self.reg, "trait", "p", llm=llm_boom,
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn, timeout=5)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "error")
        self.assertIn("net down", out["steps"][0]["detail"])


# ── 验收口径②：账本按子任务计成本（成本落账）────────────────────────

class TestCostLedgerPerTask(Base):
    """每次 run 一行、按子任务聚合可对账；预演不落账；失败不冒充。"""

    def test_per_task_rows_and_aggregation(self):
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 100\n")
        reg = routes.load_registry(self.root)
        routes.run(reg, "trait", "a",
                   llm=lambda t, p, budget=0: {"text": "x" * 5, "tokens": 10},
                   conn=self.conn)
        routes.run(reg, "trait", "b",
                   llm=lambda t, p, budget=0: {"text": "y" * 7, "tokens": 20},
                   conn=self.conn)
        routes.run(None, "scope", "c",
                   rules=lambda t, p, budget=0: {"text": "z", "tokens": 0},
                   conn=self.conn)
        routes.run(None, "scope", "d", conn=self.conn)   # rejected 也落账
        agg = {r["task"]: r for r in routes.cost_by_task(self.conn)}
        self.assertEqual(agg["trait"]["runs"], 2)
        self.assertEqual(agg["trait"]["tokens"], 30)     # 按子任务累计
        self.assertEqual(agg["trait"]["chars"], 12)
        self.assertEqual(agg["trait"]["rejects"], 0)
        self.assertEqual(agg["scope"]["runs"], 2)
        self.assertEqual(agg["scope"]["rejects"], 1)     # 拒绝行参与聚合
        self.assertEqual(agg["scope"]["tokens"], 0)

    def test_conn_none_is_dry_run(self):
        # 预演快路径（root.py「route 等不碰库的快路径」预定形态）：不落账
        out = routes.run(None, "trait", "p",
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0})
        self.assertFalse(out["recorded"])
        self.assertEqual(routes.cost_by_task(self.conn), [])  # 表未建、账为零

    def test_record_follows_caller_transaction(self):
        # 账行不自带 commit：rollback 后账行消失（与产出同生同死，gates 同
        # 口径）。读数走裸 execute 不经 self.rows()——那个 helper 自带
        # commit，会把未提交行先钉死，rollback 就测不出「随调用方事务」了。
        routes.run(None, "trait", "p",
                   rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                   conn=self.conn)
        n = self.conn.execute("SELECT count(*) FROM route_cost").fetchone()[0]
        self.assertEqual(n, 1)
        self.conn.rollback()
        n = self.conn.execute("SELECT count(*) FROM route_cost").fetchone()[0]
        self.assertEqual(n, 0)

    def test_ledger_failure_flagged_not_silent(self):
        # 落账失败不阻断产出、不冒充已入账：recorded=False + record_error
        self.conn.close()
        out = routes.run(None, "trait", "p",
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")         # 产出不受账面影响
        self.assertFalse(out["recorded"])
        self.assertIn("record_error", out)
        self.assertEqual(routes.cost_by_task(self.conn), [])  # 只读对账绝不抛

    def test_row_shape_via_ledger_log(self):
        # 专账行进统一写入口（ledger.log）：蛇形白名单闸照常生效
        routes.run(None, "trait", "p",
                   rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                   conn=self.conn)
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(route_cost)")]
        self.assertEqual(cols, ["ts", "task", "state", "chain", "budget",
                                "tokens", "chars", "note"])
        (ts, _t, state, chain, budget, tokens, chars, note), = self.rows(
            "SELECT ts, task, state, chain, budget, tokens, chars, note "
            "FROM route_cost")
        self.assertEqual(paths.now()[:10], ts[:10])     # paths.now 统一口径
        self.assertEqual((state, chain, budget, tokens, chars),
                         ("rules", "rules", 0, 0, 1))
        self.assertEqual(note, "rules:ok")

    def test_task_name_truncated_to_ledger_width(self):
        # TASK_MAX 落账列宽闸：超长 task 落账截到 64 字符，但路由仍按全名
        # 解析——结果 chain 来自注册表即证（截断是账面串膨胀闸，不是路由键改写）
        long_task = "t" * 70
        self.write_toml('[llm_routes.%s]\nchain = "llm"\nbudget = 10\n' % long_task)
        reg = routes.load_registry(self.root)
        out = routes.run(reg, long_task, "p",
                         llm=lambda t, p, budget=0: {"text": "x", "tokens": 1},
                         conn=self.conn)
        self.assertEqual(out["state"], "llm")
        self.assertEqual(out["chain"], ["llm"])         # 全名命中注册表
        (task, _s, _tk, _c, _ch, _n), = self.rows()
        self.assertEqual(task, "t" * routes.TASK_MAX)   # 账面截到 TASK_MAX

    def test_governance_ledger_untouched(self):
        # 路由成本账落专表，治理账（ledger_events）零新增行——不扩 ACTIONS
        # 枚举的红线（models.py/skills.py 同款）钉在这里。
        before = self.conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0]
        routes.run(None, "trait", "p",
                   rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                   conn=self.conn)
        after = self.conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0]
        self.assertEqual(before, after)


# ── prune_cost（评审硬义务②·prune 原语半边落地钉）───────────────────

class TestPruneCost(Base):
    """prune_inject_event 同款口径（substr(ts,1,19) 本地水位 + keep_days）。

    边界行取水位 ±10s 的余量（不钉「恰等于水位」——本测试与 prune_cost 各自
    算水位，秒界穿过会翻转判定，那正是 test_core:2586 hash flake 的教训，
    不复刻第二枚）。"""

    def insert(self, ts: str, task: str = "trait") -> None:
        routes._ensure_table(self.conn)
        self.conn.execute(
            "INSERT INTO route_cost(ts, task, state, chain, budget, tokens, "
            "chars, note) VALUES (?, ?, 'llm', 'rules', 0, 1, 1, '')", (ts, task))

    def watermark(self, keep_days: int = 30) -> str:
        return (datetime.now() - timedelta(days=keep_days)).isoformat(
            timespec="seconds")

    def test_prunes_only_stale_rows(self):
        # 水位前 10s 的陈账删、水位后 10s 的与当下行留——严格小于才删
        wm = self.watermark()
        stale = (datetime.fromisoformat(wm) - timedelta(seconds=10)
                 ).isoformat(timespec="seconds")
        fresh = (datetime.fromisoformat(wm) + timedelta(seconds=10)
                 ).isoformat(timespec="seconds")
        now_ts = paths.now()             # 一次取定：断言不吃秒界翻转的 flake
        self.insert(stale)
        self.insert(fresh)
        self.insert(now_ts)
        self.assertEqual(routes.prune_cost(self.conn, keep_days=30), 1)
        left = self.rows("SELECT ts FROM route_cost ORDER BY ts")
        self.assertEqual([r[0][:19] for r in left], [fresh[:19], now_ts[:19]])

    def test_keep_days_zero_and_none_conn_noop(self):
        # keep_days<=0 / conn=None → 0 不动账（prune_inject_event 同款闸位）
        self.insert("2020-01-01T00:00:00")
        self.assertEqual(routes.prune_cost(self.conn, keep_days=0), 0)
        self.assertEqual(routes.prune_cost(None, keep_days=30), 0)
        (left,) = self.rows("SELECT count(*) FROM route_cost")
        self.assertEqual(left[0], 1)

    def test_missing_table_is_noop_not_error(self):
        # 新根从未落账：惰性补建后 0 行 no-op，不是 no-such-table 异常——
        # 调度方 fail-open 会把这种异常误记成失败态（prune_hit 家族口径）
        self.assertEqual(routes.prune_cost(self.conn, keep_days=30), 0)
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(route_cost)")]
        self.assertEqual(len(cols), 8)   # 表已惰性补建（写路径同款 DDL）

    def test_prune_commits(self):
        # 自带 commit（归档是独立维护动作，inject_event 前例同款——与 _record
        # 的「不自带 commit 随调用方事务」是两回事）：归档后事务归零
        self.insert("2020-01-01T00:00:00")
        self.conn.commit()
        self.assertEqual(routes.prune_cost(self.conn, keep_days=30), 1)
        self.assertFalse(self.conn.in_transaction)


# ── 路由配置自解析（[llm_routes] 段，不改 config.py）─────────────────

class TestRegistrySelfParse(Base):
    """段自解析 + 每子任务独立 chain+budget + 坏条目逐条带痕丢弃。"""

    def test_no_config_all_default(self):
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(reg["notes"], [])      # 缺席是常态，零 note
        r = routes.resolve(reg, "trait")
        self.assertEqual(r["chain"], ("rules",))   # 核心零 LLM 默认链
        self.assertEqual(r["budget"], 0)
        self.assertFalse(r["configured"])

    def test_subtable_form_selfparsed(self):
        # 子表形态：[llm_routes.trait]——config._eco_by_name 的扁平归一会把
        # 这段压成 CHAIN/BUDGET 短名、子任务键位全丢，所以只能本模块自解析
        # （不改 config.py 的结构性理由，见 routes 模块 docstring）。
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 2000\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["notes"], [])
        self.assertEqual(routes.resolve(reg, "trait"),
                         {"chain": ("llm", "rules"), "budget": 2000,
                          "configured": True})
        # 未登记子任务仍走默认链——注册表只影响配置过的子任务
        self.assertEqual(routes.resolve(reg, "scope")["chain"], ("rules",))

    def test_inline_table_form(self):
        self.write_toml('[llm_routes]\ntrait = { chain = "llm→rules", budget = 500 }\n')
        reg = routes.load_registry(self.root)
        self.assertEqual(routes.resolve(reg, "trait"),
                         {"chain": ("llm", "rules"), "budget": 500,
                          "configured": True})

    def test_rules_only_chain_and_list_form(self):
        self.write_toml("[llm_routes]\ntrait = { chain = [\"rules\"] }\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["notes"], [])
        self.assertEqual(routes.resolve(reg, "trait")["chain"], ("rules",))

    def test_per_task_independence(self):
        # 「每子任务独立 route+预算+降级链」：同段两子任务各配各的，互不牵动
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 80\n"
                        "[llm_routes.tone]\nchain = \"rules\"\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(routes.resolve(reg, "trait")["budget"], 80)
        self.assertEqual(routes.resolve(reg, "trait")["chain"], ("llm", "rules"))
        self.assertEqual(routes.resolve(reg, "tone")["chain"], ("rules",))
        self.assertEqual(routes.resolve(reg, "tone")["budget"], 0)

    def test_bad_entries_dropped_with_notes(self):
        self.write_toml(
            "[llm_routes]\n"
            "a = { chain = \"magic→rules\", budget = 10 }\n"    # 未知档位
            "b = { chain = \"llm→rules\" }\n"                   # llm 档缺预算
            "c = { chain = \"llm→rules\", budget = 0 }\n"       # 预算非正
            "d = { chain = \"llm→rules\", budget = \"10\" }\n"  # 预算非 int
            "e = { chain = \"rules→llm\", budget = 10 }\n"      # 升档序≠降级链
            "f = { chain = \"rules\", budget = 10 }\n"          # budget 配纯规则链
            "g = { provider = \"x\", chain = \"rules\" }\n"     # 未知键
            "h = \"not-a-table\"\n"                             # 条目非表
            "i = { chain = [\"llm\", \"llm\"], budget = 5 }\n"  # 重复档位
        )
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})             # 全部丢弃，一条不进
        tasks = {n.split(":")[0].split(".")[-1] for n in reg["notes"]}
        self.assertEqual(tasks, set("abcdefghi"))       # 每条丢弃都带痕（不静默）
        # 丢弃条目回默认链——配置坏 ≠ 管线停摆
        self.assertEqual(routes.resolve(reg, "a")["chain"], ("rules",))

    def test_empty_task_name_dropped_with_note(self):
        self.write_toml('[llm_routes.""]\nchain = "rules"\n')
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(len(reg["notes"]), 1)

    def test_strip_collide_entries_overwrite_with_note(self):
        # 同名覆盖不许静默（评审必改，探针 P1 实证 2026-12-02）：TOML 键面
        # 不同（引号包空白变体 " trait "）strip 后同键——后者整条生效，前值
        # 在 note 留档（「每条丢弃都带 note」纪律的覆盖面延伸；同文件真重
        # 复键 tomllib 直接拒载，到不了这里）。
        self.write_toml(
            '[llm_routes." trait "]\nchain = "rules"\n'
            '[llm_routes.trait]\nchain = "llm→rules"\nbudget = 80\n')
        reg = routes.load_registry(self.root)
        self.assertEqual(len(reg["routes"]), 1)
        self.assertEqual(routes.resolve(reg, "trait"),
                         {"chain": ("llm", "rules"), "budget": 80,
                          "configured": True})      # 后者整条生效（非合并）
        self.assertEqual(len(reg["notes"]), 1)
        self.assertIn("trait", reg["notes"][0])     # 前值被取代留档不静默
        self.assertIn("取代", reg["notes"][0])

    def test_corrupt_toml_fail_open_with_note(self):
        self.write_toml("not [valid toml")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(len(reg["notes"]), 1)
        self.assertIn("解析失败", reg["notes"][0])

    def test_section_not_table_ignored_with_note(self):
        self.write_toml("llm_routes = \"on\"\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(len(reg["notes"]), 1)

    def test_registry_read_fresh_not_cached(self):
        # 注册表现读不缓存：改 eco.toml 即时生效（读取是管线级动作）
        self.write_toml("[llm_routes.trait]\nchain = \"rules\"\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(routes.resolve(reg, "trait")["budget"], 0)
        self.write_toml("[llm_routes.trait]\nchain = \"llm\"\nbudget = 9\n")
        self.assertEqual(routes.load_registry(self.root)
                         ["routes"]["trait"]["budget"], 9)

    def test_resolve_never_raises_on_broken_registry(self):
        # 注册表形态被外部改坏 → 默认链兜底，路由查询绝不抛
        self.assertEqual(routes.resolve({"routes": {"x": None}}, "x")["chain"],
                         ("rules",))
        self.assertEqual(routes.resolve({"routes": 5}, "x")["chain"], ("rules",))
        self.assertEqual(routes.resolve(None, "x")["chain"], ("rules",))


if __name__ == "__main__":
    unittest.main(verbosity=2)
