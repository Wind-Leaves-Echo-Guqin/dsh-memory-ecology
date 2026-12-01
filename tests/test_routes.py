#!/usr/bin/env python3
"""routes 库内管线任务级路由注册表（M8-G1-3，蓝图㉜ / 上限表·㉜）契约测试。

钉面：
  1. **三态断言**（验收口径「路由契约测试；三态断言」）：一次 run 的终态
     ∈ {llm, rules, rejected}，三态各有钉子——
     · llm：LLM 档产出即停（降级链不空转，rules 档不被调）；
     · rules：llm 档缺席/爆炸/空产出/超预算任一 → 降级到 rules 档，超预算档
       的已花 token 照账不隐没；
     · rejected：链走完仍无产出 → 拒绝，且 route_cost 落 state='rejected'
       行（**拒绝留账**——拒绝不许是静默的）。
  2. **账本按子任务计成本**（验收口径「成本落账」）：每次 run 一行、按 task
     聚合可对账；conn=None 预演不落账；账行随调用方事务（不自带 commit）；
     落账失败 recorded=False 如实回执不冒充。
  3. **路由配置自解析**（不改 config.py）：[llm_routes] 段由 routes 直接解析
     （config 扁平短名模型装不下段内子任务表）；坏条目逐条丢弃回默认链且
     **每条丢弃带 note**（死配置教训：静默丢弃=改配置没反应）；文件缺席/
     损坏 fail-open 回默认链。
  4. 核心零 LLM（V5）：未登记子任务默认链 ("rules",)；执行器全不注入时
     默认子任务终态=rejected（fail-closed），核心管线行为不变。

运行：python tests/test_routes.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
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
        """写实例级 eco.toml（configs 目录 init_root 不懒建，测试自建）。"""
        p = config.toml_path(self.root.path)
        p.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(p, text)

    def rows(self, sql: str = "SELECT task, state, tokens, chars, chain, note "
                              "FROM route_cost ORDER BY rowid") -> list[tuple]:
        self.conn.commit()
        return self.conn.execute(sql).fetchall()


class TestLoadRegistry(Base):
    """llm_routes 段自解析 + 坏条目带痕丢弃。"""

    def test_no_config_all_default(self):
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(reg["notes"], [])      # 缺席是常态，零 note
        r = routes.resolve(reg, "trait")
        self.assertEqual(r["chain"], ("rules",))   # 核心零 LLM 默认链
        self.assertEqual(r["budget"], 0)
        self.assertFalse(r["configured"])

    def test_section_subtable_selfparsed(self):
        # 子表形态：[llm_routes.trait]——config._eco_by_name 的扁平归一会把
        # 这段压成 CHAIN/BUDGET 短名、子任务键位全丢，所以只能本模块自解析
        # （不改 config.py 的结构性理由，见 routes 模块 docstring）。
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 2000\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["notes"], [])
        r = routes.resolve(reg, "trait")
        self.assertEqual(r["chain"], ("llm", "rules"))
        self.assertEqual(r["budget"], 2000)
        self.assertTrue(r["configured"])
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

    def test_corrupt_toml_fail_open_with_note(self):
        self.write_toml("not [valid toml")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(len(reg["notes"]), 1)
        self.assertIn("解析失败", reg["notes"][0])

    def test_section_not_table_ignored(self):
        self.write_toml("llm_routes = \"on\"\n")
        reg = routes.load_registry(self.root)
        self.assertEqual(reg["routes"], {})
        self.assertEqual(len(reg["notes"]), 1)

    def test_resolve_never_raises_on_broken_registry(self):
        # 注册表形态被外部改坏 → 默认链兜底，路由查询绝不抛
        self.assertEqual(routes.resolve({"routes": {"x": None}}, "x")["chain"],
                         ("rules",))
        self.assertEqual(routes.resolve(None, "x")["chain"], ("rules",))


class TestRunThreeStates(Base):
    """三态断言（验收口径·三态断言）。"""

    def setUp(self):
        super().setUp()
        self.write_toml("[llm_routes.trait]\nchain = \"llm→rules\"\nbudget = 100\n")
        self.reg = routes.load_registry(self.root)

    @staticmethod
    def llm_ok(task, payload, budget=0):
        return {"text": "LLM:%s" % payload, "tokens": 10}

    def test_state_llm(self):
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
                         ("trait", "rules", 0, "llm:unavailable,rules:ok"))

    def test_state_rules_llm_error(self):
        def llm_boom(task, payload, budget=0):
            raise RuntimeError("net down")
        out = routes.run(self.reg, "trait", "p", llm=llm_boom,
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "error")
        self.assertIn("net down", out["steps"][0]["detail"])

    def test_state_rules_over_budget_cost_still_counts(self):
        # 预算护栏：超预算档的产出被丢弃，但**已花 token 照账**（账本按
        # 子任务计成本——降级不隐没花费）
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "big", "tokens": 150},
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "rules")
        self.assertEqual(out["steps"][0]["verdict"], "over-budget")
        self.assertEqual(out["tokens"], 150)            # 已花 token 不隐没
        (_t, state, tokens, _c, _ch, _n), = self.rows()
        self.assertEqual((state, tokens), ("rules", 150))

    def test_llm_exactly_at_budget_is_ok(self):
        # 预算护栏是上界不是误伤：tokens == budget 精确压线 → llm 档照常成功
        # （over-budget 判据是严格大于，routes.run 兜底复核同口径）
        out = routes.run(self.reg, "trait", "p",
                         llm=lambda t, p, budget=0: {"text": "edge", "tokens": 100},
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                         conn=self.conn)
        self.assertEqual(out["state"], "llm")
        self.assertEqual(out["tokens"], 100)

    def test_state_rules_llm_empty_output(self):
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

    def test_state_rejected_chain_exhausted(self):
        # 只配 llm 档 + llm 爆炸 → 链尽 → 拒绝留账（拒绝不许是静默的）
        self.write_toml("[llm_routes.scope]\nchain = \"llm\"\nbudget = 100\n")
        reg = routes.load_registry(self.root)
        out = routes.run(reg, "scope", "p",
                         llm=lambda t, p, budget=0: (_ for _ in ()).throw(
                             RuntimeError("boom")),
                         conn=self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["state"], "rejected")      # 三态之一：拒绝
        (task, state, tokens, _c, _ch, note), = self.rows()
        self.assertEqual((task, state, tokens, note),
                         ("scope", "rejected", 0, "llm:error"))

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
        self.assertEqual((state, note), ("rejected", "rules:error"))

    def test_state_rejected_spent_tokens_still_ledgered(self):
        # 「拒绝留账」×「已花 token 照账」的交集钉：llm 档空产出（token 已花）
        # + rules 档爆炸 → 链尽 rejected，账行 state='rejected' 且 tokens 照账
        # 不隐没——拒绝行的成本口径与产出行同一本账（账本按子任务计成本）。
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
                         ("rejected", 7, "llm:empty,rules:error"))

    def test_llm_never_called_on_rules_only_chain(self):
        called = []
        def llm(task, payload, budget=0):
            called.append(task)
            return {"text": "L", "tokens": 1}
        out = routes.run(None, "trait", "p", llm=llm,
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0})
        self.assertEqual(out["state"], "rules")
        self.assertEqual(called, [])                    # 链外档位不越权执行


class TestCostLedger(Base):
    """账本按子任务计成本（验收口径·成本落账）。"""

    def test_cost_by_task_aggregates(self):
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
        out = routes.run(None, "trait", "p",
                         rules=lambda t, p, budget=0: {"text": "R", "tokens": 0})
        self.assertFalse(out["recorded"])               # 预演快路径不落账
        self.assertEqual(routes.cost_by_task(self.conn), [])  # 表未建、账为零

    def test_record_follows_caller_transaction(self):
        # 账行不自带 commit：rollback 后账行消失（与产出同生同死，gates 同口径）。
        # 读数走裸 execute 不经 self.rows()——那个 helper 自带 commit，会把
        # 未提交行先钉死，rollback 就测不出「随调用方事务」了。
        routes.run(None, "trait", "p",
                   rules=lambda t, p, budget=0: {"text": "R", "tokens": 0},
                   conn=self.conn)
        n = self.conn.execute("SELECT count(*) FROM route_cost").fetchone()[0]
        self.assertEqual(n, 1)
        self.conn.rollback()
        n = self.conn.execute("SELECT count(*) FROM route_cost").fetchone()[0]
        self.assertEqual(n, 0)

    def test_ledger_failure_flag_not_silent(self):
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
        # TASK_MAX 落账列宽闸（routes.py 超长截断声明）：超长 task 落账截到
        # 64 字符，但路由仍按全名解析——结果 chain 来自注册表即证（截断是
        # 账面串膨胀闸，不是路由键改写）。
        long_task = "t" * 70
        self.write_toml('[llm_routes.%s]\nchain = "llm"\nbudget = 10\n' % long_task)
        reg = routes.load_registry(self.root)
        out = routes.run(reg, long_task, "p",
                         llm=lambda t, p, budget=0: {"text": "x", "tokens": 1},
                         conn=self.conn)
        self.assertEqual(out["state"], "llm")
        self.assertEqual(out["chain"], ["llm"])         # 全名命中注册表
        (task, _s, _tk, _c, _ch, _n), = self.rows()
        self.assertEqual(task, "t" * 64)                # 账面截到 TASK_MAX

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
