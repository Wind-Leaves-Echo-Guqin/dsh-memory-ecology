#!/usr/bin/env python3
"""attachment 跨模态附件管线（蓝图 §4⑫ · M7-G3-1）机制契约测试。

评审必改（2026-11-23，S_eff=63）落钉——attachment.py（586 行）此前 tests/
零引用（grep 实证仅 test_core.py unlink 白名单注释命中），负面路径全无回归
钉。判据面（caption hit@1/roundtrip）归 evals/multimodal 套件（run_tests
eval-multimodal 组），本文件钉机制层治理与本轮修复面。

钉面：
  1. 只读阀：readonly 根 ingest/retention 原载荷先答，零写入（attachment.
     _readonly 与 WritePipeline 阀同源口径）。
  2. 模态校验前置：未知 --modality 在**写盘前**拒（ValueError）——孤儿
     .bin 消灭点（retention 只扫行，先写后校验的孤儿永不可清）。
  3. caption 列写入与 reindex 再投影（评审必改②）：eff caption 进
     attachment.caption 列（reindex 的数据源——列恒空则 reindex 出生即死、
     fts_index.rebuild 清光附件 FTS 行后恢复不了）；stats()['captions'] 对账。
  4. 门① 阀在 FTS 直插面同形（评审必改③，安全高危）：caption 命中
     pii-credential-reject / scope-collapsed-to-global 拒收时 mem_fts 不得
     出现 attach-<sha> 行（可见性面比拒收阀宽，绕过即静默落最宽可见面）。
  5. already/复活语义（评审必改④②）：同 sha 再摄取 already=True；保留期
     清理后显式再摄取 resurrected=True + gate4 revive 账行（删动/复活双面
     记账）+ FTS 词面随复活再投影。
  6. 保留期清理词面同批清（评审必改④③）：retention 删二进制+tombstone 后
     mem_fts 的 attach-<sha> 行不可再 MATCH——「附件删」不留索引残影。
  7. 单发口 durability（评审必改⑦）：close 失败（持久点没落定）时回执改写
     durability-failed，ok=True 不得照发（store.close 二轮评审同款立场）。
  8. 单发口失败=三方一致（评审②，2026-11-23）：INSERT 撞错/durability
     回滚面/异常裸穿三个失败窗都零孤儿（.bin/候选暂存行/缓冲 md 全零）；
     首段 commit 已落定的 durability 失败面行与二进制**保留**（不误删）。
  9. 池面排除（评审④，2026-11-23）：attach-<sha> 词面行不进混合通道池
     （retrieve._fts_channel SQL 层排除——修前大库探针 32/32 全为附件行、
     真条目零命中）；附件 caption 的直查面（fts_index.search 不带排除）照旧可见。

运行：python tests/test_attachment.py
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import attachment, fts_index, ledger, retrieve, store  # noqa: E402
from memory_ecology import root as rootmod                                 # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-attach-test-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fixture(self, name: str, text: str) -> Path:
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def rows(self):
        c = self.root.connect()
        try:
            if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                             "AND name='attachment'").fetchone():
                return {}   # 零写入的根：表还没建（零行=零盘的账面形态）
            return {r[0]: dict(zip(attachment._ROW_COLS, r))
                    for r in c.execute(
                        "SELECT %s FROM attachment"
                        % ",".join(attachment._ROW_COLS))}
        finally:
            c.close()


class TestGovernance(Base):
    """只读阀/模态校验前置/durability——写面治理三钉。"""

    def test_readonly_root_valve(self):
        """readonly 根原载荷先答（attachment._readonly 口径），零写入。"""
        self.root.readonly = True
        f = self.fixture("ro.txt", "只读根上的摄取")
        rep = attachment.ingest(self.root, f, caption="x")
        self.assertFalse(rep["ok"])
        self.assertTrue(rep["readonly"])
        rep = attachment.retention(self.root)
        self.assertFalse(rep["ok"])
        self.assertTrue(rep["readonly"])
        self.root.readonly = False
        self.assertEqual(self.rows(), {})      # 零行
        self.assertFalse((self.root.path / "attachments").exists())  # 零盘

    def test_unknown_modality_rejected_before_store(self):
        """未知模态 ValueError（词汇表纪律）且**零孤儿**：写盘前拒（评审必改
        ④①——先写后校验的孤儿 .bin retention 永不可清）。"""
        f = self.fixture("bogus.txt", "x")
        with self.assertRaises(ValueError):
            attachment.ingest(self.root, f, modality="bogus")
        self.assertEqual(list((self.root.path / "attachments").rglob("*.bin")), [])
        self.assertEqual(self.rows(), {})

    def test_singleshot_durability_failed(self):
        """close 失败（持久点没落定）→ 回执改写 durability-failed，ok=True
        不得照发（评审必改⑦；store.close 二轮评审同款立场）。首段 commit 失败
        = 整批回滚：.bin 按库面实况对账撤除、候选暂存行零残留（评审②——修前
        二进制成无行孤儿且候选经 close→flush→commit 落定）。"""
        f = self.fixture("dur.txt", "durability")
        with mock.patch.object(store.WritePipeline, "close",
                               side_effect=OSError("disk-full")):
            rep = attachment.ingest(self.root, f, caption="d")
        self.assertEqual(rep["ok"], False)
        self.assertEqual(rep["error"], "durability-failed")
        self.assertEqual(rep["receipt"]["ok"], True)   # 原回执附于 receipt 键
        self.assertEqual(list((self.root.path / "attachments").rglob("*.bin")), [])
        self.assertEqual(self.rows(), {})              # 行随回滚消失
        c = self.root.connect()
        try:
            self.assertEqual(int(c.execute(
                "SELECT count(*) FROM candidate_stage").fetchone()[0]), 0)
        finally:
            c.close()

    def test_singleshot_durability_partial_commit_keeps_row(self):
        """durability 失败但首段 commit 已落定（flush 成功后 close 才炸）→
        durability-failed 回执照发，行与二进制**保留**（评审②对账面：只读
        回查行在场就不撤盘——删了已落定的二进制比孤儿更重）。"""
        f = self.fixture("dur2.txt", "durability2")

        def flaky_close(self_pl):
            self_pl.flush()                       # 首段 commit：行已落定
            raise OSError("disk-full-after-commit")
        with mock.patch.object(store.WritePipeline, "close", flaky_close):
            rep = attachment.ingest(self.root, f, caption="d2")
        self.assertEqual(rep["ok"], False)
        self.assertEqual(rep["error"], "durability-failed")
        rows = self.rows()
        self.assertIn(rep["receipt"]["sha256"], rows)
        self.assertTrue(attachment.binary_path(
            self.root, rep["receipt"]["sha256"]).is_file())

    def test_singleshot_insert_failure_zero_orphan(self):
        """INSERT 撞错（错误触发器 ABORT——SELECT 过、INSERT 炸）→
        ledger-unavailable 回执且**零孤儿**（评审②修前主窗：候选经 close→
        flush→commit 落定、盘面残留无账行孤儿 .bin）。"""
        f = self.fixture("boom.txt", "boom")
        c = self.root.connect()
        try:
            c.execute("CREATE TABLE attachment(sha256 TEXT PRIMARY KEY,"
                      " modality TEXT NOT NULL, name TEXT NOT NULL DEFAULT '',"
                      " bytes INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL,"
                      " session TEXT NOT NULL DEFAULT '',"
                      " scope TEXT NOT NULL DEFAULT 'global',"
                      " caption TEXT NOT NULL DEFAULT '',"
                      " ocr INTEGER NOT NULL DEFAULT 0,"
                      " failed INTEGER NOT NULL DEFAULT 0,"
                      " tombstone TEXT NOT NULL DEFAULT '')")
            c.execute("CREATE TRIGGER boom BEFORE INSERT ON attachment BEGIN "
                      "SELECT RAISE(ABORT,'boom'); END")
            c.commit()
        finally:
            c.close()
        rep = attachment.ingest(self.root, f, caption="boom 现场")
        self.assertEqual(rep["ok"], False)
        self.assertEqual(rep["error"], "ledger-unavailable")
        self.assertEqual(list((self.root.path / "attachments").rglob("*.bin")), [])
        c = self.root.connect()
        try:
            self.assertEqual(int(c.execute(
                "SELECT count(*) FROM candidate_stage").fetchone()[0]), 0)
        finally:
            c.close()
        self.assertEqual(list((self.root.path / "memories" / "pending").rglob("*.md")), [])

    def test_singleshot_exception_escape_discards(self):
        """非 sqlite 异常裸穿（FTS 投影面炸 ValueError）→ 异常照抛且整班
        作废（评审②：修前 finally 的 close→flush 把候选行落定成孤儿）。"""
        f = self.fixture("esc.txt", "escape")
        real_row = fts_index._row

        def boom_row(item):
            if str(item.get("id", "")).startswith(attachment.FTS_ID_PREFIX):
                raise ValueError("boom-non-sqlite")
            return real_row(item)
        with mock.patch.object(fts_index, "_row", boom_row):
            with self.assertRaises(ValueError):
                attachment.ingest(self.root, f, caption="escape 现场")
        self.assertEqual(list((self.root.path / "attachments").rglob("*.bin")), [])
        self.assertEqual(self.rows(), {})
        c = self.root.connect()
        try:
            self.assertEqual(int(c.execute(
                "SELECT count(*) FROM candidate_stage").fetchone()[0]), 0)
        finally:
            c.close()


class TestCaptionAndFts(Base):
    """caption 列写入/reindex 再投影/门① 阀同形——检索轴三钉。"""

    def test_caption_column_written_and_reindex_reprojects(self):
        """eff caption 进 attachment.caption 列（评审必改②）；fts_index.
        rebuild 清光附件行后 reindex() 能恢复（自称的再投影原语成立）。"""
        f = self.fixture("a.txt", "hello")
        rep = attachment.ingest(self.root, f, caption="现场照片：docker 冲突")
        self.assertTrue(rep["ok"])
        rows = self.rows()
        self.assertEqual(rows[rep["sha256"]]["caption"], "现场照片：docker 冲突")
        c = self.root.connect()
        try:
            self.assertEqual(attachment.stats(c)["captions"], 1)
            self.assertEqual(len(fts_index.search(c, "docker 冲突")), 1)
            fts_index.rebuild(c, [])               # 全量重建：附件 FTS 行清零
            self.assertEqual(fts_index.count(c), 0)
            n = attachment.reindex(self.root, c)   # 再投影原语恢复
            self.assertEqual(n, 1)
            self.assertEqual(len(fts_index.search(c, "docker 冲突")), 1)
        finally:
            c.close()

    def test_fts_valve_pii_reject(self):
        """caption 命中 pii-credential-reject：mem_fts 无 attach-<sha> 行且
        caption **列**存 ''（第2轮必改①——列是 reindex/复活的再投影数据源，
        只堵直插路则拒收明文经 rebuild+reindex 例行周期回到检索面）。"""
        f = self.fixture("cred.txt", "log")
        rep = attachment.ingest(self.root, f,
                                caption="凭据 password=hunter2secret 泄漏")
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["candidate"]["ok"], False)
        self.assertEqual(rep["candidate"]["error"], "pii-credential-reject")
        self.assertEqual(rep["caption_chars"], 0)
        c = self.root.connect()
        try:
            self.assertEqual(fts_index.search(c, "password hunter2secret"), [])
            self.assertEqual(self.rows()[rep["sha256"]]["caption"], "")
            # 再投影路同阀：rebuild+reindex 例行周期后仍无密钥行（实证 A 收口）
            fts_index.rebuild(c, [])
            self.assertEqual(attachment.reindex(self.root, c), 0)
            self.assertEqual(fts_index.search(c, "password hunter2secret"), [])
            # 复活路同阀（实证 C 收口）：保留期清理后显式再摄取 → resurrected
            # 但列无料（拒收即未入列），FTS 零行
            c.execute("UPDATE attachment SET created='2026-01-01T00:00:00'")
            c.commit()
        finally:
            c.close()
        self.assertTrue(attachment.retention(self.root, keep_days=1)["ok"])
        rep2 = attachment.ingest(self.root, f,
                                 caption="凭据 password=hunter2secret 泄漏")
        self.assertTrue(rep2.get("resurrected"))
        c = self.root.connect()
        try:
            self.assertEqual(fts_index.search(c, "password hunter2secret"), [])
            self.assertEqual(fts_index.count(c), 0)
        finally:
            c.close()

    def test_fts_valve_scope_collapse(self):
        """scope 塌缩拒收（机密圈①）：mem_fts 无 attach-<sha> 行且 caption 列
        存 ''（第2轮必改①——塌缩行以 'global' 最宽可见面重投影的路一并收口）。"""
        f = self.fixture("sec.txt", "log2")
        rep = attachment.ingest(self.root, f, caption="机密现场",
                                scope="机密圈①")
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["candidate"]["ok"], False)
        self.assertEqual(rep["candidate"]["error"], "scope-collapsed-to-global")
        c = self.root.connect()
        try:
            self.assertEqual(fts_index.search(c, "机密现场"), [])
            self.assertEqual(fts_index.count(c), 0)
            fts_index.rebuild(c, [])
            self.assertEqual(attachment.reindex(self.root, c), 0)
            self.assertEqual(fts_index.search(c, "机密现场"), [])
        finally:
            c.close()


class TestLifecycle(Base):
    """already/复活/保留期——账行与词面双面。"""

    def test_already_then_retention_then_resurrect(self):
        """already 幂等；retention 删二进制+tombstone+清 FTS；显式再摄取
        resurrected + gate4 revive 账行 + FTS 词面再投影（评审必改④②③）。"""
        f = self.fixture("life.txt", "lifecycle")
        rep = attachment.ingest(self.root, f, caption="生命周期现场")
        sha = rep["sha256"]
        rep2 = attachment.ingest(self.root, f, caption="生命周期现场")
        self.assertTrue(rep2["already"])

        c = self.root.connect()
        try:
            c.execute("UPDATE attachment SET created='2026-01-01T00:00:00'")
            c.commit()
        finally:
            c.close()
        r = attachment.retention(self.root, keep_days=1)
        self.assertTrue(r["ok"])
        self.assertEqual(r["removed"], 1)
        self.assertFalse(attachment.binary_path(self.root, sha).is_file())
        c = self.root.connect()
        try:
            self.assertEqual(fts_index.search(c, "生命周期现场"), [])  # 词面同清
        finally:
            c.close()
        # 行永留（V3：hash/kind/时间在账）
        v = attachment.verify(self.root, sha)
        self.assertTrue(v["row_present"] and not v["binary_present"])

        rep3 = attachment.ingest(self.root, f, caption="生命周期现场")
        self.assertTrue(rep3.get("resurrected"))
        self.assertTrue(attachment.binary_path(self.root, sha).is_file())
        c = self.root.connect()
        try:
            n = int(c.execute(
                "SELECT count(*) FROM ledger_events WHERE gate='gate4' "
                "AND action='revive' AND subject_id=? AND "
                "note LIKE 'attachment%'", (sha[:16],)).fetchone()[0])
            self.assertEqual(n, 1)                 # 复活有账（删动/复活对称）
            self.assertEqual(len(fts_index.search(c, "生命周期现场")), 1)
        finally:
            c.close()

    def test_retention_keep_days_invalid(self):
        """keep_days ≤0 拒收（0=整批即清等于不设保留期）。"""
        rep = attachment.retention(self.root, keep_days=0)
        self.assertEqual(rep, {"ok": False, "error": "invalid",
                               "detail": "keep_days 需 ≥1"})

    def test_verify_sha_shape_gate(self):
        """sha 入参 [0-9a-f]{64} 形状闸（第2轮必改④）：binary_path 直接拼文件
        路径，id 拼路径允许 .. 等于任意文件读写——路径形态入参在闸上拦截，
        不落 binary_path。"""
        for bad in ("", "../../windows/win", "ZZ" * 32, "0123456789abcdef" * 3):
            out = attachment.verify(self.root, bad)
            self.assertEqual(out["ok"], False)
            self.assertEqual(out["row_present"], False)
            self.assertTrue(out["reason"].startswith("sha-malformed"))

    def test_retention_sweep_sha_shape_gate(self):
        """retention 主删面 sha 形状闸（M8-G1 第2轮评审必改，2026-11-24）：
        rows 从 DB 读出后直接 binary_path(rp, sha).unlink——_SHA_RE 闸只在
        verify，删除位不闸。手植行 sha256='../t'（tombstone 空、created 旧于
        水位）会以 retention 之名删根外文件（评审探针实锤 removed=1）。修后：
        不合形状跳过不删不 tombstone，根外文件存活、出口 aged_remaining 亮红；
        同 sweep 内合形状行照常清（闸不误伤）。"""
        outside = self.tmp / "victim-root-outside.txt"
        outside.write_text("ROOT-OUTSIDE", encoding="utf-8")
        f = self.fixture("gate.txt", "形状闸正常附件")
        rep = attachment.ingest(self.root, f, caption="形状闸正常行")
        self.assertTrue(rep["ok"])
        sha = rep["sha256"]
        c = self.root.connect()
        try:
            c.execute("UPDATE attachment SET created='2026-01-01T00:00:00',"
                      "sha256='../t' WHERE sha256=?", (sha,))
            # 合 sha 行已被改成手植形态（盘上二进制成为无行孤儿——本探针
            # 只对账删除位闸，复活面不在此钉）
            c.commit()
        finally:
            c.close()
        r = attachment.retention(self.root, keep_days=1)
        self.assertFalse(r["ok"])          # 坏 sha 行 = 应清未清，出口亮红
        self.assertTrue(outside.is_file())   # 根外文件零触碰
        self.assertEqual(r["aged_remaining"], 1)   # 手植行留在 aged_remaining
        self.assertEqual(r["removed"], 0)
        c = self.root.connect()
        try:
            n = int(c.execute("SELECT count(*) FROM attachment WHERE "
                              "sha256='../t' AND tombstone=''").fetchone()[0])
        finally:
            c.close()
        self.assertEqual(n, 1)             # 未写 tombstone（删了才算清）


class TestPoolExclusion(Base):
    """混合通道池的附件词面行排除（评审④）——池面与直查面双面各钉。"""

    def test_fts_pool_excludes_attach_prefix(self):
        """同词面的 attach-<sha> 行不入 retrieve._fts_channel 池（SQL 层
        NOT GLOB，取池之前排除——修后过滤拦不住），detail 条目照常入池；
        附件 caption 直查面（fts_index.search 缺省不排除）照旧可见。
        排除面是精确形状 attach-<64hex>（2026-11-30 二轮评审必改①）——写面
        _SAFE_ID 合法的 attach- 短名/同长非 hex 条目**不得**被池面误伤。"""
        f = self.fixture("pool.txt", "pool")
        rep = attachment.ingest(self.root, f, caption="向量库快照冲突现场留证")
        self.assertTrue(rep["ok"])
        # detail 索引面：同词面的条目（生产 rebuild 口径，id 拍平进 _row）；
        # attach-short / attach-+64 非 hex 是排除面收窄的判别力钉子
        c = self.root.connect()
        try:
            fts_index.rebuild(c, [{"id": "needle-1", "kind": "semantic",
                                   "scope": "global",
                                   "body": "向量库快照冲突处置记录"},
                                  {"id": "attach-short", "kind": "semantic",
                                   "scope": "global",
                                   "body": "向量库快照冲突处置记录"},
                                  {"id": "attach-" + "x" * 64,
                                   "kind": "semantic", "scope": "global",
                                   "body": "向量库快照冲突处置记录"}])
            attachment.reindex(self.root, c)   # rebuild 清附件行 → 再投影原语
            c.commit()
        finally:
            c.close()
        conn = self.root.connect_ro()
        try:
            avail, pool = retrieve._fts_channel(conn, "向量库快照冲突", 32, None)
            self.assertTrue(avail)
            self.assertTrue(pool)   # detail 条目在池
            self.assertFalse([i for i in (r["id"] for r in pool)
                              if str(i).startswith(attachment.FTS_ID_PREFIX)
                              and str(i) != "attach-short"
                              and str(i) != "attach-" + "x" * 64],
                             "attach-<sha> 行混进混合通道池（修前白占池深的洞）")
            pool_ids = {str(r["id"]) for r in pool}
            self.assertIn("needle-1", pool_ids)
            # 排除面收窄（二轮评审必改①）：合法同前缀 detail 条目不被误伤
            self.assertIn("attach-short", pool_ids)
            self.assertIn("attach-" + "x" * 64, pool_ids)
            # 直查面不排除：附件 caption 词面仍可 MATCH（multimodal 口径）
            direct = fts_index.search(conn, "向量库快照冲突", limit=8)
            self.assertTrue(any(str(h["id"]).startswith(attachment.FTS_ID_PREFIX)
                                for h in direct))
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
