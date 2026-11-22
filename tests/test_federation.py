#!/usr/bin/env python3
"""federation 测试（M6-G2-1）——验收口径的可执行化身。

真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4㉞「git 即 Dolt：push/pull 走普通
git remote，frontmatter 字段级三路合并（时间戳取新）；冲突入 quarantine」
+ §5 验收矩阵行 ㉞「双克隆同步+time-travel；字段级合并断言；冲突入隔离」
+ 上限表 ㉞ 判据（Dolt push-pull/schema guard 的我方兑现）。

验收口径 ↔ 分组对应（组内测试号与 CHANGELOG/蓝图登记引用对齐）：
  A 双克隆同步        验收「双克隆同步」「字段级合并断言」「冲突入隔离」
              的闭环：异字段双改 → 字段级合并 + 推拉全链三头收敛（A1）；
              同字段双改判不清 → 本地保留 ours + 远端版本入 quarantine/
              （副本带 quarantine_reason/quarantined_at）+ 一跳后对端采纳
              裁决收敛（A2）；时戳可判 → 新者胜、resolved 留痕、零隔离
              副本、推拉闭环（A3）；non-fast-forward 回执与拉后推平（A4）；
              theirs-new 导入 + theirs-deleted 本地保留（红线 1，A5）；
              双侧同时分叉 → 后合并者裁决不楔死（A6）
  B 合并驱动单元      merge_detail 纯函数面：outcome 矩阵逐态（B1）、正文
              三路与时戳（B2）、键序/同意删键/零 churn（B3）、损坏面
              不消费（B4）、损坏等值快路径可达（B5）
  C 边界与治理        只读阀（C1）、vault 受限炸响（C2，GIT_RESTRICTED
              声明不含 push/pull——真源 vault.py GIT_RESTRICTED）、git 缺
              席 V5 旗标（C3）、remote 面卫生（C4）、bootstrap 导入 +
              unrelated-history 拒绝（C5）、脏树参与合并（C6）、travel 态
              拒绝（C7）
  D 同步面收口        恶意远端树名词法闸（D1，../ 子树名/win32 反斜杠段/
              三级 .. 出根/quarantine stem 逃逸/尾点尾空格保留名，零越界
              写盘+errors 留证）、quarantine C2 不出快照面（D2：副本
              untracked、合并快照/远端树零携带、auto_commit no-changes）、
              手工 stage 的副本同拒（D2b）与 bootstrap 形态同拒（D2c，
              空仓 diff --cached 照常列暂存项）、损坏修复收敛（D3）、副本
              覆盖式治理（D4：同 rel+同 theirs 字节覆盖同一副本）、strict
              读 IO 失败留账（D5）、落盘写失败留账（D7，H2 写半边）、
              多分支远端定位当前分支对应（D6，不靠 FETCH_HEAD 行序）、
              byte-stable config 失败与 quarantine-write 支路回执（D8，
              ⑤失败语义契约钉）、存量 remote ext:: URL 复检（D9）

**本批边界（如实钉住）**：CLI 面（`eco sync push/pull`）未落显式留账（随
接线批）；time-travel 面归 tests/test_gitops.py（M6-G1），本文件不重复
承证——§5 行 ㉞ 的 time-travel 半边由该文件承证。

运行：
    python tests/test_federation.py         # 全部（run_tests.py federation
    python tests/test_federation.py -v      #  组已注册）
"""
from __future__ import annotations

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

from memory_ecology import gitops, paths, store, sync, vault   # noqa: E402
from memory_ecology import root as rootmod                     # noqa: E402
from memory_ecology.root import init_root                      # noqa: E402

FM = {"id": "", "type": "semantic", "status": "active", "fate": "retained",
      "scope": "global", "occurrences": "1", "session_count": "1",
      "fp": "", "source": ""}


def fmtext(fm: dict, body: str) -> str:
    """store.dump_frontmatter 同形字节（B 组纯函数面构造三版用）。"""
    return store.dump_frontmatter(fm, body)


class FederationBase(unittest.TestCase):
    """origin 裸仓 + 双克隆 A/B 沙盒（每个测试一套完整联邦，互不串台）。

    拓扑：A 建根→seed m1→auto_commit→push（origin=base0）→ git clone 出 B
    →init_root(B)。两克隆共享 base0 历史，此后各自演化互不可见——双克隆
    同步冲突/合并的原料（验收「双克隆同步」的fixture本体）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-fed-"))
        self.origin = self.tmp / "origin.git"
        self.a_path = self.tmp / "clone-a"
        self.b_path = self.tmp / "clone-b"
        rc, _out, err = gitops._git(self.tmp, "init", "--bare", "--template=",
                                    str(self.origin))
        self.assertEqual(rc, 0, err)
        self.a = init_root(self.a_path)
        self.seed(self.a, "m1", "alpha body")
        self.auto(self.a)
        r = sync.push(self.a, "origin", url=str(self.origin))
        self.assertTrue(r["ok"] and r["pushed"], r)
        # 克隆带 -c core.autocrlf=false：fixture 字节稳定前提（全局
        # autocrlf=true 的机器上克隆工作树会被换行翻面，ours/base 逐字节
        # 对拍全部失真——运行期 sync._ensure_byte_stable 同一前提）
        rc, _out, err = gitops._git(self.tmp, "-c", "core.autocrlf=false",
                                    "clone", str(self.origin),
                                    str(self.b_path))
        self.assertEqual(rc, 0, err)
        self.b = init_root(self.b_path)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 操纵助手 ----

    def seed(self, root, name: str, body: str, **extra) -> Path:
        fm = dict(FM, id=name, created=paths.now(), first_seen=paths.today(),
                  last_seen=paths.today(), last_verified=paths.today(),
                  **extra)
        return root.write_item(name, fm, body)

    def edit(self, root, name: str, field: str, value: str,
             body: str | None = None, **extra) -> None:
        """改一条 detail 的 frontmatter 字段（工作树直改，commit 走 auto）。"""
        it = root.item(name)
        self.assertIsNotNone(it, name)
        fm = dict(it["fm"], **{field: value}, **extra)
        root.write_item(name, fm, body if body is not None else it["body"])

    def auto(self, root) -> dict:
        return gitops.auto_commit(root, trigger="maintain")

    def head(self, root) -> str:
        return gitops.status(root)["head"]

    def origin_head(self) -> str:
        rc, out, err = gitops._git(self.origin, "rev-parse", "HEAD")
        self.assertEqual(rc, 0, err)
        return out.strip()

    def assert_converged(self, *roots):
        """三头收敛断言：各克隆 HEAD 与 origin tip 相等（推拉闭环闭合）。"""
        oh = self.origin_head()
        for r in roots:
            self.assertEqual(self.head(r), oh, "未收敛")


# ── A 双克隆同步（验收「双克隆同步」「字段级合并断言」「冲突入隔离」）────

class TestFederationLoop(FederationBase):

    def test_field_level_merge_full_loop_convergence(self):
        """A1（验收「字段级合并断言」）：A 改 scope、B 改 occurrences——同
        文件异字段双改经字段级三路合并取并集（互不覆盖），推拉全链
        （B push → A push 撞 → A pull 合并 → A push → B pull → B push →
        A pull）后三头收敛；合并 commit 是双亲（本地史+远端史都可达），
        git_log 账行带 ref（ref↔账行坐标面）。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        rj = sync.push(self.a, "origin")
        self.assertFalse(rj["ok"], rj)
        self.assertEqual(rj["why"], "non-fast-forward", rj)
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["files"]["merged"], 1, r)
        self.assertEqual(r["conflicts"], [], r)
        self.assertEqual(r["quarantined"], [], r)
        self.assertTrue(r["committed"] and r["ref"], r)
        fm = self.a.item("m1")["fm"]
        self.assertEqual(fm["scope"], "alpha", "本地字段保留")
        self.assertEqual(fm["occurrences"], "3", "远端字段并入")
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rb = sync.pull(self.b, "origin")
        self.assertTrue(rb["ok"] and not rb["conflicts"], rb)
        fm_b = self.b.item("m1")["fm"]
        self.assertEqual(fm_b["scope"], "alpha", "B 收敛")
        self.assertEqual(fm_b["occurrences"], "3")
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r2 = sync.pull(self.a, "origin")
        self.assertTrue(r2["ok"] and not r2["conflicts"], r2)
        self.assert_converged(self.a, self.b)
        conn = self.a.connect_ro()
        try:
            rows = conn.execute(
                "SELECT ref, subject FROM git_log ORDER BY rowid").fetchall()
        finally:
            conn.close()
        hit = [x for x in rows
               if x["ref"] == r["ref"] and "sync-pull" in x["subject"]]
        self.assertTrue(hit, rows)
        rc, raw, _err = gitops._git(self.a_path, "cat-file", "-p", "HEAD")
        self.assertEqual(rc, 0)
        self.assertEqual(raw.count("\nparent "), 2,
                         "合并 commit 双亲（本地史+远端史都可达）：%s" % raw)

    def test_conflict_quarantined_ours_kept(self):
        """A2（验收「冲突入隔离」）：A/B 同改 scope 双向分叉、时戳判不清
        （created 同源相等、无 updated）→ pull 本地保留 ours、远端版本复制
        进 quarantine/（副本 frontmatter 带 theirs 值 + quarantine_reason
        「sync-pull field-conflict: … (kept ours)」+ quarantined_at 可解析，
        gates.quarantine_copy 同款形态），裁决拓扑合并 commit 照落；副本是
        **本地证据不进快照**（C2 裁决——push 推全部可达历史，进历史=外携）
        ：合并 commit 内容与远端树都零 quarantine 条目。推上远端后对端
        一跳采纳裁决收敛——判不清不冒充收敛，裁决经合并快照传播（隔离的
        是拒收/冲突原文，不是裁决结论）。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        self.assertEqual(sync.push(self.a, "origin")["why"],
                         "non-fast-forward")
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["conflicts"], ["detail/m1.md"], r)
        self.assertEqual(r["files"]["merged"], 0, r)
        self.assertEqual(len(r["quarantined"]), 1, r)
        q = Path(r["quarantined"][0])
        self.assertTrue(q.is_file() and q.parent == self.a_path / "memories"
                        / "quarantine", q)
        qfm, qbody = store.parse_frontmatter(paths.read_text(q))
        self.assertEqual(qfm["scope"], "beta", "远端版本在副本里")
        self.assertIn("sync-pull field-conflict", qfm["quarantine_reason"])
        self.assertIn("scope", qfm["quarantine_reason"])
        self.assertIn("kept ours", qfm["quarantine_reason"])
        self.assertIsNotNone(paths.parse_ts(qfm["quarantined_at"]))
        self.assertEqual(self.a.item("m1")["fm"]["scope"], "alpha", "ours 保留")
        self.assertTrue(r["committed"] and r["ref"], "裁决拓扑合并照落")
        rc, names, _err = gitops._git(self.a_path, "show", "--name-only",
                                      "--format=", r["ref"])
        self.assertEqual(rc, 0)
        self.assertNotIn("memories/quarantine/", names,
                         "副本不进合并快照（C2）：%s" % names)
        self.assertTrue(sync.push(self.a, "origin")["pushed"],
                        "裁决推上远端")
        rc, remote_ls, _err = gitops._git(self.origin, "ls-tree", "-r",
                                          "--name-only", "HEAD")
        self.assertEqual(rc, 0)
        self.assertNotIn("memories/quarantine/", remote_ls,
                         "远端树零 quarantine（C2）：%s" % remote_ls)
        self.assertTrue(q.is_file(), "副本本地留证不删")
        rb = sync.pull(self.b, "origin")
        self.assertTrue(rb["ok"] and not rb["conflicts"], rb)
        self.assertEqual(self.b.item("m1")["fm"]["scope"], "alpha",
                         "对端采纳裁决（base==ours → theirs-take）")
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        self.assertTrue(sync.pull(self.a, "origin")["ok"])
        self.assert_converged(self.a, self.b)

    def test_timestamp_resolution_newer_wins(self):
        """A3（机制行「时间戳取新」）：同改 scope 双向分叉、双侧 updated
        可判先后 → 新侧胜（resolved 留痕）、零隔离副本；ours 胜的内容零
        落盘但**拓扑合并 commit 照落**（不合流 push 永远 non-fast-forward
        ——推拉闭环要求），推平后对端 pull 收敛到新侧值。"""
        self.edit(self.a, "m1", "scope", "alpha",
                  updated="2026-11-22T10:00:00")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta",
                  updated="2026-11-22T09:00:00")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        self.assertEqual(sync.push(self.a, "origin")["why"],
                         "non-fast-forward")
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["conflicts"], [], r)
        self.assertEqual(r["quarantined"], [], r)
        self.assertTrue(any("scope->ours" in x
                            for x in r["resolved_fields"]), r)
        self.assertEqual(self.a.item("m1")["fm"]["scope"], "alpha", "新侧胜")
        self.assertTrue(r["committed"], "拓扑合并（内容零落盘也 commit）")
        self.assertTrue(sync.push(self.a, "origin")["pushed"],
                        "时戳裁决后推拉闭环")
        self.assertTrue(sync.pull(self.b, "origin")["ok"])
        self.assertEqual(self.b.item("m1")["fm"]["scope"], "alpha",
                         "对端收敛到新侧")
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        self.assertTrue(sync.pull(self.a, "origin")["ok"])
        self.assert_converged(self.a, self.b)

    def test_simultaneous_conflict_last_merge_adjudicates(self):
        """A6：双侧同时分叉的交错——A 先推 alpha，B 拉到 alpha 判不清
        （保留 beta + 本地隔离 alpha）→ B 的裁决随合并快照推上远端 → A 纯
        fast-forward 采纳 beta——双侧同时冲突不楔死，后合并者裁决、全联邦
        收敛。隔离副本**不随树流动**（C2 裁决）：证据副本各根自留（B 根有
        一份 alpha 副本，A 根零副本零 added），跨克隆流动的只有裁决结论。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta")
        self.auto(self.b)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rb = sync.pull(self.b, "origin")
        self.assertEqual(rb["conflicts"], ["detail/m1.md"], rb)
        self.assertEqual(len(rb["quarantined"]), 1, rb)
        self.assertEqual(self.b.item("m1")["fm"]["scope"], "beta", "B 保留己见")
        self.assertTrue(sync.push(self.b, "origin")["pushed"],
                        "B 的裁决推上远端")
        ra = sync.pull(self.a, "origin")
        self.assertTrue(ra["ok"] and not ra["conflicts"], ra)
        self.assertEqual(ra["files"]["taken"], 1, ra)
        self.assertEqual(ra["files"]["added"], 0, ra)
        self.assertEqual(self.a.item("m1")["fm"]["scope"], "beta",
                         "A 采纳 B 的裁决")
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        self.assertTrue(sync.pull(self.b, "origin")["ok"])
        self.assert_converged(self.a, self.b)
        qa = list((self.a_path / "memories" / "quarantine").glob("m1.*.md"))
        qb = list((self.b_path / "memories" / "quarantine").glob("m1.*.md"))
        self.assertEqual(qa, [], "B 的证据副本不出 B 根（C2）")
        self.assertEqual(len(qb), 1, "B 本地留自己的证据副本")

    def test_non_fast_forward_then_pull_push_flat(self):
        """A4：落后方 push → why="non-fast-forward" ok:False（提示先 pull，
        不硬推）；pull 合并后 push 一次推平。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        rj = sync.push(self.a, "origin")
        self.assertFalse(rj["ok"] and rj["pushed"], rj)
        self.assertEqual(rj["why"], "non-fast-forward", rj)
        self.assertTrue(sync.pull(self.a, "origin")["ok"])
        rp = sync.push(self.a, "origin")
        self.assertTrue(rp["ok"] and rp["pushed"], rp)
        self.assertEqual(self.origin_head(), self.head(self.a))

    def test_theirs_new_import_and_theirs_deleted_kept(self):
        """A5：远端新建条目 pull 后导入（added，内容与远端一致）；远端删除 →
        红线 1 本地保留不追删（kept_deleted 留痕、文件仍在盘上）——同步面
        永不把远端删除复原成本地物理删除。"""
        self.seed(self.a, "m3", "gamma body")
        self.auto(self.a)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        r = sync.pull(self.b, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["files"]["added"], 1, r)
        m3 = self.b_path / "memories" / "detail" / "m3.md"
        self.assertTrue(m3.is_file())
        it = self.b.item("m3")
        self.assertIsNotNone(it)
        self.assertEqual(it["body"], "gamma body", "导入内容一致")
        # 远端侧手工删除（模拟外部 git 操作）并推送
        rc, _out, err = gitops._git(self.a_path, "rm", "-q",
                                    "memories/detail/m3.md")
        self.assertEqual(rc, 0, err)
        rc, _out, _err = gitops._git(self.a_path, "-c", "commit.gpgsign=false",
                                     "commit", "-m", "manual delete", "--",
                                     "memories")
        self.assertEqual(rc, 0)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rd = sync.pull(self.b, "origin")
        self.assertTrue(rd["ok"], rd)
        self.assertEqual(rd["files"]["kept_deleted"], 1, rd)
        self.assertTrue(m3.is_file(), "红线 1：远端删除不追删")


# ── B 合并驱动单元（merge_detail 纯函数面）────────────────────────────

class TestMergeDetail(unittest.TestCase):
    BASE = fmtext({"id": "m1", "scope": "global", "occurrences": "1"},
                  "alpha body")

    def tri(self, base, ours, theirs):
        return sync.merge_detail(base, ours, theirs)

    def test_outcome_matrix(self):
        """B1：outcome 矩阵逐态——clean/theirs-new（导入）/ours-new（不动）/
        ours-deleted（本地缺失=删除是 ours：远端未动保留删除、远端已改
        delete/modify 冲突）/theirs-deleted（保留不追删）/
        theirs-take（本地未动逐字节取远端）/ours-keep（远端未动零落盘）/
        merged/conflict。"""
        base = self.BASE
        self.assertEqual(self.tri(base, base, base)["outcome"], "clean")
        self.assertEqual(self.tri(None, None, base),
                         {"outcome": "theirs-new", "text": base,
                          "conflicts": [], "resolved": {}, "ts_rule": False})
        r = self.tri(None, base, None)
        self.assertEqual(r["outcome"], "ours-new")
        self.assertIsNone(r["text"])
        r = self.tri(base, None, base)     # base 在场/ours 删/theirs 未动
        self.assertEqual((r["outcome"], r["text"]),
                         ("ours-deleted", None))   # 三路删除胜，零落盘
        r = self.tri(base, None, None)     # 双删同意 → clean（等值快路径）
        self.assertEqual(r["outcome"], "clean")
        r = self.tri(base, base, None)
        self.assertEqual((r["outcome"], r["text"]), ("theirs-deleted", None))
        theirs = fmtext({"id": "m1", "scope": "global", "occurrences": "3"},
                        "alpha body")
        r = self.tri(base, None, theirs)   # 本地删/远端改 → 判不清
        self.assertEqual(r["outcome"], "conflict", r)
        self.assertEqual(r["conflicts"], ["(delete/modify)"])
        self.assertIsNone(r["text"])
        r = self.tri(base, base, theirs)
        self.assertEqual((r["outcome"], r["text"]), ("theirs-take", theirs))
        r = self.tri(base, theirs, base)
        self.assertEqual((r["outcome"], r["text"]), ("ours-keep", None))

    def test_field_merge_union_and_conflict(self):
        """B1 续：异字段双改 → merged 取并集（互不覆盖）；同字段双改无时戳
        → conflict（text=None 全有全无，不写半合成混杂文件）。"""
        base = self.BASE
        ours = fmtext({"id": "m1", "scope": "alpha", "occurrences": "1"},
                      "alpha body")
        theirs = fmtext({"id": "m1", "scope": "global", "occurrences": "3"},
                        "alpha body")
        r = self.tri(base, ours, theirs)
        self.assertEqual(r["outcome"], "merged", r)
        mfm, _ = store.parse_frontmatter(r["text"])
        self.assertEqual(mfm["scope"], "alpha")
        self.assertEqual(mfm["occurrences"], "3")
        beta = fmtext({"id": "m1", "scope": "beta", "occurrences": "1"},
                      "alpha body")
        r = self.tri(base, ours, beta)
        self.assertEqual(r["outcome"], "conflict", r)
        self.assertIsNone(r["text"])
        self.assertEqual(r["conflicts"], ["scope"], r)
        self.assertEqual(r["resolved"], {})

    def test_timestamp_takes_newer(self):
        """B2（机制行「时间戳取新」）：updated 可判先后 → 新侧值胜并留
        resolved/ts_rule 痕；ours 新且无他改 → 合成==ours 逐字节 → 降级
        ours-keep 零 churn；theirs 新 → 收敛为 theirs-take 逐字节；单侧缺
        时戳/相等 → 判不清 conflict（不奖励不守纪律的写面）。"""
        base = self.BASE
        ours = fmtext({"id": "m1", "scope": "alpha", "occurrences": "1",
                       "updated": "2026-11-22T10:00:00"}, "alpha body")
        theirs = fmtext({"id": "m1", "scope": "beta", "occurrences": "1",
                         "updated": "2026-11-22T09:00:00"}, "alpha body")
        r = self.tri(base, ours, theirs)   # ours 新
        self.assertEqual(r["outcome"], "ours-keep", r)   # 零 churn
        self.assertTrue(r["ts_rule"])
        self.assertEqual(r["resolved"], {"scope": "ours", "updated": "ours"})
        r = self.tri(base, theirs, ours)   # theirs 新
        self.assertEqual(r["outcome"], "theirs-take", r)
        self.assertEqual(r["text"], ours, "逐字节收敛")
        self.assertEqual(r["resolved"]["scope"], "theirs")
        # 混合：ours 新但 theirs 独改 occurrences → 冲突值 ours + 独改值 theirs
        theirs2 = fmtext({"id": "m1", "scope": "beta", "occurrences": "7",
                          "updated": "2026-11-22T09:00:00"}, "alpha body")
        r = self.tri(base, ours, theirs2)
        self.assertEqual(r["outcome"], "merged", r)
        mfm, _ = store.parse_frontmatter(r["text"])
        self.assertEqual(mfm["scope"], "alpha")
        self.assertEqual(mfm["occurrences"], "7")
        # 时戳相等 → 判不清
        tie = fmtext({"id": "m1", "scope": "beta", "occurrences": "1",
                      "updated": "2026-11-22T10:00:00"}, "alpha body")
        self.assertEqual(self.tri(base, ours, tie)["outcome"], "conflict")
        # 单侧缺时戳 → 判不清（不默认判旧）
        nots = fmtext({"id": "m1", "scope": "beta", "occurrences": "1"},
                      "alpha body")
        self.assertEqual(self.tri(base, ours, nots)["outcome"], "conflict")
        # created 回退键也可判
        oc = fmtext({"id": "m1", "scope": "alpha", "created":
                     "2026-11-22T10:00:00"}, "alpha body")
        tc = fmtext({"id": "m1", "scope": "beta", "created":
                     "2026-11-22T09:00:00"}, "alpha body")
        r = self.tri(base, oc, tc)
        self.assertEqual(r["resolved"]["scope"], "ours", r)

    def test_body_three_way(self):
        """B2 续：正文按同款三路整体裁决（不逐行 diff——蓝图只钉 frontmatter
        字段级，行级合并留账）：单侧改直取、双侧改无时戳 conflict("(body)")、
        有时戳新侧胜。"""
        base = fmtext({"id": "m1"}, "base body")
        ours = fmtext({"id": "m1"}, "ours body")
        theirs = fmtext({"id": "m1"}, "theirs body")
        self.assertEqual(self.tri(base, ours, base)["outcome"], "ours-keep")
        r = self.tri(base, base, theirs)
        self.assertEqual((r["outcome"], r["text"]),
                         ("theirs-take", theirs))
        r = self.tri(base, ours, theirs)
        self.assertEqual(r["outcome"], "conflict", r)
        self.assertEqual(r["conflicts"], ["(body)"], r)
        new = fmtext({"id": "m1", "updated": "2026-11-22T10:00:00"},
                     "ours body")
        old = fmtext({"id": "m1", "updated": "2026-11-22T09:00:00"},
                     "theirs body")
        r = self.tri(base, new, old)
        self.assertEqual(r["resolved"].get("(body)"), "ours", r)

    def test_key_order_deletion_agreement_zero_churn(self):
        """B3：键序 = ours 序为基 + theirs 新增键尾接（对本地位移最小、输出
        确定）；键的删除裁决（单侧删/双删同意）；theirs 改写法不改值 →
        合成==ours 零落盘。"""
        base = fmtext({"a": "0", "b": "2"}, "x")
        ours = fmtext({"a": "1", "b": "2"}, "x")
        theirs = fmtext({"c": "3", "a": "1", "b": "2"}, "x")
        r = self.tri(base, ours, theirs)
        self.assertEqual(r["outcome"], "merged", r)
        self.assertLess(r["text"].index("c: 3"), r["text"].index("\n---\n"))
        mfm, _ = store.parse_frontmatter(r["text"])
        self.assertEqual(list(mfm), ["a", "b", "c"], "新增键尾接")
        # 单侧删键（他侧未动）→ 删方胜
        base2 = fmtext({"id": "m1", "z": "1"}, "b")
        noz = fmtext({"id": "m1"}, "b")
        self.assertEqual(self.tri(base2, noz, base2)["outcome"], "ours-keep")
        r = self.tri(base2, base2, noz)
        self.assertEqual((r["outcome"], r["text"]), ("theirs-take", noz))
        # 双删同意 → 键不复活
        r = self.tri(base2, noz, noz)
        self.assertEqual(r["outcome"], "clean", r)
        # 引号形态对宽松解析器是不同的值（store.parse_frontmatter 不剥引号，
        # 与全系统读面同口径）——本地未动时逐字节取远端，不冒充零变化
        ours3 = fmtext({"k": "1"}, "body")
        theirs3 = fmtext({"k": "'1'"}, "body")
        r = self.tri(ours3, ours3, theirs3)
        self.assertEqual((r["outcome"], r["text"]), ("theirs-take", theirs3),
                         r)

    def test_damaged_frontmatter_not_consumed(self):
        """B4（H2 同步面口径）：坏 frontmatter 的解析结果不可信，字段级驱动
        不消费——双侧互异且有损坏 → conflict("(damaged)")（调用方入隔离），
        不把"全文当正文"的解析垃圾写回盘。损坏形态=写了 frontmatter 块但
        缺结束分隔符（store.damage_reason 的判定口径：完全无 frontmatter 的
        老文件不算损坏，是宽松解析的合法输入）。"""
        base = self.BASE
        broken = "---\nid: m1\nscope: alpha\n"   # 开了块没有闭合 ---
        self.assertTrue(store.damage_reason(broken), "fixture 必须真损坏")
        theirs = fmtext({"id": "m1", "scope": "beta", "occurrences": "1"},
                        "alpha body")
        r = self.tri(base, broken, theirs)
        self.assertEqual(r["outcome"], "conflict", r)
        self.assertEqual(r["conflicts"], ["(damaged)"], r)
        self.assertIsNone(r["text"])
        # 远端损坏同样不取
        r = self.tri(base, theirs, broken)
        self.assertEqual(r["outcome"], "conflict", r)
        self.assertEqual(r["conflicts"], ["(damaged)"], r)

    def test_damaged_fast_paths_reachable(self):
        """B5（damage 闸次序）：等值快路径先于损坏闸——①base==ours 同为
        损坏字节、theirs 整改 → theirs-take（远端修复面，损坏文件自动收敛
        ——闸曾挡在快路径前时此面不可达）；②ours 损坏、theirs==base →
        ours-keep 零落盘（不每轮投隔离副本）；③远端删除+本地损坏 →
        theirs-deleted（不写只有 reason 无正文的空副本）；④远端新建即损坏
        字节 → theirs-new 原样导入（字节导入面不消费解析，H2 可见性归扫描
        面）。合成路径损坏仍在闸上（B4 原钉不回归）。"""
        broken = "---\nid: m1\nscope: alpha\n"   # 开了块没有闭合（B4 同款）
        self.assertTrue(store.damage_reason(broken), "fixture 必须真损坏")
        repaired = fmtext({"id": "m1", "scope": "alpha", "occurrences": "1"},
                          "alpha body")
        r = self.tri(broken, broken, repaired)     # ① base==ours 损坏
        self.assertEqual((r["outcome"], r["text"]), ("theirs-take", repaired))
        r = self.tri(repaired, broken, repaired)   # ② theirs==base
        self.assertEqual((r["outcome"], r["text"]), ("ours-keep", None))
        r = self.tri(repaired, broken, None)       # ③ 远端删除+本地损坏
        self.assertEqual((r["outcome"], r["text"]), ("theirs-deleted", None))
        r = self.tri(None, None, broken)           # ④ 远端新建即损坏
        self.assertEqual((r["outcome"], r["text"]), ("theirs-new", broken))
        r = self.tri(repaired, broken,
                     fmtext({"id": "m1", "scope": "beta"}, "x"))
        self.assertEqual(r["outcome"], "conflict", "合成路径闸不回归")
        self.assertEqual(r["conflicts"], ["(damaged)"])


# ── C 边界与治理（只读阀 / vault / V5 旗标 / remote 卫生 / bootstrap）──

class TestBoundaries(FederationBase):

    def test_readonly_root_refused_zero_mutation(self):
        """C1：只读根 push/pull 拒绝（与写命令 readonly 同阀）——零建仓零
        fetch 零合并零快照。"""
        ro = rootmod.Root(self.a_path)
        ro.readonly = True
        rp = sync.push(ro, "origin")
        self.assertFalse(rp["ok"], rp)
        self.assertEqual(rp["why"], "root-readonly", rp)
        rl = sync.pull(ro, "origin")
        self.assertFalse(rl["ok"], rl)
        self.assertEqual(rl["why"], "root-readonly", rl)

    def test_vault_root_git_restricted(self):
        """C2：vault 根 push/pull 一律 GitRestrictedError 炸响（fail-closed）
        ——vault.GIT_RESTRICTED 声明 allowed 只含 add/commit/status/log，
        remote 面不在内；声明是真源，零突变。"""
        self.auto(self.a)
        r = vault.enable(self.a_path)
        self.assertTrue(r["ok"], r)
        tree0 = self.tree_state()
        with self.assertRaises(gitops.GitRestrictedError):
            sync.push(self.a, "origin")
        with self.assertRaises(gitops.GitRestrictedError):
            sync.pull(self.a, "origin")
        self.assertEqual(self.tree_state(), tree0, "拒绝零突变")

    def test_no_git_capability_flag(self):
        """C3：git 缺席 = 能力流关闭（V5 旗标语义）——push/pull 收 why=
        "no-git" 回执，不假装等价、不建半截仓。"""
        fresh = self.tmp / "clone-nogit"
        root = init_root(fresh)
        with mock.patch.object(gitops, "available", return_value=False):
            rp = sync.push(root, "origin")
            self.assertFalse(rp["ok"], rp)
            self.assertEqual(rp["why"], "no-git", rp)
            rl = sync.pull(root, "origin")
            self.assertFalse(rl["ok"], rl)
            self.assertEqual(rl["why"], "no-git", rl)
        self.assertFalse((fresh / ".git").exists())

    def test_remote_hygiene(self):
        """C4：remote 面卫生——坏名（选项注入面）、ext:: 任意命令传输、
        `-` 前缀 URL、缺 remote、URL 与现值不符一律拒绝（remote 重指向是
        显式动作，同步面不静默改道）。"""
        for bad in ("", "-x", "a" * 50, "or igin"):
            r = sync.push(self.a, bad)
            self.assertEqual(r["why"], "bad-remote-name", (bad, r))
        for bad_url in ("ext::sh -c evil", "EXT::x", "-upload-pack=evil"):
            r = sync.push(self.a, "up", url=bad_url)
            self.assertEqual(r["why"], "bad-remote-url", (bad_url, r))
        r = sync.push(self.a, "origin")   # setUp 已配 url，无参复用放行
        self.assertTrue(r["ok"] or r["why"] == "non-fast-forward", r)
        r = sync.push(self.a, "origin", url=str(self.tmp / "elsewhere.git"))
        self.assertEqual(r["why"], "remote-url-mismatch", r)
        r = sync.pull(init_root(self.tmp / "clone-c"), "origin")
        self.assertEqual(r["why"], "no-remote", r)

    def test_bootstrap_import_and_unrelated_history(self):
        """C5：无本地提交的空仓 pull = 全量导入（base 视作空、commit 单亲挂
        远端——冷启动 bootstrap 最简形态）；有本地史而无共同祖先 → 拒
        （unrelated-history，fail-closed 不猜历史）。"""
        c_path = self.tmp / "clone-c"
        c = init_root(c_path)
        gitops.ensure_repo(c)
        rc, _out, err = gitops._git(c_path, "remote", "add", "origin",
                                    str(self.origin))
        self.assertEqual(rc, 0, err)
        r = sync.pull(c, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["files"]["added"], 1, r)
        self.assertTrue(r["committed"] and r["ref"], r)
        self.assertTrue((c_path / "memories" / "detail" / "m1.md").is_file())
        self.assertTrue(gitops.status(c)["head"], "bootstrap 有 commit")
        # unrelated-history：两个独立建史的仓
        d_path = self.tmp / "clone-d"
        d = init_root(d_path)
        self.seed(d, "m1", "independent history")
        self.auto(d)
        rc, _out, err = gitops._git(d_path, "remote", "add", "origin",
                                    str(self.origin))
        self.assertEqual(rc, 0, err)
        r2 = sync.pull(d, "origin")
        self.assertFalse(r2["ok"], r2)
        self.assertEqual(r2["why"], "unrelated-history", r2)

    def test_dirty_worktree_participates_in_merge(self):
        """C6：脏树不拒 pull（与 checkout 的 worktree-dirty 拒绝语义分野：
        checkout 会销毁未提交改动，pull 让未快照改动作为 ours 参与三路合并）
        ——A 的未提交 scope 改动与远端 occurrences 改动合并，随合并快照一并
        commit。"""
        self.edit(self.a, "m1", "scope", "alpha")   # 故意不 commit
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["files"]["merged"], 1, r)
        fm = self.a.item("m1")["fm"]
        self.assertEqual(fm["scope"], "alpha", "未提交改动参与合并")
        self.assertEqual(fm["occurrences"], "3")
        self.assertTrue(r["committed"], "合并结果随快照 commit")

    def test_uncommitted_local_deletion_preserved(self):
        """C6b（未提交删除=ours，三路语义，评审必改）：工作树未提交的删除
        不是「工作树丢失」——pull 曾一律按远端恢复（回执伪装 restored=1），
        静默还原未提交删除，违背「未快照的本地改动作为 ours 参与三路合并」
        承诺（删除也是 ours）。①远端未动 → 经典三路删除胜（base 在场/
        ours 删/theirs 未动）：文件保持缺席、kept_deleted 留账；②远端已改
        → modify/delete 判不清 → conflicts 入账 + theirs 版本复制进
        quarantine 留证 + 本地保持删除。分歧轮不 fast-forward（分支 tip 按
        工作树实况显式入合并 commit——删除随快照入库，推拉闭环可传播）。"""
        # ① 远端未动：A 未提交删除 m1；B 推进无关条目 m2 → A pull 保留删除
        m1 = self.a_path / "memories" / "detail" / "m1.md"
        self.assertTrue(m1.is_file())
        m1.unlink()
        self.seed(self.b, "m2", "gamma body")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["files"]["kept_deleted"], 1, r)
        self.assertEqual(r["files"]["added"], 1, r)
        self.assertFalse(m1.exists(), "未提交删除保留（不按远端恢复）")
        self.assertTrue(r["committed"], "分歧轮走合并 commit")
        self.assertIsNotNone(self.a.item("m2"), "其余条目照常合并")
        # ② 远端已改 + 本地已删：A 又未提交删除 m2；B 改 m2 推送 → 判不清
        m2 = self.a_path / "memories" / "detail" / "m2.md"
        self.assertTrue(m2.is_file())
        m2.unlink()
        self.edit(self.b, "m2", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r2 = sync.pull(self.a, "origin")
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["conflicts"], ["detail/m2.md"], r2)
        self.assertFalse(m2.exists(), "modify/delete 判不清不还原本地删除")
        self.assertEqual(len(r2["quarantined"]), 1, r2)
        qfm, _body = store.parse_frontmatter(
            paths.read_text(Path(r2["quarantined"][0])))
        self.assertEqual(qfm["occurrences"], "3", "theirs 版本在副本里留证")
        self.assertIn("delete/modify", qfm["quarantine_reason"])
        self.assertEqual(r2["files"]["kept_deleted"], 1,
                         "m1（已入库的删除）三路同态保留")

    def test_time_travel_state_refused(self):
        """C7：travel 态（detached HEAD）push/pull 一律拒绝——worktree 是
        历史快照，合并/推送会污染 ref↔账行坐标面（auto_commit 同款语义，
        这里提前如实报）。"""
        rec_a = gitops.history(self.a)[0]   # setUp 后 A 只有一个 commit
        r = gitops.checkout(self.a_path, rec_a["ref"])
        self.assertTrue(r["ok"], r)
        before = self.head(self.a)
        rp = sync.push(self.a, "origin")
        self.assertFalse(rp["ok"], rp)
        self.assertEqual(rp["why"], "time-travel-detached", rp)
        rl = sync.pull(self.a, "origin")
        self.assertFalse(rl["ok"], rl)
        self.assertEqual(rl["why"], "time-travel-detached", rl)
        self.assertEqual(self.head(self.a), before, "travel 态保留")

    def tree_state(self) -> dict:
        """根内全部文件（.git 与 sqlite 瞬态除外）的 sha256 清单
        （test_gitops.tree_state 同款手法——拒绝路径零突变断言用）。"""
        import hashlib
        out = {}
        for f in sorted(self.a_path.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(self.a_path).as_posix()
            if rel == ".git" or rel.startswith(".git/"):
                continue
            if rel.endswith(("-wal", "-shm", ".tmp", ".appendlock")):
                continue
            out[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
        return out


# ── D 同步面收口（词法闸 / C2 快照面 / 损坏收敛 / 副本治理 / strict 读）──

def _git_input(cwd: Path, *args: str, stdin: str = "") -> tuple[int, str, str]:
    """测试侧 plumbing 助手：带 stdin 的裸 git 调用（gitops._git 不收 stdin
    ——mktree / hash-object --stdin 需要）。返回 (rc, stdout, stderr)。
    **必须走字节模式**（text=True 的 stdin 在 Windows 把 \\n 翻成 \\r\\n，
    mktree 条目名会带上尾部 \\r——树名变 `memories\\r`，pathspec 全失配）。"""
    proc = subprocess.run(["git", *args], cwd=str(cwd),
                          input=stdin.encode("utf-8"), capture_output=True)
    return (proc.returncode,
            proc.stdout.decode("utf-8", "replace"),
            proc.stderr.decode("utf-8", "replace"))


class TestSyncHardening(FederationBase):
    """D 组共用底座 = FederationBase（origin 裸仓 + A/B 双克隆）。"""

    def _origin_branch(self) -> str:
        rc, br, _err = gitops._git(self.origin, "symbolic-ref", "--short",
                                   "HEAD")
        self.assertEqual(rc, 0, br)
        return br.strip()

    def _mktree(self, entries: list[str]) -> str:
        rc, out, err = _git_input(self.origin, "mktree",
                                  stdin="\n".join(entries) + "\n")
        self.assertEqual(rc, 0, err)
        return out.strip()

    def _craft_hostile_commit(self) -> str:
        """在 origin 裸仓用裸 plumbing 造一棵含恶意条目名的树（不经任何
        index/worktree——git 对象层允许 `..`、`..\\x`、尾点/尾空格这类非法
        或危险名进树，工作树路线造不出来）。条目 = `..` 子树名两级逃逸
        （../escape.md、../../three.md）+ win32 反斜杠段（..\\win32.md）+
        根外反斜杠名（..\\..\\pwned.md）+ 尾点/尾空格/保留设备名三形态
        （m1.md. / m1.md␠ / nul.md——win32 归一化残留面）+ 合法对照 ok.md；
        detail/m1.md 沿用原 blob（对照组 clean）。返回新 commit sha
        （parent=现 tip，快进拓扑）。"""
        rc, blob, err = _git_input(self.origin, "hash-object", "-w", "--stdin",
                                   stdin="hostile payload\n")
        self.assertEqual(rc, 0, err)
        blob = blob.strip()
        rc, m1, err = gitops._git(self.origin, "rev-parse",
                                  "HEAD:memories/detail/m1.md")
        self.assertEqual(rc, 0, err)
        # memories/.. 子树链：单链两代（同树不能有两个 `..` 条目）——
        # ../escape.md 走第一代、../../three.md 走第二代
        dot2 = self._mktree(["100644 blob %s\tthree.md" % blob])
        dot1 = self._mktree(["100644 blob %s\tescape.md" % blob,
                             "040000 tree %s\t.." % dot2])
        detail = self._mktree(["100644 blob %s\tm1.md" % m1.strip(),
                               "100644 blob %s\tm1.md." % blob,
                               "100644 blob %s\tm1.md " % blob,
                               "100644 blob %s\tnul.md" % blob])
        memories = self._mktree([
            "040000 tree %s\tdetail" % detail,
            "040000 tree %s\t.." % dot1,
            "100644 blob %s\t..\\win32.md" % blob,
            "100644 blob %s\t..\\..\\pwned.md" % blob,
            "100644 blob %s\tok.md" % blob,
        ])
        top = self._mktree(["040000 tree %s\tmemories" % memories])
        rc, tip, _err = gitops._git(self.origin, "rev-parse", "HEAD")
        self.assertEqual(rc, 0, tip)
        rc, cmt, err = gitops._git(self.origin, "commit-tree", top,
                                   "-p", tip.strip(), "-m", "hostile tree")
        self.assertEqual(rc, 0, err)
        rc, _out, err = gitops._git(self.origin, "update-ref",
                                    "refs/heads/%s" % self._origin_branch(),
                                    cmt.strip())
        self.assertEqual(rc, 0, err)
        return cmt.strip()

    def test_malicious_remote_tree_names_rejected(self):
        """D1（远端树名词法闸，出库级）：pull 把 git ls-tree 的远端条目名拼
        进写盘路径前必须过词法闸（bundle.validate_bundle 三边界/vfs.resolve
        段级拒绝同款）。七种形态（全部 mktree 实证可造进真树对象）：`..`
        子树名两级逃逸、win32 反斜杠段、三级 .. 出根、quarantine stem 逃逸
        同族反斜杠名、尾点条目（win32 归一化把 `m1.md.` 收敛到已存在文件
        m1.md——恶意 blob 经 theirs-take 静默改写既有条目）、尾空格条目
        （verbatim 读面折叠曾静默错指）、保留设备名（nul.md）——pull 后零
        越界写盘、零既有条目改写、逐条 rel-escape 进 errors 留证、合法对照
        条目照常导入、HEAD 不被挪到含恶意条目的 commit（errors 面 disable
        pure-ff）。"""
        cmt = self._craft_hostile_commit()
        m1 = self.a_path / "memories" / "detail" / "m1.md"
        m1_before = paths.read_text(m1)
        # detail 目录清单前后对账（**不用 exists() 探尾点/保留名目标**——
        # win32 归一化让 `m1.md.` 的 exists() 解析到已存在的 m1.md，断言面
        # 与攻击面是同一个陷阱；清单对账对归一化免疫）
        detail = self.a_path / "memories" / "detail"
        listing_before = sorted(p.name for p in detail.iterdir())
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        escapes = [e for e in r["errors"] if e.startswith("rel-escape:")]
        self.assertEqual(len(escapes), 7, r["errors"])
        joined = "\n".join(escapes)
        for marker in ("../escape.md", "../../three.md", "..\\win32.md",
                       "..\\..\\pwned.md", "detail/m1.md.", "detail/nul.md"):
            self.assertIn(marker, joined, (marker, r["errors"]))
        for target in (self.a_path / "escape.md", self.tmp / "three.md",
                       self.a_path / "win32.md", self.tmp / "pwned.md"):
            self.assertFalse(target.exists(), "越界路径零写盘：%s" % target)
        self.assertEqual(sorted(p.name for p in detail.iterdir()),
                         listing_before, "detail 目录零新增（尾点/尾空格/"
                                         "保留名条目未落盘）")
        self.assertEqual(paths.read_text(m1), m1_before,
                         "尾点条目零改写既有条目")
        self.assertTrue((self.a_path / "memories" / "ok.md").is_file(),
                        "合法对照条目照常导入")
        self.assertEqual(r["files"]["added"], 1, r)
        self.assertNotEqual(self.head(self.a), cmt,
                            "HEAD 不被挪到含恶意条目的 commit")

    def test_staged_quarantine_refused_fail_closed(self):
        """D2b（C2 手工 stage 残余收口）：人裁决冲突时手工 `git add` 隔离
        副本进暂存区 → pull 的 staged-strays 预检一并拒（fail-closed：
        ok:False why=staged-strays）——write-tree 写整棵暂存树，漏拒的手工
        stage 会经合并 commit 随 push 扩散（C2：拒收面不出根）。拒合并零
        突变：HEAD 不动、远端树零 quarantine、调用方暂存区原样保留（pull
        不代清）、副本仍在盘上。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r1 = sync.pull(self.a, "origin")
        self.assertTrue(r1["ok"] and r1["quarantined"], r1)
        q = Path(r1["quarantined"][0])
        head_before = self.head(self.a)
        rc, _out, err = gitops._git(self.a_path, "add",
                                    q.relative_to(self.a_path).as_posix())
        self.assertEqual(rc, 0, err)
        # B 再推一个新 commit：给本轮 pull 一个真实合并回合（预检在 fetch/
        # merge-base 之后、任何写面前拒）
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r2 = sync.pull(self.a, "origin")
        self.assertFalse(r2["ok"], r2)
        self.assertEqual(r2["why"], "staged-strays", r2)
        self.assertEqual(self.head(self.a), head_before, "拒合并零突变")
        rc, staged, _err = gitops._git(self.a_path, "diff", "--cached",
                                       "--name-only")
        self.assertEqual(rc, 0)
        self.assertIn("memories/quarantine/", staged,
                      "调用方暂存区原样保留：%s" % staged)
        rc, remote_ls, _err = gitops._git(self.origin, "ls-tree", "-r",
                                          "--name-only", "HEAD")
        self.assertEqual(rc, 0)
        self.assertNotIn("memories/quarantine/", remote_ls, remote_ls)
        self.assertTrue(q.is_file(), "副本仍在盘上")

    def test_quarantine_never_enters_snapshot_or_remote(self):
        """D2（C2 裁决钉子）：冲突副本入 quarantine 后——①副本 untracked：
        status dirty/changed 排除口径（副本不压 pure-ff，否则推拉闭环退化
        成逐轮叠合并壳）；②auto_commit 对只有 quarantine 变化的根
        skipped=no-changes（快照面 status/add/commit 三处 exclude 同口径）；
        ③push 后远端树零 quarantine 条目、本地副本仍在（留证不删）。bundle
        通道（bundle._EXCLUSIONS 第 1 行）与 push 通道同一条 C2 边界：同一
        条被拒收内容不走两条安全等级。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"] and r["quarantined"], r)
        q = Path(r["quarantined"][0])
        self.assertTrue(q.is_file())
        st = gitops.status(self.a)
        self.assertFalse(st["dirty"], "副本 untracked 不计 dirty")
        self.assertEqual(st["changed"], 0)
        auto = self.auto(self.a)
        self.assertEqual(auto["skipped"], "no-changes", auto)
        self.assertFalse(auto["committed"])
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rc, remote_ls, _err = gitops._git(self.origin, "ls-tree", "-r",
                                          "--name-only", "HEAD")
        self.assertEqual(rc, 0)
        self.assertNotIn("memories/quarantine/", remote_ls,
                         "远端树零 quarantine（C2）：%s" % remote_ls)
        self.assertTrue(q.is_file(), "副本本地留证")

    def test_damaged_repair_and_keep_convergence(self):
        """D3（损坏修复收敛）：①远端修复面——本地损坏且未动，远端整改 →
        theirs-take 逐字节落盘（损坏文件自动收敛；B5 是纯函数面，这里钉
        pull 全链）；②远端未动——本地损坏 ours-keep 零落盘零隔离副本（不
        每轮投隔离）；③远端删除+本地损坏 → theirs-deleted 保留，不写只有
        reason 无正文的空副本。"""
        # ① 远端修复面：A 写坏 m1 并提交推送 → B 逐字节取（损坏字节原样，
        #    theirs-take 字节导入面）；A 整改推送 → B 收敛到修复字节
        m1 = self.a_path / "memories" / "detail" / "m1.md"
        fm0 = dict(self.a.item("m1")["fm"])   # 损坏前的干净 frontmatter
        broken = "---\nid: m1\nscope: alpha\n"   # 开了块没有闭合
        paths.write_atomic(m1, broken)
        self.auto(self.a)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rb = sync.pull(self.b, "origin")
        self.assertTrue(rb["ok"] and rb["files"]["taken"] == 1, rb)
        self.assertEqual(paths.read_text(self.b_path / "memories" / "detail"
                                         / "m1.md"), broken, "字节拉平原样")
        repaired = fmtext(fm0, "alpha body")   # 恢复为损坏前字节
        paths.write_atomic(m1, repaired)
        self.auto(self.a)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rb2 = sync.pull(self.b, "origin")
        self.assertTrue(rb2["ok"] and rb2["files"]["taken"] == 1, rb2)
        self.assertEqual(paths.read_text(self.b_path / "memories" / "detail"
                                         / "m1.md"), repaired, "损坏自动收敛")
        # ② 远端未动：B 本地损坏（不提交）→ ours-keep 零落盘零隔离副本
        qb = self.b_path / "memories" / "quarantine"
        paths.write_atomic(self.b_path / "memories" / "detail" / "m1.md",
                           broken)
        rb3 = sync.pull(self.b, "origin")
        self.assertTrue(rb3["ok"] and rb3["quarantined"] == [], rb3)
        self.assertEqual(paths.read_text(self.b_path / "memories" / "detail"
                                         / "m1.md"), broken, "本地损坏保留")
        self.assertEqual(len(list(qb.glob("*.md"))) if qb.is_dir() else 0,
                         0, "零隔离副本")
        # ③ 远端删除+本地损坏：A 删 m1 推送 → B theirs-deleted 本地保留，
        #    不写空副本（只有 reason 没正文的隔离噪音）
        self.seed(self.a, "m2", "gamma body")
        self.auto(self.a)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        self.assertTrue(sync.pull(self.b, "origin")["ok"])
        paths.write_atomic(self.b_path / "memories" / "detail" / "m2.md",
                           broken)
        rc, _out, err = gitops._git(self.a_path, "rm", "-q",
                                    "memories/detail/m2.md")
        self.assertEqual(rc, 0, err)
        rc, _out, _err = gitops._git(self.a_path, "-c", "commit.gpgsign=false",
                                     "commit", "-m", "manual delete", "--",
                                     "memories")
        self.assertEqual(rc, 0)
        self.assertTrue(sync.push(self.a, "origin")["pushed"])
        rb4 = sync.pull(self.b, "origin")
        self.assertTrue(rb4["ok"] and rb4["files"]["kept_deleted"] == 1, rb4)
        self.assertTrue(rb4["quarantined"] == [], rb4)
        m2 = self.b_path / "memories" / "detail" / "m2.md"
        self.assertTrue(m2.is_file() and
                        paths.read_text(m2) == broken, "红线 1 保留")
        for q in (qb.glob("*.md") if qb.is_dir() else []):
            _fm, body = store.parse_frontmatter(paths.read_text(q))
            self.assertTrue(body.strip(), "无空副本：%s" % q)

    def test_quarantine_copy_overwrite_governance(self):
        """D4（副本覆盖式治理）：同 rel+同 theirs 字节的重冲突轮覆盖同一
        副本（重拉同冲突 1→1，不随轮次无界增长）；副本名 = rel+远端字节的
        确定性哈希（同进程同毫秒同串的静默覆盖随之消除）；异 theirs 字节 →
        新副本（真新证据）；每份副本都带远端正文。同树异 commit 的二次冲突
        轮 = 联邦里撤回重推同内容的真实形态（plumbing 直造）。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r1 = sync.pull(self.a, "origin")
        self.assertEqual(len(r1["quarantined"]), 1, r1)
        qdir = self.a_path / "memories" / "quarantine"
        self.assertEqual(len(list(qdir.glob("*.md"))), 1)
        name1 = Path(r1["quarantined"][0]).name
        self.assertRegex(name1, r"^m1\.[0-9a-f]{8}\.md$", "确定性副本名")
        # 同树异 commit：B1' = commit-tree(B1 的树, parent=B1 的父)——
        # theirs 字节与轮 1 逐字节相同
        rc, tree, _err = gitops._git(self.origin, "rev-parse", "HEAD^{tree}")
        self.assertEqual(rc, 0, tree)
        rc, parent, _err = gitops._git(self.origin, "rev-parse", "HEAD^")
        self.assertEqual(rc, 0, parent)
        rc, cmt, err = gitops._git(self.origin, "commit-tree", tree.strip(),
                                   "-p", parent.strip(),
                                   "-m", "beta again (same tree)")
        self.assertEqual(rc, 0, err)
        rc, _out, err = gitops._git(self.origin, "update-ref",
                                    "refs/heads/%s" % self._origin_branch(),
                                    cmt.strip())
        self.assertEqual(rc, 0, err)
        r2 = sync.pull(self.a, "origin")
        self.assertEqual(len(r2["quarantined"]), 1, r2)
        self.assertEqual(len(list(qdir.glob("*.md"))), 1,
                         "同 rel+同 theirs 字节覆盖，不随轮次增长")
        self.assertEqual(Path(r2["quarantined"][0]).name, name1,
                         "副本名确定性")
        # 异 theirs 字节 → 新副本（真新证据）。B 先吸收重指的 origin
        # （B1' 是 B1 的兄弟重复 commit，B 不拉直拓扑 push 撞 non-ff）
        rb = sync.pull(self.b, "origin")
        self.assertTrue(rb["ok"] and rb["conflicts"] == [], rb)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        self.edit(self.b, "m1", "scope", "gamma")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        r3 = sync.pull(self.a, "origin")
        self.assertEqual(len(r3["quarantined"]), 1, r3)
        self.assertEqual(len(list(qdir.glob("*.md"))), 2, "异内容=新证据")
        for q in qdir.glob("*.md"):
            _fm, body = store.parse_frontmatter(paths.read_text(q))
            self.assertTrue(body.strip(), "副本必带远端正文：%s" % q)

    def test_pull_read_io_failure_reported(self):
        """D5（strict 读）：工作树读失败（OSError）→ 该文件 read: 前缀进
        errors 留账并跳过（不参与三路合并），绝不吞成空串参与合并（空串=
        IO 失败伪装成本地意图，违背 H2 口径）；读失败文件零写盘，其余条目
        照常合并；跳过轮不 fast-forward（add 面按工作树实况入合并 commit，
        分歧显式入库而非静默指向 worktree 不对应的 tip）。mock 注入读失败
        （Windows 无跨平台 chmod 读拒面）。"""
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        m1 = self.a_path / "memories" / "detail" / "m1.md"
        before = paths.read_text(m1)
        real_read = paths.read_text

        def deny_read(path, *a, **kw):
            # 只拒 m1 一条（pull 的 preflight 还要读 .eco/gitops.json——
            # 全局拒读会把 status 面一起炸掉，报因全偏）
            if Path(path) == m1:
                raise OSError(13, "denied")
            return real_read(path, *a, **kw)

        with mock.patch.object(paths, "read_text", deny_read):
            r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertTrue(any(e.startswith("read:") and "detail/m1.md" in e
                            for e in r["errors"]), r)
        self.assertEqual(r["files"]["merged"], 0, r)
        self.assertEqual(paths.read_text(m1), before, "读失败零写盘")
        self.assertTrue(r["committed"], "跳过轮走合并 commit（分歧显式入库）")

    def test_bootstrap_pull_staged_strays_refused(self):
        """D2c（C2 预检 bootstrap 形态，评审必改）：无 HEAD 的空仓 pull 同样
        受 staged-strays 预检——空仓 `git diff --cached --name-only` 照常列出
        暂存项（探针实测 rc=0），预检曾只在 has_head 分支内跑：手工暂存的
        memories/quarantine/ 副本与 memories/ 之外杂物会经首父合并 commit
        卷入并随 push 出根（C2 红线泄漏，origin 侧 git show 可读出明文）。
        拒合并零突变：HEAD 仍 unborn（无首父 commit）、远端内容未导入、
        调用方暂存区原样、远端树零 quarantine。"""
        c_path = self.tmp / "clone-c3"
        c = init_root(c_path)
        gitops.ensure_repo(c)
        rc, _out, err = gitops._git(c_path, "remote", "add", "origin",
                                    str(self.origin))
        self.assertEqual(rc, 0, err)
        # 探针形态：手工暂存 quarantine 副本（C2 拒收面）+ memories/ 之外杂物
        qdir = c_path / "memories" / "quarantine"
        qdir.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(qdir / "leak.md",
                           "---\nid: q\n---\n凭据原文（C2 拒收面）\n")
        paths.write_atomic(c_path / "stray.txt", "memories 之外的杂物\n")
        rc, _out, err = gitops._git(c_path, "add", "-A")
        self.assertEqual(rc, 0, err)
        r = sync.pull(c, "origin")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "staged-strays", r)
        rc, head, _err = gitops._git(c_path, "rev-parse", "--verify",
                                     "--quiet", "HEAD")
        self.assertNotEqual(rc, 0, "拒合并零突变：HEAD 仍 unborn（无首父 "
                                    "commit，凭据不入史）")
        self.assertFalse((c_path / "memories" / "detail" / "m1.md").is_file(),
                         "远端内容未导入")
        rc, staged, _err = gitops._git(c_path, "diff", "--cached",
                                       "--name-only")
        self.assertEqual(rc, 0)
        self.assertIn("memories/quarantine/leak.md", staged,
                      "调用方暂存区原样不动：%s" % staged)
        self.assertIn("stray.txt", staged)
        rc, remote_ls, _err = gitops._git(self.origin, "ls-tree", "-r",
                                          "--name-only", "HEAD")
        self.assertEqual(rc, 0)
        self.assertNotIn("memories/quarantine/", remote_ls,
                         "C2：远端树零 quarantine（探针原泄漏面收口）")

    def test_multi_branch_remote_resolves_counterpart_branch(self):
        """D6（远端 tip 定位，评审必改）：多分支远端 + 本地无 upstream 时
        pull 必须合并**当前分支的远端对应**——裸 `git fetch <remote>` 的
        FETCH_HEAD 首行按 ref 字典序落位（探针 main+aaa 两形态均解析到 aaa
        tip），曾静默合并字典序首个分支。现显式 `fetch <remote> <branch>` +
        跟踪 ref 定位远端 tip。origin 侧造字典序更靠前的 aaa 分支（tip=
        base0）：若 FETCH_HEAD 行序落到它，bootstrap 导入的是 base0 的 m1
        （occurrences=1）而非本分支 tip 的 m1（occurrences=3）。"""
        rc, base0, _err = gitops._git(self.origin, "rev-parse", "HEAD")
        self.assertEqual(rc, 0, base0)
        rc, _out, err = gitops._git(self.origin, "update-ref",
                                    "refs/heads/aaa", base0.strip())
        self.assertEqual(rc, 0, err)
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        # 无 upstream 的冷启动根（C5 同款拓扑）：远端有本分支 + aaa 两分支
        f_path = self.tmp / "clone-f"
        f = init_root(f_path)
        gitops.ensure_repo(f)
        rc, _out, err = gitops._git(f_path, "remote", "add", "origin",
                                    str(self.origin))
        self.assertEqual(rc, 0, err)
        r = sync.pull(f, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["remote_head"], self.origin_head(),
                         "远端 tip=当前分支的远端对应，非字典序首个")
        self.assertEqual(r["files"]["added"], 1, r)
        it = f.item("m1")
        self.assertIsNotNone(it)
        self.assertEqual(it["fm"]["occurrences"], "3",
                         "导入的是当前分支 tip 内容")

    def test_pull_write_failure_reported(self):
        """D7（H2 写半边，评审必改）：落盘 write_atomic OSError → write:
        前缀进 errors 留账（不裸抛、不留下无回执的合并半程态），该文件零
        写盘，其余条目照常；跳过轮走合并 commit（分歧显式入库，重跑 pull
        幂等收敛）。mock 注入写失败（Windows 无跨平台目录冲突形态）。"""
        self.edit(self.b, "m1", "occurrences", "3")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        m1 = self.a_path / "memories" / "detail" / "m1.md"
        before = paths.read_text(m1)
        real_write = paths.write_atomic

        def deny_write(path, *a, **kw):
            # 只拒 m1 一条（其余写面照常——pull 全链其他落盘面不陪炸）
            if Path(path) == m1:
                raise OSError(13, "denied")
            return real_write(path, *a, **kw)

        with mock.patch.object(paths, "write_atomic", deny_write):
            r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertTrue(any(e.startswith("write:") and "detail/m1.md" in e
                            for e in r["errors"]), r)
        self.assertEqual(paths.read_text(m1), before, "写失败零写盘")
        self.assertTrue(r["committed"], "跳过轮走合并 commit（重跑幂等收敛）")

    def test_byte_stable_config_failure_receipted(self):
        """D8（契约钉子，评审必改）：_ensure_byte_stable 的 config 写失败 rc
        回执化——曾静默继续，「逐位一致」前提（core.autocrlf=false）缺失不
        可见（gitops.ensure_repo 首建路径回执化同口径）。pull 收
        why=config:… ok:False，合并未开始零突变。"""
        real_git = gitops._git

        def deny_config(repo, *args, **kw):
            if args[:2] == ("config", "core.autocrlf"):
                return 128, "", "error: could not write config"
            return real_git(repo, *args, **kw)

        head_before = self.head(self.a)
        with mock.patch.object(gitops, "_git", deny_config):
            r = sync.pull(self.a, "origin")
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["why"].startswith("config:"), r)
        self.assertEqual(self.head(self.a), head_before, "失败零突变")

    def test_quarantine_write_failure_reported(self):
        """D8 续（契约钉子）：冲突隔离副本写失败（OSError）→ conflicts 仍
        在场（ours 保留是事实），quarantine-write: 前缀进 errors（副本缺席
        是机械故障，不冒充已隔离——H2 口径），quarantined 空如实、零裸抛、
        ok 不翻 False、其余面照常，分歧轮走合并 commit（重跑幂等收敛）。"""
        self.edit(self.a, "m1", "scope", "alpha")
        self.auto(self.a)
        self.edit(self.b, "m1", "scope", "beta")
        self.auto(self.b)
        self.assertTrue(sync.push(self.b, "origin")["pushed"])
        qdir = self.a_path / "memories" / "quarantine"
        real_write = paths.write_atomic

        def deny_qwrite(path, *a, **kw):
            if str(path).startswith(str(qdir)):
                raise OSError(13, "denied")
            return real_write(path, *a, **kw)

        with mock.patch.object(paths, "write_atomic", deny_qwrite):
            r = sync.pull(self.a, "origin")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["conflicts"], ["detail/m1.md"], r)
        self.assertTrue(any(e.startswith("quarantine-write:") and
                            "detail/m1.md" in e for e in r["errors"]), r)
        self.assertEqual(r["quarantined"], [], "副本缺席不冒充已隔离")
        self.assertEqual(self.a.item("m1")["fm"]["scope"], "alpha",
                         "ours 保留是事实")
        self.assertTrue(r["committed"], "分歧轮走合并 commit")

    def test_existing_remote_url_rechecked(self):
        """D9（security 加固钉，评审必改）：已存在 remote 的 URL 同过卫生
        闸——曾只堵自建首建面，手工配置的 ext:: 存量不经复检（fetch/push
        前无 get-url 复查，「只堵自建、不查存量」不对称；git 默认 transport
        策略虽拦 ext::，残余风险仅在目标机 protocol.ext.allow 显式放行时成
        立——闸面自己 fail-closed 才对称）。push/pull 一律 why=bad-remote-
        url，零传输零突变。"""
        rc, _out, err = gitops._git(self.a_path, "remote", "set-url",
                                    "origin", "ext::sh -c evil")
        self.assertEqual(rc, 0, err)
        head_before = self.head(self.a)
        rp = sync.push(self.a, "origin")
        self.assertFalse(rp["ok"], rp)
        self.assertEqual(rp["why"], "bad-remote-url", rp)
        rl = sync.pull(self.a, "origin")
        self.assertFalse(rl["ok"], rl)
        self.assertEqual(rl["why"], "bad-remote-url", rl)
        self.assertEqual(self.head(self.a), head_before, "零突变")


if __name__ == "__main__":
    unittest.main(verbosity=2)
