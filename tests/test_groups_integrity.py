#!/usr/bin/env python3
"""run_tests.py GROUPS 引用面 × git 索引对账钉（2026-12-01 评审必改①建议项，
防再漏钉面，S18-a「契约测试必须入组」同批入库）。

背景（同型债三代实录）：机制文件/判据面「注册先行、入库滞后」滞留 ?? 态时，
注册组在 fresh-clone 树必走 run_tests.py:689-693 文件缺失→env_missing→
:768 all_green=False——test_metrics.py 先例（965de9b 前夜 clone 探针实证红
「❌ 文件不存在」）；此前对账只能靠评审 clone 探针事后发现（且人扫曾漏数：
8 实为 13）。本钉把对账前移进门：GROUPS 注册组引用的 tests/*.py 未入 git
索引即红，注册面与入库面的同步纪律从此可执行。

口径：
  · 对账基准 = git ls-files（索引）——worktree 与提交点树/fresh clone 共用
    同一判据；批次内 staged 未提交也算已入库（归属批次收口自验不误伤，
    提交点树重放与 clone 探针按同钉复验）。
  · 跨仓注册组（M8-G3 起）：D 索引查不到时换 companion 仓索引对账——
    「入库」对跨仓引用指 companion 侧落库；两仓索引都不在才算缺（门里
    挂着覆盖不到的组是假覆盖）。v3.5.0-pre 起 gui-logs/gui-views/gui-perf
    判据面树内化（integrations/ 随发布树入库），D 索引一查即中，本兜底
    机制保留给未来跨仓组。
  · 引用面提取 = run_tests.py 源文本全字面 ``test_*.py``（含 docstring 引用
    ——文档点名的判据面同样必须入库；宽配无害，只增对账项）。
  · 非空拦截：引用面 <60 个即红（提取面失效——正则/源形态变更——时
    fail-loud，不许空转放行；2026-12-01 树实测 64 个唯一引用名）。

运行：python tests/test_groups_integrity.py
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
RUN_TESTS = REPO / "run_tests.py"

# 跨仓注册组的锚（companion 真源仓根）：从 run_tests.py 本体导入 COMPANION
# 常量——单源，钉子不复写第二份路径字面量（run_tests.py 顶层只建常量与
# GROUPS，import 无副作用）。
_spec = importlib.util.spec_from_file_location("_run_tests_gate", RUN_TESTS)
_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gate)
COMPANION = _gate.COMPANION


class TestGroupsIntegrity(unittest.TestCase):
    """GROUPS 注册面 × git 索引对账：注册组引用的判据面必须入库。"""

    def test_every_registered_test_file_is_tracked(self):
        # git 可得性先行（fail-fast 同 harness_judge.commit_probe 口径）：对账
        # 判据就是 git 索引，git 不可得时给显式红因，不许落成混淆性的
        # 「全体缺失」名单。
        probe = subprocess.run(["git", "rev-parse", "--git-dir"],
                               cwd=REPO, capture_output=True)
        if probe.returncode != 0:
            self.fail("git 不可得（%s 下无仓库？rc=%d）——索引对账判据失守，"
                      "fail-fast 不放行" % (REPO, probe.returncode))
        refs = sorted(set(re.findall(r"test_[a-z0-9_]+\.py",
                                     RUN_TESTS.read_text(encoding="utf-8"))))
        # 非空拦截：引用面显著缩水=提取失效，fail-loud 不空转。
        self.assertGreaterEqual(
            len(refs), 60,
            "run_tests.py 的 test_*.py 引用面只提取到 %d 个（防空转下限 60）"
            "——提取面失效，别静默放行" % len(refs))
        missing = []
        for name in refs:
            rel = "tests/%s" % name
            if subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                              cwd=REPO, capture_output=True).returncode == 0:
                continue
            # 跨仓注册组（M8-G3）：引用锚在 COMPANION，「入库」指 companion
            # 侧索引——D 索引查不到先换仓对账，两仓都不在才算缺。
            if subprocess.run(["git", "-C", str(COMPANION), "ls-files",
                               "--error-unmatch", rel],
                              cwd=REPO, capture_output=True).returncode == 0:
                continue
            missing.append(name)
        self.assertEqual(
            missing, [],
            "GROUPS 注册组引用的判据面未入库（?? 态）：\n  %s\n——fresh-clone"
            " 树这些组必走 run_tests.py:689-693 env_missing（test_metrics.py"
            " 先例）；注册与入库同批，归属批次收口。"
            % "\n  ".join(missing))

    def test_every_registered_script_file_is_tracked(self):
        # 提取面扩到 GROUPS 注册组引用的**非 tests 脚本**（2026-12-01 评审必改
        # ①：quickstart_check/build_zipapp 两组已注册而其 tools/*.py 滞留 ??
        # ——同型债在 tools 面的活体漏网，本钉第一版提取面只有 test_*.py 拦
        # 不住）。提取 = run_tests.py 源文本全字面 ``REPO / "目录" / "文件"``
        # 三段式（GROUPS 条目与 docstring 引用同形，宽配无害只增对账项）；
        # tests/ 目录归上一钉管，此处只对账其余目录（tools/evals/plugin）。
        probe = subprocess.run(["git", "rev-parse", "--git-dir"],
                               cwd=REPO, capture_output=True)
        if probe.returncode != 0:
            self.fail("git 不可得（%s 下无仓库？rc=%d）——索引对账判据失守，"
                      "fail-fast 不放行" % (REPO, probe.returncode))
        pairs = sorted(set(re.findall(
            r'REPO / "([a-z_0-9]+)" / "([A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:py|mjs))"',
            RUN_TESTS.read_text(encoding="utf-8"))))
        # 非空拦截（同上一钉同法）：脚本引用面缩水=提取失效，fail-loud。
        # 下限=当前实数快照（2026-12-01 评审必改③：原下限 6 少 1 个引用仍不
        # 红，偏松）——注册组增删本钉同步翻红，正是钉子目的；合法扩缩面时
        # 随批更新这个数并落 CHANGELOG。
        script_refs = [(d, n) for d, n in pairs if d != "tests"]
        self.assertGreaterEqual(
            len(script_refs), 7,
            "run_tests.py 的非 tests 脚本引用面只提取到 %d 个（实数快照下限"
            " 7）——提取失效或注册脚本面缩水，别静默放行" % len(script_refs))
        missing = []
        for d, name in script_refs:
            rel = "%s/%s" % (d, name)
            if subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                              cwd=REPO, capture_output=True).returncode != 0:
                missing.append(rel)
        self.assertEqual(
            missing, [],
            "GROUPS 注册组引用的脚本面未入库（?? 态）：\n  %s\n——fresh-clone"
            " 树这些组必走 run_tests.py:689-693 env_missing（quickstart-check/"
            "build-zipapp 先例）；注册与入库同批，归属批次收口。"
            % "\n  ".join(missing))


if __name__ == "__main__":
    unittest.main(verbosity=2)
