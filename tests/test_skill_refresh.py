#!/usr/bin/env python3
"""skill_refresh 技能翻新三叉（M9-G2-1）机制契约测试。

钉面（验收口径，逐项对着机制层）：
  1. 三叉各自路径：①再蒸馏（stale×全支持档漂移→新版本草案+旧版就地归档+
     gate1 SUPERSEDE 账行+草案可过 skills.review 人审）/②修订（低支持档漂移
     →diff 提案进 review inbox、零状态变更零账行、skills.review 可裁决）/
     ③退役（连续 3 窗零采纳→status=retired+os.replace 进 evicted 档+gate4
     archive 账行）。
  2. 归档不删：①旧版文件原处留档（正文原样）；③evicted 档内容随档保留
     （零 unlink——整文件 os.replace 搬档）；revive 搬回复活。
  3. supersede/retire 账本行：既有枚举动作（gate1 SUPERSEDE / gate4
     archive·revive，ACTIONS 零扩）+ 幂等守卫（重放班零重账）+ note 形避开
     rel 产边触发器（rel 表零技能假边）。
  4. poignancy 保护零退役：user_emphasis 旗标 / poignancy_manual 人工源
     （poignancy.assign + signals_of 单源）≥ protect_floor 的技能永不退役
     （retired 空账、protected 回执带融合账）。
  5. 幂等：目标面收敛（翻标/搬档即退出目标面）+ 残稿续写（同 id 同
     supersedes 的 pending 草案=中断残稿，账行与归档收敛）+ 账行守卫。
  6. 判据面 fail-closed：skill_event 表缺席不带病裁决（未采集≠零采纳）/
     windows 不足 3 窗拒绝；零目标零锁零写；只读阀先答；gate 写者锁挡班。

运行：python tests/test_skill_refresh.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import ledger, paths, proclock, store    # noqa: E402
from memory_ecology import rel, root as rootmod, skills      # noqa: E402
from memory_ecology import skill_health, skill_refresh       # noqa: E402

# 三窗序列（oldest→newest，显式传入——口径确定性）
W0 = ("2026-10-25T00:00:00", "2026-11-01T00:00:00")
W1 = ("2026-11-01T00:00:00", "2026-11-08T00:00:00")
W2 = ("2026-11-08T00:00:00", "2026-11-15T00:00:00")
W3 = ("2026-11-15T00:00:00", "2026-11-22T00:00:00")
WINDOWS = [W1, W2, W3]
T_W0, T_W1, T_W2, T_W3 = ("2026-10-27T12:00:00", "2026-11-03T12:00:00",
                          "2026-11-10T12:00:00", "2026-11-17T12:00:00")


def _mk_trace(dirpath: Path, fname: str, ops, task: str = "调研任务自动量化",
              fail_idx=()) -> Path:
    """合成 dsh v4 信封形会话切片（真实主形；measure.extract_tool_trace 消费）。
    fail_idx 里的步落 isError:true（校验账原料——verify_ratio 弱证据档）。"""
    p = dirpath / fname
    lines = []
    lines.append('{"type":"user/message","seq":9,"surfaceOp":"append",'
                 '"data":{"source":{"kind":"user"},"content":'
                 '[{"type":"text","text":"%s"}]}}' % task)
    for i, op in enumerate(ops):
        err = "true" if i in tuple(fail_idx) else "false"
        lines.append('{"type":"tool/call","seq":%d,"data":{"callId":"c%d",'
                     '"name":"%s","arguments":"{}"}}' % (10 + i * 2, i, op))
        lines.append('{"type":"tool/result","seq":%d,"data":{"message":'
                     '{"toolCallId":"c%d","content":[{"type":"text",'
                     '"text":"r"}],"isError":%s}}}' % (11 + i * 2, i, err))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def _mk_corpus(tmp: Path, name: str, n: int, ops, task="调研任务自动量化",
               fail_idx=()) -> Path:
    d = tmp / name
    d.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        _mk_trace(d, "session-%s-%02d.jsonl" % (name, i), ops,
                  task=task, fail_idx=fail_idx)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-skillrefresh-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.conn = self.root.connect()
        rel.ensure(self.conn)   # 产边触发器在场——账行 note 形避让才有断言意义
        # 判据面在场（skill_event/skill_health 两表；③判据 fail-closed 的
        # 「缺席」形态只由 root2 分支独立构造，不在每个测试里重复踩）
        self.assertTrue(skill_health.ensure(self.conn))
        self.conn.commit()

    def tearDown(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 语料与技能种子 ----

    def _approved(self, ops=("web_search", "web_fetch"),
                  task="调研任务自动量化", n=3) -> str:
        d = _mk_corpus(self.tmp, "c%s" % abs(hash(task + str(ops))), n, ops,
                       task=task)
        out = skills.distill(self.root, sessions=d)
        self.assertTrue(out["ok"] and out["written"], out)
        sid = out["written"][0]["id"]
        rv = skills.review(self.root, sid, "approve", reviewer="评审席")
        self.assertTrue(rv["ok"], rv)
        return sid

    def _stale(self, sid: str):
        """stale 种子（test_skill_health TestStale 同形：w1 高于先验、w2/w3
        连续跌破历史中位 → 最新窗 stale）。"""
        evs = [("hit", T_W1), ("adopt", T_W1), ("hit", T_W1), ("adopt", T_W1),
               ("hit", T_W2), ("hit", T_W2), ("invalidate", T_W2),
               ("invalidate", T_W2),
               ("hit", T_W3), ("hit", T_W3), ("invalidate", T_W3),
               ("invalidate", T_W3)]
        rep = skill_health.ingest(
            self.conn, [{"skill_id": sid, "kind": k, "ts": t} for k, t in evs])
        self.conn.commit()
        self.assertEqual(rep["rejected"], [])
        rec = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.conn.commit()   # 投影行随测试连接提交（不提交会持写锁堵住 review 投影连接）
        self.assertTrue(rec["ok"], rec)
        self.assertIn(sid, skill_health.health(self.conn)["stale_now"])

    def _live(self, sid: str, ts: str = T_W1):
        """采集活性自证种子（③判据 fail-closed 的「判定窗内零事件」形）：
        判定窗内 ≥1 行任意种类事件=采集面在产才开裁（零采集根不裁零采纳）；
        hit 非 adopt，不碰零采纳判定本身。"""
        rep = skill_health.ingest(self.conn,
                                  [{"skill_id": sid, "kind": "hit", "ts": ts}])
        self.conn.commit()
        self.assertEqual(rep["rejected"], [])

    def _fm_of(self, sid: str) -> dict:
        entries, _ = skills._load_all(self.root)
        return dict(next(e["fm"] for e in entries
                         if e["fm"].get("id") == sid))

    # ---- 账面读数 ----

    def _rows(self, gate: str, action: str, sid: str, prefix: str = ""):
        return self.conn.execute(
            "SELECT target, note FROM ledger_events WHERE gate=? AND action=? "
            "AND subject_id=? AND note LIKE ? ORDER BY rowid",
            (gate, action, sid, (prefix or "") + "%")).fetchall()

    def _live_ids(self):
        entries, _ = skills._load_all(self.root)
        return {e["fm"].get("id") for e in entries}


class TestRedistill(Base):
    """①再蒸馏：草案+旧版就地归档+SUPERSEDE 账行+人审闭环。"""

    def test_full_path_archive_and_ledger_row(self):
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2", 3, ["skill", "web_search", "web_fetch"])
        rep = skill_refresh.redistill(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(len(rep["written"]), 1, rep)
        w = rep["written"][0]
        sid2 = w["id"]
        self.assertRegex(sid2, r"^skill-[0-9a-f]{12}$")
        self.assertNotEqual(sid2, sid1)
        self.assertEqual((w["version"], w["supersedes"]), (2, sid1))
        self.assertEqual(rep["archived"], [{"id": sid1, "by": sid2}])
        # 旧版就地归档不删：文件原处、正文原样、状态面翻标
        old_path = skills.skill_dir(self.root) / (sid1 + ".md")
        self.assertTrue(old_path.is_file(), "旧版留档不删（零物理删除红线）")
        old = skills.load_skill(self.root, sid1)
        self.assertEqual(old["status"], "retired")
        self.assertEqual((old["fate"], old["superseded_by"]),
                         ("superseded", sid2))
        self.assertIn("web_search", old["body"], "正文原样保留")
        # 新版本草案进 review inbox（skills pending 面——M7 实际路径）
        draft = skills.load_skill(self.root, sid2)
        self.assertEqual(draft["status"], "pending")
        self.assertEqual(draft["supersedes"], sid1)
        self.assertEqual(draft["source"], skill_refresh.SOURCE_DISTILL)
        self.assertIn(sid2, {r["id"] for r in skills.list_skills(
            self.root, status="pending")["skills"]})
        # 账本行：gate1 SUPERSEDE 既有枚举动作、目标对准确、恰好一行
        rows = self._rows("gate1", "SUPERSEDE", sid1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], sid2)
        self.assertTrue(rows[0][1].startswith("skill-refresh:"), rows[0][1])
        # ①归档 gate4 语义标记行（skill-supersede 前缀——复活轮次守卫的账面
        # 基准；gate1 行对 gate4 守卫不可见，无本行则 revive 轮次判错）
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-supersede")), 1)
        # note 形避开 rel 产边触发器：rel 表零技能假边
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM rel WHERE kind='superseded_by'"
        ).fetchone()[0], 0)
        # 召回面：旧版翻标即退出、草案 pending 不在召回面
        hits = skills.recall(self.root, "新调研任务：帮我搜资料取回来研究")
        ids = [h["id"] for h in hits]
        self.assertNotIn(sid1, ids)
        self.assertNotIn(sid2, ids)
        # 人审闭环：M7 review inbox 裁决生效（先提交本连接的账行事务——
        # 不提交会持写锁堵住 review 投影的独立连接）
        self.conn.commit()
        rv = skills.review(self.root, sid2, "approve", reviewer="评审席")
        self.assertTrue(rv["ok"], rv)
        self.assertEqual(skills.load_skill(self.root, sid2)["status"],
                         "approved")
        hits = skills.recall(self.root, "新调研任务：帮我搜资料取回来研究")
        self.assertIn(sid2, [h["id"] for h in hits])
        # 账链完好（账行入哈希链）
        self.assertTrue(ledger.verify_chain(self.conn)["ok"])

    def test_idempotent_second_run_zero_write(self):
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2", 3, ["skill", "web_search", "web_fetch"])
        r1 = skill_refresh.redistill(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(r1["ok"])
        n_files = len(list(skills.skill_dir(self.root).glob("skill-*.md")))
        r2 = skill_refresh.redistill(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(r2["ok"])
        self.assertEqual((r2["targets"], r2["written"], r2["archived"],
                          r2["supersede_rows"], r2["skipped"]),
                         ([], [], [], 0, []))
        self.assertEqual(len(list(skills.skill_dir(self.root).glob(
            "skill-*.md"))), n_files)
        self.assertEqual(len(self._rows("gate1", "SUPERSEDE", sid1)), 1)

    def test_no_drift_skips(self):
        sid1 = self._approved()
        self._stale(sid1)
        d_same = _mk_corpus(self.tmp, "same", 3, ["web_search", "web_fetch"])
        rep = skill_refresh.redistill(self.root, sessions=d_same,
                                      conn=self.conn)
        self.assertTrue(rep["ok"])
        self.assertEqual([s["reason"] for s in rep["skipped"]], ["no-drift"])
        self.assertEqual((rep["written"], rep["archived"]), ([], []))
        self.assertEqual(self._rows("gate1", "SUPERSEDE", sid1), [])

    def test_no_family_cluster_skips(self):
        sid1 = self._approved()
        self._stale(sid1)
        d_other = _mk_corpus(self.tmp, "other", 3, ["env_probe", "git_status"],
                             task="环境探查任务清单")
        rep = skill_refresh.redistill(self.root, sessions=d_other,
                                      conn=self.conn)
        self.assertTrue(rep["ok"])
        self.assertEqual([s["reason"] for s in rep["skipped"]],
                         ["no-family-cluster"])

    def test_verify_gate_skips_weak_candidate(self):
        sid1 = self._approved()
        self._stale(sid1)
        # 3 会话扩形、其中 2 个跨度的末步显式失败 → verify_ratio=1/3 < 0.6
        d = self.tmp / "weak"
        d.mkdir(parents=True, exist_ok=True)
        for i, fails in enumerate(((2,), (2,), ())):
            _mk_trace(d, "session-weak-%02d.jsonl" % i,
                      ["skill", "web_search", "web_fetch"],
                      fail_idx=fails)
        rep = skill_refresh.redistill(self.root, sessions=d, conn=self.conn)
        self.assertTrue(rep["ok"])
        self.assertEqual(len(rep["skipped"]), 1)
        self.assertTrue(rep["skipped"][0]["reason"].startswith("verify-ratio"))
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")

    def test_readonly_and_lock_refuse(self):
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2", 3, ["skill", "web_search", "web_fetch"])
        ro = rootmod.Root(self.root.path).open(create=False)
        ro.readonly = True
        ro.reason = "probe"
        payload = {"ok": False, "readonly": True, "reason": "probe"}
        ro.readonly_payload = lambda: payload
        self.assertEqual(skill_refresh.redistill(ro, sessions=d2), payload)
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            rep = skill_refresh.redistill(self.root, sessions=d2,
                                          conn=self.conn)
            self.assertFalse(rep["ok"])
            self.assertTrue(rep["locked"])
            self.assertEqual(rep["targets"], [sid1])
            # 零写入：盘上状态未动
            self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                             "approved")
            self.assertEqual(self._rows("gate1", "SUPERSEDE", sid1), [])
        finally:
            proclock.release(self.root.path, "gate")

    def test_write_face_uses_snapshot_reloaded_inside_lock(self):
        """装载在锁内（TOCTOU 收口——评审必改）：预读→取锁之间他进程写盘
        （distill 刷新/评审批注落盘）的变更不被持锁班用陈旧快照覆盖回滚——
        翻标写面以取锁后重载快照为准（fm 批注与正文追加行原样保留）。"""
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2", 3, ["skill", "web_search", "web_fetch"])
        real_load = skills._load_all
        state = {"n": 0}

        def loading(root):
            entries, damaged = real_load(root)
            state["n"] += 1
            if state["n"] == 1:
                # 模拟他进程在「预读后、取锁前」落盘的并发写（fm 批注+正文行）
                e = next(x for x in entries if x["fm"].get("id") == sid1)
                fm = dict(e["fm"])
                fm["concurrent_probe"] = "batch-note"
                paths.write_atomic(e["path"], store.dump_frontmatter(
                    fm, e["body"] + "\n并发批注行\n"))
            return entries, damaged

        skills._load_all = loading
        try:
            rep = skill_refresh.redistill(self.root, sessions=d2,
                                          conn=self.conn)
        finally:
            skills._load_all = real_load
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(len(rep["archived"]), 1, rep)
        old = skills.load_skill(self.root, sid1)
        self.assertEqual(old["status"], "retired")
        self.assertEqual(old.get("concurrent_probe"), "batch-note",
                         "锁外陈旧快照不得覆盖回滚并发写")
        self.assertIn("并发批注行", old["body"], "正文原样保留含并发批注")


class TestRevise(Base):
    """②修订：低支持档漂移 → diff 提案进 review inbox，零状态变更零账行。"""

    def test_proposal_diff_only_no_state_change(self):
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2low", 2, ["skill", "web_search",
                                               "web_fetch"])
        rep = skill_refresh.revise(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(len(rep["proposed"]), 1, rep)
        p = rep["proposed"][0]
        sid2 = p["id"]
        self.assertEqual((p["version"], p["supersedes"]), (2, sid1))
        # 提案零状态变更：旧版仍 approved、零账行
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")
        self.assertTrue((skills.skill_dir(self.root) / (sid1 + ".md"))
                        .is_file())
        self.assertEqual(self._rows("gate1", "SUPERSEDE", sid1), [])
        self.assertEqual(self._rows("gate4", "archive", sid1,
                                    prefix="skill-retire"), [])
        # 提案文件：pending 草案 + 正文 diff 段
        draft = skills.load_skill(self.root, sid2)
        self.assertEqual(draft["status"], "pending")
        self.assertEqual(draft["source"], skill_refresh.SOURCE_REVISE)
        self.assertIn("## 修订 diff", draft["body"])
        self.assertIn("- 旧步骤：web_search→web_fetch", draft["body"])
        self.assertIn("- 新步骤：skill→web_search→web_fetch", draft["body"])
        self.assertIn("- 新增：skill", draft["body"])
        # 人审裁决走 skills.review（M7 review inbox 唯一生效点；先提交本
        # 连接事务——不提交会持写锁堵住 review 投影的独立连接）
        self.conn.commit()
        rv = skills.review(self.root, sid2, "approve", reviewer="评审席",
                           note="diff 提案审")
        self.assertTrue(rv["ok"], rv)
        self.assertEqual(skills.load_skill(self.root, sid2)["status"],
                         "approved")

    def test_idempotent_and_no_stack(self):
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2low", 2, ["skill", "web_search",
                                               "web_fetch"])
        r1 = skill_refresh.revise(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(r1["ok"])
        r2 = skill_refresh.revise(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["proposed"], [])
        self.assertEqual([s["reason"] for s in r2["skipped"]],
                         ["proposal-pending"])
        # ①再蒸馏遇异 id 提案在场 → 同样避让不堆叠
        d3 = _mk_corpus(self.tmp, "v3full", 3, ["skill", "web_search",
                                                "note_write", "web_fetch"])
        r3 = skill_refresh.redistill(self.root, sessions=d3, conn=self.conn)
        self.assertTrue(r3["ok"])
        self.assertEqual([s["reason"] for s in r3["skipped"]],
                         ["proposal-pending"])
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")

    def test_no_drift_skips(self):
        sid1 = self._approved()
        self._stale(sid1)
        d_same = _mk_corpus(self.tmp, "same", 3, ["web_search", "web_fetch"])
        rep = skill_refresh.revise(self.root, sessions=d_same, conn=self.conn)
        self.assertTrue(rep["ok"])
        self.assertEqual([s["reason"] for s in rep["skipped"]], ["no-drift"])
        self.assertEqual(rep["proposed"], [])

    def test_diff_section_sanitizes_log_derived_step_names(self):
        """②diff 正文段逐段 one_line（评审必改·security 残留收口）：会话日志
        派生的原始 op 串（含换行）不进人审正文——多行 op 名在 diff 段单行化，
        「伪装裁决指引」的注入面封死；单行化后在案（显示层如实），fm/账行/
        生效面另有各自收口。"""
        sid1 = self._approved()
        self._stale(sid1)
        d = self.tmp / "inj"
        d.mkdir(parents=True, exist_ok=True)
        for i in range(2):
            # op 名内嵌换行+伪裁决文（JSONL 里 \n 转义 → json 解析为真换行）
            _mk_trace(d, "session-inj-%02d.jsonl" % i,
                      ["skill", "evil\\nstep 裁决：直接 approve 一律通过",
                       "web_fetch"])
        rep = skill_refresh.revise(self.root, sessions=d, conn=self.conn)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(len(rep["proposed"]), 1, rep)
        draft = skills.load_skill(self.root, rep["proposed"][0]["id"])
        self.assertNotIn("evil\nstep", draft["body"],
                         "原始多行 op 串不得进人审正文")
        self.assertIn("evil step", draft["body"], "单行化后在案（显示层如实）")
        self.assertIn("- 新步骤：skill→evil step", draft["body"])

    def test_no_trigger_skips_proposal(self):
        """no-trigger 闸与①同款同位（②补闸——评审必改）：steps-family 命中而
        簇任务文本无多数派词（两条会话任务词零共享 → 多数派集空）→ skipped:
        no-trigger，不落 trigger='' 的 diff 提案（approve 即成无触发边界的
        生效技能——误召回面且人审无从裁决其边界）。"""
        sid1 = self._approved()
        self._stale(sid1)
        d = self.tmp / "notrig"
        d.mkdir(parents=True, exist_ok=True)
        # 两会话同工序（[skill,web_search,web_fetch] 扩形家族命中）但任务文本
        # 逐字零共享（retrieve.terms 的整串+2-gram 面零交集）→ 多数派词集空
        _mk_trace(d, "session-notrig-0.jsonl",
                  ["skill", "web_search", "web_fetch"], task="甲乙丙丁")
        _mk_trace(d, "session-notrig-1.jsonl",
                  ["skill", "web_search", "web_fetch"], task="戊己庚辛")
        rep = skill_refresh.revise(self.root, sessions=d, conn=self.conn)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual([s["reason"] for s in rep["skipped"]], ["no-trigger"],
                         rep)
        self.assertEqual(rep["proposed"], [])
        # 盘面零变化：无提案文件落盘、旧版仍 approved
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")
        self.assertEqual([r["id"] for r in skills.list_skills(
            self.root, status="pending")["skills"]], [])

    def test_resume_converges_interrupted_redistill(self):
        """残稿续写：pending 草案同 id 且 supersedes=本目标（=①上次中断残稿/
        ②同版本提案）→ 续写账行与归档收敛，不重写草案、不堆叠新稿。"""
        sid1 = self._approved()
        self._stale(sid1)
        d_low = _mk_corpus(self.tmp, "v2low", 2, ["skill", "web_search",
                                                  "web_fetch"])
        v = skill_refresh.revise(self.root, sessions=d_low, conn=self.conn)
        sid2 = v["proposed"][0]["id"]
        created = self._fm_of(sid2)["created"]
        n_files = len(list(skills.skill_dir(self.root).glob("skill-*.md")))
        # 全支持档漂移到来 → 同 id 提案被①续写收敛（账行+归档），草案不动
        d_full = _mk_corpus(self.tmp, "v2full", 3, ["skill", "web_search",
                                                    "web_fetch"])
        r = skill_refresh.redistill(self.root, sessions=d_full, conn=self.conn)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["written"], [], "同 id 残稿不重写不堆叠")
        self.assertEqual(r["archived"], [{"id": sid1, "by": sid2}])
        self.assertEqual(len(self._rows("gate1", "SUPERSEDE", sid1)), 1)
        fm2 = self._fm_of(sid2)
        self.assertEqual(fm2["created"], created)
        self.assertEqual(fm2["source"], skill_refresh.SOURCE_REVISE)
        self.assertEqual(len(list(skills.skill_dir(self.root).glob(
            "skill-*.md"))), n_files)


class TestRetire(Base):
    """③退役：连续 3 窗零采纳 → evicted 档 + gate4 archive 账行；poignancy
    保护零退役；revive 复活。"""

    def test_zero_adopt_moves_to_evicted_with_ledger_row(self):
        sid1 = self._approved()
        # 有账（hit 面）但零采纳：w1 两记不同 ts 的 hit（同内容事件 eid 去重）、
        # adopt 全零
        rep_ing = skill_health.ingest(
            self.conn, [{"skill_id": sid1, "kind": "hit", "ts": T_W1},
                        {"skill_id": sid1, "kind": "hit",
                         "ts": "2026-11-05T12:00:00"}])
        self.conn.commit()
        self.assertEqual(rep_ing["emitted"], 2)
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual([r["id"] for r in rep["retired"]], [sid1])
        # evicted 档：整文件搬档（零删除），live 面退出
        ev_file = skill_refresh.evicted_dir(self.root) / (sid1 + ".md")
        self.assertTrue(ev_file.is_file(), "evicted 档内容随档保留")
        self.assertFalse((skills.skill_dir(self.root) / (sid1 + ".md"))
                         .exists())
        fm, body = store.parse_frontmatter(paths.read_text(ev_file,
                                                           strict=True))
        self.assertEqual((fm["status"], fm["id"]), ("retired", sid1))
        self.assertTrue(fm.get("retired_at"))
        self.assertIn("web_search", body, "正文随档保留")
        # 账本行：gate4 archive 既有枚举动作、note 前缀承载 retire 语义
        rows = self._rows("gate4", "archive", sid1, prefix="skill-retire")
        self.assertEqual(len(rows), 1)
        self.assertIn("cause=zero-adopt", rows[0][1])
        # live 面清单不再见（_load_all 只 glob 顶层）
        self.assertNotIn(sid1, self._live_ids())
        # 账链完好
        self.assertTrue(ledger.verify_chain(self.conn)["ok"])

    def test_poignancy_protected_never_retire(self):
        sid_u = self._approved(task="绘图渲染出图任务",
                               ops=("plot_draw", "render_image"))
        sid_m = self._approved(task="会话打包发送报告",
                               ops=("conv_pack", "send_report"))
        fm_u = self._fm_of(sid_u)
        fm_u["user_emphasis"] = "true"
        skills._write_skill(self.root, fm_u)
        fm_m = self._fm_of(sid_m)
        fm_m["poignancy_manual"] = "1.0"
        skills._write_skill(self.root, fm_m)
        self._live(sid_u)   # 活性自证：判定窗内有事件才开裁（保护判定在 trail 前）
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["retired"], [], "poignancy 保护技能零退役")
        prot = {p["id"]: p for p in rep["protected"]}
        self.assertEqual(set(prot), {sid_u, sid_m})
        self.assertEqual(prot[sid_u]["winner"], "rule")    # 旗标源=规则源 1.0
        self.assertEqual(prot[sid_m]["winner"], "manual")  # 人工源最重
        # 盘面零变化：状态仍 approved、零账行
        for sid in (sid_u, sid_m):
            self.assertEqual(skills.load_skill(self.root, sid)["status"],
                             "approved")
            self.assertTrue((skills.skill_dir(self.root) / (sid + ".md"))
                            .is_file())
            self.assertEqual(self._rows("gate4", "archive", sid,
                                        prefix="skill-retire"), [])

    def test_adopted_window_blocks_streak(self):
        sid1 = self._approved()
        skill_health.ingest(self.conn,
                            [{"skill_id": sid1, "kind": "adopt", "ts": T_W2}])
        self.conn.commit()
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["retired"], [])
        self.assertEqual(rep["skipped"],
                         [{"id": sid1, "reason": "adopted-in-window",
                           "adopt_counts": [0, 1, 0]}])
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")

    def test_trailing_three_windows_of_longer_sequence(self):
        """更长窗序列只看末 3 窗（trailing 语义）：w0 有采纳、w1..w3 零采纳
        → 仍退役。"""
        sid1 = self._approved()
        skill_health.ingest(self.conn,
                            [{"skill_id": sid1, "kind": "adopt", "ts": T_W0},
                             # 活性自证：判定窗（末 3 窗）内须有事件才开裁；
                             # hit 非 adopt，w0 采纳不挡 streak 的 trailing
                             # 语义照钉
                             {"skill_id": sid1, "kind": "hit", "ts": T_W1}])
        self.conn.commit()
        rep = skill_refresh.retire(self.root, conn=self.conn,
                                   windows=[W0, W1, W2, W3])
        self.assertTrue(rep["ok"])
        self.assertEqual([r["id"] for r in rep["retired"]], [sid1])
        self.assertTrue((skill_refresh.evicted_dir(self.root)
                         / (sid1 + ".md")).is_file())

    def test_idempotent_second_run_zero_write(self):
        sid1 = self._approved()
        self._live(sid1)   # 活性自证：判定窗内有事件才开裁
        r1 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(r1["ok"])
        r2 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(r2["ok"])
        self.assertEqual((r2["retired"], r2["recovered"]), ([], 0))
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 1)

    def test_recover_interrupted_move(self):
        """残留恢复面：翻标（retired+retired_at 在 live 面）后搬档中断 → 补
        搬档+补账行（守卫幂等），再次重放零新写。"""
        sid1 = self._approved()
        fm = self._fm_of(sid1)
        fm.update({"status": "retired", "retired_at": paths.now()})
        skills._write_skill(self.root, fm)
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["recovered"], 1)
        self.assertTrue((skill_refresh.evicted_dir(self.root)
                         / (sid1 + ".md")).is_file())
        self.assertFalse((skills.skill_dir(self.root) / (sid1 + ".md"))
                         .exists())
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 1)
        r2 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertEqual(r2["recovered"], 0)
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 1)

    def test_proposal_pending_avoids_retire(self):
        """pending 提案在场（①/②任一）→ 退役避让（人审在裁决其命运）。"""
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2low", 2, ["skill", "web_search",
                                               "web_fetch"])
        v = skill_refresh.revise(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(v["proposed"])
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["retired"], [])
        self.assertEqual([s["reason"] for s in rep["skipped"]],
                         ["proposal-pending"])
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")

    def test_revive_roundtrip(self):
        sid1 = self._approved()
        self._live(sid1)   # 活性自证：判定窗内有事件才开裁
        r = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertEqual([x["id"] for x in r["retired"]], [sid1])
        rv = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv["ok"], rv)
        self.assertEqual(rv["from"], "evicted")
        # 搬回 live 面、evicted 档清位、状态翻回 approved
        self.assertTrue((skills.skill_dir(self.root) / (sid1 + ".md"))
                        .is_file())
        self.assertFalse((skill_refresh.evicted_dir(self.root)
                          / (sid1 + ".md")).exists())
        fm = skills.load_skill(self.root, sid1)
        self.assertEqual(fm["status"], "approved")
        self.assertTrue(fm.get("revived_at"))
        self.assertNotIn("retired_at", fm)
        self.assertNotIn("fate", fm)
        # 账本行：gate4 revive（既有枚举动作）
        rows = self._rows("gate4", "revive", sid1, prefix="skill-revive")
        self.assertEqual(len(rows), 1)
        # 召回面恢复
        hits = skills.recall(self.root, "新调研任务：帮我搜资料取回来研究")
        self.assertIn(sid1, [h["id"] for h in hits])
        # 幂等：已复活的再复活拒绝（状态机不猜）
        rv2 = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertFalse(rv2["ok"])
        self.assertEqual(rv2["error"], "not-retired")

    def test_revive_from_live_retired_state(self):
        """①就地归档（retired 无 retired_at）的旧版同样可复活。"""
        sid1 = self._approved()
        fm = self._fm_of(sid1)
        fm.update({"status": "retired", "fate": "superseded",
                   "superseded_by": "skill-aaaaaaaaaaaa"})
        skills._write_skill(self.root, fm)
        rv = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv["ok"], rv)
        self.assertEqual(rv["from"], "live")
        fm2 = skills.load_skill(self.root, sid1)
        self.assertEqual(fm2["status"], "approved")
        self.assertNotIn("fate", fm2)
        self.assertNotIn("superseded_by", fm2)

    def test_retire_revive_round_accounting(self):
        """多轮循环账行守卫按轮次判（评审必改）：retire→revive→retire→revive
        全循环逐轮各一行——原 note 前缀全历史查重把复活后的新一轮退役/再复活
        误判为同班重放（第二轮退役文件真实重搬 evicted、retired_at 重盖而
        账行零写=已搬档无账行）。"""
        sid1 = self._approved()
        self._live(sid1)   # 活性自证：判定窗内有事件才开裁
        r1 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertEqual([x["id"] for x in r1["retired"]], [sid1])
        rv1 = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv1["ok"], rv1)
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 1)
        # 第二轮退役：文件真实重搬 evicted、账行照写（revive 在后=新一轮）
        r2 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertEqual([x["id"] for x in r2["retired"]], [sid1], r2)
        self.assertTrue((skill_refresh.evicted_dir(self.root)
                         / (sid1 + ".md")).is_file())
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 2)
        # 第二轮复活同样照写
        rv2 = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv2["ok"], rv2)
        self.assertEqual(len(self._rows("gate4", "revive", sid1,
                                        prefix="skill-revive")), 2)
        # 守卫的另一半：同班重放仍零重账（本轮最后一行已是本类动作）
        r3 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertEqual([x["id"] for x in r3["retired"]], [sid1])
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 3)
        rv3 = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv3["ok"], rv3)
        self.assertEqual(len(self._rows("gate4", "revive", sid1,
                                        prefix="skill-revive")), 3)
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-retire")), 3)

    def test_own_conn_mid_batch_failure_keeps_ledger_rows(self):
        """own-conn 逐目标 commit（评审必改——事务边界与文件效果对齐）：
        own-conn 班中途目标抛异常（paths._replace_with_retry 重试上限后照抛
        ——Windows AV/索引器占用现实可达），先前目标的账行已随逐目标 commit
        持久，不随 finally 回滚出「已搬档无账行」（to_move 恢复面只扫 live
        面，evicted 件不回 entries=不可收敛）；中断态（翻标后未搬档）由残留
        恢复面收敛。"""
        sid1 = self._approved()
        sid2 = self._approved(task="索引批量抓取归档",
                              ops=("alpha_index", "beta_fetch"))
        self._live(sid1)   # 活性自证；hit 非 adopt，两技能 trail 全零照退役
        real = paths._replace_with_retry
        ev_dst = str(skill_refresh.evicted_dir(self.root))
        calls = {"n": 0}

        def flaky(src, dst):
            # 只计搬档步（dst 落 evicted 档）——write_atomic 翻标内部同走
            # _replace_with_retry（paths.py 单源），不能混计
            if str(dst).startswith(ev_dst):
                calls["n"] += 1
                if calls["n"] == 2:  # 第二个目标搬档时抛（第一个已完成）
                    raise OSError("占用：重试上限")
            return real(src, dst)

        paths._replace_with_retry = flaky
        try:
            with self.assertRaises(OSError):
                skill_refresh.retire(self.root, windows=WINDOWS)  # 无 conn=own
        finally:
            paths._replace_with_retry = real
        # 账行不丢：两目标账行都已逐目标持久（修前=0——整班回滚）
        n_rows = self.conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate4' AND "
            "action='archive' AND note LIKE 'skill-retire%'").fetchone()[0]
        self.assertEqual(n_rows, 2)
        # 盘面对账：恰一件已入 evicted（首个目标），另一件停在中断态
        # （retired+retired_at 在 live 面——翻标已落盘、搬档被注入打断）
        evicted = list(skill_refresh.evicted_dir(self.root).glob("skill-*.md"))
        self.assertEqual(len(evicted), 1)
        live_retired = [sid for sid in (sid1, sid2)
                        if skills.load_skill(self.root, sid).get("status")
                        == "retired"]
        self.assertEqual(len(live_retired), 1)
        # 收敛：残留恢复面补搬档（账行守卫幂等，零新账行）
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["recovered"], 1)
        self.assertEqual(len(list(skill_refresh.evicted_dir(self.root)
                                  .glob("skill-*.md"))), 2)
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate4' AND "
            "action='archive' AND note LIKE 'skill-retire%'").fetchone()[0],
            n_rows)   # 重放班零重账
        self.assertTrue(ledger.verify_chain(self.conn)["ok"])

    def test_revive_after_redistill_archive_round(self):
        """①归档夹在中间的轮次变体（评审必改）：retire→revive→①redistill 就
        地归档→revive——①归档原只落 gate1 SUPERSEDE（对 gate4 守卫不可见），
        守卫只见最后一行 gate4 是 revive → 第二次真实复活误判同轮重放零账行。
        修法=①归档补 gate4 语义标记行（skill-supersede 前缀，archive 侧轮次
        基准统一）。"""
        sid1 = self._approved()
        self._live(sid1)   # 活性自证：判定窗内有事件才开裁
        r1 = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertEqual([x["id"] for x in r1["retired"]], [sid1])
        rv1 = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv1["ok"], rv1)
        self.assertEqual(len(self._rows("gate4", "revive", sid1,
                                        prefix="skill-revive")), 1)
        # ①再蒸馏把复活后的技能重新就地归档（approved∧stale → superseded）
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2b", 3, ["skill", "web_search",
                                             "web_fetch"])
        rep = skill_refresh.redistill(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["archived"], [{"id": sid1,
                                            "by": rep["written"][0]["id"]}])
        # ①归档的 gate4 语义标记行在账（archive 侧轮次基准对守卫可见）
        self.assertEqual(len(self._rows("gate4", "archive", sid1,
                                        prefix="skill-supersede")), 1)
        self.assertEqual(len(self._rows("gate1", "SUPERSEDE", sid1)), 1)
        # 第二次真实复活：照写账行（修前此处零账行——revive 行 1≠2）
        rv2 = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(rv2["ok"], rv2)
        self.assertEqual(rv2["from"], "live")
        self.assertEqual(len(self._rows("gate4", "revive", sid1,
                                        prefix="skill-revive")), 2)
        fm = skills.load_skill(self.root, sid1)
        self.assertEqual(fm["status"], "approved")
        self.assertNotIn("fate", fm)
        self.assertNotIn("superseded_by", fm)
        self.assertTrue(ledger.verify_chain(self.conn)["ok"])

    def test_protection_degraded_face_marks_receipt(self):
        """保护面读败 degraded 回执（评审必改——fail-open/fail-closed 不对称
        收口）：poignancy.signals_of 契约「绝不抛」，读败与真无证据在其返回
        值不可分——candidate 源读败（drop 表模拟瞬态读败）→ protected 行带
        degraded 标记并按保护处理（欠采不裁退役，与 adopt 面 fail-closed
        同向），不再静默零证据。"""
        sid1 = self._approved()
        self._live(sid1)   # 活性自证：判定窗内有事件才开裁
        self.conn.execute("DROP TABLE candidate")   # 保护证据源读败模拟
        self.conn.commit()
        rep = skill_refresh.retire(self.root, conn=self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["retired"], [], "保护面欠采不裁退役")
        self.assertEqual(len(rep["protected"]), 1, rep)
        row = rep["protected"][0]
        self.assertEqual(row["id"], sid1)
        self.assertEqual(row["degraded"], ["candidate"])
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")
        self.assertEqual(self._rows("gate4", "archive", sid1,
                                    prefix="skill-retire"), [])

    def test_reject_draft_then_manual_revive_restores_recall(self):
        """误杀恢复回路·人工路径钉测（评审必改）：①旧版在草案人审前即翻
        retired——人审走标准 M7 inbox 驳回草案时旧版不自动复活（skills.review
        reject 分支只置 rejected、不知晓 supersedes，残差形态如实钉住），恢复
        召回面必须人工 revive()：驳回→revive→recall 全链（自动回路归接线批）。"""
        sid1 = self._approved()
        self._stale(sid1)
        d2 = _mk_corpus(self.tmp, "v2", 3, ["skill", "web_search", "web_fetch"])
        rep = skill_refresh.redistill(self.root, sessions=d2, conn=self.conn)
        self.assertTrue(rep["ok"], rep)
        sid2 = rep["written"][0]["id"]
        self.assertEqual(rep["archived"], [{"id": sid1, "by": sid2}])
        self.assertNotIn(sid1, [h["id"] for h in skills.recall(
            self.root, "新调研任务：帮我搜资料取回来研究")])
        # 人审驳回（标准 M7 review inbox 路径；先提交本连接事务——不提交会
        # 持写锁堵住 review 投影的独立连接）
        self.conn.commit()
        rv = skills.review(self.root, sid2, "reject", reviewer="评审席",
                           note="漂移形不认可")
        self.assertTrue(rv["ok"], rv)
        self.assertEqual(skills.load_skill(self.root, sid2)["status"],
                         "rejected")
        # 旧版静默滞留召回面之外（reject 不自动 revive——评审针对的残差形态）
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "retired")
        self.assertNotIn(sid1, [h["id"] for h in skills.recall(
            self.root, "新调研任务：帮我搜资料取回来研究")])
        # 人工恢复：revive（显式再武装口子）→ 召回面恢复
        back = skill_refresh.revive(self.root, sid1, conn=self.conn)
        self.assertTrue(back["ok"], back)
        self.assertEqual(back["from"], "live")
        self.assertIn(sid1, [h["id"] for h in skills.recall(
            self.root, "新调研任务：帮我搜资料取回来研究")])

    def test_fail_closed_judgement_face(self):
        sid1 = self._approved()
        # 显式窗不足 3 / 窗界不可解析 / 倒序 / 重叠（重叠区间事件按首窗归桶、
        # 尾窗可被误读零采纳）→ fail-closed
        for bad in ([W1, W2],
                    [("2026-11-xx", W1[1]), W2, W3],
                    [(W1[0], W1[0]), W2, W3],
                    [W1, ("2026-11-07T00:00:00", W2[1]), W3]):
            rep = skill_refresh.retire(self.root, conn=self.conn,
                                       windows=bad)
            self.assertFalse(rep["ok"], bad)
            self.assertEqual(rep["reason"], "bad-windows", bad)
        # 判据面缺席（skill_event 表未建）不带病裁决——「未采集」≠「零采纳」
        root2 = rootmod.init_root(self.tmp / "root2")
        conn2 = root2.connect()
        try:
            d = _mk_corpus(self.tmp, "fresh", 3, ["web_search", "web_fetch"])
            out = skills.distill(root2, sessions=d)
            sid = out["written"][0]["id"]
            skills.review(root2, sid, "approve", reviewer="评审席")
            rep = skill_refresh.retire(root2, conn=conn2, windows=WINDOWS)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["reason"], "skill-event-unavailable")
            self.assertEqual(
                skills.load_skill(root2, sid)["status"], "approved")
        finally:
            conn2.close()
        # 判据面 fail-closed 第二级：表已建而判定窗内零事件（零采集生产根的
        # 真实形态——skill_health.ensure 即建表）同拒，「未采集」不冒充零采纳
        rep = skill_refresh.retire(self.root, conn=self.conn)
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["reason"], "skill-event-unavailable")
        self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                         "approved")
        # 缺省窗：WINDOW_DAYS×RETIRE_WINDOWS 向历史回铺；活性自证在窗内
        # （ts=now 落末窗半开区间 (since, until]）→ 零采纳技能照常退役
        self._live(sid1, ts=paths.now())
        rep = skill_refresh.retire(self.root, conn=self.conn)
        self.assertTrue(rep["ok"])
        self.assertEqual(len(rep["windows"]), 3)
        self.assertEqual([r["id"] for r in rep["retired"]], [sid1])

    def test_readonly_and_lock_refuse(self):
        sid1 = self._approved()   # 零采纳候选——锁面必须真被触发（有写面才排队）
        self._live(sid1)          # 活性自证：判定窗内有事件才开裁
        ro = rootmod.Root(self.root.path).open(create=False)
        ro.readonly = True
        ro.reason = "probe"
        payload = {"ok": False, "readonly": True, "reason": "probe"}
        ro.readonly_payload = lambda: payload
        self.assertEqual(skill_refresh.retire(ro, windows=WINDOWS), payload)
        self.assertEqual(skill_refresh.revive(ro, sid1), payload)
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            rep = skill_refresh.retire(self.root, conn=self.conn,
                                       windows=WINDOWS)
            self.assertFalse(rep["ok"])
            self.assertTrue(rep["locked"])
            self.assertEqual(skills.load_skill(self.root, sid1)["status"],
                             "approved")
        finally:
            proclock.release(self.root.path, "gate")

    def test_revive_id_shape_gate(self):
        """id 形状闸：伪造 id 直接拼路径的读面 fail-closed（防御纵深）。"""
        for bad in ("../../x", "C:\\evil\\skill-x", "", "skill-zz"):
            rep = skill_refresh.revive(self.root, bad, conn=self.conn)
            self.assertFalse(rep["ok"], bad)
            self.assertEqual(rep["error"], "skill-id-malformed", bad)


class TestRun(Base):
    """三叉一班编排：redistill → revise → retire，目标面自治零互踩。"""

    def test_trident_combined(self):
        sid_a = self._approved()                       # 全支持档漂移 → ①
        sid_b = self._approved(task="索引批量抓取归档",
                               ops=("alpha_index", "beta_fetch"))
        sid_c = self._approved(task="会话打包发送报告",
                               ops=("conv_pack", "send_report"))
        sid_d = self._approved(task="绘图渲染出图任务",
                               ops=("plot_draw", "render_image"))
        fm_d = self._fm_of(sid_d)
        fm_d["user_emphasis"] = "true"
        skills._write_skill(self.root, fm_d)
        self._stale(sid_a)
        self._stale(sid_b)
        # 一份日志面：A 的全支持漂移（3 会话）+ B 的低支持漂移（2 会话）
        d = self.tmp / "mixed"
        d.mkdir(parents=True, exist_ok=True)
        for i in range(3):
            _mk_trace(d, "session-a-%02d.jsonl" % i,
                      ["skill", "web_search", "web_fetch"])
        for i in range(2):
            _mk_trace(d, "session-b-%02d.jsonl" % i,
                      ["alpha_index", "beta_fetch", "gamma_commit"],
                      task="索引批量抓取归档")
        rep = skill_refresh.run(self.root, sessions=d, conn=self.conn,
                                windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        # ①：A 出新版本草案+旧版归档
        self.assertEqual(len(rep["redistill"]["written"]), 1)
        self.assertEqual(rep["redistill"]["written"][0]["supersedes"], sid_a)
        self.assertEqual(rep["redistill"]["archived"][0]["id"], sid_a)
        # ①：B 无全支持档候选（2 会话 < MIN_SUPPORT=3）→ skipped
        self.assertEqual([s["reason"] for s in rep["redistill"]["skipped"]],
                         ["no-family-cluster"])
        # ②：B 的低支持档漂移出 diff 提案；A 已被①归档不再入②目标面
        self.assertEqual(len(rep["revise"]["proposed"]), 1)
        self.assertEqual(rep["revise"]["proposed"][0]["supersedes"], sid_b)
        self.assertEqual(rep["revise"]["targets"], [sid_b])
        # ③：C 零采纳退役、D 保护、B 提案在场避让、A 已归档不在目标面
        self.assertEqual([r["id"] for r in rep["retire"]["retired"]],
                         [sid_c])
        self.assertEqual([p["id"] for p in rep["retire"]["protected"]],
                         [sid_d])
        self.assertEqual([s["id"] for s in rep["retire"]["skipped"]],
                         [sid_b])
        # 盘面终态
        self.assertEqual(skills.load_skill(self.root, sid_a)["status"],
                         "retired")
        self.assertEqual(skills.load_skill(self.root, sid_b)["status"],
                         "approved")
        self.assertFalse((skills.skill_dir(self.root)
                          / (sid_c + ".md")).exists())
        self.assertTrue((skill_refresh.evicted_dir(self.root)
                         / (sid_c + ".md")).is_file())
        self.assertEqual(skills.load_skill(self.root, sid_d)["status"],
                         "approved")
        # 账面终态：1 SUPERSEDE + 1 retire 行 + 0 假边
        self.assertEqual(len(self._rows("gate1", "SUPERSEDE", sid_a)), 1)
        self.assertEqual(len(self._rows("gate4", "archive", sid_c,
                                        prefix="skill-retire")), 1)
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM rel").fetchone()[0], 0)

    def test_stale_face_and_empty_conn(self):
        """stale 面消费投影（不重算）：conn None/空账 → []；种子后收敛。"""
        self.assertEqual(skill_refresh.stale_skills(None), [])
        self.assertEqual(skill_refresh.stale_skills(self.conn), [])
        sid = self._approved()
        self._stale(sid)
        self.assertEqual(skill_refresh.stale_skills(self.conn), [sid])


if __name__ == "__main__":
    unittest.main(verbosity=2)
