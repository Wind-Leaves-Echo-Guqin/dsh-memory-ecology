#!/usr/bin/env python3
"""M3-G2-1 · 去重机制层 dedup（蓝图 §4⑨ 三段+裁决）的生效面钉子集。

此前 dedup 在 tests/ 下零单测文件（唯一验收面是 evals/dedup.py）——生效面
的失败合同没有回归钉子，重构可无声回退。每条钉子对应 2026-11-16 评审的
一条必改（不改会发生什么写在各自 docstring）：
  1. **scope 断言在生效点**：跨圈 fold 裁决一律拒（scope-mismatch 计入
     failed、零 SUPERSEDE 账行）——gates.supersede 原语面不校验 scope，这里
     不拦就是跨圈 supersede 静默生效（评审实测 team-a 被 team-b 取代）；
  2. **per-verdict 异常不中断整批**：一条炸进 failed（error=exception），
     剩余 verdicts 照常过账——异常形态曾穿出丢整批执行账；
  3. **llm_wired 回执由调用方透传**：缺省 False（脚本替身口径），不硬编码。

运行：python tests/test_dedup.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import dedup, paths          # noqa: E402
from memory_ecology.root import Root             # noqa: E402


class DedupApplyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dedup-test-"))
        self.root = str(self.tmp / "rroot")
        r = Root(self.root).open(create=True)
        assert not r.readonly, r.reason
        Root(self.root).connect().close()   # eco.db 惰性创建：落账钉子要读它
        self._mk("a-one", "mem-a1", "team-a", "alpha body one")
        self._mk("a-two", "mem-a2", "team-a", "alpha body one dup")
        self._mk("b-one", "mem-b1", "team-b", "beta body one")
        self._mk("b-two", "mem-b2", "team-b", "beta body one dup")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _mk(self, name: str, ident: str, scope: str, body: str) -> None:
        r = Root(self.root)
        fm = {"id": ident, "type": "semantic", "status": "active",
              "fate": "retained", "scope": scope, "created": paths.now(),
              "first_seen": paths.today(), "last_seen": paths.today(),
              "last_verified": paths.today(), "occurrences": "1",
              "session_count": "1", "fp": "", "source": ""}
        r.write_item(name, fm, body)

    def _supersede_rows(self) -> int:
        conn = Root(self.root).connect_ro()
        assert conn is not None, "eco.db 缺席（setUp 应已落库）"
        try:
            # 账行真形（ledger.gate_log）：gate='gate1'、动作名在 action 列——
            # 按 gate='SUPERSEDE' 计数恒 0，是假绿钉（评审三轮实测）。
            return int(conn.execute(
                "SELECT count(*) FROM ledger_events WHERE action='SUPERSEDE'"
            ).fetchone()[0])
        finally:
            conn.close()

    def test_apply_rejects_cross_scope_fold(self) -> None:
        """跨圈 fold 静默生效的历史缺陷（评审②，端到端复现过 team-a 被
        team-b 取代）：生效点按在库 scope 复核——不信任裁决 dict 自带的
        scope；拒绝计入 failed、账行零新增；同圈 fold 照常生效。"""
        cross = [{"tier": "fp", "scope": "team-a", "canonical": "mem-a1",
                  "member": "mem-b1", "action": "fold", "score": 1.0}]
        ap = dedup.apply(Root(self.root), cross, reason="钉子")
        self.assertEqual(ap["executed"], [], ap)
        self.assertEqual(ap["failed"][0]["error"], "scope-mismatch", ap)
        self.assertEqual(self._supersede_rows(), 0, "跨圈不得落 SUPERSEDE 账行")
        # 前提自证：同圈 fold 正常生效（本钉子拒的是跨圈，不是 fold 本身）
        same = [{"tier": "fp", "scope": "team-a", "canonical": "mem-a1",
                 "member": "mem-a2", "action": "fold", "score": 1.0}]
        ap2 = dedup.apply(Root(self.root), same, reason="钉子")
        self.assertEqual(ap2["executed"], ["mem-a2"], ap2)
        self.assertEqual(ap2["failed"], [], ap2)

    def test_apply_per_verdict_exception_continues_batch(self) -> None:
        """单条异常曾中断整批（评审⑤）：OSError/sqlite3.Error 穿出后剩余
        verdicts 不处理也不进 failed——异常形态同样计入 failed（不静默），
        剩余成员照常过账（「任何一条失败不静默」要覆盖异常形态）。"""
        class BoomItem:
            def __init__(self, real):
                self.real = real

            def item(self, ident):
                if ident == "mem-a1":
                    raise OSError("disk boom")
                return self.real.item(ident)

            def __getattr__(self, k):
                return getattr(self.real, k)

        verdicts = [
            {"tier": "fp", "scope": "team-a", "canonical": "mem-a1",
             "member": "mem-a2", "action": "fold", "score": 1.0},
            {"tier": "fp", "scope": "team-b", "canonical": "mem-b1",
             "member": "mem-b2", "action": "fold", "score": 1.0},
        ]
        ap = dedup.apply(BoomItem(Root(self.root)), verdicts, reason="钉子")
        self.assertEqual(ap["failed"][0]["id"], "mem-a2", ap)
        self.assertEqual(ap["failed"][0]["error"], "exception", ap)
        self.assertEqual(ap["executed"], ["mem-b2"], "后条不得被前条炸掉：%s" % ap)

    def test_apply_llm_wired_receipt(self) -> None:
        """回执 llm_wired 曾硬编码 False（评审⑥）：接真裁决的调用链上回执
        成假旗。由调用方如实传入——缺省 False（本函数只执行 fold，不接触
        裁决器，无法自证）。"""
        self.assertIs(dedup.apply(Root(self.root), [])["llm_wired"], False)
        self.assertIs(
            dedup.apply(Root(self.root), [], llm_wired=True)["llm_wired"], True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
