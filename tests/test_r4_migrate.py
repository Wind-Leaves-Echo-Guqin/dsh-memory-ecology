#!/usr/bin/env python3
"""R4 一次性迁移（蓝图 §5 M2a · M1-G1-2）：`eco migrate-ledger` 的验收断言。

验收口径（M1-G1-2 / 蓝图 §5 M2a「迁移后事件数守恒断言」）：
  1. **迁移前后账行计数守恒**：旧五表快照行数 == ledger_events 实插行数，
     且逐表分账对得上（gate1..gate4/sys）；
  2. **旧库 fixture 迁移后全套查询回归绿**：裸 SQL 读旧表名（兼容视图）、
     gate_status / action_counts / last_event / inject_summary / cost_summary
     在迁移后返回与旧实体表等价的结果（列映射与 legacy 动作归一按文档口径）；
  3. **chain 重建**：SUPERSEDE→RESTORE 前后环由 chain 指针（前驱 rowid）串起，
     链按 (gate, subject_id) 分账、(ts, rowid) 定序；
  4. **fail-closed**：枚举外又无映射的旧动作、半迁移态、进程锁——一律报错
     回滚/拒绝，绝不带病提交；`--dry-run` 零写入、错误分类学与实跑同口径
     （legacy-action-unmapped 与 mixed-form 都是 dry-run 预判/实跑同码——
     半迁移态 dry-run 报 ok:true 会把按 ok/already 分流的自动化引去跑注定
     失败的迁移，评审必改）；
  5. **迁移窗口标记**：旧形态库 gate_status/health 带 needs_migrate:true
     （含 note 指引），迁移后键消失——条件键是 sa 契约 golden 逐字节不破
     的前提，防回归只能靠这里（评审 R4 必改）。
  6. **库缺失形态可辨 + 真库中途故障显式回滚**（评审 R4 必改 · robustness）：
     root.json 在而 eco.db 被删（或五账名全缺）时 migrate-ledger 输出带
     `no_db: true`——「库没了」不与「已迁移」混同（robustness 探针 C）；
     搬运 INSERT 循环注入 sqlite3.OperationalError → 显式 rollback +
     re-raise 转 internal（exit 4），旧形态原样保留、统一表零写入。

fixture 是**手工搭的旧形态库**（五账实体表 + 老列名，含真库 legacy 动作
NOOP/SELFCHECK_FAIL/mark_dormant/refresh_lv——实测生产库 hermes/eco.db 的
distinct action 词汇）；迁移后旧五表摘除、立成 M1-G1-1 的同列兼容视图。

运行：python tests/test_r4_migrate.py
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import ledger, paths, proclock  # noqa: E402
from memory_ecology.cli import main as cli_main  # noqa: E402

# 旧形态库 DDL（v3.4.x 的 ledger._SCHEMA 快照——五账在此还是实体表）
_OLD_DDL = """
CREATE TABLE gate_log(ts TEXT, fingerprint TEXT, action TEXT, target TEXT, note TEXT);
CREATE TABLE quota_log(ts TEXT, action TEXT, slug TEXT, l1_preview TEXT, reason TEXT);
CREATE TABLE distill_log(ts TEXT, action TEXT, target TEXT, note TEXT);
CREATE TABLE review_log(ts TEXT, action TEXT, slug TEXT, reason TEXT);
CREATE TABLE event(ts TEXT, kind TEXT, target TEXT, detail TEXT);
CREATE TABLE inject_event(ts TEXT, session TEXT, source TEXT, form TEXT,
    items INTEGER, chars INTEGER, ids TEXT, tokens INTEGER);
CREATE TABLE hit(ts TEXT, id TEXT, kind TEXT, query TEXT);
CREATE TABLE candidate(fp TEXT PRIMARY KEY, id TEXT, kind TEXT, scope TEXT,
    text TEXT, session TEXT, first_seen TEXT);
CREATE TABLE pack(id TEXT PRIMARY KEY, version TEXT, kind TEXT, mode TEXT,
    enabled INTEGER, hash TEXT, provenance TEXT, path TEXT,
    installed_at TEXT, updated_at TEXT);
CREATE TABLE cost(ts TEXT, session TEXT, tools_schema INTEGER, system_prompt INTEGER,
    catalog INTEGER, injected_msgs INTEGER, injected_chars INTEGER,
    eco_msgs INTEGER, eco_chars INTEGER);
CREATE TABLE circle_hit(ts TEXT, routed TEXT, scope TEXT, id TEXT, via TEXT);
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-r4mig-"))
        self.root = self.tmp / "root"
        (self.root / ".eco").mkdir(parents=True)
        (self.root / ".eco" / "root.json").write_text(json.dumps(
            {"root_id": "mig-test", "schema_version": 1,
             "created_at": "2026-08-01T00:00:00"}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cli(self, *argv) -> dict:
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.root), *argv])
        out = buf.getvalue().strip().splitlines()
        self.assertTrue(out, "无输出：%s" % (argv,))
        data = json.loads(out[-1])
        data["_code"] = code
        return data

    def seed_old_ledger(self, conn: sqlite3.Connection) -> None:
        """旧形态账行：现行动作 + 真库 legacy 动作 + SUPERSEDE→RESTORE 环。"""
        for ts, fp, act, tgt, note in (
                ("2026-08-01T10:00:00", "fp1", "ADD", "item-a", "第一版"),
                ("2026-08-02T10:00:00", "fp2", "SUPERSEDE", "item-a", "被新事实取代"),
                ("2026-08-03T10:00:00", "fp3", "RESTORE", "item-a", "回滚取代"),
                ("2026-08-01T11:00:00", "fp4", "NOOP", "", "心跳"),
                ("2026-08-01T12:00:00", "fp5", "SELFCHECK_FAIL", "", "自检失败")):
            conn.execute("INSERT INTO gate_log VALUES (?,?,?,?,?)",
                         (ts, fp, act, tgt, note))
        for ts, act, slug, prev, reason in (
                ("2026-08-02T09:00:00", "promote", "s1", "L1预览文本", "why=B:used"),
                ("2026-08-02T09:30:00", "extrude", "s2", "预览2", "超限挤出")):
            conn.execute("INSERT INTO quota_log VALUES (?,?,?,?,?)",
                         (ts, act, slug, prev, reason))
        conn.execute("INSERT INTO distill_log VALUES (?,?,?,?)",
                     ("2026-08-04T08:00:00", "promote", "cf-1", "mode=x"))
        for ts, act, slug, reason in (
                ("2026-08-05T08:00:00", "demote", "item-a", "超期未命中"),
                ("2026-08-05T09:00:00", "idle", "", "复核心跳"),
                ("2026-08-05T10:00:00", "mark_dormant", "item-b", "标记休眠"),
                ("2026-08-05T11:00:00", "refresh_lv", "item-b", "刷新水位")):
            conn.execute("INSERT INTO review_log VALUES (?,?,?,?)", (ts, act, slug, reason))
        conn.execute("INSERT INTO event VALUES (?,?,?,?)",
                     ("2026-08-06T08:00:00", "prune", "hit", "deleted=3"))
        # 不在搬运面的表也要有行——迁移后必须原样不动
        conn.execute("INSERT INTO inject_event VALUES (?,?,?,?,?,?,?,?)",
                     ("2026-08-02T09:00:00", "s1", "eco-search", "search", 2, 120,
                      "item-a,item-b", 60))
        conn.execute("INSERT INTO hit VALUES (?,?,?,?)",
                     ("2026-08-02T09:05:00", "item-a", "semantic", "q1"))
        conn.execute("INSERT INTO cost VALUES (?,?,?,?,?,?,?,?,?)",
                     ("2026-08-02T09:00:00", "s1", 100, 2000, 300, 2, 120, 1, 60))
        conn.commit()

    def make_old_root(self) -> sqlite3.Connection:
        db = self.root / "eco.db"
        conn = sqlite3.connect(str(db))
        conn.executescript(_OLD_DDL)
        self.seed_old_ledger(conn)
        return conn


class TestConservation(Base):
    """验收 1：迁移前后账行计数守恒 + 账形收口（旧表→视图）。"""

    def test_counts_conserved_and_form_converted(self):
        conn = self.make_old_root()
        pre = {t: conn.execute("SELECT count(*) FROM %s" % t).fetchone()[0]
               for t in ("gate_log", "quota_log", "distill_log", "review_log", "event")}
        conn.close()
        out = self.cli("migrate-ledger")
        self.assertEqual(out["_code"], 0, out)
        self.assertTrue(out["ok"])
        self.assertTrue(out["conserved"])
        self.assertEqual(out["tables"], pre)          # 逐表 == 迁移前快照
        self.assertEqual(out["total"], sum(pre.values()))   # 事件数守恒
        db = self.root / "eco.db"
        conn = sqlite3.connect(str(db))
        form = {r[0]: r[1] for r in conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name IN "
            "('gate_log','quota_log','distill_log','review_log','event','ledger_events')")}
        self.assertEqual(form["ledger_events"], "table")
        for t in pre:
            self.assertEqual(form[t], "view", "%s 应回落为兼容视图" % t)
        # 统一表总行数 == 守恒总数（无重复、无丢行）
        n = conn.execute("SELECT count(*) FROM ledger_events").fetchone()[0]
        self.assertEqual(n, sum(pre.values()))
        for t, gate in (("gate_log", "gate1"), ("quota_log", "gate2"),
                        ("distill_log", "gate3"), ("review_log", "gate4"),
                        ("event", "sys")):
            per = conn.execute("SELECT count(*) FROM ledger_events WHERE gate=?",
                               (gate,)).fetchone()[0]
            self.assertEqual(per, pre[t], "%s 的行数必须分账守恒" % t)
        conn.close()
        # 一次性：重跑不重搬、不重算（already + 计数不动）
        again = self.cli("migrate-ledger")
        self.assertTrue(again["ok"])
        self.assertTrue(again["already"])
        self.assertEqual(again["tables"], pre)
        conn = sqlite3.connect(str(db))
        self.assertEqual(conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0], sum(pre.values()))
        conn.close()

    def test_rows_carry_verbatim_through_views(self):
        """搬运后经兼容视图裸 SQL 读回：非 legacy 行逐列等价（fingerprint 列按
        M1-G1-1 口径由 subject_id 承担）；legacy 行动作归一、原词留在 note 前缀。"""
        conn = self.make_old_root()
        pre_gate = conn.execute(
            "SELECT ts, action, target, note FROM gate_log ORDER BY ts").fetchall()
        pre_quota = conn.execute(
            "SELECT ts, action, slug, l1_preview, reason FROM quota_log ORDER BY ts").fetchall()
        pre_review = conn.execute(
            "SELECT ts, action, slug, reason FROM review_log ORDER BY ts").fetchall()
        pre_event = conn.execute(
            "SELECT ts, kind, target, detail FROM event ORDER BY ts").fetchall()
        conn.close()
        out = self.cli("migrate-ledger")
        self.assertTrue(out["ok"], out)
        conn = sqlite3.connect(str(self.root / "eco.db"))
        post_gate = conn.execute(
            "SELECT ts, action, target, note FROM gate_log ORDER BY ts").fetchall()
        fps = conn.execute(
            "SELECT fingerprint, target FROM gate_log WHERE action='ADD'").fetchall()
        self.assertEqual(fps, [("item-a", "item-a")],  # 视图把 subject_id 投回 fingerprint
                         "fingerprint 列按 M1-G1-1 口径由 subject_id 承担")
        norm = {"NOOP": "idle", "SELFCHECK_FAIL": "idle",
                "mark_dormant": "demote", "refresh_lv": "verify", "idle": "bring_back"}
        self.assertEqual(len(post_gate), len(pre_gate))
        for old, new in zip(pre_gate, post_gate):
            self.assertEqual(new[0], old[0])                       # ts 原样
            self.assertEqual(new[2], old[2])                       # target 原样
            if old[1] in norm:
                self.assertEqual(new[1], norm[old[1]])             # 动作归一
                self.assertEqual(new[3], "[legacy:%s] %s" % (old[1], old[3]),
                                 "原动作字节必须保留在 note 前缀")
            else:
                self.assertEqual(new[1], old[1])                   # 枚举内动作原样
                self.assertEqual(new[3], old[3])                   # note 原样
        post_quota = conn.execute(
            "SELECT ts, action, slug, l1_preview, reason FROM quota_log "
            "ORDER BY ts").fetchall()
        self.assertEqual(post_quota, pre_quota)                    # 门② 逐列等价
        post_review = conn.execute(
            "SELECT ts, action, slug, reason FROM review_log ORDER BY ts").fetchall()
        self.assertEqual(len(post_review), len(pre_review))
        for old, new in zip(pre_review, post_review):
            self.assertEqual(new[0], old[0])
            self.assertEqual(new[1], norm.get(old[1], old[1]))
            self.assertEqual(new[2], old[2])
            want_note = ("[legacy:%s] %s" % (old[1], old[3])) if old[1] in norm \
                else old[3]
            self.assertEqual(new[3], want_note)
        post_event = conn.execute(
            "SELECT ts, kind, target, detail FROM event ORDER BY ts").fetchall()
        self.assertEqual(post_event, pre_event)                    # sys 账逐列等价
        conn.close()


class TestChainRebuild(Base):
    """验收 3：chain 重建——事件链指针指向前驱 rowid。"""

    def test_supersede_restore_ring_is_linked(self):
        self.make_old_root().close()
        self.cli("migrate-ledger")
        conn = sqlite3.connect(str(self.root / "eco.db"))
        rows = conn.execute(
            "SELECT action, subject_id, chain FROM ledger_events "
            "WHERE gate='gate1' AND target='item-a' ORDER BY ts").fetchall()
        conn.close()
        # ADD（链头，无前驱）→ SUPERSEDE → RESTORE：后行指前行 rowid
        self.assertEqual([r[0] for r in rows], ["ADD", "SUPERSEDE", "RESTORE"])
        self.assertEqual(rows[0][2], "", "链头没有前驱")
        # 同主语三行是同账内 (ts, rowid) 序的连续链：每行的 chain 指向前一行。
        # 用统一表 rowid 直接取前驱核验。
        conn = sqlite3.connect(str(self.root / "eco.db"))
        rids = [r[0] for r in conn.execute(
            "SELECT rowid FROM ledger_events WHERE gate='gate1' "
            "AND target='item-a' ORDER BY ts")]
        chains = [r[0] for r in conn.execute(
            "SELECT chain FROM ledger_events WHERE gate='gate1' "
            "AND target='item-a' ORDER BY ts")]
        conn.close()
        self.assertEqual(chains, ["", str(rids[0]), str(rids[1])],
                         "SUPERSEDE→RESTORE 前后环必须由 chain 行号指针串起")

    def test_chain_scoped_by_gate_and_subject(self):
        """同主语跨账不串链；subject_id 为空的行互不指。"""
        self.make_old_root().close()
        self.cli("migrate-ledger")
        conn = sqlite3.connect(str(self.root / "eco.db"))
        # item-a 在 gate1 是一条三环链；在 gate4 只有一条 demote（链头无前驱）
        g4 = conn.execute(
            "SELECT action, subject_id, chain FROM ledger_events "
            "WHERE gate='gate4' AND subject_id='item-a'").fetchall()
        self.assertEqual(g4, [("demote", "item-a", "")])
        # gate4 唯一的链环：refresh_lv(item-b) → 前驱 demote(item-b)（同账同主语）
        linked = conn.execute(
            "SELECT action, chain FROM ledger_events WHERE gate='gate4' "
            "AND chain!=''").fetchall()
        prev_rid = conn.execute(
            "SELECT rowid FROM ledger_events WHERE gate='gate4' "
            "AND subject_id='item-b' AND action='demote'").fetchone()[0]
        self.assertEqual(linked, [("verify", str(prev_rid))])
        # bring_back（legacy:idle）与 sys 事件 subject_id 为空 → 不进链
        self.assertEqual(conn.execute(
            "SELECT count(*) FROM ledger_events WHERE (gate='gate4' OR gate='sys') "
            "AND subject_id='' AND chain!=''").fetchone()[0], 0)
        conn.close()


class TestFullQueryRegression(Base):
    """验收 2：旧库 fixture 迁移后全套查询回归绿。"""

    def test_ledger_read_side_matches_pre_migration(self):
        conn = self.make_old_root()
        # 「迁移前」的口径从旧实体表裸 SQL 取（R4 后读侧函数走统一表，
        # 迁移前老库上它们看到的是空表——这正是迁移要翻的形态）
        pre_total = {t: conn.execute("SELECT count(*) FROM %s" % t).fetchone()[0]
                     for t in ("gate_log", "quota_log", "distill_log", "review_log")}
        pre_eff = {
            "gate1": sum(1 for (a,) in conn.execute(
                "SELECT action FROM gate_log") if a in ledger.GATES["gate1"]["effective"]),
            "gate2": sum(1 for (a,) in conn.execute(
                "SELECT action FROM quota_log") if a in ledger.GATES["gate2"]["effective"]),
        }
        pre_last = conn.execute(
            "SELECT ts, target, detail FROM event WHERE kind='prune' "
            "ORDER BY ts DESC, rowid DESC LIMIT 1").fetchone()
        pre_inject = ledger.inject_summary(conn, limit_days=0)
        pre_cost = ledger.cost_summary(conn)
        conn.close()
        out = self.cli("migrate-ledger")
        self.assertTrue(out["ok"], out)
        conn = ledger.open_ro(self.root / "eco.db")
        for gate in ("gate1", "gate2", "gate3", "gate4"):
            g = [x for x in ledger.gate_status(conn, stale_days=365.0)["gates"]
                 if x["gate"] == gate][0]
            self.assertEqual(g["total"], pre_total[{"gate1": "gate_log",
                                                    "gate2": "quota_log",
                                                    "gate3": "distill_log",
                                                    "gate4": "review_log"}[gate]],
                             "%s 迁移后 total 守恒" % gate)
        # gate1：ADD/SUPERSEDE 是有效动作（RESTORE 不在其 effective 名单）
        g1 = [x for x in ledger.gate_status(conn, stale_days=365.0)["gates"]
              if x["gate"] == "gate1"][0]
        self.assertEqual(g1["effective"], pre_eff["gate1"])
        self.assertEqual(g1["last_action"], "SUPERSEDE")
        # gate2：promote/extrude 都有效；最后一次按 ts 是 extrude
        g2 = [x for x in ledger.gate_status(conn, stale_days=365.0)["gates"]
              if x["gate"] == "gate2"][0]
        self.assertEqual(g2["effective"], pre_eff["gate2"])
        self.assertEqual((g2["expected_count"], g2["last_action"]), (1, "extrude"))
        # 旧表名入参的 action_counts（GUI 旧调用口径）经 _ACCOUNT_GATE 照常工作
        self.assertEqual(ledger.action_counts(conn, "gate_log"),
                         {"ADD": 1, "SUPERSEDE": 1, "RESTORE": 1, "idle": 2})
        self.assertEqual(ledger.action_counts(conn, "review_log"),
                         {"demote": 2, "verify": 1, "bring_back": 1})
        ev = ledger.last_event(conn, "prune")
        self.assertEqual((ev["ts"], ev["target"], ev["detail"]), tuple(pre_last))
        # 不在搬运面的账：inject/cost 读侧迁移前后同一结果
        self.assertEqual(ledger.inject_summary(conn, limit_days=0), pre_inject)
        self.assertEqual(ledger.cost_summary(conn), pre_cost)
        conn.close()

    def test_non_migrated_tables_untouched(self):
        conn = self.make_old_root()
        pre = {t: conn.execute("SELECT count(*) FROM %s" % t).fetchone()[0]
               for t in ("inject_event", "hit", "candidate", "cost", "circle_hit", "pack")}
        conn.close()
        self.cli("migrate-ledger")
        conn = sqlite3.connect(str(self.root / "eco.db"))
        for t, n in pre.items():
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM %s" % t).fetchone()[0], n,
                "%s 不在搬运面，迁移后必须原样" % t)
        conn.close()


class _FlakyConn:
    """把第 N 次 `INSERT INTO ledger_events` 换成注入故障的连接代理。

    只劫持 execute，其余（rollback/close/in_transaction/…）经 __getattr__ 全部
    委托真连接——注入点必须落在搬运 INSERT 循环**内部**（第一行已插、第二行
    报错），才能证明 except 真的兜住真库中途失败并把已插行回滚掉。劫持入口是
    paths.connect（open_rw 的唯一连接来源，模块属性调用时可替换）。
    """

    def __init__(self, real, fail_on: int):
        self._real = real
        self._fail_on = fail_on
        self._ins = 0

    def execute(self, sql, *args, **kw):
        if "INSERT INTO ledger_events" in sql:
            self._ins += 1
            if self._ins >= self._fail_on:
                raise sqlite3.OperationalError("injected: disk I/O error")
        return self._real.execute(sql, *args, **kw)

    def __getattr__(self, name):
        return getattr(self._real, name)


class TestFailClosed(Base):
    """验收 4：枚举外动作/半迁移态/进程锁/只读——拒绝且不留半成品。"""

    def test_unknown_legacy_action_blocks_and_rolls_back(self):
        conn = self.make_old_root()
        conn.execute("INSERT INTO gate_log VALUES (?,?,?,?,?)",
                     ("2026-08-07T08:00:00", "fp9", "MADE_UP", "x", "不认识的旧动作"))
        conn.commit()
        conn.close()
        out = self.cli("migrate-ledger")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "legacy-action-unmapped")
        self.assertEqual(out["_code"], 4)
        conn = sqlite3.connect(str(self.root / "eco.db"))
        form = {r[0]: r[1] for r in conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name IN "
            "('gate_log','ledger_events')")}
        self.assertEqual(form["gate_log"], "table", "失败必须回滚：旧形态原样保留")
        n = conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate1'").fetchone()[0]
        self.assertEqual(n, 0, "一个字节都不能落")
        conn.close()

    def test_mixed_form_refuses(self):
        conn = self.make_old_root()
        conn.close()
        # 人造半迁移态：gate_log 已是视图（M1-G1-1 新形态），其余还是实体表
        db = self.root / "eco.db"
        conn = sqlite3.connect(str(db))
        conn.execute("DROP TABLE gate_log")
        conn.execute("CREATE VIEW gate_log AS SELECT ts, subject_id AS fingerprint, "
                     "action, target, note FROM ledger_events WHERE gate='gate1'")
        conn.commit()
        conn.close()
        out = self.cli("migrate-ledger")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "mixed-form")
        # 半迁移态不被自动收拾：实体表还在
        conn = sqlite3.connect(str(db))
        form = {r[0]: r[1] for r in conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name IN "
            "('quota_log','gate_log')")}
        self.assertEqual((form["quota_log"], form["gate_log"]), ("table", "view"))
        conn.close()

    def test_gate_lock_blocks_migration(self):
        self.make_old_root().close()
        lock = proclock.acquire(self.root, "gate")
        self.assertTrue(lock.get("ok"))
        try:
            out = self.cli("migrate-ledger")
            self.assertFalse(out["ok"])
            self.assertTrue(out["locked"])
            self.assertEqual(out["_code"], 5)
        finally:
            proclock.release(self.root, "gate")
        out = self.cli("migrate-ledger")     # 锁释放后照常迁移
        self.assertTrue(out["ok"], out)

    def test_readonly_root_degrades(self):
        shutil.rmtree(self.root)             # 未初始化的根 → 只读降级 rc=3
        (self.root / "eco.db").parent.mkdir(parents=True, exist_ok=True)
        out = self.cli("migrate-ledger")
        self.assertFalse(out["ok"])
        self.assertTrue(out["readonly"])
        self.assertEqual(out["_code"], 3)

    def test_mid_insert_db_failure_rolls_back_and_raises(self):
        """搬运中途真库故障（robustness 注入探针）：显式 rollback + re-raise。

        except 必须兜住 sqlite3.Error 全族——只接 IntegrityError 是死代码
        （_migrate_source_rows 已在 INSERT 前对每行动作做枚举归一/拒绝），
        磁盘满/锁超时这类 OperationalError 才是真实中途失败。re-raise 交
        main 转 internal（exit 4，明确失败不静默）；rollback 先于 close，
        第一行已插的账行也必须抹掉（零写入）。
        """
        self.make_old_root().close()
        real_connect = paths.connect

        def flaky_connect(db_path, timeout=15.0):
            return _FlakyConn(real_connect(db_path, timeout), fail_on=2)

        paths.connect = flaky_connect
        try:
            out = self.cli("migrate-ledger")
        finally:
            paths.connect = real_connect
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "internal")
        self.assertIn("OperationalError", out["detail"])
        self.assertEqual(out["_code"], 4)
        conn = sqlite3.connect(str(self.root / "eco.db"))
        form = {r[0]: r[1] for r in conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name IN "
            "('gate_log','ledger_events')")}
        self.assertEqual(form["gate_log"], "table", "失败必须回滚：旧形态原样保留")
        self.assertEqual(conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0], 0,
            "第一行已插、第二行注入失败——rollback 必须把第一行也抹掉")
        conn.close()


class TestMigrateWindowMarker(Base):
    """迁移窗口标记（评审 R4 必改）：旧形态库的读侧全零必须可辨认为「待迁移」。

    gate_status/health 在**旧形态库**上带 `needs_migrate: true`（含 note 指引），
    迁移后该键消失。键按形态条件出现是 sa 契约 golden（test_sa_contract
    golden[4]）逐字节不破的前提——golden 只钉统一形态不多键，旧形态必须带键
    这半边没有契约钉，防回归只能靠这里。
    """

    def test_old_form_carries_needs_migrate(self):
        conn = self.make_old_root()
        st = ledger.gate_status(conn, stale_days=365.0)
        self.assertTrue(st["needs_migrate"])
        # 模糊窗口原样在：读侧走 ledger_events（尚空）→ 四门全零全 dead
        self.assertEqual(st["dead_count"], 4)
        conn.close()
        out = self.cli("health")
        self.assertTrue(out["needs_migrate"], out.get("needs_migrate"))
        self.assertTrue(any("未迁移" in n for n in out["notes"]), out["notes"])

    def test_marker_gone_after_migration(self):
        self.make_old_root().close()
        out = self.cli("migrate-ledger")
        self.assertTrue(out["ok"], out)
        conn = sqlite3.connect(str(self.root / "eco.db"))
        st = ledger.gate_status(conn, stale_days=365.0)
        conn.close()
        self.assertNotIn("needs_migrate", st, "统一形态不带键（sa golden 逐字节口径）")
        out = self.cli("health")
        self.assertNotIn("needs_migrate", out, out)
        self.assertFalse(any("未迁移" in n for n in out["notes"]), out["notes"])


class TestNoDbShape(Base):
    """库缺失形态（root.json 在、eco.db 被删）必须可辨认为「库没了」。

    robustness 探针 C（评审 R4 必改）：库文件缺失时 dry-run 的 connect_ro 返回
    None、实跑的 connect 凭空建出带兼容视图的空库——五账名全空/全 view 下
    already 的「没旧表可搬」都是空洞真值。输出条件新增 `no_db: true`，把
    「库没了」与「已迁移」分开；正常形态（旧表/视图在）不带键。
    """

    def test_dry_run_missing_db_marks_no_db(self):
        out = self.cli("migrate-ledger", "--dry-run")
        self.assertTrue(out["ok"])
        self.assertTrue(out["dry_run"])
        self.assertTrue(out["already"])          # 空洞真值：没旧表可搬
        self.assertTrue(out["no_db"], out)       # 但「库没了」必须单独可辨
        self.assertEqual(out["total"], 0)
        self.assertFalse((self.root / "eco.db").exists(), "dry-run 绝不建库")

    def test_real_run_missing_db_creates_and_marks_no_db(self):
        out = self.cli("migrate-ledger")
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["already"])
        self.assertTrue(out["conserved"])
        self.assertTrue(out["no_db"], out)       # connect 前探明文件缺失
        self.assertEqual(out["total"], 0)
        conn = sqlite3.connect(str(self.root / "eco.db"))
        self.assertEqual(conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0], 0,
            "凭空建出的空库零账行——运维凭 no_db 知道这是丢库不是已迁移")
        conn.close()
        # 库已在（空统一形态）的重跑：文件在 → 空洞真值消失，不带 no_db 键
        again = self.cli("migrate-ledger")
        self.assertTrue(again["ok"])
        self.assertTrue(again["already"])
        self.assertNotIn("no_db", again, again)


class TestDryRun(Base):
    """--dry-run：只报形态与行数，零写入。"""

    def test_dry_run_reports_and_writes_nothing(self):
        conn = self.make_old_root()
        pre = {t: conn.execute("SELECT count(*) FROM %s" % t).fetchone()[0]
               for t in ("gate_log", "quota_log", "distill_log", "review_log", "event")}
        conn.close()
        out = self.cli("migrate-ledger", "--dry-run")
        self.assertEqual(out["_code"], 0)
        self.assertTrue(out["ok"])
        self.assertTrue(out["dry_run"])
        self.assertFalse(out["already"])
        self.assertEqual(out["tables"], pre)
        self.assertEqual(out["total"], sum(pre.values()))
        conn = sqlite3.connect(str(self.root / "eco.db"))
        # 零写入：没有 ledger_events，旧五表原样是实体表
        form = {r[0]: r[1] for r in conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name IN "
            "('gate_log','quota_log','distill_log','review_log','event','ledger_events')")}
        for t in pre:
            self.assertEqual(form.get(t), "table")
        self.assertNotIn("ledger_events", form)
        conn.close()

    def test_dry_run_on_unified_form(self):
        self.make_old_root().close()
        self.cli("migrate-ledger")
        out = self.cli("migrate-ledger", "--dry-run")
        self.assertTrue(out["ok"])
        self.assertTrue(out["already"])
        self.assertEqual(out["total"], 0)    # 搬运面已空
        self.assertGreater(out.get("ledger_events_rows", 0), 0)

    def test_dry_run_unknown_action_same_error_code(self):
        """错误分类学与实跑同口径（评审 R4 必改）：未知 legacy 动作在 dry-run
        上也报 legacy-action-unmapped/exit 4——按 error 字段分流的自动化不得把
        「需要补 _MIGRATE_LEGACY_ACTION 映射」误判成通用 invalid。"""
        conn = self.make_old_root()
        conn.execute("INSERT INTO review_log VALUES (?,?,?,?)",
                     ("2026-08-07T08:00:00", "ancient-unknown-action", "x", "考古动作"))
        conn.commit()
        n_before = conn.execute("SELECT count(*) FROM review_log").fetchone()[0]
        conn.close()
        dry = self.cli("migrate-ledger", "--dry-run")
        self.assertFalse(dry["ok"])
        self.assertEqual(dry["error"], "legacy-action-unmapped")
        self.assertEqual(dry["_code"], 4)
        self.assertTrue(dry["dry_run"])
        real = self.cli("migrate-ledger")
        self.assertFalse(real["ok"])
        self.assertEqual(real["error"], "legacy-action-unmapped")
        self.assertEqual(real["_code"], 4)
        conn = sqlite3.connect(str(self.root / "eco.db"))
        self.assertEqual(
            conn.execute("SELECT count(*) FROM review_log").fetchone()[0], n_before)
        self.assertEqual(
            conn.execute("SELECT count(*) FROM ledger_events").fetchone()[0], 0,
            "fail-closed：零账行写入（表可由 connect 幂等建出，但必须为空）")
        conn.close()

    def test_dry_run_mixed_form_predicted_before_row_scan(self):
        """错误分类学与实跑同口径（评审必改）：半迁移态 dry-run 必须在行级扫描
        **之前**预判 mixed-form——实跑在混合形态下根本进不了行扫描，dry-run 若
        只做行级检查，legacy-action-unmapped 与 mixed-form 谁先命中就会与实跑
        分叉；漏掉检查则报 ok:true/already:false，依赖 ok/already 分流的自动化
        会把注定失败的迁移预判成可执行。dry-run/实跑同 error 同 exit 码。"""
        self.make_old_root().close()
        db = self.root / "eco.db"
        conn = sqlite3.connect(str(db))
        # 人造半迁移态：gate_log 已是视图，其余还是实体表（与实跑拒绝用例同款）
        conn.execute("DROP TABLE gate_log")
        conn.execute("CREATE VIEW gate_log AS SELECT ts, subject_id AS fingerprint, "
                     "action, target, note FROM ledger_events WHERE gate='gate1'")
        conn.commit()
        conn.close()
        dry = self.cli("migrate-ledger", "--dry-run")
        self.assertFalse(dry["ok"])
        self.assertEqual(dry["error"], "mixed-form")
        self.assertEqual(dry["_code"], 4)
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["form"].get("gate_log"), "view")
        self.assertEqual(dry["form"].get("quota_log"), "table")
        real = self.cli("migrate-ledger")
        self.assertFalse(real["ok"])
        self.assertEqual(real["error"], "mixed-form")
        self.assertEqual(real["_code"], 4)
        # 两路同款载荷：同一 error、同一详文、同一 form（口径漂移即测试红）
        self.assertEqual(dry["detail"], real["detail"])
        self.assertEqual(dry["form"], real["form"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
