#!/usr/bin/env python3
"""冻结语料 manifest 测试（M0-G2-3）—— 蓝图 ⑤⑯⑬㊼「语料 v1 先冻结 + recipe 公开」前置的可执行判据。

用法：
    python tests/test_freeze_manifest.py          # 全部
    python tests/test_freeze_manifest.py -v

分组（对应 evals/freeze_protocol.md / recipe_spec.md）：
  T-Families   族注册表：四族名单与 evals/registry.json ⑤⑯⑬㊼ 行 --suite 值同串
  T-Build      manifest 装配：未交付族=pending 带里程碑，不编 frozen 不丢条目
  T-Freeze     族级冻结：recipe-version 提取、缺 recipe/缺版本行必拒、sha 可复算
  T-Idempotent 幂等（验收口径）：两次运行 manifest sha 一致；跨根目录同内容同 sha
  T-Drift      冻结纪律（协议 §1）：--check 检出语料改/增/删、版本不 bump、幽灵族
  T-Docs       单源防漂移：两份规范文档与 freeze.py FAMILIES 互证
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))

from evals import freeze  # noqa: E402


def _make_family(root: Path, name: str, *, recipe_version: str = "v1",
                 files: dict[str, str] | None = None) -> Path:
    """在 root 下种一个最小可冻结族：recipe.md（带版本行）+ 若干语料文件。"""
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    body = "# recipe\n\nrecipe-version: %s\n\n构造步骤略。\n" % recipe_version
    (d / "recipe.md").write_text(body, encoding="utf-8")
    for rel, text in (files or {"corpus/cases.jsonl": '{"case": 1}\n'}).items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-freeze-t-"))
        self.root = self.tmp / "corpora"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestFamilies(unittest.TestCase):
    """T-Families 族注册表与 44 维注册表同串（协议 §2）。"""

    def setUp(self):
        self.dims = {d["glyph"]: d for d in json.loads(
            (REPO / "evals" / "registry.json").read_text(encoding="utf-8"))["dims"]}

    def test_family_roster_exact(self):
        # 四族精确名单（2026-11-18 M5-G1 评审必改补登记 pii_redteam_v1——
        # ⑯ 语料冻结锚点，登记前出数按试跑口径的协议 §0 前置自此满足；
        # v3.5.0-pre 剥离：dream-delta/dedup 两族随被裁模块回撤）
        self.assertEqual(list(freeze.FAMILIES),
                         ["contradictions", "pii_redteam_v1", "skills",
                          "curriculum"])

    def test_family_names_match_registry_suites(self):
        # 套件名同串：registry.json 对应维的 --suite 值必须含族名（漂移必红）。
        # 例外：pii_redteam_v1 的套件名是 `pii`（registry ⑯ 命令线 --suite pii，
        # 语料目录带版本后缀）——例外值由 FAMILIES meta 的 `suite` 键单源登记，
        # 不在测试里持第二张映射表。
        for family, meta in freeze.FAMILIES.items():
            with self.subTest(family=family):
                self.assertIn(meta["glyph"], self.dims)
                self.assertIn("--suite %s" % meta.get("suite", family),
                              self.dims[meta["glyph"]]["command"])

    def test_deliver_milestones_match_blueprint(self):
        # §5/§6 里程碑：⑤ 冻结交付在 M3，⑯ 在 M5（合规轴），⑬㊼ 在 M7
        self.assertEqual({f["deliver"] for f in freeze.FAMILIES.values()},
                         {"M3", "M5", "M7"})
        for family in ("contradictions",):
            self.assertEqual(freeze.FAMILIES[family]["deliver"], "M3")
        for family in ("skills", "curriculum"):
            self.assertEqual(freeze.FAMILIES[family]["deliver"], "M7")
        self.assertEqual(freeze.FAMILIES["pii_redteam_v1"]["deliver"], "M5")


class TestBuild(Base):
    """T-Build manifest 装配：空根全 pending。"""

    def test_empty_root_all_pending_with_milestone(self):
        m = freeze.build_manifest(self.root)
        self.assertEqual(m["corpora_root"], "evals/corpora")   # 固定相对串，非绝对路径
        self.assertEqual(len(m["families"]), len(freeze.FAMILIES))
        for family, entry in m["families"].items():
            self.assertEqual(entry["status"], "pending")
            self.assertEqual(entry["deliver"], freeze.FAMILIES[family]["deliver"])
            self.assertNotIn("corpus_sha256", entry)           # pending 不许带冻结字段

    def test_dir_without_recipe_stays_pending(self):
        (self.root / "curriculum").mkdir(parents=True)              # 半交付：目录在 recipe 不在
        (self.root / "curriculum" / "cases.jsonl").write_text("x", encoding="utf-8")
        m = freeze.build_manifest(self.root)
        self.assertEqual(m["families"]["curriculum"]["status"], "pending")

    def test_missing_corpus_root_equivalent_to_empty(self):
        # 「缺根 ≡ 空根」对照用显式空临时根（M3-G1-2 修订：原 None→默认根
        # 间接比较夹带「默认根为空」前提，该前提随冻结族交付
        # 到期——默认根现在合法地含冻结族，两 manifest 必然不同）。
        empty = self.tmp / "empty-root"
        empty.mkdir()
        self.assertEqual(freeze.manifest_sha256(freeze.build_manifest(self.root)),
                         freeze.manifest_sha256(freeze.build_manifest(empty)))


class TestFreeze(Base):
    """T-Freeze 族级冻结：判据逐条可执行。"""

    def test_frozen_entry_fields_complete(self):
        _make_family(self.root, "curriculum")
        entry = freeze.freeze_family("curriculum", self.root / "curriculum")
        self.assertEqual(entry["status"], "frozen")
        self.assertEqual(entry["recipe_version"], "v1")
        self.assertEqual(entry["glyph"], "㊼")
        self.assertEqual(entry["file_count"], 2)               # recipe + 语料文件

    def test_file_sha256_recomputable(self):
        _make_family(self.root, "curriculum", files={"corpus/cases.jsonl": '{"case": 1}\n'})
        entry = freeze.freeze_family("curriculum", self.root / "curriculum")
        by_path = {f["path"]: f for f in entry["files"]}
        import hashlib
        blob = (self.root / "curriculum" / "corpus" / "cases.jsonl").read_bytes()
        self.assertEqual(by_path["corpus/cases.jsonl"]["sha256"],
                         hashlib.sha256(blob).hexdigest())
        self.assertEqual(by_path["corpus/cases.jsonl"]["bytes"], len(blob))
        self.assertEqual(by_path["corpus/cases.jsonl"]["path"],
                         "corpus/cases.jsonl")                 # posix 斜杠（win32 也不许反斜杠）

    def test_missing_recipe_refused(self):
        (self.root / "curriculum").mkdir(parents=True)
        with self.assertRaises(freeze.FreezeError):
            freeze.freeze_family("curriculum", self.root / "curriculum")

    def test_recipe_without_version_line_refused(self):
        d = self.root / "curriculum"
        d.mkdir(parents=True)
        (d / "recipe.md").write_text("# recipe\n无版本行\n", encoding="utf-8")
        with self.assertRaises(freeze.FreezeError):
            freeze.freeze_family("curriculum", d)

    def test_recipe_version_non_v_shape_refused(self):
        # recipe_spec R2 须 v<N>：自由文本版本串没有全序，「recipe_version ≥ v1」
        # 的验收判据（协议前置段）无从执行——冻结时就拒，不许 'banana' 入 manifest。
        d = _make_family(self.root, "curriculum", recipe_version="banana")
        with self.assertRaises(freeze.FreezeError):
            freeze.freeze_family("curriculum", d)
        for bad in ("1", "v", "v01", "v1.1", "v-2"):
            _make_family(self.root, "curriculum", recipe_version=bad)
            with self.subTest(version=bad), self.assertRaises(freeze.FreezeError):
                freeze.freeze_family("curriculum", d)

    def test_corpus_sha_covers_content_and_paths(self):
        _make_family(self.root, "curriculum", files={"a.txt": "甲", "b.txt": "乙"})
        one = freeze.freeze_family("curriculum", self.root / "curriculum")
        _make_family(self.root, "curriculum", files={"a.txt": "甲", "b.txt": "丙"})
        two = freeze.freeze_family("curriculum", self.root / "curriculum")
        self.assertNotEqual(one["corpus_sha256"], two["corpus_sha256"])


class TestIdempotent(Base):
    """T-Idempotent 幂等（验收口径：两次运行 sha 一致）。"""

    def test_two_runs_identical_manifest_sha(self):
        _make_family(self.root, "contradictions")
        _make_family(self.root, "curriculum", recipe_version="v2")
        one = freeze.build_manifest(self.root)
        two = freeze.build_manifest(self.root)
        self.assertEqual(freeze.manifest_sha256(one),
                         freeze.manifest_sha256(two))

    def test_write_twice_identical_bytes_and_no_rewrite_when_same(self):
        out = self.tmp / "manifest.json"
        _make_family(self.root, "curriculum")
        sha1 = freeze.write_manifest(freeze.build_manifest(self.root), out)
        first = out.read_bytes()
        mtime1 = out.stat().st_mtime_ns
        sha2 = freeze.write_manifest(freeze.build_manifest(self.root), out)
        self.assertEqual(sha1, sha2)
        self.assertEqual(first, out.read_bytes())              # 逐字节一致
        self.assertEqual(mtime1, out.stat().st_mtime_ns)       # 内容同 → 跳过重写

    def test_idempotent_across_different_roots(self):
        # 跨根目录（跨机器的代理）：同内容不同绝对路径 → 族 corpus_sha 一致
        other = self.tmp / "elsewhere" / "corpora"
        _make_family(self.root, "skills")
        _make_family(other, "skills")
        a = freeze.freeze_family("skills", self.root / "skills")
        b = freeze.freeze_family("skills", other / "skills")
        self.assertEqual(a["corpus_sha256"], b["corpus_sha256"])
        self.assertEqual(a["files"], b["files"])

    def test_pycache_skipped_not_in_sha(self):
        _make_family(self.root, "curriculum")
        cache = self.root / "curriculum" / "__pycache__"
        cache.mkdir()
        (cache / "builder.cpython-312.pyc").write_bytes(b"\x00noise")
        entry = freeze.freeze_family("curriculum", self.root / "curriculum")
        self.assertEqual(entry["file_count"], 2)               # 缓存不进语料 sha


class TestDrift(Base):
    """T-Drift 冻结纪律（协议 §1）：--check 对账语义。"""

    def _seed(self) -> dict:
        _make_family(self.root, "curriculum")
        return freeze.build_manifest(self.root)

    def test_check_green_when_untouched(self):
        m = self._seed()
        self.assertEqual(freeze.check_manifest(m, self.root), [])

    def test_check_detects_content_change(self):
        m = self._seed()
        (self.root / "curriculum" / "corpus" / "cases.jsonl").write_text(
            '{"case": 2}\n', encoding="utf-8")
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("corpus_sha256 漂移" in d and "curriculum" in d for d in drifts))

    def test_check_detects_added_and_removed_files(self):
        m = self._seed()
        (self.root / "curriculum" / "extra.txt").write_text("新增", encoding="utf-8")
        self.assertTrue(freeze.check_manifest(m, self.root))
        (self.root / "curriculum" / "extra.txt").unlink()
        (self.root / "curriculum" / "corpus" / "cases.jsonl").unlink()
        self.assertTrue(freeze.check_manifest(m, self.root))

    def test_check_detects_recipe_version_change(self):
        m = self._seed()
        recipe = self.root / "curriculum" / "recipe.md"
        recipe.write_text(recipe.read_text(encoding="utf-8").replace("v1", "v2"),
                          encoding="utf-8")
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("recipe_version" in d for d in drifts))

    def test_check_detects_status_flip(self):
        m = self._seed()
        (self.root / "curriculum" / "recipe.md").unlink()           # 冻结态被拆回待交付
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("status" in d and "curriculum" in d for d in drifts))

    def test_check_detects_ghost_family_in_manifest(self):
        m = self._seed()
        m["families"]["phantom"] = {"status": "frozen"}
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("phantom" in d for d in drifts))

    def test_check_detects_manifest_header_drift(self):
        # 版本头也是对账对象：协议/规范升级（版本头 bump）后旧 manifest 必须重出，
        # 否则 --check 放行的是旧判据下的冻结（版本头此前不在账上，实测可漂）。
        m = self._seed()
        m["manifest_version"] = 999
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("manifest_version" in d for d in drifts))
        m = self._seed()
        m["protocol_version"] = "protocol/0"
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("protocol_version" in d for d in drifts))
        m = self._seed()
        m["recipe_spec_version"] = "recipe-spec/0"
        drifts = freeze.check_manifest(m, self.root)
        self.assertTrue(any("recipe_spec_version" in d for d in drifts))

    def test_check_collects_all_drifts_not_first_only(self):
        _make_family(self.root, "curriculum")
        _make_family(self.root, "skills")
        m = freeze.build_manifest(self.root)                   # curriculum 与 skills 皆冻结
        (self.root / "curriculum" / "corpus" / "cases.jsonl").write_text(
            '{"case": 8}\n', encoding="utf-8")                 # curriculum：只动内容
        (self.root / "skills" / "corpus" / "cases.jsonl").write_text(
            '{"case": 9}\n', encoding="utf-8")
        (self.root / "skills" / "recipe.md").write_text(
            "# recipe\nrecipe-version: v9\n", encoding="utf-8")  # skills：内容+版本
        drifts = freeze.check_manifest(m, self.root)
        self.assertEqual(len(drifts), 3)                       # 收齐再报，不遇错即停


class TestDocs(unittest.TestCase):
    """T-Docs 单源防漂移：规范文档与 freeze.py 互证。"""

    def test_protocol_names_all_families_and_glyphs(self):
        text = (REPO / "evals" / "freeze_protocol.md").read_text(encoding="utf-8")
        for family, meta in freeze.FAMILIES.items():
            self.assertIn("`%s`" % family, text)
            self.assertIn(meta["glyph"], text)

    def test_recipe_spec_names_all_families(self):
        text = (REPO / "evals" / "recipe_spec.md").read_text(encoding="utf-8")
        for family in freeze.FAMILIES:
            self.assertIn("`%s`" % family, text)

    def test_doc_versions_match_constants(self):
        # 文档头版本与 freeze.py 常量互钉（改语义必同步 bump，协议/规范头注）
        proto = (REPO / "evals" / "freeze_protocol.md").read_text(encoding="utf-8")
        spec = (REPO / "evals" / "recipe_spec.md").read_text(encoding="utf-8")
        self.assertIn("`%s`" % freeze.PROTOCOL_VERSION, proto)
        self.assertIn("`%s`" % freeze.RECIPE_SPEC_VERSION, spec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
