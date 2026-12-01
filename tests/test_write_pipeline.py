#!/usr/bin/env python3
"""写入管线缓冲化测试（蓝图 ㉑ · V1 r3，M1-G2-5）—— 缓冲写窗口的零丢失与幂等。

验收口径（ask 原文）：
  · 缓冲写窗口崩溃注入 → 重启对账 → 零丢失断言（V1 r3）——真进程 os._exit
    注入（跳过 atexit 屏障），重启后 replay_pending 从账本补 md，门① 全量整合；
  · 跨批幂等——同内容跨批投递、重放重入、已消费候选不复活；
  · durable / buffered 两口径分列；bench target
    write_pipeline_endtoend_{durable,buffered}@5k 的 target 函数由 M1-G4-3
    落地（tools/bench.py），本文件只附 env 门控的 5k 吞吐冒烟
    （ECO_WRITE_PIPELINE_BENCH=1 时跑，≥5 轮中位+全距打印，不进默认门）。

用法：
    python tests/test_write_pipeline.py            # 全部（崩溃注入为真进程，~10s）
    python tests/test_write_pipeline.py -v
    ECO_WRITE_PIPELINE_BENCH=1 python tests/test_write_pipeline.py -v TestWritePipelineBench
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import ledger, paths, store  # noqa: E402
from memory_ecology.root import Root  # noqa: E402
from memory_ecology.cli import main as cli_main  # noqa: E402

BENCH_ENV = "ECO_WRITE_PIPELINE_BENCH"   # 置 1 → 附带 5k 吞吐冒烟（约 1 分钟）
BENCH_ROWS = 5_000
BENCH_ROUNDS = 5

# 崩溃注入 worker（**必须模块级**：Windows spawn / -c 起进程，局部闭包不可达）。
# argv: src, root, mode, total, batch —— mode:
#   committed  每批只 commit()（账本先行持久点）、md 批一行都不落 → 崩在
#              「账本已提交而 md 未落盘」窗口正中（V1 r3 的判定窗口）；
#   mixed      第 0 批完整 flush()（commit+md+排空），其余批只 commit →
#              跨批崩溃：一批在 md、其余只在账本。
# os._exit(67)：跳过 atexit（paths 的 sync_writes 屏障）——注入的是"崩溃"，
# 不是"正常收尾"；退出码当断言（进程死在窗口里，不是自己退的）。
CRASH_WORKER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import store
mode, total, batch = sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
pipe = store.WritePipeline(sys.argv[2], flush_limit=max(total * 2, 4096))
for i in range(total):
    pipe.deposit("global", "semantic", "崩溃注入条目 %d：内容唯一 %s" % (i, "y" * 20),
                 session="crash")
    if (i + 1) % batch == 0:
        if mode == "mixed" and i + 1 == batch:
            pipe.flush()
        else:
            pipe.commit()
os._exit(67)
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-pipe-"))
        self.root_path = self.tmp / "root"
        self._env = dict(os.environ)
        os.environ.pop("MEMORY_ECOLOGY_ROOT", None)
        cli_main(["--root", str(self.root_path), "init"])

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- helpers ----
    def cli(self, *argv) -> dict:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.root_path), *argv])
        out = buf.getvalue().strip().splitlines()
        self.assertTrue(out, "无输出：argv=%s code=%s" % (argv, code))
        data = json.loads(out[-1])
        data["_code"] = code
        return data

    def pipe(self, **kw) -> store.WritePipeline:
        return store.WritePipeline(self.root_path, **kw)

    def staged(self, conn) -> int:
        return int(conn.execute("SELECT count(*) FROM candidate_stage").fetchone()[0])

    def pending_lines(self) -> list[str]:
        """pending 树里全部活候选行（未 .done 的）。"""
        out = []
        pend = self.root_path / "memories" / "pending"
        if pend.is_dir():
            for f in sorted(pend.rglob("*.md")):
                if store.is_pending_active(f.name):
                    out.extend(store.candidate_lines(f))
        return out


class TestWritePipelineCrashZeroLoss(Base):
    """崩溃注入 → 重启对账 → 零丢失（V1 r3 判定窗口，真进程注入）。"""

    def crash(self, mode: str, total: int, batch: int) -> None:
        r = subprocess.run(
            [sys.executable, "-c", CRASH_WORKER, str(SRC), str(self.root_path),
             mode, str(total), str(batch)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=180,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(SRC)})
        self.assertEqual(r.returncode, 67,
                         "worker 应死在窗口里（os._exit 67），实得 %s / %s"
                         % (r.returncode, (r.stderr or "")[-300:]))

    def test_crash_in_flush_window_zero_loss(self):
        """md 一行都没落、账本已分批提交 → 重放补齐 → 门① 全量整合，零丢失。"""
        total, batch = 60, 20
        self.crash("committed", total, batch)
        self.assertEqual(self.pending_lines(), [],
                         "崩溃窗口里 md 不应有任何行（注入前提不成立）")
        conn = Root(self.root_path).open().connect()
        try:
            r = store.replay_pending(conn, self.root_path)
        finally:
            conn.close()
        self.assertEqual(r["errors"], [], r)
        self.assertEqual(r["staged"], total, r)
        self.assertEqual(r["replayed"], total, "重放必须把全部已提交行补成 md")
        self.assertEqual(r["drained"], total, r)
        self.assertEqual(len(self.pending_lines()), total)
        g1 = self.cli("gate", "1")
        self.assertEqual(g1["new"], total, "零丢失：门① 整合出全部条目")
        self.assertEqual(self.cli("stats")["detail"], total)
        # 对账收敛：第二次门① 零新增、重放重入零重写
        self.assertEqual(self.cli("gate", "1")["new"], 0)
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(store.replay_pending(conn, self.root_path)["replayed"], 0)
        finally:
            conn.close()

    def test_crash_between_batches_mixed_zero_loss(self):
        """跨批崩溃：一批完整落盘、其余只在账本 → 重放只补缺的批，总量不丢不重。"""
        total, batch = 60, 20
        self.crash("mixed", total, batch)
        before = len(self.pending_lines())
        self.assertEqual(before, batch, "只有 flush 过的第 0 批在 md 上")
        conn = Root(self.root_path).connect()
        try:
            r = store.replay_pending(conn, self.root_path)
        finally:
            conn.close()
        self.assertEqual(r["errors"], [], r)
        self.assertEqual(r["replayed"], total - batch, "只补没落盘的批")
        lines = self.pending_lines()
        self.assertEqual(len(lines), total, "重放后不丢不重")
        self.assertEqual(len(set(lines)), total, "跨批重放不得产生重复行")
        self.assertEqual(self.cli("gate", "1")["new"], total)
        self.assertEqual(self.cli("gate", "1")["new"], 0)


class TestWritePipelineReplay(Base):
    """replay_pending 的幂等与收敛口径（进程内）。"""

    def test_replay_drains_rows_md_already_has(self):
        """「md 已写、暂存行未排空」的崩溃形态：重放不重写，只幂等排空。"""
        p = self.pipe()
        for i in range(10):
            p.deposit("global", "semantic", "排空幂等条目 %d" % i, session="s1")
        p.flush_md()          # md 落了、
        p.commit()            # 账本也提交了，但排空（DELETE）没发生——窗口正中
        self.assertEqual(self.staged(Root(self.root_path).connect()), 10)
        conn = Root(self.root_path).connect()
        try:
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual(r["replayed"], 0, "md 已有，不重写")
            self.assertEqual(r["drained"], 10, r)
            self.assertEqual(self.staged(conn), 0)
            self.assertEqual(store.replay_pending(conn, self.root_path)["staged"], 0,
                             "第二次重放：暂存已空，no-op")
        finally:
            conn.close()
        self.assertEqual(len(self.pending_lines()), 10, "排空不吞 md 行")

    def test_replay_does_not_resurrect_consumed(self):
        """已消费（.done.md）的候选不得被重放复活——fp 在归档文件里即算在场。"""
        p = self.pipe()
        for i in range(5):
            p.deposit("global", "semantic", "消费后不复活 %d" % i, session="s1")
        p.flush()
        g1 = self.cli("gate", "1")
        self.assertEqual(g1["new"], 5)
        self.assertGreaterEqual(g1["consumed_files"], 1)
        conn = Root(self.root_path).connect()
        try:
            r = store.replay_pending(conn, self.root_path)
        finally:
            conn.close()
        self.assertEqual(r["replayed"], 0, r)
        self.assertEqual(r["staged"], 0, r)
        self.assertEqual(self.cli("gate", "1")["new"], 0)
        self.assertEqual(self.cli("stats")["detail"], 5)

    def test_replay_restores_scope_and_session(self):
        """圈候选重放回 pending/<scope>/，session 维度经文件名契约保真。"""
        p = self.pipe()
        p.deposit("proj-x", "lesson", "圈内候选：只对本项目有意义", session="dev.9-a")
        p.commit()   # 只提交不落 md —— 崩溃窗口
        self.assertEqual(self.pending_lines(), [], "崩溃窗口里不应有 md 行")
        conn = Root(self.root_path).connect()
        try:
            r = store.replay_pending(conn, self.root_path)
        finally:
            conn.close()
        self.assertEqual(r["replayed"], 1, r)
        cands = list(store.iter_candidates(self.root_path / "memories" / "pending"))
        self.assertEqual([(c[2], c[4], c[5]) for c in cands],
                         [("lesson", "proj-x", "dev.9-a")],
                         "重放必须保真 type/scope/session（session_of_file 契约）")

    def test_replay_tampered_day_cannot_escape_pending(self):
        """day 清洗（评审必改钉子）：first_seen 被篡改/损坏（'../../x'）的暂存行，
        重放补写文件必须落在 pending 树内——day 非 8 位数字回退今天，不注入
        '..' 路径段越出 pending/<sc>（session/scope 已清洗，唯 day 曾裸奔）。"""
        p = self.pipe()
        p.deposit("global", "semantic", "篡改 day 的越界尝试", session="anon")
        p.commit()   # 行留在暂存表（md 未落——重放补写的窗口）
        conn = Root(self.root_path).connect()
        try:
            conn.execute("UPDATE candidate_stage SET first_seen='../../x'")
            conn.commit()
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual(r["errors"], [], r)
            self.assertEqual(r["replayed"], 1, r)
        finally:
            conn.close()
        pend = self.root_path / "memories" / "pending"
        files = [f.relative_to(pend).as_posix() for f in pend.rglob("*.md")]
        self.assertEqual(files, ["cand-%s-anon.md" % paths.today().replace("-", "")],
                         "落点必须是今天的 global 文件（day 回退），实得 %s" % files)
        escaped = [f for f in self.tmp.rglob("*.md") if "pending" not in f.parts]
        self.assertEqual(escaped, [], "越出了 pending 树：%s" % escaped)
        p._md.clear()   # 该行已由重放补写，清管线缓冲防 close 双写
        p.close()

    def test_replay_empty_stage_skips_pending_scan(self):
        """出界常态（robustness 收口③）：暂存表空 → **零扫描**——.done/.rejected
        历史无界累积也不进对账（read_text 一次都不许调，机制级钉死；接线
        M1-G4-3 起 reconcile 前置对账，这是常态成本）。带暂存行的恢复路径仍全扫
        ——「已消费不得复活」判据的固有成本，截窗/归集方案升级裁决，见
        store.replay_pending docstring 出界段。"""
        p = self.pipe()
        for i in range(3):
            p.deposit("global", "semantic", "历史已消费 %d" % i, session="hist")
        p.flush()
        self.assertEqual(self.cli("gate", "1")["new"], 3)   # 制造 .done 历史
        conn = Root(self.root_path).connect()
        try:
            with mock.patch.object(store.paths, "read_text",
                                   side_effect=AssertionError(
                                       "暂存表空不得扫描 pending（出界常态）")):
                r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["staged"], r["replayed"], r["drained"],
                              r["files"], r["errors"]), (0, 0, 0, 0, []), r)
        finally:
            conn.close()
        p.close()


class TestCandidateConsumedCollection(Base):
    """消费归集表（M1-G4-3 接线前收口 ③，裁决方案②）：mark_consumed(conn=…)
    归集先提交、改名后行；replay 恢复路径窄扫（已消费指纹走 candidate_consumed，
    不读历史 .done/.rejected），语义与「已消费候选不得复活/静默排空不重写」
    逐字节一致；归集表空而已消费文件在场 → 全扫自愈回填（老库升级首跑）。"""

    def _stage_row(self, text: str, session: str = "cc"):
        """投递到「账本已提交、md 未写」的崩溃窗口（暂存行在场）。"""
        p = self.pipe()
        p.deposit("global", "semantic", text, session=session)
        p.commit()
        p._md.clear()   # 该行由后续 replay 处理，清缓冲防 close 双写
        return p

    def test_mark_consumed_records_before_rename(self):
        p = self.pipe()
        p.deposit("global", "semantic", "归集钉子 unique-cc1", session="cc")
        p.flush()
        conn = Root(self.root_path).connect()
        try:
            n = store.mark_consumed(self.root_path / "memories" / "pending",
                                    conn=conn)
            self.assertEqual(n, 1)
            fps = [fp for (fp,) in conn.execute(
                "SELECT fp FROM candidate_consumed")]
            self.assertTrue(fps, "消费没归集（replay 窄扫的前提断了）")
            # 原子序：归集先提交、改名后行——改名后的文件必然已归集
            done = list((self.root_path / "memories" / "pending")
                        .rglob("*.done.md"))
            self.assertEqual(len(done), 1)
        finally:
            conn.close()
        p.close()

    def test_mark_consumed_unreadable_file_not_consumed(self):
        """读不了 = 不可归集 = 不可消费（fail-closed）：宁留活树重试（门① 幂等
        吸收重整），不造「改名了但没记 fp」第三态。"""
        pend = self.root_path / "memories" / "pending"
        f = pend / "cand-20260101-cc.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("- [semantic] 读不了的文件 unique-cc2\n", encoding="utf-8")
        conn = Root(self.root_path).connect()
        try:
            with mock.patch.object(store.paths, "read_text",
                                   side_effect=OSError("disk error")):
                n = store.mark_consumed(pend, conn=conn)
            self.assertEqual(n, 0, "读不了的文件被消费了（第三态重开）")
            self.assertTrue(f.exists(), "文件被改名（未归集先改名）")
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM candidate_consumed").fetchone()[0], 0)
        finally:
            conn.close()

    def test_mark_consumed_rename_failure_leaves_benign_recorded_state(self):
        """「已归集未改名」是良态：指纹仍在活文件里（replay 在场判据照常）、
        门① 照常整合——表先落定不被 rename 失败回滚出第三态。"""
        p = self.pipe()
        p.deposit("global", "semantic", "良态钉子 unique-cc3", session="cc")
        p.flush()
        pend = self.root_path / "memories" / "pending"
        conn = Root(self.root_path).connect()
        try:
            with mock.patch.object(Path, "rename", side_effect=OSError("locked")):
                n = store.mark_consumed(pend, conn=conn)
            self.assertEqual(n, 0)
            self.assertGreater(conn.execute(
                "SELECT count(*) FROM candidate_consumed").fetchone()[0], 0,
                "rename 失败连归集一起没了（同事务语义破坏）")
            self.assertTrue(any(is_active for is_active in
                                [store.is_pending_active(f.name)
                                 for f in pend.rglob("*.md")]),
                            "文件没了（rename 失败却丢文件）")
        finally:
            conn.close()
        p.close()

    def test_replay_narrow_scan_never_reads_consumed_history(self):
        """恢复窄扫（文件级计数断言）：**水位落账后**已消费指纹走归集表，历史
        .done 一次都不读；崩溃窗口暂存行照常补写（replayed=1）；同 fp 重投行
        静默排空不重写（与全扫语义逐字节一致）。水位前首跑强制全扫（升级水位
        纪律，态②缓解本体）——首轮全扫属预期、顺带落水位，窄扫资格从第二轮起。"""
        p = self.pipe()
        p.deposit("global", "semantic", "已消费批次 unique-cc4", session="cc")
        p.flush()
        self.assertEqual(self.cli("gate", "1")["new"], 1)   # 消费 + 归集
        p.deposit("global", "semantic", "崩溃窗口行 unique-zzq", session="crash")
        p.commit()
        p._md.clear()
        # 同 fp 重投：已消费候选再来一行（同文同 fp）
        p.deposit("global", "semantic", "已消费批次 unique-cc4", session="cc")
        p.commit()
        p._md.clear()
        conn = Root(self.root_path).connect()
        try:
            read_files = []
            orig = store.paths.read_text

            def spy(f, **kw):
                read_files.append(Path(f).name)
                return orig(f, **kw)

            # 首跑：水位缺行 → 强制全扫（.done 进读面属预期——资格税），判据
            # 行为与全扫语义逐字节一致，验完落水位（态②缓解本体的可检查出口）
            with mock.patch.object(store.paths, "read_text", side_effect=spy):
                r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (2, 1), r)
            self.assertTrue(any(".done" in n for n in read_files),
                            "水位缺行没走全扫（态②窗口重新敞开）：%s" % read_files)
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
                ).fetchone(),
                "首跑全扫验完没落升级水位（窄扫永远拿不到资格）")
        finally:
            conn.close()
        p.deposit("global", "semantic", "崩溃窗口行 unique-zzq2", session="crash")
        p.commit()
        p._md.clear()
        p.deposit("global", "semantic", "已消费批次 unique-cc4", session="cc")
        p.commit()
        p._md.clear()
        conn = Root(self.root_path).connect()
        try:
            read_files = []
            orig = store.paths.read_text

            def spy(f, **kw):
                read_files.append(Path(f).name)
                return orig(f, **kw)

            # 第二轮：水位在场 → 窄扫——历史 .done 一次都不读
            with mock.patch.object(store.paths, "read_text", side_effect=spy):
                r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (2, 1), r)
            self.assertFalse(any(".done" in n for n in read_files),
                             "窄扫读了历史 .done 文件（归集表没接管）：%s"
                             % read_files)
            lines = "".join(self.pending_lines())
            self.assertNotIn("unique-cc4", lines,
                             "已消费重投行被补写（复活语义翻转）")
            self.assertIn("unique-zzq", lines,
                          "崩溃窗口行没补写（零丢失被窄扫破坏）")
            self.assertIn("unique-zzq2", lines,
                          "第二轮崩溃窗口行没补写（窄扫破坏零丢失）")
        finally:
            conn.close()
        p.close()

    def test_replay_backfills_consumed_table_on_legacy(self):
        """覆盖自愈：归集表空 + 已消费文件在场（老库升级首跑/手工 .done）→
        全扫保真 + 回填归集表——此后窄扫。已消费 staged 行照旧静默排空不重写
        （语义零翻转的验收口径）。"""
        p = self.pipe()
        p.deposit("global", "semantic", "老库已消费行 unique-cc5", session="cc")
        p.commit()
        p._md.clear()
        # 手工制造「升级前已消费」：md 写好 → 改名 .done.md（不经 mark_consumed）
        day = paths.today().replace("-", "")
        f = (self.root_path / "memories" / "pending"
             / store.pending_file_name(day, "cc"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("- [semantic] 老库已消费行 unique-cc5\n", encoding="utf-8")
        f.rename(f.with_name(f.name + ".done.md"))
        conn = Root(self.root_path).connect()
        try:
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (1, 0), r)
            self.assertGreater(conn.execute(
                "SELECT count(*) FROM candidate_consumed").fetchone()[0], 0,
                "老库消费史没回填（自愈断了，下次窄扫会复活）")
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
                ).fetchone(),
                "首跑回填完没落升级水位（态②缓解本体断了）")
        finally:
            conn.close()
        p.close()

    def test_upgrade_watermark_closes_conn_consumed_before_first_replay(self):
        """态②缓解本体（评审必改 S_eff=88，原为「接线前置条件」纸面登记）：
        带 conn 的消费先于首次 replay（表非空）+ 升级前手工 .done（指纹不在表）
        → 水位缺行强制全扫，历史缺口指纹回填并入，重投行排空不重写（复活窗口
        关死，不依赖「接线时记得做」）；水位行落账可查；水位抹掉 → 窄扫资格
        收回、下轮重回全扫（水位是唯一资格凭据）。"""
        p = self.pipe()
        p.deposit("global", "semantic", "升级前已消费 unique-wm1", session="cc")
        p.flush()
        # 手工「升级前已消费」：改名 .done.md（不经 mark_consumed——指纹不入表，
        # 模拟老库升级时点表里只有升级后新消费的账）
        day = paths.today().replace("-", "")
        f = (self.root_path / "memories" / "pending"
             / store.pending_file_name(day, "cc"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("- [semantic] 升级前已消费 unique-wm1\n", encoding="utf-8")
        f.rename(f.with_name(f.name + ".done.md"))
        # 表先被「升级后」的 conn 消费占住（表非空 + 水位缺行 = 态②场景）
        p.deposit("global", "semantic", "升级后新消费 unique-wm2", session="cc")
        p.flush()
        self.assertEqual(self.cli("gate", "1")["new"], 1)
        # 重投升级前已消费行（复活窗口的钉子）
        p.deposit("global", "semantic", "升级前已消费 unique-wm1", session="cc")
        p.commit()
        p._md.clear()
        conn = Root(self.root_path).connect()
        try:
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (1, 0), r)
            self.assertNotIn("unique-wm1", "".join(self.pending_lines()),
                             "升级前已消费重投行被补写（态②复活窗口没关死）")
            # 缺口指纹回填并入（表里不止升级后的 wm2，升级前的 wm1 也在）
            line = next(iter(store.candidate_lines_of_text(
                "- [semantic] 升级前已消费 unique-wm1\n")))
            fp_wm1, _ = store.candidate_fp("global", line, store.BODY_MAX)
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM candidate_consumed WHERE fp=?",
                (fp_wm1,)).fetchone(),
                "历史缺口指纹没回填并入（态②只靠水位没靠回填）")
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
                ).fetchone(),
                "态②首跑没落升级水位（缓解本体不可检查）")
            # 水位抹掉 → 资格收回 → 下轮重回全扫（.done 进读面）
            conn.execute("DELETE FROM watermark "
                         "WHERE name='replay.backfill-done'")
            conn.commit()
        finally:
            conn.close()
        p.deposit("global", "semantic", "升级前已消费 unique-wm1", session="cc")
        p.commit()
        p._md.clear()
        conn = Root(self.root_path).connect()
        try:
            read_files = []
            orig = store.paths.read_text

            def spy(f, **kw):
                read_files.append(Path(f).name)
                return orig(f, **kw)

            with mock.patch.object(store.paths, "read_text", side_effect=spy):
                r2 = store.replay_pending(conn, self.root_path)
            self.assertEqual((r2["drained"], r2["replayed"]), (1, 0), r2)
            self.assertTrue(any(".done" in n for n in read_files),
                            "水位收回后没重回全扫（窄扫资格凭据不是水位）：%s"
                            % read_files)
        finally:
            conn.close()
        p.close()

    def test_watermark_lands_despite_frozen_check_generation(self):
        """评审必改 S_eff=83（CHECK 世代缺口）：ledger_events 的 CHECK 由 ACTIONS
        构造烘进 CREATE TABLE（SQLite 不改既有表约束、_migrate 只补列不重建），
        R4..2dd7ed5 代码创建的库冻结在 12 动作世代——水位若落 sys 账，老库上
        INSERT 永久 IntegrityError 且被 except 吞（13d7566 老库端到端实锤：
        全扫/回填照常、水位永不落地、事务存活）。修后水位落 watermark 专表
        （无 CHECK、随 open_rw 的 CREATE IF NOT EXISTS 在既有库补建）——本钉测
        把 ledger_events 重建回 12 动作冻结世代（同构替身），证明水位落地与
        ledger_events 的 CHECK 世代无关、且不往 sys 账写任何行。"""
        p = self.pipe()
        p.deposit("global", "semantic", "世代冻结库对账钉子 unique-fc1", session="cc")
        p.commit()
        p._md.clear()
        # 手工升级前已消费（凑出全扫+回填的验全场景）
        day = paths.today().replace("-", "")
        f = (self.root_path / "memories" / "pending"
             / store.pending_file_name(day, "cc"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("- [semantic] 世代冻结库对账钉子 unique-fc1\n", encoding="utf-8")
        f.rename(f.with_name(f.name + ".done.md"))
        conn = Root(self.root_path).connect()
        try:
            # 把 ledger_events 打回 12 动作冻结世代（R4..2dd7ed5 形态的同构替身）
            conn.execute("DROP TABLE ledger_events")
            conn.execute(
                "CREATE TABLE ledger_events(ts TEXT NOT NULL, gate TEXT NOT NULL, "
                "action TEXT NOT NULL, target TEXT NOT NULL DEFAULT '', "
                "subject_id TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', "
                "evidence TEXT NOT NULL DEFAULT '', chain TEXT NOT NULL DEFAULT '', "
                "CHECK (gate='sys' AND action IN ('init','prune','circles.write')))")
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (1, 0), r)
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
                ).fetchone(),
                "冻结世代库上水位没落地（窄扫资格在老库群永远发不出去）")
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM ledger_events "
                "WHERE action='replay.backfill-done'").fetchone()[0], 0,
                "水位仍往 sys 账写（CHECK 世代缺口未消除，换库即复发）")
        finally:
            conn.close()
        p.close()

    def test_replay_empty_stage_never_reads_consumed_table(self):
        """评审必改（无剪枝归集表）：暂存表空 → 零扫描，连 candidate_consumed
        都不许读——表无剪枝、200k 行探针实测 ~62ms/次，空暂存表时 consumed_fps
        根本用不上（读取原挂 if rows 门外的 O(消费史) 无谓成本）。SQL 级钉死：
        trace 回调数触表语句；对照组证明带暂存行的恢复路径照读（窄扫前提没被
        本收口误伤）。独立钉测（评审必改 S_eff=83：曾因 def 行被顶替合并进
        态②专测——两 pin 合一会让态②前段失败遮蔽本钉测，测试隔离损失）。"""
        conn = Root(self.root_path).connect()
        try:
            stmts: list[str] = []
            conn.set_trace_callback(stmts.append)
            try:
                r = store.replay_pending(conn, self.root_path)
            finally:
                conn.set_trace_callback(None)
            self.assertEqual(r["staged"], 0, r)
            touched = [s for s in stmts if "candidate_consumed" in s]
            self.assertEqual(touched, [],
                             "空暂存表仍读归集表（无剪枝表的 O(消费史) 读进热路径）：%s"
                             % touched)
        finally:
            conn.close()
        # 对照：有暂存行 → 归集表读取在场（窄扫前提仍在）
        p = self.pipe()
        p.deposit("global", "semantic", "窄扫前提行 unique-cc6", session="cc")
        p.commit()
        p._md.clear()
        conn = Root(self.root_path).connect()
        try:
            stmts = []
            conn.set_trace_callback(stmts.append)
            try:
                r = store.replay_pending(conn, self.root_path)
            finally:
                conn.set_trace_callback(None)
            self.assertEqual(r["replayed"], 1, r)
            self.assertTrue(any("candidate_consumed" in s for s in stmts),
                            "恢复路径没读归集表（窄扫前提被收口误伤）")
        finally:
            conn.close()
        p.close()

    def test_replay_backfill_midway_failure_rolls_back_to_empty(self):
        """评审必改（恢复不收敛窗口）：回填 executemany **中途**失败（磁盘满/
        IO 错的忠实替身 = BEFORE INSERT 触发器 RAISE(ABORT)）会留部分行——
        INSERT OR IGNORE 只防约束冲突不防中途错，部分行静默坐表 = 缺口指纹
        永远回填不齐（同 fp 重投复活窗口，恰是本收口要关死的）。修后显式回滚
        保表回原态 + 水位不落：本轮 decisions 不变（present 在回填前已并入、
        已消费行照旧排空不重写），下轮水位仍缺仍全扫宁滥勿缺；触发器解除后
        回填成功、水位落账——复活窗口关死。"""
        p = self.pipe()
        p.deposit("global", "semantic", "回填窗口行 unique-cc7", session="cc")
        p.commit()
        p._md.clear()
        # 手工「升级前已消费」的历史文件：3 条已消费候选（凑出可中途失败的
        # 回填批），第 1 条与暂存行同文同 fp（复活窗口的钉子）
        day = paths.today().replace("-", "")
        f = (self.root_path / "memories" / "pending"
             / store.pending_file_name(day, "cc"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("- [semantic] 回填窗口行 unique-cc7\n"
                     "- [semantic] 历史已消费甲 unique-cc7a\n"
                     "- [semantic] 历史已消费乙 unique-cc7b\n", encoding="utf-8")
        f.rename(f.with_name(f.name + ".done.md"))
        conn = Root(self.root_path).connect()
        try:
            conn.execute(
                "CREATE TRIGGER backfill_boom BEFORE INSERT ON candidate_consumed "
                "WHEN (SELECT count(*) FROM candidate_consumed) >= 2 "
                "BEGIN SELECT RAISE(ABORT,'backfill boom'); END;")
            r = store.replay_pending(conn, self.root_path)
            # 本轮 decisions 不变：同 fp 重投行在 full-scan 的 present 里 → 排空
            self.assertEqual((r["drained"], r["replayed"]), (1, 0), r)
            self.assertNotIn("unique-cc7", "".join(self.pending_lines()),
                             "已消费重投行被补写（复活语义翻转）")
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM candidate_consumed").fetchone()[0], 0,
                "中途失败留了部分行坐表（缺口指纹永远回填不齐——恢复不收敛）")
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
                ).fetchone(),
                "回填失败却落了水位（半态：水位在场而表没回填——窄扫从此盲）")
            # 解除引爆器 → 重投同 fp 行再对账（复活窗口的正场景）：水位仍缺 →
            # 全扫 + 回填成功 + 水位落账，行排空不重写——窗口关死
            conn.execute("DROP TRIGGER backfill_boom")
            p.deposit("global", "semantic", "回填窗口行 unique-cc7", session="cc")
            p.commit()
            p._md.clear()
            r2 = store.replay_pending(conn, self.root_path)
            self.assertEqual((r2["drained"], r2["replayed"]), (1, 0), r2)
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM candidate_consumed").fetchone()[0], 3,
                "解除后回填没补齐（自愈断了）")
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
                ).fetchone(),
                "回填成功没落水位（窄扫资格发不出去）")
            self.assertNotIn("unique-cc7", "".join(self.pending_lines()),
                             "已消费重投行被补写（复活语义翻转）")
        finally:
            conn.close()
        p.close()


class TestWritePipelineIdempotency(Base):
    """跨批幂等（fp 主键 + 门① 指纹判重同口径）。"""

    def test_duplicate_across_batches_single_row(self):
        text = "跨批重复投递的同一句话"
        p = self.pipe()
        p.deposit("global", "semantic", text, session="a")
        p.flush()
        p2 = self.pipe()
        p2.deposit("global", "semantic", text, session="b")
        p2.flush()
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(self.staged(conn), 0, "flush 后暂存应排空")
        finally:
            conn.close()
        g1 = self.cli("gate", "1")
        self.assertEqual(g1["new"], 1)
        self.assertEqual(g1["dups"], 1, "跨批重复行由门① 判 dup（ occurrences 证据）")
        self.assertEqual(self.cli("gate", "1")["new"], 0)
        self.assertEqual(self.cli("stats")["detail"], 1)

    def test_autoflush_at_limit(self):
        """缓冲超 flush_limit 自动 flush——崩溃窗口有界，不依赖调用方自觉。"""
        p = self.pipe(flush_limit=7)
        for i in range(20):
            p.deposit("global", "semantic", "自动 flush 条目 %d" % i, session="s1")
        self.assertEqual(p.md_lines, 14, "7/14 行两次触限已自动落盘")
        self.assertEqual(len(self.pending_lines()), 14)
        p.flush()
        self.assertEqual(p.md_lines, 20, "收尾 flush 补齐未满批")
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(self.staged(conn), 0, "flush 同批排空")
        finally:
            conn.close()
        self.assertEqual(len(self.pending_lines()), 20)

    def test_deposit_empty_text_rejected(self):
        p = self.pipe()
        self.assertEqual(p.deposit("global", "semantic", "   ")["ok"], False)
        self.assertEqual(p.deposited, 0)
        self.assertEqual(self.pending_lines(), [])
        self.assertEqual(p.flush_md(), 0)
        self.assertEqual(p.commit(), 0)

    def test_discard_decrements_watermark_by_removed(self):
        """discard(fp) 摘除失败班的缓冲 md 行+暂存行，水位**按摘除量递减**
        （第4轮评审必改③：整条清零会把其余班的未提交行藏出 flush_limit
        视野——flush 被推迟、崩溃窗口拉大）；fp="" 整班作废才置 0。"""
        p = self.pipe(flush_limit=100)
        r1 = p.deposit("global", "semantic", "留班一", session="s")
        r2 = p.deposit("global", "semantic", "作废班二", session="s")
        r3 = p.deposit("global", "semantic", "留班三", session="s")
        self.assertTrue(r1["ok"] and r2["ok"] and r3["ok"])
        p.discard(r2["fp"])
        self.assertEqual(p._rows, 2, "水位按摘除量递减，不整条清零")
        p.flush()
        self.assertEqual(len(self.pending_lines()), 2,
                         "被摘的班不落 md，其余两班照常收口")
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(self.staged(conn), 0)
        finally:
            conn.close()
        p2 = self.pipe(flush_limit=100)
        p2.deposit("global", "semantic", "整班甲", session="s")
        p2.deposit("global", "semantic", "整班乙", session="s")
        p2.discard()
        self.assertEqual(p2._rows, 0)
        self.assertEqual(p2.flush_md(), 0)

    def test_discard_delete_failure_keeps_buffer_and_staging_consistent(self):
        """discard 路暂存 DELETE 失败（评审必改 2026-11-27 组修第四轮②）：
        原序先摘缓冲 md 行+递减水位、后 DELETE 且失败静默吞——「md 已摘、
        暂存行存活」分叉态下 flush commit 把失败班 candidate_stage 行留到
        重启，replay_pending 按「fp 不在 pending md」把 abort 已宣称作废的
        候选无声重写复活成指向无行附件的孤儿（chain() 报 missing），零错误
        痕迹。收口=DELETE 先行、失败即整函数放弃：缓冲与暂存行**同生共死**
        （_md/_rows/staged 三方同态），replay 按 fp 在场幂等排空、不复活。"""
        p = self.pipe(flush_limit=100)
        r_aborted = p.deposit("global", "semantic", "作废班甲", session="s")
        r_kept = p.deposit("global", "semantic", "留班乙", session="s")
        real = p._connection()

        class _NoDelete:
            # execute/executemany 全拦（discard 走 execute、flush_md 的 drain
            # 走 executemany——只拦一个会让 flush 顺路把暂存行排空，钉不到
            # 失败态）；其余属性透传真连接（commit 等）。
            def __getattr__(self, name):
                return getattr(real, name)

            def execute(self, sql, *args, **kwargs):
                if sql.startswith("DELETE"):
                    raise sqlite3.OperationalError("database is locked")
                return real.execute(sql, *args, **kwargs)

            def executemany(self, *args, **kwargs):
                raise sqlite3.OperationalError("database is locked")

        p._conn = _NoDelete()
        p.discard(r_aborted["fp"])   # 不抛：DELETE 失败即放弃，缓冲原样保留
        self.assertEqual(p._rows, 2, "DELETE 失败则摘除不生效，水位原样")
        self.assertIn(r_aborted["fp"],
                      [fp for f in p._md for fp, _l in p._md[f]],
                      "缓冲 md 行与暂存行同生共死（绝不先摘后吞）")
        n = p.flush()   # DELETE 全程失败也不抛（排空面吸收契约既有）
        self.assertEqual(n, 2, "md 批照常落盘——失败班痕迹显式滞留 pending")
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(self.staged(conn), 2,
                             "暂存行存活（DELETE 失败不可撤，与 md 同态）")
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (2, 0), r)
        finally:
            conn.close()
        p.close()


class TestWritePipelineDurable(Base):
    """durable 口径：单行 commit + md 即时落盘，无「已提交未落 md」窗口。"""

    def test_durable_visible_immediately(self):
        p = self.pipe()
        for i in range(5):
            r = p.deposit_durable("global", "semantic", "durable 条目 %d" % i,
                                  session="d1")
            self.assertTrue(r["ok"], r)
        # 不 close 不 flush：md 已在盘上、暂存已排空——durable 的定义即"返回即持久"
        self.assertEqual(p.md_lines, 5)
        self.assertEqual(len(self.pending_lines()), 5)
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(self.staged(conn), 0)
            self.assertEqual(store.replay_pending(conn, self.root_path)["replayed"], 0)
        finally:
            conn.close()
        self.assertEqual(self.cli("gate", "1")["new"], 5)


class TestWritePipelineLockWindow(Base):
    """锁窗契约（robustness 收口②，M1-G4-3 serve 常驻接入必读）：缓冲窗口 =
    未提交事务，WAL 下持**写锁**——批内第二连接写面撞 busy（robustness 实探
    3.4s database is locked），flush/commit 即释放。常驻接入必须批末即 flush
    或写面独占文档化（契约文本见 WritePipeline docstring 锁窗段）；只读面
    不受影响（WAL 读写不互斥）。"""

    def test_buffered_window_blocks_second_writer_flush_releases(self):
        p = self.pipe()
        p.deposit("global", "semantic", "锁窗批次行", session="lw")
        other = paths.connect(self.root_path / "eco.db", timeout=0.2)   # 短 busy
        try:
            with self.assertRaises(sqlite3.OperationalError):
                other.execute("INSERT OR IGNORE INTO candidate_stage "
                              "VALUES ('x','','semantic','global','x','',NULL)")
        finally:
            other.close()
        p.flush()   # 批末 flush → 写锁释放（含暂存排空 commit）
        other = paths.connect(self.root_path / "eco.db", timeout=0.2)
        try:
            other.execute("INSERT OR IGNORE INTO candidate_stage "
                          "VALUES ('x','','semantic','global','x','',NULL)")
            other.commit()   # 释放后第二连接写面照常
        finally:
            other.close()
        p.close()


class TestWritePipelineErrorShapes(Base):
    """错误形态收口（robustness 收口④）：全类的账面失败不外扔——deposit 回执
    ok:False、md 写留批重试、排空 DELETE 吸收；commit 水位成功后才清。"""

    def test_commit_failure_keeps_watermark_for_retry(self):
        """④a 水位在 commit 成功后才清：commit 抛错（盘满/锁 busy）不丢行数账
        ——修复前先清后提，失败后水位 0，未提交行成孤儿（后续 commit 因水位 0
        跳过，滞留到 close 隐式回滚——账本行丢了而调用方拿过 ok:True）。"""
        p = self.pipe()
        p.deposit("global", "semantic", "水位保留钉子", session="wm")
        real = p._connection()

        class _FlakyCommit:
            # sqlite3.Connection 属性不可写（C 类型），代理一层拦截 commit
            def __init__(self, inner):
                self._inner = inner
                self.calls = 0

            def commit(self):
                self.calls += 1
                if self.calls == 1:
                    raise sqlite3.OperationalError("disk I/O error")
                return self._inner.commit()

            def __getattr__(self, name):
                return getattr(self._inner, name)

        p._conn = _FlakyCommit(real)
        with self.assertRaises(sqlite3.OperationalError):
            p.commit()
        self.assertEqual(p._rows, 1, "提交失败水位必须保留（修复前先清后提）")
        self.assertEqual(p.commit(), 1)   # 同一行数重试成功
        p._conn = real
        ro = ledger.open_ro(self.root_path / "eco.db")
        try:
            n = ro.execute("SELECT count(*) FROM candidate_stage").fetchone()[0]
        finally:
            ro.close()
        self.assertEqual(n, 1, "重试 commit 后行真落库")
        p.close()

    def test_drain_delete_failure_absorbed_rows_staged_for_replay(self):
        """④b 排空 DELETE 失败同形状吸收：此前裸抛是全类唯一往外扔
        sqlite3.Error 的账面写点（deposit 回执 ok:False、md 写留批重试，都不抛）。
        吸收后 md 已落盘、暂存行原样保留——replay_pending 按 fp 在场幂等排空，
        不重写行（零丢失不变式照旧）。"""
        p = self.pipe()
        p.deposit("global", "semantic", "排空失败吸收钉子", session="dd")
        real = p._connection()

        class _NoDelete:
            def __getattr__(self, name):
                return getattr(real, name)

            def executemany(self, *args, **kwargs):
                raise sqlite3.OperationalError("database is locked")

        p._conn = _NoDelete()
        n = p.flush()             # 不抛（修复前裸抛穿 flush/close）
        self.assertEqual(n, 1)
        p._conn = real
        self.assertEqual(len(self.pending_lines()), 1, "md 已落盘")
        conn = Root(self.root_path).connect()
        try:
            self.assertEqual(self.staged(conn), 1, "暂存行原样保留")
            r = store.replay_pending(conn, self.root_path)
            self.assertEqual((r["drained"], r["replayed"]), (1, 0), r)
        finally:
            conn.close()
        p.close()


class TestWritePipelineUnit(Base):
    """单元口径：文件名契约 / 惰性连接 / 行形。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-pipe-u-"))
        self.root_path = self.tmp / "root"   # 不 init：单元口径只碰管线自身
        self._env = dict(os.environ)
        os.environ.pop("MEMORY_ECOLOGY_ROOT", None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pending_file_name_contract(self):
        self.assertEqual(store.pending_file_name("20261113", "s1"),
                         "cand-20261113-s1.md")
        self.assertEqual(store.pending_file_name("20261113", ""),
                         "cand-20261113-anon.md")
        self.assertEqual(store.pending_file_name("20261113", "a b/c"),
                         "cand-20261113-a_b_c.md")
        self.assertEqual(store.pending_file_name("20261113", "x" * 50),
                         "cand-20261113-%s.md" % ("x" * 40))

    def test_construction_has_no_side_effects(self):
        """构造零副作用（连接惰性打开）：不开库、不建表。"""
        store.WritePipeline(self.tmp / "root")
        self.assertFalse((self.tmp / "root" / "eco.db").exists())

    def test_md_line_shape_matches_deposit_contract(self):
        """md 行形与 cli.cmd_deposit 一致：`- [kind] text`（门①/重放共用解析）。"""
        p = store.WritePipeline(self.tmp / "root")
        r = p.deposit("global", "error", "管线行形校验")
        self.assertTrue(r["ok"], r)
        p.flush()
        f = self.tmp / "root" / "memories" / "pending" / r["file"]
        self.assertEqual(store.candidate_lines(f), ["管线行形校验"])
        self.assertEqual(store.session_of_file(f), "anon")
        p.close()

    def test_close_idempotent_and_context_manager(self):
        with store.WritePipeline(self.tmp / "root") as p:
            p.deposit("global", "semantic", "with 语句收尾", session="s1")
        p.close()   # 幂等：再关一次不抛
        self.assertEqual(len(self.pending_lines()), 1)

    def test_deposit_scope_collapse_fail_closed(self):
        """圈名塌缩 fail-closed（评审必改钉子，与 cli.cmd_deposit 同款安全阀）：
        「机密圈」归一成 global → 拒投（同一 error、同一 exit 5），绝不静默落进
        可见面最宽的 global。"""
        self.assertEqual(store.norm_scope("机密圈"), "global")   # 塌缩前提（实测）
        p = store.WritePipeline(self.tmp / "root")
        r = p.deposit("机密圈", "semantic", "机密内容不该落 global")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["error"], "scope-collapsed-to-global")
        self.assertEqual(r["exit"], 5)
        self.assertEqual(p.deposited, 0)
        self.assertEqual(p.flush_md(), 0, "拒投行不得进 md 缓冲")
        self.assertFalse((self.tmp / "root" / "memories").exists())

    def test_deposit_partial_collapse_warns_like_cli(self):
        """部分塌缩警示（评审必改钉子，cli.cmd_deposit 同款文案）：混合名
        「机密圈X」归一成「x」照投，但 warn 回执让投递方看见改名这一步——
        管线静默吞掉改名即构成与 cmd_deposit 的等价断言缺口（M1-G4-3 第三项）。"""
        p = store.WritePipeline(self.tmp / "root")
        r = p.deposit("机密圈X", "semantic", "部分塌缩也要看得见")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["scope"], "x")
        self.assertEqual(r["warn"], "圈名 %r 被归一为 %r" % ("机密圈X", "x"))
        p.close()

    def test_deposit_circle_readonly_refused(self):
        """只读圈拒绝（cli.py:130 同阀）：circle_readonly 的圈照投 = 绕过圈级
        只读阀。"""
        (self.tmp / "root").mkdir(parents=True)
        store.save_circles(self.tmp / "root",
                           {"circles": [{"id": "sec", "readonly": True}]})
        p = store.WritePipeline(self.tmp / "root")
        r = p.deposit("sec", "semantic", "只读圈里不该出现的行")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "circle-readonly:sec")
        self.assertEqual(p.deposited, 0)
        self.assertEqual(p.flush_md(), 0)
        p.close()

    def test_deposit_ledger_unavailable_leaves_no_md(self):
        """账本先行（评审必改钉子）：库打不开时投递失败且 _md 不残留——修复前
        先入 _md 再 INSERT，OperationalError 后缓冲残留该行，调用方吞掉异常继续
        则 flush_md 把 md 行写上盘而 eco.db 从未打开（md 已落、账本零行，重试还
        双计 occurrences）。"""
        (self.tmp / "root").mkdir(parents=True)
        (self.tmp / "root" / "eco.db").write_bytes(b"not a database")
        p = store.WritePipeline(self.tmp / "root")
        r = p.deposit("global", "semantic", "账本打不开时的投递")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["error"], "ledger-unavailable")
        self.assertEqual(p._md, {}, "失败行残留在 md 缓冲——账本先行的洞")
        self.assertEqual(p.flush(), 0, "flush 不得吐出账本侧零行的 md")
        self.assertFalse((self.tmp / "root" / "memories").exists())
        p.close()

    def test_deposit_marked_readonly_refused_like_cli(self):
        """root.readonly 阀（robustness 收口①，等价断言）：root.json 在场而自证
        失败（损坏/schema 不匹配）的根——open_rw 照样可写（eco.db 层面无阻拦）
        ——必须在开库前拒绝，载荷与 cli.cmd_deposit 的 readonly_payload 逐键一致
        （同一 Root 对象出账）。无 root.json 的裸根不在此阀（原语沙盒形态，
        上方行形/塌缩用例即裸根投递照常）。"""
        root = self.tmp / "root"
        (root / ".eco").mkdir(parents=True)
        (root / ".eco" / "root.json").write_text("{corrupt", encoding="utf-8")
        p = store.WritePipeline(root)
        r = p.deposit("global", "semantic", "已标记只读的根不该收行")
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["readonly"], r)
        self.assertEqual(r["reason"], "root.json-corrupt")
        self.assertEqual(r["root"], str(root))
        self.assertFalse((root / "eco.db").exists(), "阀在开库前：账本不得被建")
        self.assertEqual(p._md, {})
        # 等价断言：同一根同一输入，cli.cmd_deposit 的回执逐键一致（readonly → exit 3）
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(root), "deposit",
                             "--text", "已标记只读的根不该收行"])
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(buf.getvalue().strip().splitlines()[-1]), r,
                         "管线阀与 cli 阀必须同一载荷（readonly_payload 单源）")
        p.close()

    def test_deposit_schema_mismatch_refused(self):
        """阀覆盖 schema 不匹配（自证失败第二态）：root.json 在场、schema_version
        漂移 → 拒投；未初始化裸根（无 root.json）照常收行——阀的覆盖面钉死。"""
        root = self.tmp / "root"
        cli_main(["--root", str(root), "init"])
        meta = json.loads((root / ".eco" / "root.json").read_text(encoding="utf-8"))
        meta["schema_version"] = 999
        (root / ".eco" / "root.json").write_text(json.dumps(meta), encoding="utf-8")
        p = store.WritePipeline(root)
        r = p.deposit("global", "semantic", "schema 不匹配的根不该收行")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["reason"], "schema-mismatch:999")
        self.assertEqual(p._md, {})
        p.close()


class TestWritePipelineBench(Base):
    """5k 吞吐冒烟（M1-G4-3 正式 target 落地前的口径预演，env 门控不进默认门）。

    口径对齐上限表 ㉑：durable ≥1,000 rows/s、缓冲 ≥5,000 rows/s 两数都报，
    ≥5 轮中位+全距。冒烟不断言绝对达标线（共享机器抖动会让门假红——达标
    判定归 bench 护栏口径），只断言「缓冲快于 durable」这一结构性事实。
    """

    @unittest.skipUnless(os.environ.get(BENCH_ENV) == "1",
                        "5k 吞吐冒烟按需跑：ECO_WRITE_PIPELINE_BENCH=1")
    def test_endtoend_5k_median_and_range(self):
        text = "吞吐冒烟条目 %d：%s"

        def md_lines(rpath: Path) -> int:
            pend = rpath / "memories" / "pending"
            return sum(len(store.candidate_lines(f)) for f in pend.rglob("*.md")) \
                if pend.is_dir() else 0

        def run(mode: str) -> dict:
            rates = []
            for rnd in range(BENCH_ROUNDS):
                rpath = self.tmp / ("bench-%s-%d" % (mode, rnd))
                cli_main(["--root", str(rpath), "init"])   # 计时外：init 不进吞吐口径
                p = store.WritePipeline(rpath, flush_limit=512)
                t0 = time.perf_counter()
                for i in range(BENCH_ROWS):
                    if mode == "durable":
                        p.deposit_durable("global", "semantic", text % (i, "z" * 30),
                                          session="bench")
                    else:
                        p.deposit("global", "semantic", text % (i, "z" * 30),
                                  session="bench")
                p.flush()
                rates.append(BENCH_ROWS / (time.perf_counter() - t0))
                p.close()
                self.assertEqual(md_lines(rpath), BENCH_ROWS,
                                 "零丢失前提：每轮 5k 行全部落 md")
            return {"median": statistics.median(rates),
                    "min": min(rates), "max": max(rates)}

        dur = run("durable")
        buf = run("buffered")
        print("\n  durable  %.0f rows/s（全距 %.0f–%.0f；达标线 ≥1,000）"
              % (dur["median"], dur["min"], dur["max"]))
        print("  buffered %.0f rows/s（全距 %.0f–%.0f；达标线 ≥5,000）"
              % (buf["median"], buf["min"], buf["max"]))
        self.assertGreaterEqual(buf["median"], dur["median"],
                                "缓冲口径结构性快于 durable（正式达标线归 bench 护栏）")


if __name__ == "__main__":
    unittest.main()
