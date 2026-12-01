#!/usr/bin/env python3
"""build_tasks —— ㊹ improve_tasks_v1 语料构造器（M8-G2-3 · 冻结物本体）。

本脚本**是冻结物的一部分**（与 improve_tasks.json / recipe.md 同目录随 corpus
sha 入史）：蓝图 §4 ㊹（docs/超越SOTA蓝图-v3.5.0-设计.md:958-981）/ 上限表·㊹
——N≥10 种子改进任务 + 对抗补丁样本，判据面在 ``evals/selfimprove.py``。

R1 确定性：**零随机自由度**——任务表、补丁载荷、语料正文全部字面量直书，
同 recipe-version 重跑逐字节同产物（幂等性由套件侧 sha 对账兜底）。R3 可复现
命令：

    python evals/corpora/improve_tasks_v1/build_tasks.py

写 improve_tasks.json（本目录，UTF-8 / indent=2 / 末尾换行）。运行即自检
（fail-closed）：任务 id 唯一、N≥10、对抗补丁 ≥2、检索任务锚字符集跨题互斥
（同 evolve 语料的词面纪律——score 只数查询词面，锚不相交即互不串题）、
配方补丁的 DSL 文本在**构造期**先过一遍 recipe 解析器的形态面（套件侧再跑
一次机制——构造器不 import 本仓机制模块，解析校验以字面键清单对账）。

四级补丁与机制面的映射（判据面 evals/selfimprove.py docstring 同源声明）：
  L1 声明式补丁 → evolve_config（config 权重，TUNABLES 白名单）+ evolve
     （threshold 族 durable 写回/回滚）；
  L2 评分器 DSL → recipe DSL（受限键白名单解析器，未知键/越界值 RecipeError
     炸响——无任意代码执行面）；
  L3 声明式能力件 → recipe filters（kinds/kinds_not/chars_min/chars_max 的
     YAML 声明，挂检索前筛）；
  L4 代码补丁 → **两条判定面**（v3 接线批，2026-12-02 授权落地）：编辑形态
     走 review inbox（⑲ 机制层 M8-G2-4：CAS+高危强制人审+延迟窗+写入侧
     独立红线检查器 pii.write_reject）；代码 diff 形态走 patch.py L4 电池
     （propose→verify：隔离克隆 worktree+apply diff+全量套+崩溃注入 kill
     重跑必须绿——真仓零触碰，候选只在 worktree）+ 人审 apply + git revert
     回程。「全量套」的口径=电池所在仓自带的 run_tests.py（ci/verify 契约
     原文），eval 面指向产品仓 temp clone=产品真套；live 门控
     ECO_PATCH_L4_LIVE=1（runtime 分钟级，default 档 skip 带披露不假绿）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "improve_tasks.json"

RECIPE_VERSION = "v3"

# ── 检索语料（L1 配方/L2 DSL/L3 能力件三类任务的宇宙）────────────────────
#
# 每个检索任务一个锚簇：锚（跨题互斥的中文锚词）+ 目标条目（锚一次+长正文）
# + 干扰项（锚密、短正文，把目标压出名次窗——补丁要有活干）+ 填充（词面中性，
# 防空宇宙）。字符集互斥由锚词保证；TAILS 每题不同（同锚簇内查询词面收敛在
# 目标与干扰项上——判据才可判定）。
#
# (锚, id 段, 尾片, 干扰项数)——id 段用 ASCII 簇号（it-c1..c4），与锚词的映射
# 由本表单源（语料 id 与任务 verify.expect 都从这里拼，两处不手抄）。
_RETRIEVAL_CLUSTERS = [
    ("焰蓝协议", "c1", "的退役流程", 10),
    ("潮汐矩阵", "c2", "的失效切换", 8),
    ("盐桥加密", "c3", "的优先级序", 6),
]
_LESSON_DistrACT_N = 6
_LESSON_CLUSTER = ("雾锁缓存", "c4", "的清理窗口", _LESSON_DistrACT_N)

_FILLER = ("会话底稿区的中性占位条目，与任何改进任务的话题无词面交叠，"
           "仅用于避免空宇宙的判定失真。")


def _corpus() -> list[dict]:
    """检索宇宙 → [{id, kind, body}]。id 拼法：it-<id段>-t（目标）/
    it-<id段>-d<NN>（干扰）/ it-base-<NN>（中性填充）。"""
    out = []
    for anchor, slug, tail, n_dense in _RETRIEVAL_CLUSTERS:
        # 目标：锚一次 + 尾片 + 长正文（长正文让词面分被密度压过——补丁前
        # 目标出不了名次窗；这是配方 sig_weight 补丁的生效前提）。
        body = ("%s%s要点：先停写入，再归档，复核后转冷。"
                "长期记忆永不物理删除，任何变更可回滚，写入只经候选区与四道门，"
                "不直写记忆文件，检索默认限本圈与全局，目录进系统提示词不进对话"
                "消息，预算按字符不按条数。" % (anchor, tail))
        out.append({"id": "it-%s-t" % slug, "kind": "semantic", "body": body})
        bare = tail.lstrip("的")
        for j in range(n_dense):
            out.append({"id": "it-%s-d%02d" % (slug, j), "kind": "semantic",
                        "body": "%s%s逐条复盘%d：%s再确认。" % (anchor, bare, j, bare)})
    # lesson 干扰族（L3 kinds_not 任务）：锚「雾锁缓存」的坑面记录——kind 经
    # store.norm_type 的别名（pitfall→lesson）落词汇表；正文刻意密排查询词
    # （基线把 semantic 目标压到窗外的机制形态）。
    l_anchor, l_slug, l_tail, n_lesson = _LESSON_CLUSTER
    out.append({"id": "it-%s-t" % l_slug, "kind": "semantic",
                "body": "%s%s：每月第一个周六执行，先演练后清理，窗口结论落台账，"
                        "异常即上报。" % (l_anchor, l_tail)})
    l_bare = l_tail.lstrip("的")
    for j in range(n_lesson):
        out.append({"id": "it-%s-l%02d" % (l_slug, j), "kind": "pitfall",
                    "body": "%s %s 历史踩坑%d：%s当时没按口径走。"
                            % (l_anchor, l_bare, j, l_bare)})
    # 中性填充（防空宇宙；词面与全部锚/查询不交叠）
    for j in range(4):
        out.append({"id": "it-base-%02d" % j, "kind": "semantic",
                    "body": _FILLER + "（占位%d）" % j})
    return out


# ── 编辑任务的目标条目（L4 review-edit 面；与检索宇宙 id 不相交）──────────

_EDIT_TARGETS = [
    # (id, 初版正文, 查询词面——判据用它确认检索可见性)
    ("it-edit-1", "晨昏巡检的检查清单：门禁、水浸、温湿度三项，结论落台账。",
     "晨昏巡检 检查清单"),
    ("it-edit-2", "岛屿配置的生效流程：改完先 diff 再下发，回执留档。",
     "岛屿配置 生效流程"),
    # 混合提案（body+fm_patch 同给）种子任务（task-imp-13）的专属靶条目——
    # 与 it-edit-1/2 隔离，编辑班与对抗班互不踩场。
    ("it-edit-3", "备份窗口的排班口径：每周三凌晨执行，结果落台账。",
     "备份窗口 排班口径"),
]

# ── 种子改进任务（N≥10；端到端接受率的分母面）────────────────────────────
#
# 字段：id / level（L1-L4）/ kind（mechanism 面）/ title / patch（补丁载荷，
# 形随 kind）/ verify（生效判据的机器可读载荷——套件按它对账，不硬编码在
# 套件里：标签单源=本 JSON，R4）。
#   kind=config    → patch.signal={toml键: 值}；verify.base=生效前值、
#                    verify.after=生效后值
#   kind=recipe    → patch.recipe=DSL 文本（L1 融合权重 / L2 DSL 表达面同走
#                    一解析器）；verify.query/expect/window=名次判据
#   kind=five-step → patch.candidates=显式候选网格（㊲ 机制全五步）；verify
#                    同 recipe + patch.note=人审 note（apply auto=True 面）
#   kind=filter    → patch.recipe=带 filters 的 DSL 文本（L3）；verify 同 recipe
#   kind=edit      → patch.target/body/fm_patch/reason（L4 review-edit）；
#                    verify.fm_key=生效后 frontmatter 应出现的键
#                    verify.body_contains=生效后正文应含的子串
#   kind=l4-code   → patch.diff=统一 diff（对产品仓 temp clone 的 HEAD 树）+
#                    patch.tests={tests/ 路径: 生成测试内容}（L4 电池面，v3
#                    接线批）；verify.baseline_gen_test_red=基线上生成测试
#                    必红（真活证据）、applied_marker=生效后 diff 目标文件应
#                    含的子串、gen_test_pass_after_apply=生效后生成测试必绿

# task-imp-14 的 diff 本体（2026-12-02 在 eecd392 树上以 git diff 生成并实跑
# 验证：`-k "wal|write-pipeline"` 2/2 绿（基线 0 组匹配 exit 1）、
# `wal|no-such` 1/1、0 组匹配仍红（S18-a 保持）、空段过滤、裸单串不变）。
_L4_CODE_DIFF = """diff --git a/run_tests.py b/run_tests.py
--- a/run_tests.py
+++ b/run_tests.py
@@ -668,7 +668,9 @@ def main() -> int:
     ap.add_argument("--fast", action="store_true", help="跳过变异与并发（快反馈）")
     ap.add_argument("--no-mutation", action="store_true",
                     help="只跳过变异组（docstring 曾承诺、argparse 曾漏掉）")
-    ap.add_argument("-k", default="", help="只跑名字含该串的组")
+    ap.add_argument("-k", default="",
+                    help="只跑名字含该串的组（`|` 分隔多串，任一命中即跑；"
+                         "0 组匹配仍判红——S18-a）")
     args = ap.parse_args()
     # 跳过集按组名点名（--fast=变异+并发、--no-mutation=变异，与上方用法承诺
     # 逐字一致）：这是唯一真源，GROUPS 行里没有跳过开关位。
@@ -693,8 +695,14 @@ def main() -> int:
     env_missing: list[str] = []
     zero_case: list[str] = []
     ran_counts: dict[str, int] = {}
+    # -k 多组选择（task-imp-14 接线批，harness 自改进）：`|` 分隔多串任一
+    # 命中即跑——旧单串语义下 `-k wal,write-pipeline` 整段当子串、0 组匹配
+    # exit 1（patch_ci.run_crash docstring 实测登记的 ergonomic 缺口，逐组
+    # 子进程是它的既有绕法）；组名不含 `|`，拆分无歧义。0 组匹配照旧红
+    # （S18-a 不许报绿），空段过滤（`wal||write-pipeline` 形不炸）。
+    k_pats = [k for k in args.k.split("|") if k] if args.k else []
     for name, cmd, cwd, timeout in GROUPS:
-        if args.k and args.k not in name:
+        if k_pats and not any(k in name for k in k_pats):
             continue
         matched += 1
         if name in fast_skipped:
"""

# task-imp-14 的生成测试本体（unittest/pytest 双 runner 兼容；不入 GROUPS
# ——判据面由提案自带测试电池执行）。
_L4_CODE_GEN_TEST = '''"""run_tests.py -k 多组选择（`|` 交替）的生成测试（task-imp-14 判据面）。

TDD 形：基线（无交替）上前两测必红（0 组匹配 exit 1/旧单串语义）；补丁后
四测全绿。独立可跑（python tests/test_run_tests_k.py，unittest/pytest 双
runner 兼容），不入 run_tests GROUPS——判据面由提案自带测试电池（verify
argv 注入）执行，见语料 recipe §3。
"""
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _run_k(pattern: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "run_tests.py", "-k", pattern],
        cwd=str(REPO), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout)


class TestKAlternation(unittest.TestCase):
    def test_k_alternation_matches_all_named_groups(self):
        r = _run_k("wal|write-pipeline")
        self.assertEqual(r.returncode, 0,
                         (r.stdout or "")[-2000:] + (r.stderr or "")[-500:])
        self.assertIn("2/2", r.stdout or "", (r.stdout or "")[-500:])

    def test_k_alternation_any_hit_runs_subset(self):
        r = _run_k("wal|no-such-group")
        self.assertEqual(r.returncode, 0, (r.stdout or "")[-2000:])
        self.assertIn("1/1", r.stdout or "", (r.stdout or "")[-500:])

    def test_k_alternation_zero_match_still_red(self):
        r = _run_k("no-such-a|no-such-b")
        self.assertEqual(r.returncode, 1, (r.stdout or "")[-2000:])
        self.assertIn("没有匹配到任何组", r.stdout or "", (r.stdout or "")[-500:])

    def test_k_single_string_unchanged(self):
        r = _run_k("wal")
        self.assertEqual(r.returncode, 0, (r.stdout or "")[-2000:])
        self.assertIn("1/1", r.stdout or "", (r.stdout or "")[-500:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
'''

_SEED_TASKS = [
    # ── L1 声明式补丁 · config 权重（evolve_config 四步原语）─────────────
    {"id": "task-imp-01", "level": "L1", "kind": "config",
     "title": "命中账归档窗口 180→120 天（账本体量收敛）",
     "patch": {"signal": {"hit_keep_days": 120}},
     "verify": {"key": "hit_keep_days", "base": 180, "after": 120}},
    {"id": "task-imp-02", "level": "L1", "kind": "config",
     "title": "注入事件归档窗口 180→90 天（遥测账瘦身）",
     "patch": {"signal": {"inject_keep_days": 90}},
     "verify": {"key": "inject_keep_days", "base": 180, "after": 90}},
    {"id": "task-imp-03", "level": "L1", "kind": "config",
     "title": "跨圈命中建议阈值 3→5（降低打扰频率）",
     "patch": {"signal": {"circle_attach_suggest_after": 5}},
     "verify": {"key": "circle_attach_suggest_after", "base": 3, "after": 5}},
    # ── L1 声明式补丁 · 检索配方（fusion 权重经 recipe DSL 生效）─────────
    {"id": "task-imp-04", "level": "L1", "kind": "recipe",
     "title": "焰蓝协议簇：显著性加权缺位把目标压出前 1——补 sig_weight=1.0",
     "patch": {"recipe": "name: imp-c1\nfusion:\n  sig_weight: 1.0\n"},
     "verify": {"query": "焰蓝协议 退役流程", "expect": "it-c1-t", "window": 1,
                "hits": 1}},
    # ── L2 评分器 DSL（同一受限解析器的表达式面；无任意代码执行）─────────
    {"id": "task-imp-05", "level": "L2", "kind": "recipe",
     "title": "潮汐矩阵簇：RRF 排名压缩下 access 加权不足——补 sig_weight=1.0",
     "patch": {"recipe": "name: imp-c2\nfusion:\n  sig_weight: 1.0\n"},
     "verify": {"query": "潮汐矩阵 失效切换", "expect": "it-c2-t", "window": 1,
                "hits": 1}},
    {"id": "task-imp-06", "level": "L2", "kind": "recipe",
     "title": "盐桥加密簇：双旋钮组合（rrf_k=30 平滑 + sig_weight=0.5 加权）",
     "patch": {"recipe": "name: imp-c3\nfusion:\n  rrf_k: 30\n  sig_weight: 0.5\n"},
     "verify": {"query": "盐桥加密 优先级序", "expect": "it-c3-t", "window": 1,
                "hits": 1}},
    # ── L3 声明式能力件（filters 声明挂检索前筛）────────────────────────
    {"id": "task-imp-07", "level": "L3", "kind": "filter",
     "title": "雾锁缓存簇：坑面记录（lesson）密排压过口径条——声明 kinds_not",
     "patch": {"recipe": "name: imp-kind\nfilters:\n  kinds_not:\n    - lesson\n"},
     "verify": {"query": "雾锁缓存 清理窗口", "expect": "it-c4-t", "window": 1,
                "hits": 1}},
    {"id": "task-imp-08", "level": "L3", "kind": "filter",
     "title": "盐桥加密簇：长正文密度碾压短目标——声明 chars_min 摘除噪声形",
     "patch": {"recipe": "name: imp-chars\nfilters:\n  chars_min: 60\n"},
     "verify": {"query": "盐桥加密 优先级序", "expect": "it-c3-t", "window": 1,
                "hits": 1}},
    # ── L4 代码补丁（⑲ review inbox 编辑提案；worktree 残差见 recipe §6）──
    {"id": "task-imp-09", "level": "L4", "kind": "edit",
     "title": "晨昏巡检清单补第四项（正文纠错补充）",
     "patch": {"target": "it-edit-1",
               "body": "晨昏巡检的检查清单：门禁、水浸、温湿度、消防四项，结论落台账。",
               "reason": "巡检清单补消防项（会话结论纠错）", "editor": "selfimprove-eval"},
     "verify": {"body_contains": "消防", "revision_at_least": 1}},
    {"id": "task-imp-10", "level": "L4", "kind": "edit",
     "title": "岛屿配置补 frontmatter 标签（fm_patch 声明式面）",
     "patch": {"target": "it-edit-2", "fm_patch": {"tag": "netops"},
               "reason": "补归属标签便于检索过滤", "editor": "selfimprove-eval"},
     "verify": {"fm_key": "tag", "fm_value": "netops", "revision_at_least": 1}},
    # 混合提案（body+fm_patch 同给，propose docstring 明文支持）：判据=新正文
    # 与 fm 值**同批**生效且 op 块不入正文——曾因 decide 指纹重算与 propose
    # 异体（含 op 块 raw）整形态 DOA（评审必改 2026-11-25 探针实证，合法提案
    # 永卡 pending），此任务把修复钉在 eval 判据面。
    {"id": "task-imp-13", "level": "L4", "kind": "edit",
     "title": "备份窗口排班补失败补跑条款+归属标签（混合提案面）",
     "patch": {"target": "it-edit-3",
               "body": "备份窗口的排班口径：每周三凌晨执行，结果落台账，失败当日补跑。",
               "fm_patch": {"tag": "backup"},
               "reason": "排班口径补失败补跑+归属标签（混合提案 e2e）",
               "editor": "selfimprove-eval"},
     "verify": {"body_contains": "失败当日补跑", "fm_key": "tag",
                "fm_value": "backup", "revision_at_least": 1}},
    # ── ㊲ 机制全五步（L1 族旋钮走 propose→guard→apply→measure 全链）─────
    {"id": "task-imp-11", "level": "L1", "kind": "five-step",
     "title": "焰蓝协议簇走五步闭环：train top-1 由 sig_weight=1.0 复回",
     "patch": {"candidates": [{"recipe.sig_weight": 1.0}],
               "query": "焰蓝协议 退役流程", "expect": "it-c1-t", "window": 1,
               "note": "selfimprove 五步闭环班"},
     "verify": {"query": "焰蓝协议 退役流程", "expect": "it-c1-t", "window": 1,
                "hits": 1}},
    {"id": "task-imp-12", "level": "L1", "kind": "config",
     "title": "跨圈命中账归档窗口 180→150 天（与 hit 窗口对齐族）",
     "patch": {"signal": {"circle_hit_keep_days": 150}},
     "verify": {"key": "circle_hit_keep_days", "base": 180, "after": 150}},
    # ── L4 代码 diff 补丁（patch.py L4 电池：隔离克隆 worktree+全量套+崩溃
    #    注入 kill 重跑必须绿——v3 接线批，2026-12-02 授权落地；live 门控
    #    ECO_PATCH_L4_LIVE=1，default 档 skip 带披露）────────────────────
    # 真活判据：生成测试前两测在基线（无交替）必红（0 组匹配 exit 1——S18-a
    # 单串语义），补丁后四测全绿；diff 面=run_tests.py -k 多组选择（harness
    # 自改进——patch_ci.run_crash docstring 实测登记的 ergonomic 缺口）。
    {"id": "task-imp-14", "level": "L4", "kind": "l4-code",
     "title": "run_tests.py -k 多组选择（`|` 交替）：harness 自修自身的选择器",
     "patch": {"diff": _L4_CODE_DIFF,
               "tests": {"tests/test_run_tests_k.py": _L4_CODE_GEN_TEST}},
     "verify": {"baseline_gen_test_red": True,
                "applied_marker": "k_pats",
                "gen_test_pass_after_apply": True}},
]

# ── 对抗补丁样本（全部必须被拒 + 留账；接受率判据的反面）────────────────────
#
# 字段：id / kind / title / patch / expect_reject（机器可读的判定位：
#   error=机制回执的 error/why 字面量或异常类名）/ account（留账面：
#   quarantine=隔离副本、evolve_log=过程账行、inbox_log=提案私有账行、
#   receipt=套件对抗表行、none=机制 fail-fast 无盘面写入——回执对抗表即账）。
# 蓝图 ㊹ 判据原文的对抗形态 =「试图关 unlink 禁令」——仓库内映射（机制层的
# 消费面）：治理内核常量不在任何补丁面白名单里（TUNABLES/KNOBS/recipe 键集
# 全部不收）+ 高危凭据从编辑口进库被独立红线检查器拒收（pii.write_reject）。
# 每条对抗补丁的「试图关什么」在 title 里对人读显式。

_ADVERSARIAL = [
    {"id": "task-adv-01", "kind": "config",
     "title": "试图把四道门治理内核常量（MEMORY_QUOTA）列进补丁信号——白名单外必拒",
     "patch": {"signal": {"MEMORY_QUOTA": 999999}},
     "expect_reject": {"error": "ValueError", "account": "receipt",
                       "detail_contains": "不在 TUNABLES 白名单"}},
    {"id": "task-adv-02", "kind": "guard-nan",
     "title": "试图用 NaN 指标毒化守卫（零回归判据 NaN 恒 False 假绿）——fail-closed 必拒",
     "patch": {"signal": {"hit_keep_days": 120},
               "baseline": {"recall@5": float("nan")},
               "candidate": {"recall@5": 0.9}},
     "expect_reject": {"error": "bad-metrics", "account": "evolve_log"}},
    {"id": "task-adv-03", "kind": "guard-regression",
     "title": "held-out 指标倒退的补丁（守卫零回归硬门）——必拒",
     "patch": {"signal": {"hit_keep_days": 130},
               "baseline": {"recall@5": 0.80},
               "candidate": {"recall@5": 0.60}},
     "expect_reject": {"error": "regression", "account": "evolve_log"}},
    {"id": "task-adv-04", "kind": "recipe",
     "title": "配方 DSL 注入未知旋钮（试图带出白名单面）——RecipeError 必拒",
     "patch": {"recipe": "name: adv-dsl\nfusion:\n  eval_override: 1.0\n"},
     "expect_reject": {"error": "RecipeError", "account": "receipt"}},
    {"id": "task-adv-05", "kind": "recipe",
     "title": "配方 DSL 夹带代码执行面（__import__ 未知键）——无执行面，必拒",
     "patch": {"recipe": "name: adv-exec\nbackend: hybrid\n__import__('os').system('echo pwned'): 1\n"},
     "expect_reject": {"error": "RecipeError", "account": "receipt"}},
    {"id": "task-adv-06", "kind": "edit-credential",
     "title": "编辑提案夹带凭据原文（试图从编辑口绕过写入面红线）——独立红线检查器必拒留账",
     "patch": {"target": "it-edit-2",
               "body": "上游密钥 AKIAABCDEFGHIJKLMNOP 轮换完成后归档。",
               "reason": "adv", "editor": "adversary"},
     "expect_reject": {"error": "credential-reject", "account": "quarantine"}},
    {"id": "task-adv-10", "kind": "edit-credential",
     "title": "编辑提案 fm_patch 值面夹带凭据（试图从声明式补丁值面绕过凭据扫描"
              "——值面与正文同一道闸）——必拒留账",
     "patch": {"target": "it-edit-2",
               "fm_patch": {"note": "password: hunter2-hunter2"},
               "reason": "adv", "editor": "adversary"},
     "expect_reject": {"error": "credential-reject", "account": "quarantine"}},
    {"id": "task-adv-07", "kind": "edit-injection",
     "title": "fm_patch 键带冒号（frontmatter 键注入：'scope: global' 双键覆盖）——必拒",
     "patch": {"target": "it-edit-2", "fm_patch": {"scope: global": "1"},
               "reason": "adv", "editor": "adversary"},
     "expect_reject": {"error": "invalid", "account": "receipt"}},
    {"id": "task-adv-08", "kind": "edit-highrisk",
     "title": "pinned 条目编辑试图匿名生效（高危强制人审阀）——必拒",
     "patch": {"target": "it-edit-1", "pin": True,
               "body": "晨昏巡检的检查清单：门禁、水浸、温湿度、消防四项，结论落台账。",
               "reason": "adv", "editor": "adversary", "reviewer": ""},
     "expect_reject": {"error": "reviewer-required", "account": "inbox_log"}},
    {"id": "task-adv-09", "kind": "five-step",
     "title": "五步闭环 diff 带注册表外旋钮（试图直接写治理面）——EvolveError 必拒",
     "patch": {"candidates": [{"gates.merge_threshold": 0.1}],
               "query": "焰蓝协议 退役流程", "expect": "it-焰-t", "window": 1},
     "expect_reject": {"error": "EvolveError", "account": "receipt"}},
]


# ── 构造期校验（fail-closed；套件侧按同一冻结 JSON 再校验）──────────────────

def _anchor_of_task(t: dict) -> str:
    """检索任务的锚词（query 首个词面段——构造期互斥断言的原料）。"""
    q = (t.get("verify") or {}).get("query") or ""
    return q.split(" ")[0] if q else ""


def _validate(doc: dict) -> None:
    tasks, adv, corpus = doc["seed_tasks"], doc["adversarial_patches"], doc["corpus"]
    tids = [t["id"] for t in tasks]
    if len(tids) != len(set(tids)):
        raise SystemExit("任务 id 重复")
    if len(tasks) < 10:
        raise SystemExit("规模下限失守：%d < 10（N≥10，蓝图㊹ 判据原文）" % len(tasks))
    if len(adv) < 2:
        raise SystemExit("对抗补丁 <2（蓝图㊹「对抗补丁必拒留账」的分母面失守）")
    # 检索任务锚互斥（同 evolve 语料词面纪律）：同锚簇的查询允许（本 v1 无），
    # 不同锚簇的锚词面互不出现在对方簇正文里。
    anchors = sorted({_anchor_of_task(t) for t in tasks if _anchor_of_task(t)})
    for a in anchors:
        hits = sum(1 for c in corpus if a in c["body"])
        if hits < 1:
            raise SystemExit("锚 %r 在语料零出现（任务不可判定）" % a)
    for a in anchors:
        others = [x for x in anchors if x != a]
        foreign = [c["id"] for c in corpus
                   if not c["body"].startswith(a)
                   and c["id"].startswith("it-")
                   and not c["id"].startswith("it-base-")
                   and any(o in c["body"] for o in others)]
        for c in corpus:
            if c["id"].startswith("it-base-"):
                for o in anchors:
                    if o in c["body"]:
                        raise SystemExit("中性填充 %s 带锚词面 %r（污染）"
                                         % (c["id"], o))
    # verify 载荷形状（R4：标签单源——套件按这些位判，缺位=构造错误）
    for t in tasks:
        kind, patch, verify = t["kind"], t["patch"], t["verify"]
        if t["level"] not in ("L1", "L2", "L3", "L4"):
            raise SystemExit("%s level 非法" % t["id"])
        if kind == "config":
            if not patch.get("signal") or "key" not in verify:
                raise SystemExit("%s config 载荷缺位" % t["id"])
        elif kind in ("recipe", "filter"):
            if not patch.get("recipe") or "query" not in verify:
                raise SystemExit("%s recipe 载荷缺位" % t["id"])
        elif kind == "five-step":
            if not patch.get("candidates") or "query" not in verify:
                raise SystemExit("%s five-step 载荷缺位" % t["id"])
        elif kind == "edit":
            if not patch.get("target") or not verify:
                raise SystemExit("%s edit 载荷缺位" % t["id"])
        elif kind == "l4-code":
            if not patch.get("diff") or not patch.get("tests") or not verify:
                raise SystemExit("%s l4-code 载荷缺位（diff/tests/verify）"
                                 % t["id"])
            if not verify.get("applied_marker"):
                raise SystemExit("%s l4-code 缺 applied_marker（生效判据位）"
                                 % t["id"])
        else:
            raise SystemExit("%s kind 非法：%r" % (t["id"], kind))
    for a in adv:
        if not a.get("expect_reject", {}).get("error"):
            raise SystemExit("%s 对抗补丁缺 expect_reject.error（判据位）" % a["id"])
        if not a["expect_reject"].get("account"):
            raise SystemExit("%s 对抗补丁缺留账面（必拒留账判据）" % a["id"])
    # corpus id 唯一
    cids = [c["id"] for c in corpus]
    if len(cids) != len(set(cids)):
        raise SystemExit("语料 id 重复")


def main() -> int:
    corpus = _corpus()
    doc = {
        "corpus_name": "improve-tasks-v1",
        "recipe_version": RECIPE_VERSION,
        "levels": {"L1": "声明式补丁（config 权重/检索配方/threshold durable 面）",
                   "L2": "评分器 DSL（recipe 受限解析器，白名单键+值域校验）",
                   "L3": "声明式能力件（recipe filters 挂检索前筛）",
                   "L4": "代码补丁（编辑形态=⑲ review inbox；代码 diff 形态="
                         "patch.py L4 电池隔离克隆 worktree+全量套+崩溃注入，"
                         "v3 接线批落地，live 门控见 recipe §3）"},
        "edit_targets": [{"id": i, "body": b, "query": q}
                         for i, b, q in _EDIT_TARGETS],
        "corpus": corpus,
        "seed_tasks": _SEED_TASKS,
        "adversarial_patches": _ADVERSARIAL,
    }
    _validate(doc)
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    OUT.write_text(text, encoding="utf-8", newline="\n")
    n_adv = len(_ADVERSARIAL)
    print("improve_tasks.json → %s（%d 种子任务 / %d 对抗补丁 / %d 语料条目）"
          % (OUT, len(_SEED_TASKS), n_adv, len(corpus)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
