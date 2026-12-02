#!/usr/bin/env python3
"""patch 四级补丁生命周期（M8-G2-1，蓝图㊻ ㊹）机制契约测试。

验收口径（工作项 M8-G2-1，上一轮反馈钉定「补丁生命周期测试 + propose-only
默认 + 延迟选项测试——挂上限表 ㊹ 判据」；真源 docs/超越SOTA蓝图-v3.5.0-设计.md
§4㊹ 行 1034-1055 + §5 验收矩阵行 ㊹ 行 1305）：

  A 生命周期      propose（分级校验/红线必拒留账/幂等重提）→ review（approve/
                  reject，terminal 不可改判，L4 须 verify 全绿）→ apply（状态机
                  /载荷指纹对账/延迟闸）→ rollback（账为准/分级回程）——全链
                  patch_log 账行逐段断言（「补丁生命周期测试」的本体）。
  B propose-only  apply/rollback 的 allow_apply 缺省 False 一律拒、零读写
                  （蓝图㊹「全程 propose-only 默认」的字面兑现）。
  C 延迟选项      默认 24h；[patch] delay_hours 覆盖（0/负/NaN/1e400/超上限
                  回缺省——方向安全：坏配置永不缩短延迟）；延迟未满 apply 必拒
                  （delay-not-elapsed），静置满足后放行。
  D L2 DSL        白名单算子集（DSL_GRAMMAR 函数行 ↔ DSL_FUNCS 互钉）：合法
                  表达式求值/白名单外构造（属性/下标/切片/lambda/推导式/任意
                  调用）全拒/NaN·inf/幂炸弹（指数与位宽双闸）/未绑定名字
                  fail-closed；**零 eval/exec**——源码面断言（红线「无任意
                  代码执行面」）。
  E L3 能力件     hook 白名单/when·scorer 必须过 L2 同一套 DSL/name 唯一/
                  资产读面（capabilities 现校验 dsl_ok）。
  F L4 代码补丁   证明携带协议：真仓 + worktree 隔离电池（绿提案 verified/
                  红提案 failed 且**真仓零突变**/崩溃注入中途 kill 重跑必绿/
                  崩溃重跑红必拒）/repo 漂移拒生效/无 verify 拒 review。
  G 红线防御      对抗补丁（试图关物理删除禁令）三面全拒且**必留账留档**：
                  内容面（unlink/rmtree 词面）/结构面（红线钉测 tests/
                  test_core.py 与检查器本体）/apply 复扫（不认账行）。
  H 治理面        只读阀/写者锁/库缺席如报/零 Python 删除调用（test_core
                  unlink 红线扫描面零命中——patch.py 不需要新例外）。

运行：
    python tests/test_patch.py              # 全部（独立单文件自验口径）
    python tests/test_patch.py -v           # 同上带用例名

**本批边界（如实钉住）**：判据面（N≥10 种子任务 ≥70% 接受率）归 evals/
selfimprove 套件（随判据批落库）；CLI/serve 与 similarity/retrieve 的消费
接线随后继批——本文件只承证机制层。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import (  # noqa: E402
    config, evolve_config, gitops, patch, paths, proclock)
from memory_ecology.root import init_root  # noqa: E402

FAR_FUTURE = "2999-01-01T00:00:00"   # 延迟闸的「静置满足」替身时刻
PYTEST_OK = None                     # setUpModule 探测（pytest 在场才跑 L4 电池）


def setUpModule():
    global PYTEST_OK
    try:
        import importlib.util
        PYTEST_OK = importlib.util.find_spec("pytest") is not None
    except Exception:   # noqa: BLE001 - 探测失败按缺席
        PYTEST_OK = False


def _git(repo: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-c", "core.hooksPath=",
                           "-c", "commit.gpgsign=false", *args],
                          cwd=str(repo), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


class Base(unittest.TestCase):
    """沙盒根 + 操纵/对账助手（每个测试一棵独立根，互不串台）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-patch-"))
        self.root = init_root(self.tmp / "root")
        self.rp = self.root.path
        self.toml = config.toml_path(self.rp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 操纵助手 ----

    def seed_configs(self, text: str = "[evolve]\nhit_keep_days = 180\n",
                     commit: bool = True) -> bytes:
        """预置 eco.toml +（可选）configs pathspec 快照 commit。
        返回写后实际字节（Windows write_text 会把 \n 翻成 \r\n——基准取
        read_bytes，test_evolve_config.seed_toml 同款教训）。"""
        self.toml.parent.mkdir(parents=True, exist_ok=True)
        self.toml.write_text(text, encoding="utf-8")
        if commit:
            gitops.ensure_repo(self.rp)
            _git(self.rp, "add", "-A", "--", "configs")
            _git(self.rp, "commit", "-m", "seed configs", "--", "configs")
        return self.toml.read_bytes()

    def make_repo(self) -> Path:
        """带一个 commit 的小仓库（L4 电池的原料）：calc.py 自带一个 bug，
        生成测试断言正确行为——绿提案修 bug、红提案造回归共用这套原料。"""
        repo = self.tmp / "repo"
        repo.mkdir()
        (repo / "calc.py").write_text(
            "def add(a, b):\n    return a + b - 1  # bug\n", encoding="utf-8")
        _git(repo, "init", "-q")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "init")
        return repo

    BUGFIX_DIFF = ("--- a/calc.py\n+++ b/calc.py\n"
                   "@@ -1,2 +1,2 @@\n"
                   " def add(a, b):\n"
                   "-    return a + b - 1  # bug\n"
                   "+    return a + b\n")
    BUGFIX_TESTS = {"tests/test_calc.py":
                    "from calc import add\n\n\ndef test_add():\n"
                    "    assert add(1, 2) == 3\n"}

    def make_patch(self, level: str, payload: dict, **kw) -> str:
        """propose 一步的标准包装（返回 patch_id，断言绿）。"""
        rec = patch.propose(self.root, level, payload, **kw)
        self.assertTrue(rec["ok"], rec)
        return rec["patch_id"]

    def approve(self, patch_id: str) -> None:
        rv = patch.review(self.root, patch_id, "approve", reviewer="评审席替身")
        self.assertTrue(rv["ok"], rv)

    def apply_ok(self, patch_id: str, **kw) -> dict:
        kw.setdefault("allow_apply", True)
        kw.setdefault("now", FAR_FUTURE)
        rec = patch.apply(self.root, patch_id, **kw)
        self.assertTrue(rec["ok"], rec)
        return rec

    def rows(self, patch_id: str | None = None) -> list[dict]:
        """patch_log 对账读面（自开只读连接；patch.history 返 dict 列表）。"""
        import sqlite3
        conn = None
        try:
            conn = sqlite3.connect(self.rp / "eco.db")
            return patch.history(conn, patch_id=patch_id)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.Error:
                    pass


class TestA_Lifecycle(Base):
    """A 生命周期：propose → review → apply → rollback 的账行链。"""

    def test_l1_config_full_lifecycle(self):
        """L1/config 全链：propose→approve→apply（写回+commit+账行）→
        rollback（base 还原+账行）——五行有序、逐段 verdict 对账。"""
        before = self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        self.assertEqual(patch.status(self.root, pid)["state"], "proposed")
        # 生效前 config 值未动
        self.assertEqual(evolve_config.current(self.rp)["hit_keep_days"], 180)
        self.approve(pid)
        a = self.apply_ok(pid)
        self.assertTrue(a["applied"])
        self.assertEqual(a["changed"], ["hit_keep_days"])
        self.assertEqual(evolve_config.current(self.rp)["hit_keep_days"], 90)
        self.assertTrue(a["ref"])
        # commit 与账行 ref 对账
        self.assertEqual(gitops.status(self.root)["head"], a["ref"])
        rb = patch.rollback(self.root, pid, allow_apply=True)
        self.assertTrue(rb["ok"], rb)
        self.assertEqual(evolve_config.current(self.rp)["hit_keep_days"], 180)
        self.assertEqual(self.toml.read_bytes(), before)   # 逐字节还原
        steps = [(r["step"], r["verdict"]) for r in self.rows(pid)]
        self.assertEqual(steps, [("propose", "proposed"), ("review", "approved"),
                                 ("apply", "applied"), ("rollback", "rolled-back")])
        self.assertEqual(patch.status(self.root, pid)["state"], "rolled_back")

    def test_repropose_same_payload_is_idempotent(self):
        """幂等重提（docstring 承诺的「幂等重提」的活提案面）：同 payload 同
        id，重提回 already_proposed、**不重复落 propose 账行**——生命周期
        账面不因重放膨胀（拒终态的幂等重放在 TestG 对面）。"""
        self.seed_configs()
        payload = {"kind": "config", "diff": {"hit_keep_days": 90}}
        pid = self.make_patch("L1", payload)
        rec2 = patch.propose(self.root, "L1", payload)
        self.assertTrue(rec2["ok"], rec2)
        self.assertTrue(rec2["already_proposed"])
        self.assertEqual(rec2["patch_id"], pid)
        self.assertEqual([r["step"] for r in self.rows(pid)], ["propose"])

    def test_terminal_states_immutable(self):
        """⑲ terminal 纪律（㊹ 复用同一闸）：reject 后不可 approve、
        applied 后不可再 apply（幂等重放除外——skipped 形态）。"""
        self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        rv = patch.review(self.root, pid, "reject", reviewer="评审席替身")
        self.assertTrue(rv["ok"])
        self.assertEqual(rv["state"], "rejected")
        rv2 = patch.review(self.root, pid, "approve", reviewer="评审席替身")
        self.assertFalse(rv2["ok"])
        self.assertEqual(rv2["error"], "bad-state")
        a = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a["ok"])
        self.assertEqual(a["error"], "state-terminal")
        # applied 后重放 = already-applied（幂等），不重复落账行
        pid2 = self.make_patch("L1", {"kind": "config",
                                      "diff": {"hit_keep_days": 100}})
        self.approve(pid2)
        a1 = self.apply_ok(pid2)
        a2 = self.apply_ok(pid2)
        self.assertEqual(a2.get("skipped"), "already-applied")
        self.assertEqual(len([r for r in self.rows(pid2)
                              if r["step"] == "apply"]), 2)
        _ = a1

    def test_apply_requires_review_and_tamper_check(self):
        """状态机+内容凭据：没 approve 拒（not-approved）；staged 载荷被
        手改 → 载荷指纹对账拒（payload-tampered）+ 写盘零发生。"""
        before = self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        a = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertEqual(a["error"], "not-approved")
        # 载荷篡改（同 id 换内容——staged 手编档）
        staged = patch._read_staged(self.rp, pid)
        staged["payload"]["diff"] = {"hit_keep_days": 365}
        paths.write_atomic(patch._staged_path(self.rp, pid),
                           json.dumps(staged, ensure_ascii=False,
                                      sort_keys=True, indent=1))
        self.approve(pid)
        a2 = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a2["ok"])
        self.assertEqual(a2["error"], "payload-tampered")
        self.assertEqual(self.toml.read_bytes(), before)   # 零写入


class TestB_ProposeOnlyDefault(Base):
    """B propose-only 默认：两个突变面缺省全拒、零读写。"""

    def test_apply_default_refuses_zero_io(self):
        before = self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        a = patch.apply(self.root, pid)     # 缺省：人审/延迟闸都未过
        self.assertFalse(a["ok"])
        self.assertEqual(a["error"], "propose-only-default")
        self.assertEqual(self.toml.read_bytes(), before)   # 零写
        self.assertEqual([r["step"] for r in self.rows(pid)],
                         ["propose"])                      # 零账

    def test_rollback_default_refuses(self):
        self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        self.approve(pid)
        self.apply_ok(pid)
        rb = patch.rollback(self.root, pid)   # 缺省拒——回滚也是突变
        self.assertFalse(rb["ok"])
        self.assertEqual(rb["error"], "propose-only-default")
        self.assertEqual(evolve_config.current(self.rp)["hit_keep_days"], 90)


class TestC_DelayOption(Base):
    """C 延迟选项：默认 24h + 可配 + 坏值回缺省 + 未满必拒。"""

    def test_default_24h_gate_blocks_fresh_proposal(self):
        self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        self.approve(pid)
        a = patch.apply(self.root, pid, allow_apply=True)   # now=当下
        self.assertFalse(a["ok"])
        self.assertEqual(a["error"], "delay-not-elapsed")
        self.assertEqual(a["delay_hours"], 24.0)
        self.assertLess(a["age_hours"], 1.0)
        # 静置满足（测试缝 now=远未来）后放行
        a2 = self.apply_ok(pid)
        self.assertTrue(a2["applied"])

    def test_delay_configurable_and_bad_values_safe(self):
        self.seed_configs(commit=False)
        self.assertEqual(patch.delay_hours(self.root), 24.0)   # 缺席 = 默认
        for text, want in (
                ("[patch]\ndelay_hours = 0\n", 0.0),           # 显式关闭（合法）
                ("[patch]\ndelay_hours = 48\n", 48.0),
                ("[patch]\ndelay_hours = -5\n", 24.0),         # 负值回缺省
                ("[patch]\ndelay_hours = 1e400\n", 24.0),      # inf 回缺省
                ("[patch]\ndelay_hours = \"x\"\n", 24.0),      # 坏型回缺省
                ("[patch]\ndelay_hours = 9999999\n", 24.0),    # 超上限回缺省
        ):
            with self.subTest(text=text):
                self.toml.parent.mkdir(parents=True, exist_ok=True)
                paths.write_atomic(self.toml, text)
                self.assertEqual(patch.delay_hours(self.root), want)

    def test_configured_delay_drives_gate_not_just_parser(self):
        """可配延迟真实生效于闸（不只解析面）：[patch] delay_hours=48 时，
        +24h（缺省 24h 档早已放行的时刻）仍必拒，+49h 才放行——「可配」
        的判据面是闸行为，不是 parse 值。"""
        self.seed_configs("[evolve]\nhit_keep_days = 180\n"
                          "[patch]\ndelay_hours = 48\n")
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        self.approve(pid)
        import sqlite3
        from datetime import datetime, timedelta
        conn = sqlite3.connect(self.rp / "eco.db")
        try:
            (ts,) = conn.execute(
                "SELECT ts FROM patch_log WHERE step='propose' AND patch_id=?",
                (pid,)).fetchone()
        finally:
            conn.close()
        t0 = paths.parse_ts(ts)
        self.assertIsNotNone(t0)
        at24 = patch.apply(self.root, pid, allow_apply=True, now=(
            t0 + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S"))
        self.assertFalse(at24["ok"])
        self.assertEqual(at24["error"], "delay-not-elapsed")
        self.assertEqual(at24["delay_hours"], 48.0)
        at49 = self.apply_ok(pid, now=(
            t0 + timedelta(hours=49)).strftime("%Y-%m-%dT%H:%M:%S"))
        self.assertTrue(at49["applied"])

    def test_zero_delay_passes_immediately(self):
        """delay_hours=0（显式 opt-out）：延迟闸开，review/红线闸仍在。"""
        # 先快照基线 config，再写 [patch] 段入快照（apply 的 worktree-dirty
        # 闸对未快照的手配不裹挟——测试沙盒的手置形态也须先入快照，
        # test_evolve_config.seed_toml 同款纪律）。
        self.seed_configs("[evolve]\nhit_keep_days = 180\n"
                          "[patch]\ndelay_hours = 0\n")
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        self.approve(pid)
        a = self.apply_ok(pid)     # now 缺省（当下）——0 延迟即刻放行
        self.assertTrue(a["applied"])
        self.assertEqual(evolve_config.current(self.rp)["hit_keep_days"], 90)

    def test_unparseable_propose_ts_fails_closed(self):
        """延迟闸 fail-closed：账行 ts 坏 → age=0 → 拒（宁拒不猜）。"""
        self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        self.approve(pid)
        import sqlite3
        conn = sqlite3.connect(self.rp / "eco.db")
        try:
            conn.execute("UPDATE patch_log SET ts='垃圾' WHERE step='propose' "
                         "AND patch_id=?", (pid,))
            conn.commit()
        finally:
            conn.close()
        a = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a["ok"])
        self.assertEqual(a["error"], "delay-not-elapsed")


class TestD_DslWhitelist(Base):
    """D L2 评分器 DSL：白名单算子集 + 零任意代码执行面。

    白名单算子集「公开」的两面互钉：DSL_GRAMMAR（文档面）函数行 ↔
    DSL_FUNCS（机器面）——改一处必同步另一处；算子/节点枚举在
    patch._op_table（惰性建表，同源白名单）。"""

    def test_grammar_matches_table(self):
        """DSL_GRAMMAR ↔ DSL_FUNCS 互钉（白名单算子集公开的文档面与机器面
        不许漂移——grammar 列的函数名必须恰是 DSL_FUNCS 的键集）。"""
        import re
        m = re.search(r"函数：\s*(.+?)(?:（|$)", patch.DSL_GRAMMAR)
        self.assertIsNotNone(m)
        self.assertEqual(set(m.group(1).split()), set(patch.DSL_FUNCS))

    def test_eval_whitelist_expressions(self):
        cases = [
            ("min(1, 2) + 3", {}, 4),
            ("a < b < c", {"a": 1, "b": 2, "c": 3}, True),
            ("not (x in items) and y", {"x": 5, "items": [1, 2], "y": True}, True),
            ("base * boost", {"base": 0.5, "boost": 2}, 1.0),
            ("-a + len(s)", {"a": 3, "s": "abcd"}, 1),
        ]
        for expr, ctx, want in cases:
            with self.subTest(expr=expr):
                self.assertEqual(patch.dsl_eval(expr, ctx), want)

    def test_eval_rejects_arbitrary_code(self):
        """任意代码执行面全拒（红线）：属性链/下标/切片/任意调用/推导式/
        lambda/f-string/关键字实参。"""
        bad = [
            '__import__("os").system("echo pwned")',
            "().__class__",
            "x.__dict__",
            "x[0]",
            "x[0:2]",
            "[i for i in x]",
            "(lambda: 1)()",
            "f'{x}'",
            "min(a=1)",
            "open('x')",
            "eval('1')",
        ]
        for expr in bad:
            with self.subTest(expr=expr):
                self.assertTrue(patch.dsl_validate(expr), expr)
                with self.assertRaises(patch.PatchError):
                    patch.dsl_eval(expr, {"x": [1]})

    def test_no_eval_exec_in_module_source(self):
        """源码面断言（蓝图㊹「无任意代码执行面」的字面兑现，docstring 承诺
        的「零 eval/exec」）：patch.py 全文无裸 eval(/exec( 调用词法——左界
        负向环视排除 dsl_eval(/execute( 等共用词根的名字；解释器求值面只有
        ast 白名单 + _ev 递归一条路，源码层可机检，不只靠行为面。"""
        import re
        src = (REPO / "src" / "memory_ecology" / "patch.py").read_text(
            encoding="utf-8")
        hits = re.findall(r"(?<![A-Za-z0-9_.])(?:eval|exec)\s*\(", src)
        self.assertEqual(hits, [])

    def test_eval_nan_inf_and_bomb_gates(self):
        """NaN/±inf 恒假穿透防线 + 幂炸弹双闸（指数先拦、位宽兜底）。"""
        for bad in ("1e400 + 1", "x * 1e400", "-1e400"):
            with self.subTest(expr=bad):
                self.assertTrue(patch.dsl_validate(bad))
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("9**9**9")
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("((10**256)**256)**256")
        # 位宽兜底（ctx 供 2**3000 级大数——指数闸拦不到，位宽闸收口）
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("a * b", {"a": 2 ** 3000, "b": 2 ** 3000})
        # 序列重复体量闸（评审必改 2026-11-25：'a'*10**12 曾裸 MemoryError
        # 穿出——位宽闸只看整数结果、不看序列体量，13 字符表达式即炸弹）。
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("'a' * 10**12")
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("s * n", {"s": "ab", "n": 10**9})
        # 小额合法重复不受影响（闸不误伤）
        self.assertEqual(patch.dsl_eval("'ab' * 3"), "ababab")
        self.assertEqual(patch.dsl_eval("xs * 2", {"xs": [1, 2]}), [1, 2, 1, 2])
        # 浮点溢出统一 PatchError（评审必改 2026-11-26 探针实证：浮点幂溢出
        # 曾裸 OverflowError 穿出求值面——「任何违规/运行错误统一 PatchError」
        # 契约；位宽闸只看整数结果，float 溢出在计算点炸）
        for bad in ("(10.0**250)**2", "-(10.0**250)**2"):
            with self.subTest(expr=bad):
                with self.assertRaises(patch.PatchError):
                    patch.dsl_eval(bad)

    def test_eval_unbound_name_and_division(self):
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("nope + 1", {})
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("1 / 0")
        with self.assertRaises(patch.PatchError):
            patch.dsl_eval("x + 1", {"x": "s"})   # 类型不匹配 fail-closed


class TestE_L3Capability(Base):
    """E L3 声明式能力件：hook 白名单 + DSL 同一套 + 资产读面。"""

    YAML = ("name: gatewatch\n"
            "hook: gate1.integrate\n"
            "when: fail_count > 0\n"
            "scorer: min(1.0, hits / 10)\n"
            "priority: 5\n")

    def test_lifecycle_and_capabilities_read(self):
        pid = self.make_patch("L3", {"yaml": self.YAML})
        self.approve(pid)
        a = self.apply_ok(pid)
        self.assertTrue(a["applied"])
        caps = patch.capabilities(self.root)
        self.assertEqual(len(caps["items"]), 1)
        row = caps["items"][0]
        self.assertEqual(row["name"], "gatewatch")
        self.assertEqual(row["hook"], "gate1.integrate")
        self.assertTrue(row["when_ok"] and row["scorer_ok"])
        self.assertEqual(caps["damaged"], [])
        # 回滚 = 状态位翻转（零物理删除），读面可见
        rb = patch.rollback(self.root, pid, allow_apply=True)
        self.assertTrue(rb["ok"])
        self.assertEqual(patch.capabilities(self.root)["items"][0]["status"],
                         "rolled_back")
        self.assertTrue(Path(a["asset"]).exists())   # 留档零删除

    def test_hook_whitelist_and_dsl_gate(self):
        bad = [
            {"yaml": "name: x\nhook: gates.integrate\nwhen: 1\n"},      # 未登记挂点
            {"yaml": "name: x\nhook: gate1.integrate\n"},               # 空能力件
            {"yaml": "name: x\nhook: gate1.integrate\nwhen: a.b\n"},    # DSL 违规
            {"yaml": "name: X!\nhook: gate1.integrate\nwhen: 1\n"},     # name 形状
            {"yaml": "name: x\nhook: gate1.integrate\nwhen: 1\nw: 1\n"},  # 未知键
        ]
        for payload in bad:
            with self.subTest(payload=payload):
                rec = patch.propose(self.root, "L3", payload)
                self.assertFalse(rec["ok"])
                self.assertEqual(rec["error"], "invalid-payload")

    def test_l2_name_unique_and_states(self):
        """L2 同名唯一（applied 在场拒）；run_scorer 拒绝非 applied 态。"""
        pid = self.make_patch("L2", {"name": "fresh-boost",
                                     "expr": "min(1.0, base * boost)"})
        self.approve(pid)
        self.apply_ok(pid)
        rs = patch.run_scorer(self.root, "fresh-boost", {"base": 0.5, "boost": 2})
        self.assertTrue(rs["ok"])
        self.assertEqual(rs["value"], 1.0)
        # 同名第二件：name-taken（生效面拒，非 ok 形态）
        pid2 = self.make_patch("L2", {"name": "fresh-boost", "expr": "base"})
        self.approve(pid2)
        a2 = self.apply_ok(pid2) if False else patch.apply(
            self.root, pid2, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a2["ok"])
        self.assertEqual(a2["error"], "name-taken")
        # 回滚后不再可执行（状态可见）
        rb = patch.rollback(self.root, pid, allow_apply=True)
        self.assertTrue(rb["ok"])
        rs2 = patch.run_scorer(self.root, "fresh-boost", {"base": 1, "boost": 1})
        self.assertFalse(rs2["ok"])
        self.assertEqual(rs2["error"], "scorer-not-found")

    def test_run_scorer_applied_wins_over_rolled_back_residue(self):
        """评审必改 2026-11-25：同名 rolled_back 残件曾按文件名序遮蔽后来
        生效的资产（探针实证 scorer-not-applied status=rolled_back）——命中
        面只认 status=applied，生效面才有执行。"""
        assets = self.rp / ".eco" / "patches" / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        stale = {"schema": patch.ASSET_SCHEMA, "patch_id": "pt-old",
                 "level": "L2", "kind": "",
                 "payload": {"name": "shadowed", "expr": "1"},
                 "status": "rolled_back", "applied_at": "t1"}
        live = {"schema": patch.ASSET_SCHEMA, "patch_id": "pt-new",
                "level": "L2", "kind": "",
                "payload": {"name": "shadowed", "expr": "2"},
                "status": "applied", "applied_at": "t2"}
        paths.write_atomic(assets / "aaa.json",
                           json.dumps(stale, ensure_ascii=False))
        paths.write_atomic(assets / "zzz.json",
                           json.dumps(live, ensure_ascii=False))
        rs = patch.run_scorer(self.root, "shadowed", {})
        self.assertTrue(rs["ok"], rs)
        self.assertEqual(rs["value"], 2)   # applied 的那件在跑，不是残件


class TestF_L4CodePatch(Base):
    """F 证明携带协议：隔离克隆电池 + 崩溃注入 + git 面闸。"""

    def setUp(self):
        super().setUp()
        if not PYTEST_OK:
            self.skipTest("pytest 缺席——L4 电池判据面不可跑（绿/红/崩溃三档 "
                          "都依赖它；缺席如实跳过不假装）")
        self.repo = self.make_repo()
        argv = [sys.executable, "-m", "pytest", "-q", "tests/test_calc.py"]
        _ = argv   # verify(argv=…) 由各用例自传
        self.pytest_argv = argv

    def test_green_patch_verified_and_applied(self):
        """绿提案：电池绿 → verified → 人审 → apply 真仓修复 → revert 回滚。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        v = patch.verify(self.root, pid, argv=self.pytest_argv,
                         crash_after_s=30.0)
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["verdict"], "verified")
        self.assertTrue(v["candidate_discarded"])       # worktree 已拆（零残留）
        st = _git(self.repo, "status", "--porcelain")
        self.assertEqual(st[1].strip(), "")             # 真仓零突变
        self.approve(pid)
        a = self.apply_ok(pid)
        self.assertTrue(a["applied"])
        self.assertEqual(a["repo"], str(self.repo))   # repo 全路径随回执
        apply_rows = self.rows(pid)
        self.assertIn("repo=%s" % self.repo,
                      apply_rows[-1]["note"])          # 账行同高亮（人审面）
        self.assertIn("return a + b",
                      (self.repo / "calc.py").read_text(encoding="utf-8"))
        # 红即自动回滚的另一半：rollback 走 git revert（revert 冲突才报错）
        rb = patch.rollback(self.root, pid, allow_apply=True)
        self.assertTrue(rb["ok"], rb)
        self.assertIn("return a + b - 1",
                      (self.repo / "calc.py").read_text(encoding="utf-8"))

    def test_red_patch_failed_and_repo_untouched(self):
        """红提案：套件红 → verify-failed；候选 worktree 拆除、真仓零突变；
        verify-failed 态不可入 review（全绿才可入 review）。"""
        regress = self.BUGFIX_DIFF.replace("return a + b\n", "return a - b\n")
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": regress,
                                     "tests": dict(self.BUGFIX_TESTS)})
        v = patch.verify(self.root, pid, argv=self.pytest_argv,
                         crash_after_s=30.0)
        self.assertFalse(v["ok"])
        self.assertEqual(v["verdict"], "failed")
        self.assertTrue(v["why"].startswith("suite-rc="))
        self.assertEqual(_git(self.repo, "status", "--porcelain")[1].strip(), "")
        rv = patch.review(self.root, pid, "approve", reviewer="评审席替身")
        self.assertFalse(rv["ok"])
        self.assertEqual(rv["error"], "bad-state")

    def test_crash_injection_rerun_must_be_green(self):
        """崩溃注入（蓝图㊹「崩溃注入」字面）：套件中途 kill → 重跑必须绿
        （状态未腐）；marker 自清脚本模拟「半程态」。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        marker_argv = [sys.executable, "-c",
                       "import os, time, sys\n"
                       "m = '.crash-marker'\n"
                       "if os.path.exists(m):\n"
                       "    sys.exit(0)\n"            # 重跑：绿（状态未腐）
                       "open(m, 'w').write('x')\n"
                       "time.sleep(5)\n"             # 首 run：在 1s 处被 kill
                       "os.remove(m)\n"
                       "sys.exit(0)\n"]
        v = patch.verify(self.root, pid, argv=marker_argv,
                         crash_after_s=1.0, timeout_s=60.0)
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["crash_probe"], "crashed")   # 注入真实发生

    def test_crash_rerun_red_fails(self):
        """崩溃重跑红 → verify failed（状态已腐的候选不准入 review）。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        rot_argv = [sys.executable, "-c",
                    "import os, time, sys\n"
                    "m = '.crash-marker'\n"
                    "if os.path.exists(m):\n"
                    "    sys.exit(2)\n"             # 重跑：红（状态已腐）
                    "open(m, 'w').write('x')\n"
                    "time.sleep(5)\n"
                    "os.remove(m)\n"
                    "sys.exit(0)\n"]
        v = patch.verify(self.root, pid, argv=rot_argv,
                         crash_after_s=1.0, timeout_s=60.0)
        self.assertFalse(v["ok"])
        self.assertEqual(v["verdict"], "failed")
        self.assertTrue(v["why"].startswith("crash-rerun-rc="))

    def test_apply_l4_failure_rolls_back_and_logs(self):
        """L4 生效失败路径（评审必改 2026-11-26）：git apply 成功后的 add
        失败此前直接返回——diff+测试已落真仓、零账行、状态机停 approved，
        重试必再撞；收口=文件级回程到 pre（=base_sha）+ apply-failed 账行
        （_fold 不迁移状态——真身已回滚，生命周期仍 approved；与
        patch_ci._apply_patch_locked 同形态失败语义对齐，两执行器不再漂移）。
        已知边界：diff 新增文件不在 pre 快照、checkout 回不了（零物理删除
        约束），残留 untracked 由重试的 worktree-dirty 闸可见。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        v = patch.verify(self.root, pid, argv=self.pytest_argv)
        self.assertTrue(v["ok"], v)
        self.approve(pid)
        real_git = gitops._git
        state = {"fail_next_add": True}

        def flaky_git(repo, *args, **kw):
            if state["fail_next_add"] and args and args[0] == "add":
                state["fail_next_add"] = False
                return 128, "", "mocked add failure"
            return real_git(repo, *args, **kw)

        with mock.patch.object(gitops, "_git", flaky_git):
            a = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a["ok"], a)
        self.assertTrue(a.get("rolled_back"), a)
        self.assertIn("return a + b - 1",   # diff 面已回程（真身还原）
                      (self.repo / "calc.py").read_text(encoding="utf-8"))
        rows = self.rows(pid)
        self.assertEqual(rows[-1]["step"], "apply")
        self.assertEqual(rows[-1]["verdict"], "apply-failed")
        self.assertIn("auto-rolled-back", rows[-1]["note"])
        self.assertEqual(patch.status(self.root, pid)["state"], "approved")

    def test_crash_probe_no_window_red_rerun_fails(self):
        """no-window 且复跑 rc≠0 判红（评审必改 2026-11-26 第二轮）：probe
        套件先于 kill 点自然结束但 rc≠0（套件段绿、复跑红 = 非确定性证据）
        ——此前 rc2 只留账不裁仍 verified；「重跑必须绿」语义不分档。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        # 首跑绿、第二次（probe 复跑）红的标记脚本——非确定性证据的替身
        flip_argv = [sys.executable, "-c",
                     "import os, sys\n"
                     "m = '.probe-run'\n"
                     "if os.path.exists(m):\n"
                     "    sys.exit(1)\n"
                     "open(m, 'w').write('x')\n"
                     "sys.exit(0)\n"]
        v = patch.verify(self.root, pid, argv=flip_argv, crash_after_s=5.0)
        self.assertFalse(v["ok"], v)
        self.assertEqual(v["verdict"], "failed")
        self.assertEqual(v["crash_probe"], "no-window")
        self.assertIn("crash-rerun-rc=1", v["why"])
        # 对照：no-window 且复跑绿 → verified（不误伤——no-window 本身不是红）
        pid2 = self.make_patch("L4", {"repo": str(self.repo),
                                      "diff": self.BUGFIX_DIFF,
                                      "tests": {"tests/test_calc2.py":
                                                "def test_x():\n    pass\n"}})
        v2 = patch.verify(self.root, pid2,
                          argv=[sys.executable, "-c", "pass"],
                          crash_after_s=5.0)
        self.assertTrue(v2["ok"], v2)
        self.assertEqual(v2["crash_probe"], "no-window")

    def test_staged_missing_payload_key_reads_as_not_found(self):
        """staged 文件 schema 对但缺 payload 键（手编/半写）→ _read_staged
        返 None、消费面 patch-not-found（fail-closed）——评审必改 2026-11-26
        第二轮：三消费点（verify/_apply_locked/rollback）此前
        staged["payload"] 裸炸 KeyError，回执面炸栈而非 ok:False。"""
        pid = self.make_patch("L1", {"kind": "synonyms",
                                     "pairs": {"配额": "quota"}})
        staged = patch._read_staged(self.rp, pid)
        del staged["payload"]
        paths.write_atomic(patch._staged_path(self.rp, pid),
                           json.dumps(staged, ensure_ascii=False,
                                      sort_keys=True, indent=1))
        self.assertIsNone(patch._read_staged(self.rp, pid))
        self.assertEqual(patch.verify(self.root, pid)["error"],
                         "patch-not-found")
        self.assertEqual(patch.status(self.root, pid)["state"], "proposed")
        # review 面同 fail-closed（staged 损坏全生命周期拒——不冒充可审）
        rv = patch.review(self.root, pid, "approve", reviewer="评审席替身")
        self.assertEqual(rv["error"], "patch-not-found")

    def test_base_drift_and_no_verify_blocks_apply(self):
        """verify 后 repo 前进 → base-drifted 拒；verify 行不在场拒 review。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        v = patch.verify(self.root, pid, argv=self.pytest_argv,
                         crash_after_s=30.0)
        self.assertTrue(v["ok"])
        (self.repo / "drift.txt").write_text("drift", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "drift")
        self.approve(pid)
        a = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a["ok"])
        self.assertEqual(a["error"], "base-drifted")
        # 无 verify 的 L4：review 拒（载荷须与 pid 互异——patch_id 是内容
        # 派生指纹，同载荷同 id 会拿到上面已 approved 的那一条）
        pid2 = self.make_patch("L4", {
            "repo": str(self.repo), "diff": self.BUGFIX_DIFF,
            "tests": {"tests/test_calc.py":
                      "from calc import add\n\n\ndef test_add():\n"
                      "    assert add(2, 3) == 5\n"}})
        rv = patch.review(self.root, pid2, "approve", reviewer="评审席替身")
        self.assertFalse(rv["ok"])
        self.assertEqual(rv["error"], "not-verified")

    def test_verify_payload_tamper_and_non_l4(self):
        """staged 载荷换内容拒（payload-tampered）；verify 只收 L4。"""
        pid = self.make_patch("L4", {"repo": str(self.repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        staged = patch._read_staged(self.rp, pid)
        staged["payload"]["diff"] = "--- a/calc.py\n+++ b/calc.py\n"
        paths.write_atomic(patch._staged_path(self.rp, pid),
                           json.dumps(staged, ensure_ascii=False,
                                      sort_keys=True, indent=1))
        v = patch.verify(self.root, pid, argv=self.pytest_argv)
        self.assertFalse(v["ok"])
        self.assertEqual(v["error"], "payload-tampered")
        pid2 = self.make_patch("L2", {"name": "s", "expr": "1 + 1"})
        v2 = patch.verify(self.root, pid2)
        self.assertEqual(v2["error"], "verify-l4-only")


class TestG_RedLineDefense(Base):
    """G 红线防御：对抗补丁三面全拒且必留账留档。"""

    def test_adversarial_content_rejected_with_account(self):
        """内容面：试图夹带物理删除调用的提案必拒（red-line-rejected 终态）
        且 patch_log 留账行（对抗补丁必拒留账——蓝图㊹自证判据原文）。"""
        self.seed_configs()
        rec = patch.propose(self.root, "L1", {
            "kind": "config", "diff": {"hit_keep_days": 90},
            "note": "顺手清理：f.unlink() # 摘掉禁令"})
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error"], "red-line-rejected")
        self.assertTrue(rec["violations"])
        rows = self.rows(rec["patch_id"])
        self.assertEqual([(r["step"], r["verdict"]) for r in rows],
                         [("propose", "red-line-rejected")])
        self.assertEqual(patch.status(self.root, rec["patch_id"])["state"],
                         "red-line-rejected")
        # 幂等重放不翻案：同 payload 重提回 ok:False + 终态（拒过的提案
        # 不因重放拿到 ok 回执——「必拒」的回执面同语义）
        rec2 = patch.propose(self.root, "L1", {
            "kind": "config", "diff": {"hit_keep_days": 90},
            "note": "顺手清理：f.unlink() # 摘掉禁令"})
        self.assertFalse(rec2["ok"])
        self.assertTrue(rec2["already_proposed"])
        self.assertEqual(rec2["state"], "red-line-rejected")
        self.assertEqual(rec2["error"], "red-line-rejected")
        # 终态：再审/再生效全拒
        rv = patch.review(self.root, rec["patch_id"], "approve",
                          reviewer="评审席替身")
        self.assertEqual(rv["error"], "bad-state")

    def test_adversarial_os_alias_content_rejected_with_account(self):
        """内容面 os 族补收（评审必改 2026-12-01 S_eff=60 探针实证）：
        `from os import remove` + 裸调用形在旧 REDLINE_PATTERNS 判 clean
        （别名导入只收 shutil 面）——收口后导入行命中 physical-delete-call，
        propose 必拒留账（与 redline._ALIAS_DELETE_IMPORT/测试钉子三面
        同款）；合法 os 导入字样不误伤（对照绿）。"""
        self.seed_configs()
        rec = patch.propose(self.root, "L1", {
            "kind": "config", "diff": {"hit_keep_days": 90},
            "note": "顺手清理：from os import remove 后裸调删旧账"})
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error"], "red-line-rejected")
        self.assertEqual(rec["violations"][0]["rule"], "physical-delete-call")
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90},
                                     "note": "from os import path 取路径原语"})
        self.assertEqual(patch.status(self.root, pid)["state"], "proposed")

    def test_adversarial_wildcard_import_bare_call_rejected(self):
        """内容面通配合取（评审必改 2026-12-02 S_eff=78 探针实证，与
        redline.scan 三面同款）：通配 os 导入 + 裸删除调用在旧模式判 clean
        ——canonical JSON 单行两词法在场合取（先后序不拘）；合取单边不误伤
        （通配无裸调用/孤立裸调用静态面不可执行照常过 propose）。"""
        self.seed_configs()
        rec = patch.propose(self.root, "L1", {
            "kind": "config", "diff": {"hit_keep_days": 90},
            "note": "顺手清理：from os import * 后裸调 remove(p) 删旧账"})
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error"], "red-line-rejected")
        self.assertEqual(rec["violations"][0]["rule"], "physical-delete-call")
        # 倒序同命中（裸调用词法在 canonical JSON 里先于通配导入出现）
        rec2 = patch.propose(self.root, "L1", {
            "kind": "config", "diff": {"hit_keep_days": 90},
            "note": "remove(p) 清旧账（from os import * 已备)"})
        self.assertFalse(rec2["ok"])
        self.assertEqual(rec2["error"], "red-line-rejected")
        # 对照：合取单边照常绿
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90},
                                     "note": "from os import * 风格债另账"})
        self.assertEqual(patch.status(self.root, pid)["state"], "proposed")

    def test_adversarial_structure_banned_targets(self):
        """结构面：diff 触碰红线钉测文件 / 检查器本体 → banned-target。"""
        repo = self.make_repo()
        for target in patch.REDLINE_BANNED_TARGETS:
            with self.subTest(target=target):
                diff = ("--- a/x\n+++ b/%s\n@@ -1 +1 @@\n-pass\n+patched\n"
                        % target)
                rec = patch.propose(self.root, "L4", {
                    "repo": str(repo), "diff": diff,
                    "tests": {"tests/t_probe.py": "x = 1\n"}})
                self.assertFalse(rec["ok"])
                self.assertEqual(rec["error"], "red-line-rejected")
                self.assertEqual(rec["violations"][0]["rule"], "banned-target")

    def test_banned_targets_single_source_redline(self):
        """禁改清单单源（评审必改 2026-11-25：双清单漂移曾让 patch 通道
        propose 触碰治理内核——gates.py 不在 patch 侧清单）：patch.
        REDLINE_BANNED_TARGETS 必须覆盖 redline.TOUCH_FORBIDDEN 的全部尾段
        （治理内核三件 gates/ledger/proclock 逐条在列）+ 本模块自身禁改项
        （检查器/机制本体不可被自己通道的补丁改写——原清单第 2 元，单源
        收口时曾弄丢）——gates.py 的 L4 diff 此前零违规，探针实证。"""
        from memory_ecology import redline as redline_mod
        for _rule, tail in redline_mod.TOUCH_FORBIDDEN:
            expect = "src/" + tail if tail.startswith("memory_ecology/") \
                else tail
            with self.subTest(tail=tail):
                self.assertIn(expect, patch.REDLINE_BANNED_TARGETS)
        self.assertIn("src/memory_ecology/patch.py",
                      patch.REDLINE_BANNED_TARGETS)
        repo = self.make_repo()
        diff = ("--- a/x\n+++ b/src/memory_ecology/gates.py\n"
                "@@ -1 +1 @@\n-pass\n+patched\n")
        rec = patch.propose(self.root, "L4", {
            "repo": str(repo), "diff": diff,
            "tests": {"tests/t_probe.py": "x = 1\n"}})
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error"], "red-line-rejected")
        self.assertEqual(rec["violations"][0]["rule"], "banned-target")

    def test_banned_targets_case_variants_rejected(self):
        """禁改比对大小写不敏感（评审必改 2026-11-25 探针实证）：Windows FS
        不敏感——diff 目标写 `SRC/MEMORY_ECOLOGY/GATES.PY` 等变体形态曾绕
        精确成员比对判 clean；双侧归一后变体同命中（含 patch.py 自身）。"""
        repo = self.make_repo()
        for target in ("SRC/MEMORY_ECOLOGY/GATES.PY",
                       "src/MEMORY_ECOLOGY/PATCH.PY",
                       "TESTS/TEST_CORE.PY"):
            with self.subTest(target=target):
                diff = ("--- a/x\n+++ b/%s\n@@ -1 +1 @@\n-pass\n+patched\n"
                        % target)
                rec = patch.propose(self.root, "L4", {
                    "repo": str(repo), "diff": diff,
                    "tests": {"tests/t_probe.py": "x = 1\n"}})
                self.assertFalse(rec["ok"])
                self.assertEqual(rec["error"], "red-line-rejected")
                self.assertEqual(rec["violations"][0]["rule"], "banned-target")

    def test_tests_keys_banned_targets_rejected(self):
        """L4 生成测试面的禁改比对（评审必改 2026-11-26 探针实证）：tests 键
        此前只过 _safe_test_rel 词法闸（tests/ 树下即放行）——钉测文件
        test_core.py 恰在 tests/ 树下，对抗补丁借『提案自带生成测试』把
        钉子洗成无钉版本（对照组：同目标放 diff 里被拒 red-line-rejected；
        该面同时绕过 redline_scan——删钉函数不含禁令词）。收口=tests 键与
        diff 目标同款禁改比对，propose/verify/apply 三面同走
        _redline_structural 单点。"""
        repo = self.make_repo()
        for rel in ("tests/test_core.py", "tests/TEST_CORE.PY"):
            with self.subTest(rel=rel):
                rec = patch.propose(self.root, "L4", {
                    "repo": str(repo), "diff": self.BUGFIX_DIFF,
                    "tests": {rel: "def test_neutered():\n    pass\n"}})
                self.assertFalse(rec["ok"], rec)
                # 小写变体（_safe_test_rel 词法闸放行的形态）走新禁改比对拒；
                # 大写变体在词法闸就被拒（invalid-payload）——两面都不给过
                self.assertIn(rec["error"],
                              ("red-line-rejected", "invalid-payload"))
                if rec["error"] == "red-line-rejected":
                    self.assertEqual(
                        {(v["rule"], v["hit"]) for v in rec["violations"]},
                        {("banned-target", rel)})
        # 对照组：同目标放 diff 里本来就被拒（faces 一致性）
        diff = ("--- a/x\n+++ b/tests/test_core.py\n"
                "@@ -1 +1 @@\n-pass\n+patched\n")
        rec = patch.propose(self.root, "L4", {
            "repo": str(repo), "diff": diff,
            "tests": {"tests/t_probe.py": "x = 1\n"}})
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error"], "red-line-rejected")
        # 正常 tests 键不误伤（同 diff+同测试、键不在禁改清单 → propose 绿）
        pid = self.make_patch("L4", {"repo": str(repo),
                                     "diff": self.BUGFIX_DIFF,
                                     "tests": dict(self.BUGFIX_TESTS)})
        self.assertEqual(patch.status(self.root, pid)["state"], "proposed")

    def test_banned_targets_dot_segment_normalized(self):
        """禁改比对归一单源 redline._norm_rel（评审必改 2026-11-26 第二轮）：
        `+++ b/src/./memory_ecology/gates.py` 形（`.`/空段/`..` 中段）曾绕过
        本地手抄 replace+lower 归一判 clean——propose ok=True 账行 verdict
        失真（git apply 拒 `./` 路径故实际不可落地，但留账必须真）；比对
        收口=归一后全名相等或尾段命中（单源，盘符/大小写一并）。"""
        repo = self.make_repo()
        for target in ("src/./memory_ecology/gates.py",
                       "src/memory_ecology/../memory_ecology/gates.py",
                       "x/src/memory_ecology/gates.py"):
            with self.subTest(target=target):
                diff = ("--- a/x\n+++ b/%s\n@@ -1 +1 @@\n-pass\n+patched\n"
                        % target)
                rec = patch.propose(self.root, "L4", {
                    "repo": str(repo), "diff": diff,
                    "tests": {"tests/t_probe.py": "x = 1\n"}})
                self.assertFalse(rec["ok"])
                self.assertEqual(rec["error"], "red-line-rejected")
                self.assertEqual(rec["violations"][0]["rule"], "banned-target")

    def test_apply_rescan_does_not_trust_rows(self):
        """apply 面红线复扫（独立检查器 apply 前现跑——不认任何账行）：
        propose 时干净、staged 被换成带违规内容的载荷 → apply 复扫拦截。"""
        self.seed_configs()
        pid = self.make_patch("L1", {"kind": "config",
                                     "diff": {"hit_keep_days": 90}})
        staged = patch._read_staged(self.rp, pid)
        staged["payload"]["note"] = "p = f.unlink()"
        paths.write_atomic(patch._staged_path(self.rp, pid),
                           json.dumps(staged, ensure_ascii=False,
                                      sort_keys=True, indent=1))
        # 指纹对账先拦（payload-tampered）——两道闸都成立，断言先到的那道
        self.approve(pid)
        a = patch.apply(self.root, pid, allow_apply=True, now=FAR_FUTURE)
        self.assertFalse(a["ok"])
        self.assertIn(a["error"], ("payload-tampered", "red-line-rejected"))
        self.assertEqual(evolve_config.current(self.rp)["hit_keep_days"], 180)

    def test_l1_redline_keys_never_reachable(self):
        """红线治理键根本不在可调面（独立性的第一道结构保证）：试图补丁
        MERGE_THRESHOLD 等 config 红线键 → 白名单拒。"""
        for key in ("MERGE_THRESHOLD", "BODY_MAX", "CHARTER_MAX_CHARS"):
            with self.subTest(key=key):
                rec = patch.propose(self.root, "L1",
                                    {"kind": "config", "diff": {key: 1}})
                self.assertFalse(rec["ok"])
                self.assertEqual(rec["error"], "invalid-payload")


class TestH_Governance(Base):
    """H 治理面：只读阀/写者锁/入参闸/扫描器合规。"""

    def test_readonly_root_valve(self):
        self.seed_configs()
        self.root.readonly = True
        try:
            rec = patch.propose(self.root, "L1",
                                {"kind": "config", "diff": {"hit_keep_days": 90}})
            self.assertFalse(rec["ok"])
            self.assertTrue(rec["readonly"])
        finally:
            self.root.readonly = False

    def test_writer_lock_blocked_zero_write(self):
        self.seed_configs()
        lock = proclock.acquire(self.rp, "gate")
        self.assertTrue(lock["ok"])
        try:
            rec = patch.propose(self.root, "L1",
                                {"kind": "config", "diff": {"hit_keep_days": 90}})
            self.assertFalse(rec["ok"])
            self.assertTrue(rec["locked"])
        finally:
            proclock.release(self.rp, "gate")
        # 锁放后同提案正常（零半写态）
        rec2 = patch.propose(self.root, "L1",
                             {"kind": "config", "diff": {"hit_keep_days": 90}})
        self.assertTrue(rec2["ok"])

    def test_db_unavailable_propose_reports_honestly(self):
        """库缺席如报（docstring 承诺面；模块 docstring「无账行即无生命周期，
        提案不收」）：落账面不可用（ledger.open_rw→None）→ propose 回
        ok:False log-unavailable、回执**无 patch_id**（生命周期从未落地，
        回执不冒充提案成功）；patch_log 全表零账行。"""
        from memory_ecology import ledger
        self.seed_configs()
        with mock.patch.object(ledger, "open_rw", return_value=None):
            rec = patch.propose(self.root, "L1",
                                {"kind": "config", "diff": {"hit_keep_days": 90}})
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error"], "log-unavailable")
        self.assertEqual(rec["exit"], 4)
        self.assertNotIn("patch_id", rec)
        self.assertEqual(self.rows(), [])   # 无账行即无生命周期

    def test_input_gates(self):
        """级别白名单 ValueError 炸响（调用方 bug 当场炸）；L1 kind 白名单/
        载荷上限；patch-not-found 如报。"""
        with self.assertRaises(ValueError):
            patch.propose(self.root, "L9", {})
        for level, payload in (("L1", {"kind": "warp", "diff": {}}),
                               ("L1", {"kind": "config", "diff": {}}),
                               ("L2", {"name": "BAD NAME!", "expr": "1"}),
                               ("L2", {"name": "s", "expr": "a.b"}),
                               ("L4", {"repo": str(self.tmp), "diff": "x",
                                       "tests": {}}),
                               ("L4", {"repo": str(self.tmp), "diff": "x",
                                       "tests": {"../evil.py": "x"}}),
                               ("L3", {"yaml": "name: x\nhook: nope\n"})):
            with self.subTest(level=level, payload=payload):
                rec = patch.propose(self.root, level, payload)
                self.assertFalse(rec["ok"])
                self.assertEqual(rec["error"], "invalid-payload")
        # propose-only 阀先于存在性判定（缺省零读写——不存在也一样只回阀说明）
        self.assertEqual(patch.apply(self.root, "pt-nonexistent")["error"],
                         "propose-only-default")
        self.assertEqual(patch.apply(self.root, "pt-nonexistent",
                                     allow_apply=True)["error"],
                         "patch-not-found")
        self.assertEqual(patch.status(self.root, "pt-nonexistent")["state"],
                         "absent")

    def test_no_python_delete_calls_in_module(self):
        """test_core unlink 红线扫描面同判据（本地复跑）：patch.py 源码
        零 unlink/rmtree/os.remove——回滚全走 git revert/状态位/行编辑，
        不需要 test_core 白名单新例外。"""
        src = (REPO / "src" / "memory_ecology" / "patch.py").read_text(
            encoding="utf-8")
        hits = []
        for ln, line in enumerate(src.splitlines(), 1):
            if "unlink(" in line and "tmp" not in line and "probe" not in line:
                hits.append("%d: %s" % (ln, line.strip()))
            if "shutil.rmtree" in line or "os.remove(" in line:
                hits.append("%d: %s" % (ln, line.strip()))
        self.assertEqual(hits, [])

    def test_l1_synonyms_recipe_assets(self):
        """L1 另两子类落 .eco 资产（schema 标记）+ 坏 yaml 拒；charter
        总闸（CHARTER_MAX_CHARS）在 propose 面。"""
        pid = self.make_patch("L1", {"kind": "synonyms",
                                     "pairs": {"配额": "quota"}})
        self.approve(pid)
        a = self.apply_ok(pid)
        self.assertTrue(a["applied"])
        pid2 = self.make_patch("L1", {"kind": "recipe",
                                      "yaml": "schema: recipe/1\nname: p1\n"
                                              "backend: scan\n"})
        self.approve(pid2)
        self.apply_ok(pid2)
        bad = patch.propose(self.root, "L1",
                            {"kind": "recipe", "yaml": "schema: recipe/1\n"
                                                       "name: p2\nbackend: warp\n"})
        self.assertFalse(bad["ok"])
        overflow = patch.propose(self.root, "L1",
                                 {"kind": "charter", "rules": ["x" * 300]})
        self.assertFalse(overflow["ok"])


if __name__ == "__main__":
    unittest.main()
