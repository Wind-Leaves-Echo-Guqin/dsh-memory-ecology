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
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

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
