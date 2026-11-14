#!/usr/bin/env python3
"""M1-G3-3 · 声明式检索配方（蓝图 ㉘：recipe 解析器→引擎参数面）的测试矩阵。

验收口径（工作项 M1-G3-3，对应蓝图 §4 ㉘ 证明口径「recipe 测试矩阵 +
evals/recipe-grid 网格出表」）：
  1. **解析矩阵**：合法（全字段 / 极简缺省 / 行内结构 / 注释引号）· 非法
     （未知键 / 坏枚举 / 坏类型 / 坏缩进 / 重复键 / 非法根——一律 RecipeError
     且报错带定位，坏值不静默回默认）· 默认回退（缺省字段 → 引擎常量，
     defaults_fallback 账可断言）；
  2. **参数面**：applied 作用域把配方参数钉进引擎（backend env / 融合旋钮 /
     rrf_fuse 默认 k），退出逐项还原（含异常路径）；rrf_k 改动对融合分数
     真实生效（不是只改了没人读的属性）；
  3. **过滤代数 + 解释面**：kinds / kinds_not / chars 窗口 AND 合取，
     per-recipe 解释账（生效参数 + source + 过滤前后 + 通道/降级旗标）；
  4. **网格出表且每配方自带数字**：run_grid × 冻结数据集 → 每配方自带
     evals 声明数字（hit@1 / hit@3）与实测逐项对账（ok / drift）——内置
     GRID 每档都必须带声明（联动不许只在手工配方上成立）。

运行：python tests/test_recipe.py
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from memory_ecology import fts_index, ledger, recipe, retrieve  # noqa: E402
from evals import recipe_grid  # noqa: E402
from evals import DATASET_VERSION, TASKS  # noqa: E402


def make_items() -> list[dict]:
    """小语料（形同 load_detail 行：name/fm/type/body——scan 降级档吃 it["name"]）。"""
    def item(ident, kind, body):
        return {"id": ident, "name": ident, "kind": kind, "type": kind,
                "scope": "global", "body": body, "fm": {"id": ident}}
    return [
        item("m-0001", "semantic", "发布流水线：zipapp 打包单文件 eco.pyz，冷启动五秒。"),
        item("m-0002", "semantic", "账本保留一百八十天，归档走 ledger 通道。"),
        item("m-0003", "procedural", "操作步骤：先跑冒烟再打包发布。"),
        item("m-0004", "semantic", "短"),
    ]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-recipe-"))
        self.items = make_items()
        self.conn = ledger.open_rw(self.tmp / "eco.db")
        fts_index.rebuild(self.conn, self.items)

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


# ── 1. 解析矩阵 ──────────────────────────────────────────────────────

class TestParseLegal(Base):
    """合法面：全字段 / 极简缺省 / 行内结构 / 注释与引号。"""

    def test_minimal_name_only(self):
        r = recipe.Recipe.parse("name: x\n")
        self.assertEqual(r.name, "x")
        self.assertEqual(r.backend, "hybrid")
        self.assertEqual(r.limit, retrieve.SEARCH_DEFAULT)
        self.assertIsNone(r.scope)
        self.assertEqual(r.filters, {})
        self.assertEqual(r.fusion, {})
        self.assertIsNone(r.evals)

    def test_minimal_defaults_fallback_ledger(self):
        """缺省字段 → 引擎默认，且默认回退账逐名可断言（解释面的口径）。"""
        r = recipe.Recipe.parse("name: x\n")
        self.assertEqual(r.defaults_fallback(),
                         ["backend", "filters", "limit", "rrf_k", "scan_join_max",
                          "scope", "sig_weight"])
        eff = r.effective()
        self.assertEqual(eff["limit"]["value"], retrieve.SEARCH_DEFAULT)
        self.assertEqual(eff["limit"]["source"], "default")
        self.assertEqual(eff["rrf_k"]["value"], retrieve.RRF_K)

    def test_full_recipe(self):
        text = """
schema: recipe/1
name: full
backend: scan
limit: 5
scope: routed
notes: "带引号的备注"
filters:
  kinds:
    - semantic
    - procedural
  chars_min: 2
  chars_max: 800
fusion:
  rrf_k: 30
  sig_weight: 0.25
  scan_join_max: 0
evals:
  dataset: smoke-synth/1
  receipts: evals/receipts/sample.json
  metrics:
    hit@1: 0.9
    hit@3: 1.0
"""
        r = recipe.Recipe.parse(text)
        self.assertEqual(r.backend, "scan")
        self.assertEqual(r.limit, 5)
        self.assertEqual(r.scope, "routed")
        self.assertEqual(r.notes, "带引号的备注")
        self.assertEqual(r.filters, {"kinds": ["semantic", "procedural"],
                                     "chars_min": 2, "chars_max": 800})
        self.assertEqual(r.fusion, {"rrf_k": 30, "sig_weight": 0.25, "scan_join_max": 0})
        self.assertEqual(r.evals, {"dataset": "smoke-synth/1",
                                   "receipts": "evals/receipts/sample.json",
                                   "metrics": {"hit@1": 0.9, "hit@3": 1.0}})
        self.assertNotIn("limit", r.defaults_fallback())
        # fusion 子键声明过 → 不在默认回退账（键名是 effective() 的顶层名，
        # 不带点号——断言带点的 "fusion.rrf_k" 是空真，拦不住任何回归）
        self.assertNotIn("rrf_k", r.defaults_fallback())
        self.assertNotIn("sig_weight", r.defaults_fallback())
        self.assertNotIn("scan_join_max", r.defaults_fallback())
        self.assertEqual(r.effective()["rrf_k"]["source"], "recipe")

    def test_inline_structures(self):
        """行内列表 / 行内映射 / 值为行内列表的映射（逗号不误切）。"""
        r = recipe.Recipe.parse(
            "name: x\nfilters: {kinds: [semantic, procedural], chars_max: 10}\n"
            "fusion: {rrf_k: 30}\n")
        self.assertEqual(r.filters["kinds"], ["semantic", "procedural"])
        self.assertEqual(r.filters["chars_max"], 10)
        self.assertEqual(r.fusion, {"rrf_k": 30})

    def test_list_item_colon_caliber(self):
        """列表项键值对判定按 YAML 块面口径（冒号后须空白或行尾）：
        '- http://a.b' 是纯标量，不是 {'http': '//a.b'}（误判会把解析层错误
        报成校验层，定位误导）；'- key: value' 照旧是键值对。"""
        r = recipe.Recipe.parse(
            "name: x\nfilters:\n  kinds:\n    - http://a.b\n    - semantic\n")
        self.assertEqual(r.filters["kinds"], ["http://a.b", "semantic"])
        # 键值对侧也钉住（notes 在 from_dict 被 str() 收编，键值对断言落解析层）
        parsed = recipe.parse_yaml("notes:\n  - k: v\n  - k2:v2\n")
        self.assertEqual(parsed["notes"], [{"k": "v"}, "k2:v2"])

    def test_comments_and_quotes(self):
        r = recipe.Recipe.parse(
            "# 顶部注释\nname: x  # 行尾注释\nnotes: \"值 # 不是注释\"  # 真注释\n")
        self.assertEqual(r.name, "x")
        self.assertEqual(r.notes, "值 # 不是注释")

    def test_explicit_null_scope(self):
        """显式空值 = 键在场声明过（值为 None 与缺省同值，但来源账记 recipe）。"""
        r = recipe.Recipe.parse("name: x\nscope:\n")
        self.assertIsNone(r.scope)
        self.assertNotIn("scope", r.defaults_fallback())
        self.assertEqual(r.effective()["scope"], {"value": None, "source": "recipe"})

    def test_fusion_subkeys_source_account(self):
        """fusion 子键声明 → source=recipe（点号下钻账）：声明了哪个旋钮哪个
        旋钮出 recipe，未声明的照旧回 default——「默认回退账」不许在融合
        旋钮上说谎。"""
        r = recipe.Recipe.parse("name: x\nfusion: {rrf_k: 30, scan_join_max: 5}\n")
        eff = r.effective()
        self.assertEqual(eff["rrf_k"], {"value": 30, "source": "recipe"})
        self.assertEqual(eff["scan_join_max"], {"value": 5, "source": "recipe"})
        self.assertEqual(eff["sig_weight"]["source"], "default")
        self.assertEqual(r.defaults_fallback(),
                         ["backend", "filters", "limit", "scope", "sig_weight"])


class TestParseIllegal(Base):
    """非法面：一律 RecipeError + 定位；坏值不静默回默认（模块 docstring 的立场）。"""

    def test_illegal_matrix(self):
        cases = {
            "unknown-key": ("name: x\nbogus: 1\n", "未知键"),
            "bad-backend": ("name: x\nbackend: vector\n", "backend"),
            "limit-zero": ("name: x\nlimit: 0\n", "≥1"),
            "limit-str": ("name: x\nlimit: abc\n", "必须是整数"),
            "limit-bool": ("name: x\nlimit: true\n", "必须是整数"),
            "limit-underscore": ("name: x\nlimit: 1_0\n", "必须是整数"),
            "limit-fullwidth": ("name: x\nlimit: １２\n", "必须是整数"),
            "no-name": ("backend: scan\n", "name"),
            "empty-name": ('name: ""\n', "name"),
            "rrf-k-zero": ("name: x\nfusion: {rrf_k: 0}\n", "fusion.rrf_k"),
            "sig-negative": ("name: x\nfusion: {sig_weight: -0.1}\n", "sig_weight"),
            "scan-join-negative": ("name: x\nfusion: {scan_join_max: -1}\n", "scan_join_max"),
            "fusion-unknown": ("name: x\nfusion: {nope: 1}\n", "未知旋钮"),
            "filters-unknown": ("name: x\nfilters: {author: bob}\n", "未知子句"),
            "kinds-empty": ("name: x\nfilters: {kinds: []}\n", "非空列表"),
            "kinds-empty-item": ("name: x\nfilters:\n  kinds:\n    - \"  \"\n", "非空字符串"),
            "chars-crossed": ("name: x\nfilters: {chars_min: 100, chars_max: 10}\n", "chars_min"),
            "schema-mismatch": ("schema: recipe/9\nname: x\n", "schema"),
            "scope-not-normalized": ("name: x\nscope: Routed\n", "归一圈名"),
            "scope-bad-chars": ("name: x\nscope: a b\n", "归一圈名"),
            "evals-unknown": ("name: x\nevals:\n  nope: 1\n", "evals"),
            "metrics-non-numeric": ("name: x\nevals:\n  metrics:\n    hit@1: high\n",
                                    "必须是数字"),
            "metrics-empty": ("name: x\nevals:\n  metrics: {}\n", "非空映射"),
            "root-list": ("- a\n- b\n", "根必须是映射"),
            "empty-text": ("", "name"),
            "no-colon": ("just-a-word\n", "缺冒号"),
            "tab-indent": ("name: x\n\tlimit: 3\n", "Tab"),
            "dup-key": ("name: x\nname: y\n", "重复"),
            "unclosed-quote": ('name: x\nnotes: "abc\n', "引号未闭合"),
            "unclosed-inline-list": ("name: x\nfilters:\n  kinds: [semantic\n", "未闭合"),
            "nested-inline": ("name: x\nfilters: {kinds: [[a]]}\n", "嵌套行内"),
            "seq-at-key-position": ("name: x\n- a\n", "键位置"),
            "indent-jump": ("name: x\n  limit: 3\n", "缩进不齐"),
        }
        for label, (text, frag) in cases.items():
            with self.subTest(case=label):
                with self.assertRaises(recipe.RecipeError) as ctx:
                    recipe.Recipe.parse(text)
                self.assertIn(frag, str(ctx.exception), label)

    def test_error_carries_location(self):
        with self.assertRaises(recipe.RecipeError) as ctx:
            recipe.Recipe.parse("name: x\nbogus: 1\n", source="demo.yaml")
        self.assertIn("demo.yaml", str(ctx.exception))

    def test_from_file_missing(self):
        with self.assertRaises(recipe.RecipeError):
            recipe.Recipe.from_file(self.tmp / "nope.yaml")


# ── 2. 参数面 ────────────────────────────────────────────────────────

class TestParamPlane(Base):
    """applied 作用域：进改退还原 + 行为真实生效。"""

    ENV = "MEMORY_ECOLOGY_SEARCH_BACKEND"

    def recipe(self, yaml_text: str) -> recipe.Recipe:
        return recipe.Recipe.parse(yaml_text)

    def test_knobs_set_and_restored(self):
        before = (retrieve.RRF_K, retrieve.SIG_WEIGHT, retrieve.SCAN_JOIN_MAX,
                  retrieve.rrf_fuse.__defaults__, os.environ.get(self.ENV))
        r = self.recipe("name: k\nbackend: scan\n"
                        "fusion: {rrf_k: 7, sig_weight: 0.5, scan_join_max: 0}\n")
        with recipe.applied(r):
            self.assertEqual(retrieve.RRF_K, 7)
            self.assertEqual(retrieve.rrf_fuse.__defaults__, (7,))
            self.assertEqual(retrieve.SIG_WEIGHT, 0.5)
            self.assertEqual(retrieve.SCAN_JOIN_MAX, 0)
            self.assertEqual(retrieve.backend(), "scan")
            self.assertEqual(os.environ[self.ENV], "scan")
        self.assertEqual((retrieve.RRF_K, retrieve.SIG_WEIGHT, retrieve.SCAN_JOIN_MAX,
                          retrieve.rrf_fuse.__defaults__, os.environ.get(self.ENV)), before)

    def test_restored_on_exception(self):
        before = (retrieve.RRF_K, os.environ.get(self.ENV))
        r = self.recipe("name: k\nbackend: scan\nfusion: {rrf_k: 7}\n")
        with self.assertRaises(RuntimeError):
            with recipe.applied(r):
                raise RuntimeError("炸在作用域里")
        self.assertEqual((retrieve.RRF_K, os.environ.get(self.ENV)), before)

    def test_rrf_k_changes_fused_scores(self):
        """rrf_k 改动对融合分数真实生效（头名 = Σ 1/(k+rank)，k 不同分不同）。"""
        r1 = self.recipe("name: k1\nfusion: {rrf_k: 1}\n")
        r2 = self.recipe("name: k2\nfusion: {rrf_k: 500}\n")
        s1 = r1.search(self.items, "zipapp 冷启动", conn=self.conn)
        s2 = r2.search(self.items, "zipapp 冷启动", conn=self.conn)
        self.assertTrue(s1 and s2)
        self.assertEqual(s1[0]["id"], s2[0]["id"])
        self.assertNotEqual(s1[0]["score"], s2[0]["score"])

    def test_scan_backend_flagged_degraded(self):
        r = self.recipe("name: s\nbackend: scan\n")
        hits, explain = r.run(self.items, "zipapp 冷启动", conn=self.conn)
        self.assertEqual(explain["backend"], "scan")
        self.assertTrue(explain["degraded"])
        self.assertTrue(hits)

    def test_limit_clamps_window(self):
        r = self.recipe("name: w\nlimit: 1\n")
        hits, explain = r.run(self.items, "发布 zipapp", conn=self.conn)
        self.assertEqual(len(hits), 1)
        self.assertEqual(explain["effective"]["limit"], {"value": 1, "source": "recipe"})


# ── 3. 过滤代数 + 解释面 ─────────────────────────────────────────────

class TestFiltersAndExplain(Base):
    def test_kinds_whitelist(self):
        r = recipe.Recipe.parse("name: f\nfilters: {kinds: [semantic]}\n")
        hits, explain = r.run(self.items, "发布 zipapp", conn=self.conn)
        self.assertEqual(explain["filters"], {"in": 4, "out": 3})
        self.assertNotIn("m-0003", [h["id"] for h in hits])

    def test_kinds_not(self):
        r = recipe.Recipe.parse("name: f\nfilters: {kinds_not: [semantic]}\n")
        hits, explain = r.run(self.items, "操作步骤 冒烟 发布", conn=self.conn)
        self.assertEqual(explain["filters"]["out"], 1)
        self.assertEqual([h["id"] for h in hits], ["m-0003"])

    def test_chars_window(self):
        r = recipe.Recipe.parse("name: f\nfilters: {chars_max: 3}\n")
        _, explain = r.run(self.items, "发布 zipapp", conn=self.conn)
        self.assertEqual(explain["filters"]["out"], 1)   # 只剩「短」

    def test_channel_errors_reach_explain(self):
        """评审必改闭环：通道失败账到得了解释面（条件键 channel_errors）——
        evals/ablation 归因走本账，不透传则「异常/违约 vs 没注册」在阶梯行
        混同；成功零命中只在 channels 在场，不进 channel_errors。"""
        r = recipe.Recipe.parse("name: ce\n")
        saved = dict(retrieve._CHANNELS)
        retrieve._CHANNELS.clear()
        retrieve._CHANNELS.update({"boom": lambda *a: 1 / 0,
                                   "shape": lambda *a: 42,   # 违约返回形
                                   "zero": lambda *a: []})
        try:
            hits, explain = r.run(self.items, "发布 zipapp", conn=self.conn)
        finally:
            retrieve._CHANNELS.clear()
            retrieve._CHANNELS.update(saved)
        self.assertNotIn("boom", explain["channels"], "失败通道混进 channels 在场")
        self.assertNotIn("shape", explain["channels"], "违约返回形混进 channels 在场")
        self.assertIn("zero", explain["channels"],
                      "成功零命中的通道不在场（零命中 ≠ 缺席）")
        self.assertEqual(sorted(explain["channel_errors"]), ["boom", "shape"])
        self.assertIn("ZeroDivisionError", explain["channel_errors"]["boom"])
        self.assertIn("TypeError", explain["channel_errors"]["shape"])

    def test_no_filters_passthrough(self):
        r = recipe.Recipe.parse("name: f\n")
        _, explain = r.run(self.items, "发布 zipapp", conn=self.conn)
        self.assertEqual(explain["filters"]["in"], explain["filters"]["out"])

    def test_explain_shape(self):
        r = recipe.Recipe.parse("name: f\nlimit: 4\n")
        hits, explain = r.run(self.items, "zipapp 冷启动", conn=self.conn)
        self.assertEqual(explain["recipe"], "f")
        self.assertEqual(explain["schema"], recipe.RECIPE_SCHEMA)
        self.assertEqual(explain["channels"], ["fts", "scan"])   # 小库：双通道融合
        self.assertFalse(explain["degraded"])
        self.assertEqual(explain["hits"], len(hits))
        self.assertIn("filters", explain["defaults_fallback"])
        self.assertNotIn("limit", explain["defaults_fallback"])  # 上面声明过 limit
        self.assertTrue(explain["ms"] >= 0.0)


# ── 4. 网格出表且每配方自带数字（evals 联动）─────────────────────────

class TestGrid(Base):
    def setUp(self):
        super().setUp()
        self.grid_items = recipe_grid.build_items()
        fts_index.rebuild(self.conn, self.grid_items)

    def test_grid_rows_carry_numbers(self):
        """出表逐行带实测数字（hit@1 / hit@3 / ms_median），窗口与包含关系成立。"""
        recipes = [recipe.Recipe.default("default"),
                   recipe.Recipe.parse("name: kinds-procedural\n"
                                       "filters: {kinds: [procedural]}\n"
                                       "evals:\n"
                                       "  metrics:\n"
                                       "    hit@1: 0.0\n"
                                       "    hit@3: 0.0\n")]
        rows = recipe_grid.run_grid(recipes, list(TASKS), self.grid_items, self.conn)
        self.assertEqual([r["recipe"] for r in rows], ["default", "kinds-procedural"])
        for row in rows:
            for key in ("hit@1", "hit@3", "ms_median"):
                self.assertIsInstance(row[key], float, (row["recipe"], key))
            self.assertGreaterEqual(row["hit@3"], row["hit@1"])
            self.assertEqual(row["queries"], len(TASKS))
        # 基线档：冻结数据集为词面基线设计，10 题应全中（钉住，掉点即红）
        self.assertEqual(rows[0]["hit@1"], 1.0)
        # 过滤代数演示档：全 semantic 语料上 procedural 白名单 → 全零，且与声明对上
        self.assertEqual(rows[1]["hit@1"], 0.0)
        self.assertEqual(rows[1]["evals_check"], "ok")

    def test_builtin_grid_every_recipe_declares_numbers(self):
        """「每配方自带数字」不许只在手工配方上成立：内置 GRID 每档必须带
        evals.metrics 声明，且跑出来逐档与实测对上（声明漂移当场红）。"""
        recipes = recipe_grid.load_recipes(None)
        self.assertTrue(recipes)
        for r in recipes:
            self.assertIsNotNone(r.evals, r.name)
            self.assertIn("metrics", r.evals, r.name)
            self.assertEqual(r.evals["dataset"], DATASET_VERSION, r.name)
        rows = recipe_grid.run_grid(recipes, list(TASKS), self.grid_items, self.conn)
        for row in rows:
            self.assertEqual(row["evals_check"], "ok", row["recipe"])

    def test_grid_renders_markdown_with_declared_column(self):
        rows = recipe_grid.run_grid(recipe_grid.load_recipes(None),
                                    list(TASKS), self.grid_items, self.conn)
        table = recipe_grid.render_markdown(rows)
        self.assertIn("| default |", table)
        self.assertIn("hit@1", table)
        self.assertIn("declared", table)          # 声明数字列在表上可见
        self.assertIn("ok", table)                # 对账结果在表上可见
        self.assertNotIn("None", table)

    def test_grid_json_meta(self):
        rows = recipe_grid.run_grid([recipe.Recipe.default("default")],
                                    list(TASKS), self.grid_items, self.conn)
        table = recipe_grid.render_json(rows)
        self.assertEqual(table["glyph"], "㉘")
        self.assertEqual(table["schema"], recipe.RECIPE_SCHEMA)
        self.assertEqual(table["hit_k"], 3)

    def test_evals_check_matrix(self):
        measured = {"hit@1": 1.0, "hit@3": 1.0}
        self.assertEqual(recipe_grid.evals_check(None, measured), "-")
        self.assertEqual(recipe_grid.evals_check({"hit@3": 1.0}, measured), "ok")
        self.assertEqual(recipe_grid.evals_check({"hit@1": 0.99}, measured),
                         "drift(hit@1)")
        self.assertEqual(recipe_grid.evals_check({"miss@5": 0.5}, measured),
                         "drift(无同名指标)")
        # 整数声明的数字与浮点实测对得上（声明 0 / 实测 0.0 不算漂移）
        self.assertEqual(recipe_grid.evals_check({"hit@1": 0}, {"hit@1": 0.0}), "ok")

    def test_declared_dataset_must_match_frozen(self):
        """声明数字换数据集即失效：dataset 与冻结数据集不符 → RecipeError。"""
        (self.tmp / "wrong-ds.yaml").write_text(
            "name: wrong-ds\nevals:\n  dataset: other/9\n  metrics: {hit@1: 1.0}\n",
            encoding="utf-8")
        with self.assertRaises(recipe.RecipeError) as ctx:
            recipe_grid.load_recipes(str(self.tmp / "wrong-ds.yaml"))
        self.assertIn("dataset", str(ctx.exception))

    def test_load_recipes_from_directory(self):
        d = self.tmp / "recipes"
        d.mkdir()
        (d / "b.yaml").write_text("name: b\n", encoding="utf-8")
        (d / "a.yml").write_text("name: a\n", encoding="utf-8")
        (d / "ignored.txt").write_text("name: nope\n", encoding="utf-8")
        recipes = recipe_grid.load_recipes(str(d))
        self.assertEqual([r.name for r in recipes], ["a", "b"])   # 文件名序，确定性


if __name__ == "__main__":
    unittest.main(verbosity=2)
