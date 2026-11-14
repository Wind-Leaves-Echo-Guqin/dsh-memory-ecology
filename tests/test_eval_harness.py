#!/usr/bin/env python3
"""eval harness 契约测试（M0-G1 评审必改补钉）——评测核 ~1400 行此前零契约测试
（tests/ 无任何文件 import harness_judge 或引用 _external_suites/_run_external，
run_tests 无对应组），JUDGE_VERSION 口径漂移与分发面漂移全量门拦不住。

三面钉子：
  1. 判定原语：covered / hit_in_top / abstained（judge/2 空结果口径）——
     judge/1 的「top-1 名次深于阈值」判据在单通道 RRF 下数学不可实现
     （top-1 融合分恒 1/(RRF_K+1)×significance ≥ 1/61，任何钉死阈值都够不着，
     三套件实测 abstention_accuracy 全 0.0），judge/2 降格为空结果代理；
     JUDGE_VERSION 钉死 + 「有结果恒不判 abstain」反向钉死——回退 judge/1
     判据或再改口径不 bump 版本必红。
  2. 种子幂等：seed_entries 二次种入不复制条目、fp 逐位稳定——评测沙盒
     重种是常态路径（cold/warm 双跑、重跑复现），种子面漂移会静默改变
     检索宇宙（receipts 的 dataset_sha256 还对得上，谎报无痕）。
  3. 外部分发拒绝矩阵：未注册套件名（别名回退 halumem_s / 裸模块名
     longmemeval / 内置名 / all）一律 {} → parse_suites exit 2——「不猜、
     不静默跳过」不变量的可执行化身；显式分发面 _EXTERNAL_SUITE_MODULES
     与内置 SUITES 不相交；已注册名模块坏 → RuntimeError 不谎报「未注册」；
     --out 在外部分发档是目录语义，文件路径/.json 后缀 fail-fast exit 2
     （旧实现炸 WinError 183 被泛 except 包成「套件失败」，报因全误导）。

用法：
    python tests/test_eval_harness.py            # 全部（纯离线，秒级）
    python tests/test_eval_harness.py -v

红线钉子（同文件顺带）：tools/eval.py 与 evals/ablation.py 的 _ENV_ROOT_KEYS
必须含 MEMORY_ECOLOGY_SEARCH_BACKEND——宿主设 scan 时回执硬钉 mode=fts 却
真跑 scan（评审必改 ①：回执谎报检索档位，security/correctness 双命中）。
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

import evals  # noqa: E402
from evals import harness_judge as hj  # noqa: E402
from memory_ecology import retrieve, store  # noqa: E402


def _load_eval_runner():
    """加载 tools/eval.py（tools 不是包，spec 直载——test_bench_guardrail 的
    _load_bench 同款；模块级只有 sys.path 注入，无副作用）。"""
    spec = importlib.util.spec_from_file_location("eco_eval_tools",
                                                  REPO / "tools" / "eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


eval_tools = _load_eval_runner()


class TestJudgePrimitives(unittest.TestCase):
    """判定原语契约（harness_judge；三套件共享的判定面）。"""

    def test_judge_version_pinned(self):
        # 口径漂移必须 bump 版本（harness_judge docstring 纪律）；本钉让
        # 「改判据不 bump」在全量门必红。
        self.assertEqual(hj.JUDGE_VERSION, "judge/2")

    def test_abstained_empty_result_is_true(self):
        self.assertTrue(hj.abstained(None))

    def test_abstained_any_result_is_false(self):
        # judge/2 反向钉：有候选恒不判 abstain（替身唯一的可实现拒答行为）。
        # judge/1 回退在此必红——1/61 是单通道 RRF top-1 的恒定分值。
        for s in (0.0, 1 / 61, 1 / 61 * retrieve.significance(200), 9.9):
            self.assertFalse(hj.abstained(s), "score=%r" % s)

    def test_covered_exact_substring(self):
        self.assertTrue(hj.covered("用户偏好深色主题",
                                   "会话里提到他的用户偏好深色主题设置"))

    def test_covered_token_ratio_boundary(self):
        # gold 3 个 token 全命中（覆盖率 1.0 ≥ tau=0.6）→ True；
        # 3 中 1（0.33 < tau）→ False。分母取 gold 侧（recall 向判据）。
        self.assertTrue(hj.covered("alpha beta gamma", "xx alpha yy beta zz gamma"))
        self.assertFalse(hj.covered("alpha beta gamma", "alpha only"))

    def test_covered_disjoint_and_empty_gold(self):
        self.assertFalse(hj.covered("alpha beta", "完全无关的中文正文"))
        # gold 无 token（纯标点）→ 覆盖率分母 0，如实 False 不虚报。
        self.assertFalse(hj.covered("。，！", "任意正文"))

    def test_hit_in_top_bounds(self):
        ids = ["a", "b", "c", "d", "e", "f"]
        self.assertTrue(hj.hit_in_top(ids, {"c"}))          # 第 3 名 ≤ HIT_K
        self.assertFalse(hj.hit_in_top(ids, {"f"}))         # 第 6 名出窗
        self.assertTrue(hj.hit_in_top(ids, {"f"}, k=6))
        self.assertFalse(hj.hit_in_top(ids, {"z"}))         # 无金条目


class TestSeedIdempotency(unittest.TestCase):
    """种子幂等（tools/eval.py seed_entries）：二次种入不复制、fp 稳定。"""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="eco-eval-harness-t-"))
        eval_tools.seed_entries(self.root)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def _snapshot(self) -> dict:
        detail = self.root / "memories" / "detail"
        return {it["fm"]["id"]: it["fm"]["fp"] for it in
                store.load_detail(detail)}

    def test_second_seed_no_duplication(self):
        first = self._snapshot()
        self.assertEqual(len(first), len(evals.entries_for_tasks([])))
        eval_tools.seed_entries(self.root)          # 同进程二次种入（重跑常态）
        second = self._snapshot()
        self.assertEqual(len(second), len(first))   # 零复制
        self.assertEqual(set(second), set(first))   # id 面逐位同

    def test_fp_stable_across_seeds(self):
        first = self._snapshot()
        eval_tools.seed_entries(self.root)
        second = self._snapshot()
        # fp 走 store.candidate_fp 单源（scope+body 决定），重种漂移 = 去重面
        # 漂移 = 检索宇宙静默改变。
        for ident, fp in first.items():
            self.assertEqual(second[ident], fp, ident)


class TestExternalDispatchMatrix(unittest.TestCase):
    """外部分发拒绝矩阵（tools/eval.py _external_suites / parse_suites）。"""

    def test_alias_fallback_rejected(self):
        # 评审必改 ②：removesuffix("_s") 别名回退曾放 halumem_s 照跑。
        self.assertEqual(eval_tools._external_suites("halumem_s"), {})

    def test_bare_module_name_rejected(self):
        # 裸模块名（非分发面注册名）一律拒绝，不猜。
        for raw in ("longmemeval", "longmemeval_v2", "ablation.py"):
            self.assertEqual(eval_tools._external_suites(raw), {}, raw)

    def test_builtin_and_all_and_mixed_rejected(self):
        for raw in ("smoke", "all", "smoke,halumem", "longmemeval-s,smoke", ""):
            self.assertEqual(eval_tools._external_suites(raw), {}, raw)

    def test_registered_names_dispatch(self):
        ext = eval_tools._external_suites("longmemeval-s")
        self.assertEqual(set(ext), {"longmemeval-s"})
        self.assertEqual(ext["longmemeval-s"].__name__, "evals.longmemeval")
        ext = eval_tools._external_suites("ablation")
        self.assertEqual(set(ext), {"ablation"})
        # 多值逗号分隔：全命中才分发（保持输入序）。
        ext = eval_tools._external_suites("halumem,longmemeval-s")
        self.assertEqual(list(ext), ["halumem", "longmemeval-s"])

    def test_dispatch_surface_disjoint_from_builtin(self):
        # 显式分发面与内置 SUITES 不相交——两套语义永不混跑。
        self.assertFalse(set(eval_tools._EXTERNAL_SUITE_MODULES) & set(evals.SUITES))

    def test_registered_broken_module_errors_not_fallback(self):
        # 已注册名模块坏 → RuntimeError 带真因，不回退主管线谎报「未注册」。
        eval_tools._EXTERNAL_SUITE_MODULES["__bogus__"] = "__no_such_module__"
        try:
            with self.assertRaises(RuntimeError) as cm:
                eval_tools._external_suites("__bogus__")
            self.assertIn("__bogus__", str(cm.exception))
        finally:
            del eval_tools._EXTERNAL_SUITE_MODULES["__bogus__"]

    def test_parse_suites_still_rejects_unregistered(self):
        # 分发面拒绝后落回主管线：未注册名由 parse_suites 报 exit 2 的原语义。
        for raw in ("halumem_s", "longmemeval"):
            with self.assertRaises(ValueError):
                eval_tools.parse_suites(raw)


class TestRunExternalOutGuard(unittest.TestCase):
    """--out 目录语义 fail-fast（_run_external；评审必改 ④）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-eval-outguard-t-"))
        self.saved = {k: os.environ.get(k)
                      for k in eval_tools._ENV_ROOT_KEYS}
        self.saved_dsh = os.environ.get("DSH_HOME")

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if self.saved_dsh is None:
            os.environ.pop("DSH_HOME", None)
        else:
            os.environ["DSH_HOME"] = self.saved_dsh
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _args(self, out: str):
        import argparse
        return argparse.Namespace(root=None, out=out, limit=None)

    def test_existing_file_path_rejected(self):
        f = self.tmp / "receipts-x.json"
        f.write_text("{}", encoding="utf-8")
        self.assertEqual(eval_tools._run_external({}, self._args(str(f))), 2)

    def test_json_suffix_rejected_even_if_absent(self):
        # 文件路径语义（.json 后缀）在进沙盒跑题之前就拦——不让 N 题白跑。
        p = self.tmp / "receipts-ablation.json"     # 不存在也拒
        self.assertEqual(eval_tools._run_external({}, self._args(str(p))), 2)


class TestEnvRedLine(unittest.TestCase):
    """红线 1（评审必改 ①）：根指针与检索后端旗标进程启动即摘。"""

    def setUp(self):
        self.saved = {k: os.environ.get(k)
                      for k in eval_tools._ENV_ROOT_KEYS}
        self.saved_dsh = os.environ.get("DSH_HOME")

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if self.saved_dsh is None:
            os.environ.pop("DSH_HOME", None)
        else:
            os.environ["DSH_HOME"] = self.saved_dsh
        eval_tools.RUN_BASE = None

    def test_env_keys_include_search_backend(self):
        self.assertIn("MEMORY_ECOLOGY_SEARCH_BACKEND",
                      eval_tools._ENV_ROOT_KEYS)
        # 直跑消融阶梯的摘除名单同批（回执谎报检索档位同款洞）。
        spec = importlib.util.spec_from_file_location(
            "eco_ablation", REPO / "evals" / "ablation.py")
        ab = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ab)
        self.assertIn("MEMORY_ECOLOGY_SEARCH_BACKEND", ab._ENV_ROOT_KEYS)

    def test_setup_run_base_strips_planted_backend(self):
        os.environ["MEMORY_ECOLOGY_SEARCH_BACKEND"] = "scan"
        os.environ["MEMORY_ECOLOGY_ROOT"] = "D:/somewhere-real"
        eval_tools._setup_run_base()
        self.addCleanup(eval_tools._cleanup_run_base)
        # 修复前：宿主 scan 存活 → retrieve.backend()=="scan"，回执硬钉
        # mode="fts" 谎报档位；修复后摘净 → 默认 hybrid。
        self.assertEqual(retrieve.backend(), "hybrid")
        self.assertNotIn("MEMORY_ECOLOGY_ROOT", os.environ)

    def test_gate_runners_strip_planted_backend(self):
        # 评审必改收口（S_eff=80）：同一红线五个 runner 必须同步——bench/eval/
        # ablation 钉在 _ENV_ROOT_KEYS（上方测试），两个**闸门运行器**钉在这里：
        # run_tests.child_env 此前只摘 ROOT（后补 SIM/SEARCH，再补 CONFIG 凑齐
        # 四键名单）、test_sa_contract.child_env 此前只摘 ROOT+CONFIG——宿主
        # export 旗标会流入全部子进程（含 sa golden 逐字节重放），契约假红/
        # 漂移。行为钉（种植后验摘净全名单四键），不钉源码文本——改名/重构
        # 掉钉即红。
        planted = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                   "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND")
        for k in planted[1:]:
            os.environ[k] = "scan"
            self.addCleanup(os.environ.pop, k, None)
        os.environ["MEMORY_ECOLOGY_ROOT"] = "D:/somewhere-real"
        rt = importlib.util.spec_from_file_location("eco_run_tests",
                                                    REPO / "run_tests.py")
        rt_mod = importlib.util.module_from_spec(rt)
        rt.loader.exec_module(rt_mod)
        env = rt_mod.child_env()
        for k in planted:
            self.assertNotIn(k, env, "run_tests.child_env 未摘 %s" % k)
        sac = importlib.util.spec_from_file_location("eco_sa_contract",
                                                     REPO / "tests"
                                                     / "test_sa_contract.py")
        sac_mod = importlib.util.module_from_spec(sac)
        sac.loader.exec_module(sac_mod)
        env2 = sac_mod.child_env(Path(tempfile.mkdtemp(prefix="eco-pin-")))
        for k in planted:
            self.assertNotIn(k, env2, "test_sa_contract.child_env 未摘 %s" % k)


if __name__ == "__main__":
    unittest.main(verbosity=2)
