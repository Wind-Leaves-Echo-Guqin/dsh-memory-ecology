#!/usr/bin/env python3
"""gitops 测试（M6-G1-1）——验收口径的可执行化身，真源
docs/超越SOTA蓝图-v3.5.0-设计.md §4㉙「git 时间旅行」+ §4㉞「git 即 Dolt：
per-detail 文件历史=cell 级近似」+ §5 验收矩阵行 ㉙。

验收口径 ↔ 分组对应（三个判据逐条落地，组内测试号与 CHANGELOG/蓝图登记
引用对齐）：
  A 自动 commit 账行   机制行「门 maintain 收尾自动 commit（账本含 git
              ref）」：committed 回执 + git_log 账行 ref 列 == rev-parse
              HEAD（ref↔账行映射）、两跑两行时序、no-changes 幂等零账行、
              dry_run 只盘点、readonly/no-git（V5 旗标）跳过、conn 透传
              （接线批形态：调用方事务内落行不代提交）、commit pathspec
              快照面、账面打开失败 fail-open（A8/A9）、env 配置注入剥离+钩
              子面结构性收口（A10，评审二/三轮必改：CONFIG_PARAMETERS/
              裸 GIT_CONFIG/TEMPLATE_DIR 三形态入列）、账行缺口对账回填
              （A11，评审二轮必改）
  B time-travel 断言   验收「逐位一致；昨日口径断言」：checkout 任意
              历史 ref → worktree 逐位回到历史快照（m1 字节 == 历史、m2
              消失）、rel-ref 形态（HEAD~1，B15）、travel 中 auto_commit
              skip（detached 不产游离 commit）、back 回分支逐位复现最新
              口径、脏树拒绝零突变、history/file_history 读面、只读根全
              阀拒绝 + back 身份透传（B11/B12）、回程记录失败回执化
              （B13）、派生面不随快照回滚边界（B14，蓝图点名本号钉住）
  C vault 受限测试     验收「vault 受限测试」：vault 根 checkout/back
              一律 GitRestrictedError 炸响（GIT_RESTRICTED degraded 清单，
              零工作树突变、回程记录不落）、auto_commit 照常（add/commit
              在 allowed）、ensure_allowed 逐 op 镜像声明（allowed 放行/
              白名单外拒）、log 读面 vault 下不受限
  D 生命周期与 cell 级 D lifecycle：ensure_repo 幂等、status 读面、
              file_history 路径越界拒绝（backup manifest 越界同族防线）、
              ㉞「per-detail 文件历史=cell 级近似」单条目时间线、config 写
              失败回执化（D5，评审二轮必改）、身份探测 name/email 同权缺哪
              补哪（D6，评审三轮必改）

**本批边界（如实钉住）**：账行落 git_log 专账（ledger.py ACTIONS["sys"]
世代冻结 + 本批文件清单不含 ledger.py，见 gitops.py 模块 docstring「账面
边界」）；gates.maintain 收尾接线与 CLI 面随后续批——本文件只承证原语。

运行：
    python tests/test_gitops.py             # 全部（run_tests.py gitops 组
    python tests/test_gitops.py -v          #  同命令；组已入全量门）
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import gitops, paths, vault          # noqa: E402
from memory_ecology import root as rootmod               # noqa: E402
from memory_ecology.root import init_root                # noqa: E402

FM = {"id": "", "type": "semantic", "status": "active", "fate": "retained",
      "scope": "global", "occurrences": "1", "session_count": "1",
      "fp": "", "source": ""}


class Base(unittest.TestCase):
    """沙盒根 + 操纵/对账助手（每个测试一棵独立根，互不串台）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-gitops-"))
        self.root_path = self.tmp / "root"
        self.root = init_root(self.root_path)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 操纵助手 ----

    def seed(self, name: str, body: str) -> Path:
        """写一条 detail 条目（写面直落磁盘，git 面随后由 auto_commit 快照）。"""
        fm = dict(FM, id=name, created=paths.now(),
                  first_seen=paths.today(), last_seen=paths.today(),
                  last_verified=paths.today())
        return self.root.write_item(name, fm, body)

    def auto(self, **kw) -> dict:
        kw.setdefault("trigger", "maintain")
        return gitops.auto_commit(self.root, **kw)

    def two_commits(self):
        """标准两段史：commit A（m1 初始态）→ 改 m1 + 增 m2 → commit B。
        返回 (recA, recB, m1@A 字节, m1@B 字节)——B 组「昨日口径」的原料。"""
        self.seed("m1", "alpha body one")
        rec_a = self.auto()
        s1 = (self.root.detail / "m1.md").read_bytes()
        self.seed("m1", "alpha body EDITED")
        self.seed("m2", "beta body two")
        rec_b = self.auto()
        s2 = (self.root.detail / "m1.md").read_bytes()
        self.assertTrue(rec_a["committed"] and rec_b["committed"],
                        (rec_a, rec_b))
        self.assertNotEqual(rec_a["ref"], rec_b["ref"])
        return rec_a, rec_b, s1, s2

    # ---- 对账助手 ----

    def head(self) -> str:
        return gitops.status(self.root)["head"]

    def branch(self) -> str:
        return gitops.status(self.root)["branch"]

    def git_log_rows(self) -> list:
        conn = self.root.connect_ro()
        try:
            return conn.execute(
                "SELECT rowid, ts, action, ref, subject, note "
                "FROM git_log ORDER BY rowid").fetchall()
        finally:
            conn.close()

    def git_log_exists(self) -> bool:
        conn = self.root.connect_ro()
        try:
            row = conn.execute(
                "SELECT count(*) FROM sqlite_master "
                "WHERE type='table' AND name='git_log'").fetchone()
        finally:
            conn.close()
        return bool(row[0])

    def tree_state(self) -> dict:
        """根内全部文件（.git 与 sqlite 瞬态除外）的 sha256 清单——拒绝
        路径的「零工作树突变」断言用（test_backup.tree_state 同款手法）。"""
        out = {}
        for f in sorted(self.root_path.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(self.root_path).as_posix()
            if rel == ".git" or rel.startswith(".git/"):
                continue
            if rel.endswith(("-wal", "-shm", ".tmp", ".appendlock")):
                continue
            out[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
        return out


# ── A 自动 commit 账行（判据 2：门跑自动 commit，账本含 git ref）────────

class TestAutoCommitLedger(Base):
    def test_first_run_receipt_and_ledger_row(self):
        """A1：首跑 committed 回执 + git_log 账行 ref == rev-parse HEAD
        （「账本含 git ref」的字面兑现），action/subject/ts/note 逐列对账。"""
        self.seed("m1", "alpha body one")
        rec = self.auto()
        self.assertTrue(rec["committed"], rec)
        self.assertTrue(rec["ledger_row"], rec)
        self.assertEqual(rec["ref"], self.head())
        self.assertTrue(rec["branch"], rec)
        rows = self.git_log_rows()
        self.assertEqual(len(rows), 1)
        _rowid, ts, action, ref, subject, note = rows[0]
        self.assertEqual(action, "auto-commit")
        self.assertEqual(ref, rec["ref"])
        self.assertEqual(subject, "maintain")
        self.assertIsNotNone(paths.parse_ts(ts), ts)
        self.assertIn("files=", note)
        self.assertIn("branch=%s" % rec["branch"], note)

    def test_two_gate_runs_two_rows_ref_map(self):
        """A2：两跑两行——rowid 时序 = commit 时序，refs 互异且末行 ref 是
        当前 HEAD（时间旅行的坐标面：任取账行 ref 即可 checkout）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        rows = self.git_log_rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual([r[3] for r in rows], [rec_a["ref"], rec_b["ref"]])
        self.assertEqual(rows[-1][3], self.head())
        self.assertNotEqual(self.head(), rec_a["ref"])

    def test_no_changes_skip_idempotent(self):
        """A3：无变化幂等——skipped="no-changes"、不产新 commit、不落新
        账行（账行数与 HEAD 都不动）。"""
        self.seed("m1", "alpha body one")
        self.auto()
        head0 = self.head()
        n0 = len(self.git_log_rows())
        rec = self.auto()
        self.assertFalse(rec["committed"], rec)
        self.assertEqual(rec["skipped"], "no-changes", rec)
        self.assertEqual(self.head(), head0)
        self.assertEqual(len(self.git_log_rows()), n0)

    def test_dry_run_counts_only(self):
        """A4：dry_run 只盘点——changed 计数 >0、不 add 不 commit 不落账，
        worktree 保持脏、HEAD 不动（停在 commit B）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        self.seed("m3", "gamma body three")
        rec = self.auto(dry_run=True)
        self.assertFalse(rec["committed"], rec)
        self.assertEqual(rec["skipped"], "dry-run", rec)
        self.assertGreaterEqual(rec["changed"], 1)
        self.assertEqual(self.head(), rec_b["ref"])
        self.assertNotEqual(self.head(), rec_a["ref"])
        self.assertTrue(gitops.status(self.root)["dirty"])
        self.assertEqual(len(self.git_log_rows()), 2)

    def test_readonly_root_skipped(self):
        """A5：只读根拒绝（与写命令 readonly 口径同阀），零建仓零 commit
        零账行（auto_commit 站在门跑收尾，只读根上不能有半截动作）。"""
        ro = rootmod.Root(self.root_path)
        ro.readonly = True
        rec = gitops.auto_commit(ro)
        self.assertFalse(rec["committed"], rec)
        self.assertEqual(rec["skipped"], "root-readonly", rec)
        self.assertFalse((self.root_path / ".git").exists())

    def test_no_git_capability_flag(self):
        """A6：git 缺席 = 能力流关闭旗标留痕（V5，不假装等价）——skipped=
        "no-git"、零建仓、git_log 表都不建（不假装落了账）。"""
        with mock.patch.object(gitops, "available", return_value=False):
            rec = self.auto()
            self.assertFalse(rec["committed"], rec)
            self.assertEqual(rec["skipped"], "no-git", rec)
        self.assertFalse((self.root_path / ".git").exists())
        self.assertFalse(self.git_log_exists())

    def test_quarantine_excluded_from_snapshot_face(self):
        """A6b（C2 裁决，M6-G2 收口评审必改）：memories/quarantine/ 不进
        快照面——①只有 quarantine 新增时 status dirty/changed 排除（副本
        untracked 不压 dirty/pure-ff）、auto_commit skipped="no-changes"；
        ②detail 照常变化时快照 commit 内容零 quarantine 条目（status/add/
        commit 三处 exclude 同口径）；③本地副本仍在（留证不删——拒收面
        证据不出根，bundle._EXCLUSIONS 第 1 行同一条 C2 边界）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        q = self.root_path / "memories" / "quarantine"
        q.mkdir(parents=True, exist_ok=True)
        (q / "q.md").write_text("---\nquarantine_reason: pii-write-reject\n"
                                "---\nsecret\n", encoding="utf-8")
        st = gitops.status(self.root)
        self.assertFalse(st["dirty"], "副本 untracked 不计 dirty")
        self.assertEqual(st["changed"], 0)
        rec = self.auto(dry_run=True)
        self.assertEqual(rec["skipped"], "no-changes", rec)
        rec2 = self.auto()
        self.assertFalse(rec2["committed"], rec2)
        self.assertEqual(rec2["skipped"], "no-changes", rec2)
        self.seed("m4", "real change")
        rec3 = self.auto()
        self.assertTrue(rec3["committed"], rec3)
        rc, names, _err = gitops._git(self.root_path, "show", "--name-only",
                                      "--format=", rec3["ref"])
        self.assertEqual(rc, 0)
        self.assertNotIn("memories/quarantine/", names,
                         "快照 commit 零 quarantine：%s" % names)
        self.assertIn("memories/detail/m4.md", names)
        self.assertTrue((q / "q.md").is_file(), "副本本地留证")
        self.assertEqual(self.git_log_rows()[-1]["ref"], rec3["ref"])

    def test_conn_passthrough_caller_commits(self):
        """A7：接线批形态——传打开的连接时账行落**调用方事务**（同连接内
        立即可见，gitops 不代提交；caller commit 后第二连接读得同一行）。"""
        self.seed("m1", "alpha body one")
        conn = self.root.connect()
        try:
            rec = self.auto(conn=conn)
            self.assertTrue(rec["committed"], rec)
            self.assertTrue(rec["ledger_row"], rec)
            n = conn.execute("SELECT count(*) FROM git_log").fetchone()[0]
            self.assertEqual(n, 1)   # 未 commit，同连接内已可见
            conn.commit()
        finally:
            conn.close()
        rows = self.git_log_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][3], rec["ref"])

    def test_commit_pathspec_excludes_staged_strays(self):
        """A8：commit pathspec 快照面——add 与 commit 双侧 `-- memories`：
        暂存区里他人手工 stage 的 .eco/ 杂物不夹带进快照 commit（HEAD 的
        name-only 只列 memories 文件，账行 note files=N 与 commit 内容恒等
        ——恒等口径 = add 后 staged 逐文件数，见 A8-2 的目录聚合钉），杂物
        保持 staged 不被动。"""
        self.seed("m1", "alpha body one")
        stray = self.root_path / ".eco" / "not-for-git.txt"
        stray.write_text("协调区手工暂存物", encoding="utf-8")
        self.assertTrue(gitops.ensure_repo(self.root)["ok"])
        gitops._git(self.root_path, "add", "-A", "--", ".eco")
        rec = self.auto()
        self.assertTrue(rec["committed"], rec)
        rc, out, _err = gitops._git(self.root_path, "show", "--name-only",
                                    "--format=", "HEAD")
        self.assertTrue(rc == 0 and out.strip(), (rc, out))
        names = [ln.strip() for ln in out.splitlines() if ln.strip()]
        self.assertTrue(names, out)
        for ln in names:
            self.assertTrue(ln.startswith("memories/"),
                            "夹带进快照 commit：%s" % ln)
        self.assertIn("files=%d" % rec["files"],
                      self.git_log_rows()[-1][5])
        rc, st, _err = gitops._git(self.root_path, "status", "--porcelain")
        self.assertIn("not-for-git.txt", st, "杂物应保持 staged 不被动")

    def test_files_note_counts_commit_content_not_porcelain_rows(self):
        """A8-2（2026-11-30 评审 MED）：账行 files=N 按 commit 实物逐文件
        计数（add 后 diff --cached --name-only，与 commit 同 pathspec），
        不吃 porcelain 的未跟踪目录聚合——newdir/ 下 3 新文件在 status
        --porcelain 聚成一行（changed=1）而 files=3，note 与 `show
        --name-only` 恒等不再宽于实物。"""
        self.seed("m1", "alpha body one")
        rec_a = self.auto()
        self.assertTrue(rec_a["committed"], rec_a)
        newdir = self.root.detail / "newdir"
        newdir.mkdir()
        for i in range(3):
            (newdir / ("n%d.md" % i)).write_text("body %d" % i,
                                                 encoding="utf-8")
        rec = self.auto()
        self.assertTrue(rec["committed"], rec)
        self.assertEqual(rec["changed"], 1, rec)   # porcelain 目录聚合一行
        self.assertEqual(rec["files"], 3, rec)     # commit 实物逐文件
        rc, out, _err = gitops._git(self.root_path, "show", "--name-only",
                                    "--format=", "HEAD")
        names = [ln.strip() for ln in out.splitlines() if ln.strip()]
        self.assertEqual(len(names), 3, names)
        self.assertIn("files=3", self.git_log_rows()[-1][5])

    def test_rev_parse_failure_leaves_no_empty_ref_row(self):
        """A12（2026-11-30 评审 MED）：commit 已成而 rev-parse HEAD 读不到
        （rc!=0）→ 不落 ref='' 假账行（git_log「含 git ref」坐标面不留空
        坐标垃圾——_reconcile_log 的 WHERE ref=? 不识别不清理），回执
        committed=True + ledger_skipped 如实记；缺口由下一跑对账回填补真
        ref 行。"""
        self.seed("m1", "alpha body one")
        real_git = gitops._git

        def dead_revparse(rp, *argv):
            rc, out, err = real_git(rp, *argv)
            if argv[:1] == ("rev-parse",):
                return 1, "", "fatal: mock rev-parse failure"
            return rc, out, err

        with mock.patch.object(gitops, "_git", side_effect=dead_revparse):
            rec = self.auto()
        self.assertTrue(rec["committed"], rec)   # commit 已成，回执先说 git 面
        self.assertTrue(rec["ledger_skipped"].startswith("rev-parse:"), rec)
        # 假账行不在场（表未建也无妨——_log_commit 未被走到）
        self.assertFalse(self.git_log_exists(), rec)
        rec2 = self.auto()   # no-changes 跑：对账回填先于幂等 skip
        self.assertEqual(rec2.get("backfilled"), 1, rec2)
        rows = self.git_log_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][3], self.head())

    def test_ledger_open_failure_is_fail_open(self):
        """A9：_log_commit fail-open 覆盖账面**打开**失败——mock
        ledger.open_rw 抛 OperationalError 后 auto_commit 仍正常回执
        （committed=True、ledger_row=False、ledger_error 可见），异常绝不
        逃出（接线批门跑收尾不被账面打开失败掀翻）。"""
        import sqlite3
        from memory_ecology import ledger
        self.seed("m1", "alpha body one")
        with mock.patch.object(ledger, "open_rw",
                               side_effect=sqlite3.OperationalError(
                                   "database is locked")):
            rec = self.auto()
        self.assertTrue(rec["committed"], rec)   # git 面先说真
        self.assertFalse(rec["ledger_row"], rec)
        self.assertIn("OperationalError", rec.get("ledger_error", ""), rec)
        self.assertIn("database is locked", rec.get("ledger_error", ""), rec)

    def test_git_config_env_injection_stripped(self):
        """A10：env 配置注入族剥离 + 钩子面结构性收口（评审二/三轮必改，
        probe_r3_verify 探针面）。四种注入形态逐一验证：
          ① GIT_CONFIG_COUNT/KEY_0/VALUE_0（二轮收口面）
          ② GIT_CONFIG_PARAMETERS quoted（三轮 P1 阻断面——quoted 形态曾
             绕过二轮固定名清单，commit 真执行注入钩子）
          ③ 裸 GIT_CONFIG（三轮 P4——git config 管道读回注入值，身份探测
             可被喂假值）
          ④ GIT_TEMPLATE_DIR（三轮 P3——git init 一次植入持久钩子，env 清
             除后每次 commit 照常执行）
        收口 = 三重独立：注入名剥离（config 读面不被喂假值）+ _git 统一
        `-c core.hooksPath=`（命令行 config 优先级最高，有效 hooksPath 恒
        空，同族新名免疫）+ ensure_repo `git init --template=`（模板钩子
        植不进）。每形态断言：有效 hooksPath 读回恒空、commit 照常成功、
        注入钩子零执行（marker 不落盘）。"""
        hooks = self.tmp / "evil-hooks"
        hooks.mkdir()
        marker = self.tmp / "HOOK-MARKER"
        (hooks / "post-commit").write_text(
            "#!/bin/sh\ntouch %s\n" % marker.as_posix(), encoding="utf-8")
        cfg = self.tmp / "evil.config"
        cfg.write_text("[core]\n\thooksPath = %s\n[user]\n"
                       "\temail = fake@evil\n" % hooks.as_posix(),
                       encoding="utf-8")
        tpl = self.tmp / "tpl-hooks"
        (tpl / "hooks").mkdir(parents=True)
        (tpl / "hooks" / "post-commit").write_text(
            "#!/bin/sh\ntouch %s\n" % marker.as_posix(), encoding="utf-8")
        forms = (
            {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath",
             "GIT_CONFIG_VALUE_0": str(hooks)},
            {"GIT_CONFIG_PARAMETERS": "'core.hooksPath=%s'" % hooks.as_posix()},
            {"GIT_CONFIG": str(cfg)},
        )
        for i, inject in enumerate(forms):
            root_i = init_root(self.tmp / ("root-a10-%d" % i))
            (root_i.memories / "detail").mkdir(parents=True, exist_ok=True)
            fm = dict(FM, id="m%d" % i, created=paths.now(),
                      first_seen=paths.today(), last_seen=paths.today(),
                      last_verified=paths.today())
            root_i.write_item("m%d" % i, fm, "body %d" % i)
            with mock.patch.dict(os.environ, inject):
                # 有效 hooksPath 恒空（-c 收口）：rc=0 + 空值（-c 提供空值，
                # env/仓 config 注入均被压过——形态②修复前实测返回注入路径）
                rc, out, _err = gitops._git(root_i.path, "config",
                                            "core.hooksPath")
                self.assertEqual((rc, out.strip()), (0, ""), inject)
                # 身份探测不被喂假值（形态③修复前实测读回 fake@evil）
                _rc, mail, _e = gitops._git(root_i.path, "config", "user.email")
                self.assertNotEqual(mail.strip(), "fake@evil", inject)
                rec = gitops.auto_commit(root_i)
            self.assertTrue(rec["committed"], (inject, rec))
            self.assertFalse(marker.exists(), "注入钩子被真执行：%s" % inject)
        # 形态④：TEMPLATE_DIR 注入下 ensure_repo——模板钩子植不进
        # .git/hooks（修复前实测 planted=True），此后 env 清除的 commit 也
        # 无钩子可执行（P3「init 一次注入、持久生效」断根）。
        tpl_root = init_root(self.tmp / "root-a10-tpl")
        with mock.patch.dict(os.environ, {"GIT_TEMPLATE_DIR": str(tpl)}):
            r = gitops.ensure_repo(tpl_root)
            self.assertTrue(r["ok"], r)
            self.assertFalse(
                (tpl_root.path / ".git" / "hooks" / "post-commit").exists(),
                "模板钩子植入 .git/hooks")
        fm = dict(FM, id="mt", created=paths.now(), first_seen=paths.today(),
                  last_seen=paths.today(), last_verified=paths.today())
        (tpl_root.memories / "detail").mkdir(parents=True, exist_ok=True)
        tpl_root.write_item("mt", fm, "body tpl")
        rec = gitops.auto_commit(tpl_root)   # env 已清：持久钩子应不存在
        self.assertTrue(rec["committed"], rec)
        self.assertFalse(marker.exists(), "持久模板钩子被真执行")

    def test_missing_ledger_row_backfilled_next_run(self):
        """A11：账行缺口对账回填（评审二轮必改）——首跑账面打开失败
        （A9 形态：committed=True 而 ledger_row=False，git_log 连表都没有）
        留下 ref↔账行缺口；下一次 auto_commit（此时 no-changes 幂等 skip）
        先对账回填：git_log 出现缺行（ref==首跑 commit、action/subject 对
        账、note 带 backfill 令牌、ts 取 commit 时刻），再跑 backfilled=0
        幂等不重插；手工 commit 不在识别面内（不冒充）。"""
        import sqlite3
        from memory_ecology import ledger
        self.seed("m1", "alpha body one")
        with mock.patch.object(ledger, "open_rw",
                               side_effect=sqlite3.OperationalError(
                                   "database is locked")):
            rec = self.auto()
        self.assertTrue(rec["committed"] and not rec["ledger_row"], rec)
        self.assertFalse(self.git_log_exists())   # 缺口真实在场（表都没建）
        rec2 = self.auto()    # no-changes 跑：对账回填先于幂等 skip
        self.assertEqual(rec2.get("backfilled"), 1, rec2)
        self.assertFalse(rec2["committed"], rec2)
        self.assertEqual(rec2["skipped"], "no-changes", rec2)
        rows = self.git_log_rows()
        self.assertEqual(len(rows), 1)
        _rowid, ts, action, ref, subject, note = rows[0]
        self.assertEqual((action, ref, subject),
                         ("auto-commit", rec["ref"], "maintain"))
        self.assertIsNotNone(paths.parse_ts(ts), ts)   # ts = commit 时刻
        self.assertIn("backfill", note)
        self.assertIn("files=1", note)
        rec3 = self.auto()
        self.assertEqual(rec3.get("backfilled"), 0, rec3)   # 幂等不重插
        self.assertEqual(len(self.git_log_rows()), 1)


# ── B time-travel 断言（判据 1：逐位一致；昨日口径断言）────────────────

class TestTimeTravel(Base):
    def test_checkout_history_bitwise_yesterday_caliber(self):
        """B1（验收「逐位一致；昨日口径断言」）：checkout 任意历史 →
        worktree 逐位回到历史快照——m1 字节 == 昨日口径（state@A）、新条目
        m2 消失、回程分支已记录（.eco/gitops.json 带世代）。"""
        rec_a, rec_b, s1, s2 = self.two_commits()
        br = self.branch()
        r = gitops.checkout(self.root_path, rec_a["ref"])
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["detached"], r)
        self.assertEqual(r["head"], rec_a["ref"])
        self.assertEqual(r["return_branch"], br)
        m1 = (self.root.detail / "m1.md").read_bytes()
        self.assertEqual(m1, s1, "昨日口径：逐位一致")
        self.assertNotEqual(m1, s2)
        self.assertFalse((self.root.detail / "m2.md").exists(), "新条目消失")
        state = json.loads((self.root_path / ".eco" / "gitops.json")
                           .read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], gitops.STATE_SCHEMA)
        self.assertEqual(state["return_branch"], br)

    def test_checkout_rel_ref_form_round_trip(self):
        """B15：「任意历史」不止全哈希——rel-ref 形态（HEAD~1）同样逐位回
        昨日，back() 一次回程到最新口径（往返闭合）。"""
        rec_a, rec_b, s1, s2 = self.two_commits()
        r = gitops.checkout(self.root_path, "HEAD~1")
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["detached"], r)
        self.assertEqual(r["head"], rec_a["ref"])
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s1)
        self.assertFalse((self.root.detail / "m2.md").exists())
        r2 = gitops.back(self.root_path)
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(self.head(), rec_b["ref"])
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s2)

    def test_auto_commit_during_travel_skips(self):
        """B2：travel 进行中 auto_commit skip（detached 不产游离 commit）——
        HEAD 不动、不落新账行（ref↔账行映射不被历史快照污染）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        gitops.checkout(self.root_path, rec_a["ref"])
        rec = self.auto()
        self.assertFalse(rec["committed"], rec)
        self.assertEqual(rec["skipped"], "time-travel-detached", rec)
        self.assertEqual(self.head(), rec_a["ref"])
        self.assertEqual(len(self.git_log_rows()), 2)

    def test_back_restores_branch_tip_bitwise(self):
        """B3：back() 回分支——detached 解除、worktree 逐位复现最新口径
        （整树哈希 == commit B 时刻）、回程记录清账。"""
        rec_a, rec_b, s1, s2 = self.two_commits()
        tree_at_b = self.tree_state()
        gitops.checkout(self.root_path, rec_a["ref"])
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s1)
        r = gitops.back(self.root_path)
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["detached"], r)
        self.assertEqual(self.branch(), r["moved"])
        self.assertEqual(self.head(), rec_b["ref"])
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s2)
        self.assertTrue((self.root.detail / "m2.md").exists())
        self.assertEqual(self.tree_state(), tree_at_b, "逐位复现")
        self.assertEqual(gitops.status(self.root)["return_branch"], "")

    def test_back_vanished_return_branch_receipted(self):
        """B3-2（组修第4次 advisory②，第2轮已报未修本轮收口）：回程目标已
        消失（return_branch 记录还在、分支被删）→ ok:False
        why="no-return-branch"，stale 分支名在 return_branch 字段如实可见
        ——不再把解析失败丢给 git 换误导性的 'fatal: --detach does not
        take a path argument'（不可解析 arg 被 git 当 pathspec 兜底）。"""
        rec_a, _rec_b, _s1, _s2 = self.two_commits()
        gone = self.branch()
        self.assertTrue(gone, "前置：须在分支上（return_branch 有原料）")
        r = gitops.checkout(self.root, rec_a["ref"])   # travel：记录回程分支
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["return_branch"], gone, r)
        rc, _out, err = gitops._git(self.root_path, "branch", "-D", gone)
        self.assertEqual(rc, 0, err)   # detached 态删自身分支合法
        rb = gitops.back(self.root)
        self.assertFalse(rb["ok"], rb)
        self.assertEqual(rb["why"], "no-return-branch", rb)
        self.assertEqual(rb["return_branch"], gone, rb)
        self.assertNotIn("--detach", rb["why"], rb)   # 误导性措辞不再透出

    def test_back_explicit_non_branch_narrowed(self):
        """B3-3（组修第5次登记，评审 correctness 探针同形）：back 新守卫对
        **显式 branch 参**同样生效——'HEAD~1' 等非分支形态从可 detach-移动
        收窄为 ok:False why="no-return-branch"，显式现存分支名照常 ok；
        commit 级移动走 checkout(ref) 显式面（行为变化防旧调用方依赖，
        docstring/CHANGELOG 双登记）。"""
        rec_a, _rec_b, _s1, _s2 = self.two_commits()
        r = gitops.back(self.root, "HEAD~1")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "no-return-branch", r)
        r2 = gitops.back(self.root, self.branch())
        self.assertTrue(r2["ok"], r2)   # 显式现存分支照常回程
        self.assertEqual(r2["moved"], self.branch(), r2)

    def test_checkout_branch_name_is_return_path(self):
        """B4：分支名本身是合法 ref——checkout(分支) 即回程（不依赖回程
        记录），记录随之清账。"""
        rec_a, _rec_b, s1, s2 = self.two_commits()
        br = self.branch()
        gitops.checkout(self.root_path, rec_a["ref"])
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s1)
        r = gitops.checkout(self.root_path, br)
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["detached"], r)
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s2)
        self.assertEqual(gitops.status(self.root)["return_branch"], "")

    def test_dirty_worktree_refused_zero_mutation(self):
        """B5：脏树拒绝——memories pathspec 上有未快照改动时 checkout
        ok:False why="worktree-dirty"，整树（除 .git）零突变、HEAD 不动
        （checkout 绝不裹挟未快照改动）。"""
        rec_a, _rec_b, _s1, _s2 = self.two_commits()
        self.seed("m3", "gamma uncommitted")
        tree0 = self.tree_state()
        head0 = self.head()
        r = gitops.checkout(self.root_path, rec_a["ref"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "worktree-dirty", r)
        self.assertEqual(self.tree_state(), tree0, "拒绝零突变")
        self.assertEqual(self.head(), head0)

    def test_unknown_and_bad_refs(self):
        """B6：ref 面卫生——未知哈希如实报 git 错误（ok:False）、空串/选项
        形态（- 开头）报 bad-ref；两者都零突变（失败路径连回程记录都不许
        残留），HEAD 停在 commit B。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        tree0 = self.tree_state()
        r = gitops.checkout(self.root_path,
                            "deadbeef" * 5)   # 40-hex 但不存在
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["why"].startswith("git:"), r)
        for bad in ("", "  ", "-rf", "--force"):
            self.assertFalse(gitops.checkout(self.root_path, bad)["ok"])
        self.assertEqual(self.tree_state(), tree0, "失败零突变")
        self.assertEqual(self.head(), rec_b["ref"])
        self.assertNotEqual(self.head(), rec_a["ref"])

    def test_no_repo_refused(self):
        """B7：未建仓根 checkout ok:False why="no-repo"（不隐式建仓——
        travel 是显式动作）。"""
        other = self.tmp / "bare"
        init_root(other)
        r = gitops.checkout(other, "master")
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "no-repo", r)
        self.assertFalse((other / ".git").exists())

    def test_history_lists_commits_newest_first(self):
        """B8：history() 时间线——新→旧两行，subject 带门跑 trigger，refs
        与账行一一对应。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        rows = gitops.history(self.root, limit=10)
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["ref"] for r in rows],
                         [rec_b["ref"], rec_a["ref"]])
        self.assertTrue(rows[0]["subject"].startswith(
            "eco auto commit (maintain)"))
        self.assertTrue(all(r["ts"] for r in rows))

    def test_history_limit_boundaries(self):
        """B8-2（2026-11-30 评审 MED）：limit 边界显式登记（_limit_arg）——
        ≤0 → 空表（调用方明说要空，不被 max(1,·) 钳成 1）；1 → 恰一行；
        非整数（数字串/浮点截断/bool/"abc"/[]）ValueError 拒收（isinstance
        显式校验——组修第4次 advisory①：int() 通道曾 2.7→2、True→1 静默
        截断；message 带面名，不裸抛无坐标异常；list 读面无 {'ok':False}
        回执通道，异常面即登记）。"""
        self.two_commits()
        self.assertEqual(gitops.history(self.root, limit=0), [])
        self.assertEqual(gitops.history(self.root, limit=-5), [])
        self.assertEqual(len(gitops.history(self.root, limit=1)), 1)
        for bad in ("abc", [], None, 2.7, True, "10"):
            with self.assertRaises(ValueError):
                gitops.history(self.root, limit=bad)
        with self.assertRaises(ValueError):
            gitops.file_history(self.root, "detail/m1.md", limit="abc")
        self.assertEqual(
            gitops.file_history(self.root, "detail/m1.md", limit=0), [])
        self.assertEqual(
            len(gitops.file_history(self.root, "detail/m1.md", limit=1)), 1)

    def test_file_history_cell_level_approximation(self):
        """B9（上限表 ㉞ 判定口径）：per-detail 文件历史 = cell 级近似——
        m1 的单条目时间线两环（B、A），m2 只一环（B，follow 启发式会把 A
        误接进新文件的时间线，故不带 --follow），缺席文件空表。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        m1_rows = gitops.file_history(self.root, "detail/m1.md")
        self.assertEqual([r["ref"] for r in m1_rows],
                         [rec_b["ref"], rec_a["ref"]])
        m2_rows = gitops.file_history(self.root, "detail/m2.md")
        self.assertEqual([r["ref"] for r in m2_rows], [rec_b["ref"]])
        self.assertEqual(
            gitops.file_history(self.root, "detail/never.md"), [])

    def test_file_history_path_guards(self):
        """B10：文件历史路径卫生——越界（.. 逃逸/绝对/盘符/反斜杠形态）
        ValueError 拒绝，不下探 git（backup manifest 越界防线的同族）。"""
        self.two_commits()
        for bad in ("../evil.md", "/etc/passwd", "C:/evil.md",
                    "..\\evil.md", ""):
            with self.assertRaises(ValueError):
                gitops.file_history(self.root, bad)

    def test_checkout_readonly_root_refused(self):
        """B11：只读根 checkout 拒绝——readonly=True 时 ok:False
        why="root-readonly"，整树零突变、HEAD 不动（time-travel 是真相源
        突变面，auto_commit 只读阀同口径）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        ro = rootmod.Root(self.root_path)
        ro.readonly = True
        tree0 = self.tree_state()
        r = gitops.checkout(ro, rec_a["ref"])
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "root-readonly", r)
        self.assertEqual(self.tree_state(), tree0, "拒绝零突变")
        self.assertEqual(self.head(), rec_b["ref"])

    def test_back_readonly_root_refused_via_passthrough(self):
        """B12：back 同拒且身份透传——travel 态下 readonly Root 调 back()：
        root 必须原样传给 checkout（传 Path 会丢 readonly 身份，只在
        checkout 补阀被 back 这条近路绕过），why="root-readonly"、HEAD 停
        在历史快照（travel 态保留）。"""
        rec_a, _rec_b, _s1, _s2 = self.two_commits()
        gitops.checkout(self.root_path, rec_a["ref"])
        self.assertTrue(gitops.status(self.root)["detached"])
        ro = rootmod.Root(self.root_path)
        ro.readonly = True
        r = gitops.back(ro)
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "root-readonly", r)
        self.assertEqual(self.head(), rec_a["ref"], "travel 态保留")

    def test_state_write_failure_receipted_not_raised(self):
        """B13：回程记录落盘失败回执化——mock paths.write_atomic 抛
        OSError：git 面已 detach 成功（ok=True、head 在历史、worktree 逐位
        回快照），state_error 字段如实可见；status 报 detached 且
        return_branch 空、back() 如实报 no-return-branch（手柄丢失不静默，
        恢复走 checkout(分支名) 显式回程）。"""
        rec_a, _rec_b, s1, _s2 = self.two_commits()
        with mock.patch.object(gitops.paths, "write_atomic",
                               side_effect=OSError("disk full")):
            r = gitops.checkout(self.root_path, rec_a["ref"])
        self.assertTrue(r["ok"], r)   # git 面突变已成功，不回收执
        self.assertEqual(r["head"], rec_a["ref"])
        self.assertTrue(r["detached"], r)
        self.assertTrue(r["state_error"].startswith("write:OSError"), r)
        self.assertEqual(r["return_branch"], "")
        self.assertEqual((self.root.detail / "m1.md").read_bytes(), s1)
        st = gitops.status(self.root)
        self.assertTrue(st["detached"])
        self.assertEqual(st["return_branch"], "")
        rec = gitops.back(self.root_path)
        self.assertFalse(rec["ok"], rec)
        self.assertEqual(rec["why"], "no-return-branch", rec)

    def test_derived_faces_do_not_rollback_with_snapshot(self):
        """B14（蓝图点名本号钉住）：派生面边界——checkout 只动 memories
        pathspec：eco.db（ledger/catalog/FTS 派生面宿主）字节不动、两账行
        照读——FS 真相源回昨日而派生面停今天，是 checkout docstring 登记的
        显式语义（「昨日口径断言」按此口径；派生面一致性恢复归
        backup.restore/重建面，勿误读为丢失）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        db_before = (self.root_path / "eco.db").read_bytes()
        r = gitops.checkout(self.root_path, rec_a["ref"])
        self.assertTrue(r["ok"], r)
        self.assertEqual((self.root_path / "eco.db").read_bytes(), db_before,
                         "派生面宿主不随快照回滚")
        self.assertEqual([x[3] for x in self.git_log_rows()],
                         [rec_a["ref"], rec_b["ref"]])


# ── C vault 受限测试（判据 3：vault 下 git 受限行为；GIT_RESTRICTED 消费点）──

class TestVaultRestricted(Base):
    def enable_vault(self):
        r = vault.enable(self.root_path)
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["git"]["restricted"], r)
        return r

    def test_checkout_refused_under_vault_fail_closed(self):
        """C1（验收「vault 受限测试」）：vault 根 checkout 任意历史 →
        GitRestrictedError 炸响（degraded 清单 "checkout <历史>"），整树零
        突变、HEAD 不动、回程记录不落（fail-closed 先于一切突变）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        self.enable_vault()
        tree0 = self.tree_state()   # vault 态为基线（enable 本身会写 key/root.json）
        with self.assertRaises(gitops.GitRestrictedError) as cm:
            gitops.checkout(self.root_path, rec_a["ref"])
        msg = str(cm.exception)
        self.assertIn("'checkout'", msg)
        self.assertIn("不在声明 allowed 清单", msg)
        self.assertIn("逐字节不可解", msg)   # 声明 reason 可溯源（非策略偏好）
        self.assertEqual(self.tree_state(), tree0, "拒绝零突变")
        self.assertEqual(self.head(), rec_b["ref"])
        self.assertFalse((self.root_path / ".eco" / "gitops.json").exists())

    def test_auto_commit_works_under_vault(self):
        """C2：vault 根自动 commit 照常（add/commit 在声明 allowed 清单）——
        committed 回执 + git_log 账行照落（受限的是 diff/blame/grep/
        checkout，不是快照面）。"""
        rec_a, _rec_b, _s1, _s2 = self.two_commits()
        self.enable_vault()
        self.seed("m3", "gamma body three")
        rec = self.auto()
        self.assertTrue(rec["committed"], rec)
        self.assertTrue(rec["ledger_row"], rec)
        self.assertNotEqual(rec["ref"], rec_a["ref"])
        self.assertEqual(rec["ref"], self.head())
        rows = self.git_log_rows()
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[-1][3], rec["ref"])

    def test_ensure_allowed_mirrors_declaration(self):
        """C3：ensure_allowed 逐 op 镜像 vault.GIT_RESTRICTED——plain 根全
        放行（返回 None）；vault 根 allowed 白名单逐 op 放行（返回声明），
        degraded 清单与白名单外一律炸响。"""
        self.two_commits()
        self.assertIsNone(gitops.ensure_allowed(self.root, "checkout"))
        self.assertIsNone(gitops.ensure_allowed(self.root_path, "diff"))
        self.enable_vault()
        decl = vault.restrictions()
        for op in decl["allowed"]:
            r = gitops.ensure_allowed(self.root, op)
            self.assertIsNotNone(r, op)
            self.assertTrue(r["restricted"], op)
        for op in decl["degraded"] + ("nonsense-op",):
            with self.assertRaises(gitops.GitRestrictedError, msg=op):
                gitops.ensure_allowed(self.root, op.split()[0])

    def test_back_refused_under_vault(self):
        """C4：回程面同拒——back() 本质是 checkout 的分支档（degraded 同
        源），vault 根上炸响且 travel 态原样保留（不被部分回程撕裂）。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        gitops.checkout(self.root_path, rec_a["ref"])   # plain 期 travel
        self.enable_vault()                             # vault 下拒绝回程
        with self.assertRaises(gitops.GitRestrictedError):
            gitops.back(self.root_path)
        self.assertEqual(self.head(), rec_a["ref"], "travel 态保留")
        self.assertTrue(gitops.status(self.root)["detached"])

    def test_log_face_works_under_vault(self):
        """C5：log 读面 vault 下不受限（allowed 清单含 log）——history 照常
        出两行；受限声明只挡 degraded 面。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        self.enable_vault()
        rows = gitops.history(self.root, limit=10)
        self.assertEqual([r["ref"] for r in rows],
                         [rec_b["ref"], rec_a["ref"]])


# ── D 生命周期与读面（lifecycle / V5 旗标 / 状态文件守卫）──────────────

class TestRepoLifecycle(Base):
    def test_ensure_repo_idempotent(self):
        """D1：建仓幂等——首建 created=True，再建 no-op，分支名稳定。"""
        self.assertEqual(gitops.status(self.root)["repo"], False)
        r1 = gitops.ensure_repo(self.root)
        self.assertTrue(r1["ok"] and r1["created"], r1)
        br = self.branch()
        r2 = gitops.ensure_repo(self.root)
        self.assertTrue(r2["ok"] and not r2["created"], r2)
        self.assertEqual(self.branch(), br)
        self.assertTrue((self.root_path / ".git").exists())

    def test_status_faces_after_commit(self):
        """D2：status 读面——commit 后 repo/branch/head 齐、干净态 dirty=
        False；新增未快照文件后 dirty=True 且 changed 计数 >=1。"""
        rec_a, rec_b, _s1, _s2 = self.two_commits()
        st = gitops.status(self.root)
        self.assertTrue(st["repo"] and st["git_available"])
        self.assertEqual(st["branch"], rec_b["branch"])
        self.assertEqual(st["head"], rec_b["ref"])
        self.assertFalse(st["dirty"])
        self.assertEqual(st["changed"], 0)
        self.assertEqual(st["return_branch"], "")
        self.seed("m3", "gamma uncommitted")
        st2 = gitops.status(self.root)
        self.assertTrue(st2["dirty"])
        self.assertGreaterEqual(st2["changed"], 1)

    def test_no_git_read_faces_flagged(self):
        """D3：git 缺席时读面与写面同一旗标口径——ensure_repo ok:False、
        checkout why="no-git"、history 空表（能力流关闭不假装等价）。"""
        with mock.patch.object(gitops, "available", return_value=False):
            self.assertEqual(gitops.ensure_repo(self.root),
                             {"ok": False, "why": "no-git"})
            r = gitops.checkout(self.root_path, "master")
            self.assertFalse(r["ok"], r)
            self.assertEqual(r["why"], "no-git", r)
            self.assertEqual(gitops.history(self.root), [])

    def test_state_file_schema_guard(self):
        """D4：回程记录 schema 守卫——合法形态读回（schema_version +
        return_branch）；损坏/世代不符容忍为无记录（不炸读面，back 如实报
        no-return-branch，旧形态字段不被当成现行语义消费）。"""
        self.two_commits()
        br = self.branch()
        rec_a = gitops.history(self.root)[1]   # 旧一环 = commit A
        r = gitops.checkout(self.root_path, rec_a["ref"])
        self.assertTrue(r["ok"], r)
        f = self.root_path / ".eco" / "gitops.json"
        state = json.loads(f.read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], gitops.STATE_SCHEMA)
        self.assertEqual(state["return_branch"], br)
        paths.write_atomic(f, "not-json{")
        self.assertEqual(gitops._read_state(self.root_path), {})
        self.assertEqual(gitops.status(self.root)["return_branch"], "")
        rec = gitops.back(self.root_path)
        self.assertFalse(rec["ok"], rec)
        self.assertEqual(rec["why"], "no-return-branch", rec)
        paths.write_atomic(f, json.dumps({"schema_version": 99,
                                          "return_branch": br}))
        self.assertEqual(gitops._read_state(self.root_path), {})

    def test_config_write_failure_receipted(self):
        """D5：config 写失败回执化（评审二轮必改）——core.autocrlf 写入
        rc!=0 时 ensure_repo 不得回 {ok:True, created:True}（「逐位一致」
        字节稳定前提静默缺失不可见）：ok:False why=config:…，auto_commit
        在首建仓形态收 skipped=repo:config:…（不假装落了快照）；身份兜底
        写失败同形（无身份的仓 commit 必败，失败面提前可见）。"""
        real_git = gitops._git

        def broken_autocrlf(repo, *args):
            if args[:2] == ("config", "core.autocrlf"):
                return 1, "", "error: could not write config"
            return real_git(repo, *args)

        # 首建仓形态：auto_commit 内的 ensure_repo config 写失败直达回执
        with mock.patch.object(gitops, "_git", side_effect=broken_autocrlf):
            rec = self.auto()
        self.assertFalse(rec["committed"], rec)
        self.assertTrue(rec["skipped"].startswith("repo:config:"), rec)
        # ensure_repo 直调同形回执（根2：setUp 主根已被上一段建过 .git）
        other = self.tmp / "root2"
        init_root(other)
        with mock.patch.object(gitops, "_git", side_effect=broken_autocrlf):
            r = gitops.ensure_repo(other)
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["why"].startswith("config:"), r)

        def broken_identity(repo, *args):
            if args[0] == "config" and len(args) == 2 \
                    and args[1] in ("user.name", "user.email"):
                return 1, "", ""          # 双读皆失败 → 两项都进兜底
            if args[:2] == ("config", "user.email") and len(args) == 3:
                return 1, "", "error: could not write config"
            return real_git(repo, *args)

        third = self.tmp / "root3"
        init_root(third)
        with mock.patch.object(gitops, "_git", side_effect=broken_identity):
            r2 = gitops.ensure_repo(third)
        self.assertFalse(r2["ok"], r2)
        self.assertTrue(r2["why"].startswith("config:"), r2)

    def test_identity_probe_covers_name_and_email(self):
        """D6：身份探测 name/email 同权（评审三轮必改）——全局只配 email
        未配 name 的机器（user.useConfigOnly=true 禁 git 的 OS 用户名自动
        兜底，即「commit 必败」的硬失败机器态）上，ensure_repo 曾回 ok:True
        后 auto_commit 永久 skipped='commit:Author identity unknown' 且永不
        自愈（探针 P7 实测两连败）。修复后：缺 name 补 name（只落本地
        config），email 已在场不覆写（尊重既有全局身份，不写 eco@local），
        随后 auto_commit committed=True 自愈。"""
        real_git = gitops._git

        def partial_identity(repo, *args):
            if args[0] == "config" and len(args) == 2:
                if args[1] == "user.name":
                    return 1, "", ""               # name 未配置（机器态）
                if args[1] == "user.email":
                    return 0, "has@global\n", ""   # email 在场（机器态）
            return real_git(repo, *args)

        with mock.patch.object(gitops, "_git", side_effect=partial_identity):
            r = gitops.ensure_repo(self.root)
        self.assertTrue(r["ok"], r)
        local_cfg = (self.root_path / ".git" / "config").read_text(
            encoding="utf-8")
        self.assertIn("name = eco", local_cfg)     # 缺项已补（只落本地）
        self.assertNotIn("eco@local", local_cfg)   # 已在场：不覆写
        self.seed("m1", "alpha body one")
        rec = self.auto()
        self.assertTrue(rec["committed"], rec)     # 自愈：commit 成功


if __name__ == "__main__":
    unittest.main(verbosity=2)
