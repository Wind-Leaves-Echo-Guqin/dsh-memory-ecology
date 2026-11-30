"""工具面判据测试（M4-G2-3，上限表㉟「工具面 ≤15」）。

计数口径（与 cli 模块 docstring / `--help` epilog 同一份披露）：agent/宿主
工具面 = `cli.TOOL_SURFACE`（15 个主工具）；治理/运维通道 `cli.OPS_FACE`
（四道门/一次性迁移/备份归档/建根/圈配置写入等宿主侧命令）与兼容面
`cli._COMPAT_FACE`（旧名/别名）**不计数**——仍可调用、`--help` 如实披露，
只是不是记忆工具。对照 agentmemory 54 tools 同力面小 3.6×（54/15）。

两条验收判据（评审口径）都在本文件：
  · 工具面计数断言 ≤15，外加「面不悄悄长大」的全集守恒（parser choices /
    _DISPATCH / serve 白名单与三张面表互钉）；
  · 帮助文本 golden（`--help` 全文逐字节钉住，版本号归一）。COLUMNS 显式
    固定：epilog 走 RawDescriptionHelpFormatter 原文渲染不随宽回流，但
    argparse 3.13 会把子命令表按列宽折行——宽度必须钉死 golden 才稳。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import cli, serve  # noqa: E402

# golden 基线：COLUMNS=100（formatter 宽 98）下 `build_parser().format_help()`
# 的逐字节输出，版本号归一为 v<VER>（八处对齐自检会随版本史 bump，不算漂移）。
_GOLDEN_HELP = """\
usage: eco [-h] [--root ROOT] [--subject SUBJECT] [--version] TOOL ...

记忆生态核心 CLI（v<VER>）

positional arguments:
  TOOL                  子命令（工具面/运维面/兼容面三段披露见下）
    init                建根（幂等）
    deposit             投一条候选
    reconcile           门①：候选 → detail
    gate                跑某一门（1|2|3|4|all）
    catalog             目录载荷
    load                读正文
    search              词面检索
    circles             列圈
    route               cwd → 圈
    l1                  L1 常驻段（MEMORY.md/USER.md）载荷与注入文本
    charter             主圈物理法则段（前缀字节稳定层）
    inject              注入两通道组装（稳定前缀+append-only 尾段，四档披露+预算路由器）
    circle-attach       挂载圈（校验 fail-closed + 落账 + 返回圈目录）
    circle-detach       分离圈（落账）
    circles-stats       跨圈命中聚合（驯化/桥接数据源）
    materialize         物化目录到 .eco/catalog/
    stats               统计
    health              健康快照（GUI/G2 用）
    version             版本八处对齐自检
    prune               账本/备份归档（不做物理删除记忆）
    bring-back          把休眠/归档的条目恢复成 active（回目录）
    memory-trace (memory_trace)
                        条目来龙去脉（rel 图谱系：R9 §3.2 memory_trace）
    handoff             跨会话交接协议（contract/prepare/ack/outcome 四步 claim-once + report/pending
                        只读投影；M4 · ㉟）
    circles-write       写圈配置（GUI G4 通道）
    pack                记忆包（mount/integrate）
    migrate-ledger      R4 一次性迁移：旧账事件表逐行搬入 ledger_events（chain 重建+事件数守恒断言）
    backup              全根快照到 .eco/backups/<stamp>/（--drill 跑恢复演练）
    restore             从快照整根恢复（写前五道预检 fail-closed，幂等收敛）
    chain-verify        哈希链审计账读侧验证（篡改必红；exit 4 = 链不连续）
    wal-replay          WAL 意图账重启对账（在途意图补执行；errors 在场 exit 4）
    skills              技能蒸馏闭环（distill/list/recall/review 四步；M7 · ⑬）
    attach              附件摄取（sha256 内容寻址+六模态统一管线+caption 入 FTS5 索引+门① provenance=attach；M7 · ⑫）
    models              模型管理器（pull/verify/status 三动作；M7 · ㉛）
    review              记忆编辑与人审（propose/inbox/decide 三步；M8 · ⑲：expected_version CAS+terminal
                        states+高危强制人审+延迟选项）

options:
  -h, --help            show this help message and exit
  --root ROOT           数据根（默认：MEMORY_ECOLOGY_ROOT > ~/.dsh/memory-eco-root > 布局派生）
  --subject SUBJECT     调用主体身份（per-root ACL 的 subject，⑮；全局旗标，置于子命令之前）：ACL 在场时按 deny 优先/默认拒绝评估；不带 =
                        匿名（显式声明模式下默认拒绝。子命令既有 --role 同口径回退）
  --version             show program's version number and exit

工具面（15 个 · 上限表㉟「工具面 ≤15」；agentmemory 54 tools 同力面小 3.6×；详情 `eco <cmd> --help`）：
  deposit search catalog load inject
  l1 charter circles circles-stats route
  handoff memory-trace stats health version

运维/治理面（宿主侧治理命令，不在工具面计数口径，调用方式不变）：
  init reconcile gate materialize prune
  bring-back circles-write pack migrate-ledger backup
  restore chain-verify wal-replay skills attach
  models review

兼容面（旧名/别名，行为同原命令，不另计）：
  circle-attach circle-detach memory_trace
"""


def _help_text() -> str:
    """COLUMNS 钉在 100 的 --help 全文，版本号归一（golden 口径见文件头）。"""
    old = os.environ.get("COLUMNS")
    os.environ["COLUMNS"] = "100"
    try:
        text = cli.build_parser().format_help()
    finally:
        if old is None:
            del os.environ["COLUMNS"]
        else:
            os.environ["COLUMNS"] = old
    return re.sub(r"v\d+(?:\.\d+)*", "v<VER>", text, count=1)


class TestToolSurface(unittest.TestCase):
    """工具面计数与口径披露（上限表㉟：≤15，同力面小 3.6×）。"""

    def test_tool_surface_le_15(self):
        """核心判据：主工具数 ≤15；54/15=3.6× 的同力面算术不虚标。"""
        self.assertLessEqual(len(cli.TOOL_SURFACE), 15)
        self.assertGreaterEqual(54 / len(cli.TOOL_SURFACE), 3.6)

    def test_surface_matches_parser_and_dispatch(self):
        """三张面表与 parser choices / _DISPATCH 全集互钉——面不悄悄长大。"""
        parser = cli.build_parser()
        sub = next(a for a in parser._actions
                   if isinstance(a, argparse._SubParsersAction))
        names = set(sub.choices)
        self.assertEqual(names,
                         set(cli.TOOL_SURFACE) | set(cli.OPS_FACE)
                         | set(cli._COMPAT_FACE))
        # dispatch 与 parser 同源（memory_trace 旧名别名两键都登记的纪律）
        self.assertEqual(set(cli._DISPATCH), names)

    def test_faces_disjoint(self):
        """工具面与运维/兼容面零交集：口径披露不靠两可归类撑数。"""
        self.assertFalse(set(cli.TOOL_SURFACE) & set(cli.OPS_FACE))
        self.assertFalse(set(cli.TOOL_SURFACE) & set(cli._COMPAT_FACE))

    def test_serve_whitelist_within_tool_surface(self):
        """serve 网络面是工具面的子集（口径不漂：网络白名单不再独立记一套）。"""
        self.assertLessEqual(set(serve._METHOD_WHITELIST), set(cli.TOOL_SURFACE))

    def test_help_golden(self):
        """帮助文本 golden：三段披露（工具面/运维面/兼容面）逐字节钉住。"""
        self.assertEqual(_help_text(), _GOLDEN_HELP)


class TestHandoffTool(unittest.TestCase):
    """handoff 工具面接线（机制单源 handoff.py，这里只钉 CLI 出口的形状）。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root_path = tmp.name
        rc, _ = self._run(["init"])
        self.assertEqual(rc, 0)

    def _run(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["--root", self.root_path] + argv)
        lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
        return rc, (json.loads(lines[-1]) if lines else None)

    def test_full_chain_then_claim_once(self):
        """四步走通；第二个 ack 被库层唯一索引拒收 → exit 5 claim-once。"""
        for act, extra in (("contract", ["--text", "交接边界", "--note", "立契"]),
                           ("prepare", []),
                           ("ack", [])):
            rc, out = self._run(["handoff", act, "--task", "T1",
                                 "--session", "A" if act == "contract" else "B",
                                 *extra])
            self.assertEqual((rc, out["ok"]), (0, True), out)
            self.assertEqual(out["action"], act)
        rc, out = self._run(["handoff", "pending"])
        self.assertEqual((rc, out["ok"], out["count"]), (0, True, 0))
        # claim-once：ack 已落，第二次领走落不了账（exit 5，非 internal）
        rc, out = self._run(["handoff", "ack", "--task", "T1", "--session", "B"])
        self.assertEqual(rc, 5)
        self.assertEqual(out["ok"], False)
        self.assertEqual(out["error"], "handoff-rejected")
        rc, out = self._run(["handoff", "outcome", "--task", "T1",
                             "--session", "B", "--result", "completed",
                             "--note", "收口"])
        self.assertEqual((rc, out["ok"], out["step"]), (0, True, "outcome"))
        rc, out = self._run(["handoff", "report", "--task", "T1"])
        self.assertEqual((rc, out["ok"], out["count"]), (0, True, 1))
        self.assertEqual(out["tasks"][0]["status"], "closed")
        self.assertEqual(out["tasks"][0]["result"], "completed")

    def test_skip_step_rejected(self):
        """跳步（无 prepare 直接 ack）→ exit 5，协议顺序不静默放行。"""
        self._run(["handoff", "contract", "--task", "T2", "--session", "A"])
        rc, out = self._run(["handoff", "ack", "--task", "T2", "--session", "B"])
        self.assertEqual(rc, 5)
        self.assertEqual(out["error"], "handoff-rejected")


if __name__ == "__main__":
    unittest.main()
