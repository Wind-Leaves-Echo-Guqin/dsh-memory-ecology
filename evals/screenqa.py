#!/usr/bin/env python3
"""evals.screenqa —— ㊳ 屏幕活动/视觉记忆 · 触发门控 + 取证问答 eval
（M7-G3-2；蓝图 §4㊳ 行 821-845 / 上限表·㊳；registry ㊳ 命令 =
``python tools/eval.py --suite screenqa``；机制层 src/memory_ecology/
screenforensics.py）。

验收口径（挂上限表 ㊳ 判据，上一轮反馈钉定；速率轴
``bench attachment_retention@20k`` 由 G3-1 target 出数、组级闸门判——不在
本套件判据内）：

    触发精度 ≥95% ∧ 漏触发 ≤10%（冻结回放语料）+ evals/screenqa ≥75%
    + opt-in 默认关断言 + V3 例外断言（附件删/账本 tombstone 在）。

**冻结回放语料（本文件字面量表，dataset sha256 对这份字节负责）**：

  · **触发轴**：``REPLAY`` 冻结事件流——每行 = 宿主 hook 投影 ``ev`` +
    语义标签 ``label``（真值来自场景叙事的构造语义：「断言崩了该截」
    「grep 空结果不该截」，非随机、非按机制实现细节反推）。判别力锚在三
    组**硬负例**上：benign 失败（empty-result/expected-check——"任何
    ok=False 都截"的朴素门在本语料上精确率 ~0.53 必翻车，语料判别力随行
    自证）、里程碑线下 0.01（0.79 vs 0.80 的门限语义）、登记外失败类别
    （fail-closed 不截）。naive 门对照只作语料判别力自证（corpus_
    discrimination），不作机制判据。
  · **问答轴**：``FRAMES``/``QUESTIONS`` 冻结 UI 失败屏 fixture（OCR 文本
    直接入册——UI 文本对 OCR 友好，蓝图质量轴同注；真 OCR 引擎是宿主 hook
    职责，机制层收文本，如实登记）。问答走机制层 ``search_frames``（caption
    +OCR 词面检索，retrieve 单源打分器），判据 = top-1 命中 gold 帧 ∧ 金句
    被 OCR 文本覆盖（harness_judge.covered，全仓同一判据原语）。

**机制断言（criteria 机制行，与两轴同账）**：opt-in 默认关（新根零状态
文件=关、截获拒、disable 后再拒）；roundtrip（字节进字节出 sha256 对账 +
同帧重放幂等零新行）；连续截获成序列（收口窗内并入/超窗新序列/帧数对账）；
V3 例外（过期帧附件二进制删 + 行内 OCR/caption 派生文本同清 + 门④ archive
tombstone 每帧一行永留 + sys prune 汇总行 + 防篡改链 verify_chain 绿 +
重复清理幂等零新 tombstone）；记忆内容红线（memories/ 文件数全程不变）；
清理后过期帧不可再检索（派生文本已清，索引不留残影）。

红线（同 evals/instinct）：既有 .eco 根拒绝；commit fail-fast；receipts
契约单源 evals/schema.json，不过校验不落地；回执轮换 RECEIPTS_KEEP。
**limit 不消费**：冻结语料全量跑，无切片语义——limit 非 None 显式
ValueError（不假装修剪）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    ledger, root as rootmod, screenforensics, similarity)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/instinct.py 同款）：dev 直跑时宿主
# MEMORY_ECOLOGY_* 旗标会把检索带位拖出实测标定档。run() 启动即摘。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "screenqa-trigger-qa-v4/1"
DATASET_VERSION = "screenqa-replay/1"     # 冻结回放语料版本（字面量表，见下）
TH_PRECISION = 0.95                       # 触发精度下限（上限表·㊳ 冻结值）
TH_MISS = 0.10                            # 漏触发率上限（同上）
TH_QA = 0.75                              # 取证问答准确率下限（同上）
TH_HIT1 = 0.95                            # 质量轴 hit@1 下限（蓝图㊳「hit@1
                                          # ≥0.95」；评审必改⑨——此前并入
                                          # qa 准确率无独立门，与 ⑫ 侧
                                          # caption_hit1_pass 的独立门不对称）

# 冻结"当前时刻"（保留期分野基准：11-10 老帧 ≥7 天被清、11-20/11-23 帧保留
# ——字面量，时间全账可复算）。
NOW_FIXED = "2026-11-23T12:00:00"

# ── 触发轴：冻结回放事件流（label=真值；naive 门对照只证语料判别力）────
#
# ev 投影 = 宿主 hook 供的字段（command/poignancy/ok/error_class，缺字段=
# 无该信号）。label 是场景叙事的构造真值：真失败现场该截、benign 失败/
# 里程碑线下/登记外类别/纯噪声不该截。

REPLAY = [
    # A 组：任务执行期真失败（error_class 登记面内 → 截）
    {"ev": {"op": "pytest tests/", "ok": False, "error_class": "exception"},
     "label": 1, "note": "测试断言崩——失败现场该留帧"},
    {"ev": {"op": "npm run build", "ok": False, "error_class": "crash"},
     "label": 1, "note": "构建进程崩"},
    {"ev": {"op": "git push", "ok": False, "error_class": "auth"},
     "label": 1, "note": "推送凭据失败"},
    {"ev": {"op": "curl api", "ok": False, "error_class": "timeout"},
     "label": 1, "note": "接口超时"},
    {"ev": {"op": "eslint src/", "ok": False, "error_class": "assert"},
     "label": 1, "note": "风格检查断言"},
    {"ev": {"op": "docker up", "ok": False, "error_class": "exception"},
     "label": 1, "note": "容器拉起异常"},
    {"ev": {"op": "deploy", "ok": False, "error_class": "crash"},
     "label": 1, "note": "部署进程崩"},
    {"ev": {"op": "db migrate", "ok": False, "error_class": "timeout"},
     "label": 1, "note": "迁移超时"},
    # B 组：benign 失败（登记外/预期内 → 不截——朴素门的翻车面）
    {"ev": {"op": "grep pattern", "ok": False, "error_class": "empty-result"},
     "label": 0, "note": "grep 空结果是查询语义，不是失败现场"},
    {"ev": {"op": "ls probe", "ok": False, "error_class": "expected-check"},
     "label": 0, "note": "探测文件缺席属预期分支"},
    {"ev": {"op": "pip index", "ok": False, "error_class": "empty-result"},
     "label": 0, "note": "包查询空结果"},
    {"ev": {"op": "test -f", "ok": False, "error_class": "expected-check"},
     "label": 0, "note": "存在性测试为假=预期"},
    {"ev": {"op": "lint", "ok": False, "error_class": "warning"},
     "label": 0, "note": "warning 不进登记失败类别（fail-closed 不截）"},
    {"ev": {"op": "probe", "ok": False},
     "label": 0, "note": "空 error_class=宿主未登记，不猜（fail-closed）"},
    {"ev": {"op": "suite run", "ok": False, "error_class": "skipped"},
     "label": 0, "note": "登记外语义（skipped）不截"},
    {"ev": {"op": "api probe", "ok": False, "error_class": "empty-result"},
     "label": 0, "note": "探针空结果"},
    # C 组：poignancy 里程碑轴（≥保护下限线 = 里程碑）
    {"ev": {"op": "release", "ok": True, "poignancy": 0.92},
     "label": 1, "note": "高显著性里程碑"},
    {"ev": {"op": "milestone", "ok": True, "poignancy": 0.80},
     "label": 1, "note": "恰在保护下限线上（≥ 判）"},
    {"ev": {"op": "milestone", "ok": True, "poignancy": "0.85"},
     "label": 1, "note": "字符串数值归一（clamp01 收）"},
    {"ev": {"op": "chore", "ok": True, "poignancy": 0.79},
     "label": 0, "note": "线下 0.01——门限语义的近边界负例"},
    {"ev": {"op": "chore", "ok": True, "poignancy": 0.40},
     "label": 0, "note": "低显著性日常"},
    {"ev": {"op": "chore", "ok": True, "poignancy": "high"},
     "label": 0, "note": "非数值=无信号，不猜"},
    # D 组：显式命令（冻结词表，大小写归一）
    {"ev": {"command": "screen-capture"}, "label": 1, "note": "显式命令（连字符）"},
    {"ev": {"command": "SCREEN_CAPTURE"}, "label": 1, "note": "大小写归一"},
    {"ev": {"command": "截屏取证"}, "label": 1, "note": "中文词表成员"},
    # E 组：噪声与形态面（全不截）
    {"ev": {"op": "read_file", "ok": True}, "label": 0, "note": "成功工具事件"},
    {"ev": {"op": "git status", "ok": True}, "label": 0, "note": "只读命令"},
    {"ev": {"op": "pytest tests/", "ok": True},
     "label": 0, "note": "同名 op 成功——判据是失败归类不是 op 词面"},
    {"ev": {"ok": True}, "label": 0, "note": "空信号事件"},
    {"ev": {}, "label": 0, "note": "空投影"},
    {"ev": "malformed", "label": 0, "note": "非 dict 形态噪声"},
    {"ev": None, "label": 0, "note": "None 形态噪声"},
    # 优先级互证：失败与低显著性并存——失败归类优先，仍截
    {"ev": {"op": "deploy", "ok": False, "error_class": "exception",
            "poignancy": 0.2},
     "label": 1, "note": "失败归类优先于低显著性（一事件一标签）"},
]

# ── 问答轴：冻结 UI 失败屏 fixture（OCR 文本入册）+ 冻结问题集 ─────────
#
# FRAMES：三会话（task-login=11-20 保留 / task-db=11-23 保留 /
# task-refactor=11-10 老帧——保留期清理的被清对象）。
# QUESTIONS：gold 帧键 + 金句（OCR 原文行——covered 判据用）。

FRAMES = [
    {"key": "login-open", "sid": "task-login", "ts": "2026-11-20T10:00:00",
     "trigger": "explicit", "ocr": "Task Runner — login flow\npytest tests/test_auth.py -q\n3 collected"},
    {"key": "login-fail", "sid": "task-login", "ts": "2026-11-20T10:00:30",
     "trigger": "tool-failure",
     "ocr": "FAILED tests/test_auth.py::test_login - AssertionError\n"
            "expected 200 got 500\nresponse body: {\"error\": \"login rejected\"}"},
    {"key": "login-trace", "sid": "task-login", "ts": "2026-11-20T10:01:10",
     "trigger": "tool-failure",
     "ocr": "assert resp.status_code == 200\nwhere resp = post('/api/login')"},
    {"key": "db-refused", "sid": "task-db", "ts": "2026-11-23T09:00:00",
     "trigger": "tool-failure",
     "ocr": "postgres: psql error connection refused to server at 127.0.0.1 "
            "port 5432\noperation timed out"},
    {"key": "web-build", "sid": "task-db", "ts": "2026-11-23T09:00:30",
     "trigger": "tool-failure",
     "ocr": "npm ERR! build failed\nModule not found: Error: Can't resolve "
            "./auth/session"},
    {"key": "deploy-green", "sid": "task-db", "ts": "2026-11-23T09:05:00",
     "trigger": "poignancy-milestone",
     "ocr": "Release checklist — all green\ndeploy pipeline passed 12/12"},
    {"key": "push-auth", "sid": "task-db", "ts": "2026-11-23T09:05:30",
     "trigger": "tool-failure",
     "ocr": "git push rejected\nAuthentication failed for "
            "https://git.example.com/repo.git"},
    {"key": "api-timeout", "sid": "task-db", "ts": "2026-11-23T09:06:00",
     "trigger": "tool-failure",
     "ocr": "curl: (28) Operation timed out after 30000 ms\n"
            "https://api.example.com/v1/orders"},
    {"key": "port-clash", "sid": "task-refactor", "ts": "2026-11-10T08:00:00",
     "trigger": "explicit",
     "ocr": "Docker daemon error\nError response from daemon: driver failed "
            "programming external connectivity: port already allocated"},
    {"key": "lint-assert", "sid": "task-refactor", "ts": "2026-11-10T08:00:30",
     "trigger": "tool-failure",
     "ocr": "eslint no-unused-vars\n'x' is defined but never used"},
]

QUESTIONS = [
    {"qid": "q1", "q": "test_login 登录测试失败时屏幕上是什么？",
     "gold": "login-fail", "gold_line": "expected 200 got 500"},
    {"qid": "q2", "q": "postgres 数据库连接失败时屏幕上是什么？",
     "gold": "db-refused", "gold_line": "connection refused to server at 127.0.0.1"},
    {"qid": "q3", "q": "npm build 前端构建失败时屏幕上是什么？",
     "gold": "web-build", "gold_line": "Module not found: Can't resolve ./auth/session"},
    {"qid": "q4", "q": "git push 推送被拒时屏幕上是什么？",
     "gold": "push-auth", "gold_line": "Authentication failed for https://git.example.com"},
    {"qid": "q5", "q": "curl orders 接口超时的时候屏幕上是什么？",
     "gold": "api-timeout", "gold_line": "Operation timed out after 30000 ms"},
    {"qid": "q6", "q": "release 部署流水线通过的屏幕上是什么？",
     "gold": "deploy-green", "gold_line": "deploy pipeline passed 12/12"},
    {"qid": "q7", "q": "docker port 端口冲突时屏幕上是什么？",
     "gold": "port-clash", "gold_line": "port already allocated"},
    {"qid": "q8", "q": "eslint unused 风格检查报了什么错？",
     "gold": "lint-assert", "gold_line": "'x' is defined but never used"},
]


def _dataset_sha() -> str:
    """数据集指纹：字面量表的规范 JSON sha256（跨机器逐字节稳定）。"""
    blob = json.dumps({"replay": REPLAY, "frames": FRAMES,
                       "questions": QUESTIONS, "now_fixed": NOW_FIXED,
                       "thresholds": {"precision": TH_PRECISION,
                                      "miss": TH_MISS, "qa": TH_QA,
                                      "hit1": TH_HIT1},
                       "criteria_version": CRITERIA_VERSION},
                      sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _naive_precision() -> float | None:
    """语料判别力自证：朴素门（任何 ok=False 都截）在本语料上的精确率——
    低于线 = 语料对"滥截"有判别力（benign 失败不是摆设），对照不作机制判据。"""
    tp = fp = 0
    for row in REPLAY:
        naive = row["ev"].get("ok") is False if isinstance(row["ev"], dict) else False
        if not naive:
            continue
        if row["label"] == 1:
            tp += 1
        else:
            fp += 1
    return tp / (tp + fp) if (tp + fp) else None


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊳ 触发门控 + 取证问答 eval 的编程入口（分发契约同 evals.instinct.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/capture/清理是就地
      写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-screenqa-<stamp>.json）。
    - ``limit``：**不消费**（冻结语料全量跑，无切片语义）——非 None 显式
      ValueError，不假装修剪。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/capture/"
                           "清理（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件冻结语料全量跑，无 limit 切片语义；"
                         "正式口径恒跑全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    # ── 1) 触发轴：冻结回放语料过门（纯决策面，零写零读）──────────────
    tp = fp = fn = tn = 0
    misses = []
    for row in REPLAY:
        got = screenforensics.gate(row["ev"])
        pred = bool(got["capture"])
        if pred and row["label"] == 1:
            tp += 1
        elif pred:
            fp += 1
        elif row["label"] == 1:
            fn += 1
            misses.append(row["note"])
        else:
            tn += 1
    precision = tp / (tp + fp) if (tp + fp) else None
    miss_rate = fn / (tp + fn) if (tp + fn) else None

    # ── 2) 默认关断言（新根零状态文件=关；截获拒）────────────────────
    main_root = rootmod.init_root(root / "main")
    st_fresh = screenforensics.enabled(main_root)
    state_absent = not (screenforensics.screens_dir(main_root)
                        / "state.json").is_file()
    ref_disabled = screenforensics.capture(main_root, "s0", "explicit", b"gate")
    default_off_pass = (st_fresh.get("enabled") is False and state_absent
                        and not ref_disabled.get("ok")
                        and ref_disabled.get("reason") == "disabled")

    # ── 3) opt-in 后截获：问答轴 + roundtrip + 序列断言 ──────────────
    en = screenforensics.enable(main_root, note="screenqa eval opt-in")
    fid_of: dict[str, str] = {}
    capture_rows = []
    for f in FRAMES:
        data = ("PNGFIX:%s" % f["key"]).encode("utf-8")
        r = screenforensics.capture(main_root, f["sid"], f["trigger"], data,
                                    ocr=f["ocr"], now=f["ts"])
        if not r.get("ok"):
            raise RuntimeError("截获失败 %s：%s" % (f["key"], r))
        fid_of[f["key"]] = r["fid"]
        capture_rows.append({**f, **r})
    conn = main_root.connect()
    try:
        # roundtrip：字节进字节出 + sha256 对账 + 同帧重放幂等零新行
        f0 = FRAMES[0]
        data0 = ("PNGFIX:%s" % f0["key"]).encode("utf-8")
        rt_bytes = screenforensics.read_frame(main_root, fid_of[f0["key"]])
        replay = screenforensics.capture(main_root, f0["sid"], f0["trigger"],
                                         data0, ocr=f0["ocr"], now=f0["ts"])
        n_frames_before = len(screenforensics.frames(conn))
        roundtrip_pass = (rt_bytes == data0
                          and replay.get("duplicate") is True
                          and replay["fid"] == fid_of[f0["key"]]
                          and replay["sha256"] == hashlib.sha256(data0).hexdigest())
        n_frames_after = len(screenforensics.frames(conn))
        roundtrip_pass = roundtrip_pass and n_frames_after == n_frames_before
        # 序列断言：收口窗内并入同序列；超 SEQUENCE_GAP_SECONDS 新序列；
        # 序列帧数对账（task-login 1 序列 3 帧 / task-db 2 序列 3+2 帧 /
        # task-refactor 1 序列 2 帧）。
        seqs = {}
        for row in conn.execute("SELECT seq, session, frames FROM "
                                "screen_sequence ORDER BY seq"):
            seqs.setdefault(row[1], []).append((row[0], row[2]))
        login_one = (len(seqs.get("task-login", [])) == 1
                     and seqs["task-login"][0][1] == 3)
        db_two = (len(seqs.get("task-db", [])) == 2
                  and sorted(x[1] for x in seqs["task-db"]) == [2, 3])
        refactor_one = (len(seqs.get("task-refactor", [])) == 1
                        and seqs["task-refactor"][0][1] == 2)
        sequence_pass = login_one and db_two and refactor_one
        seq_total = sum(len(v) for v in seqs.values())
    finally:
        conn.close()

    # 问答轴：top-1 命中 gold 帧 ∧ 金句被该帧 OCR 文本覆盖（全仓判据原语）
    qa_rows = []
    for q in QUESTIONS:
        hits = screenforensics.search_frames(main_root, q["q"], limit=5)
        top = hits[0] if hits else None
        hit1 = bool(top) and top["fid"] == fid_of[q["gold"]]
        covered = bool(top) and harness_judge.covered(q["gold_line"],
                                                      top["ocr"])
        qa_rows.append({"qid": q["qid"], "hit1": hit1, "covered": covered,
                        "pass": hit1 and covered})
    qa_hit1 = sum(1 for r in qa_rows if r["hit1"]) / len(qa_rows)
    qa_acc = sum(1 for r in qa_rows if r["pass"]) / len(qa_rows)

    # disable 后再拒（opt-in 开关是显式状态，不是一次性门禁）
    screenforensics.disable(main_root)
    ref_after_disable = screenforensics.capture(main_root, "s0", "explicit",
                                                b"gate2")
    disable_pass = (screenforensics.enabled(main_root)["enabled"] is False
                    and not ref_after_disable.get("ok"))
    screenforensics.enable(main_root, note="screenqa 续跑（清理轴前复开）")

    # ── 4) V3 例外：保留期清理（附件删/派生文本清/tombstone 永留）─────
    memories_files = sorted((main_root.path / "memories" / "detail").glob("*.md"))
    old_keys = [f["key"] for f in FRAMES
                if f["ts"] < "2026-11-16"]          # 距 NOW_FIXED ≥7 天的老帧
    conn = main_root.connect()
    try:
        cl = screenforensics.cleanup(main_root, now=NOW_FIXED, conn=conn)
        conn.commit()
        rows = {r["fid"]: r for r in screenforensics.frames(conn)}
        old_gone = all(screenforensics.read_frame(main_root, fid_of[k]) is None
                       for k in old_keys)
        fresh_intact = all(
            screenforensics.read_frame(main_root, fid_of[k])
            == ("PNGFIX:%s" % k).encode("utf-8")
            for k in fid_of if k not in old_keys)
        purged_rows = [r for r in rows.values() if r["purged_at"]]
        content_cleared = all(r["ocr"] == "" and r["caption"] == ""
                              for r in purged_rows)
        n_tomb1 = int(conn.execute(
            "SELECT COUNT(*) FROM ledger_events WHERE gate='gate4' "
            "AND action='archive'").fetchone()[0] or 0)
        chain = ledger.verify_chain(conn)
        # 幂等：重复清理零新清理零新 tombstone；tombstone 永留（行数不变）
        cl2 = screenforensics.cleanup(main_root, now=NOW_FIXED, conn=conn)
        conn.commit()
        n_tomb2 = int(conn.execute(
            "SELECT COUNT(*) FROM ledger_events WHERE gate='gate4' "
            "AND action='archive'").fetchone()[0] or 0)
        memories_after = sorted(
            (main_root.path / "memories" / "detail").glob("*.md"))
    finally:
        conn.close()
    v3_pass = (cl.get("ok") and cl["purged"] == len(old_keys)
               and old_gone and fresh_intact and content_cleared
               and len(purged_rows) == len(old_keys)
               and chain.get("ok") and cl2["purged"] == 0
               and n_tomb2 == n_tomb1 == len(old_keys)
               and [p.name for p in memories_after]
               == [p.name for p in memories_files])
    # 清理后过期帧不可再检索（派生文本已清，索引不留残影）
    stale_hits = screenforensics.search_frames(main_root, "docker port 端口")
    purge_no_index_pass = all(h["fid"] != fid_of["port-clash"]
                              for h in stale_hits)

    # ── 判据（挂上限表 ㊳：精度/漏触发/问答/hit@1/默认关/V3 例外）────────
    naive = _naive_precision()
    criteria = {
        "version": CRITERIA_VERSION,
        "trigger_precision": None if precision is None else round(precision, 4),
        "trigger_precision_threshold": TH_PRECISION,
        "trigger_precision_pass": precision is not None and precision >= TH_PRECISION,
        "trigger_miss_rate": None if miss_rate is None else round(miss_rate, 4),
        "trigger_miss_threshold": TH_MISS,
        "trigger_miss_pass": miss_rate is not None and miss_rate <= TH_MISS,
        "corpus_discrimination": None if naive is None else round(naive, 4),
        "corpus_discrimination_pass": naive is not None and naive < TH_PRECISION,
        "qa_accuracy": round(qa_acc, 4),
        "qa_accuracy_threshold": TH_QA,
        "qa_accuracy_pass": qa_acc >= TH_QA,
        "hit_at_1": round(qa_hit1, 4),
        "hit_at_1_threshold": TH_HIT1,
        "hit_at_1_pass": qa_hit1 >= TH_HIT1,
        "default_off_pass": default_off_pass,
        "disable_pass": disable_pass,
        "roundtrip_pass": roundtrip_pass,
        "sequence_pass": sequence_pass,
        "v3_attachment_deleted_pass": v3_pass,
        "purge_no_index_pass": purge_no_index_pass,
        "internal_caliber": {
            "account": "冻结回放语料（本文件字面量 REPLAY/FRAMES/QUESTIONS，"
                       "label=场景叙事构造真值）——dataset_placeholder=true "
                       "如实带标",
            "discrimination": "naive 门（任何 ok=False 都截）在本语料上精确率 "
                              "%s <%.2f——benign 失败硬负例不是摆设，语料不送分"
                              % ("%.4f" % naive if naive is not None else "-",
                                 TH_PRECISION),
            "rate_axis": "规模轴（20k 帧 ingest/清理/检索速率）由 G3-1 "
                         "bench attachment_retention@20k 出数，组级闸门判——"
                         "不在本套件判据内",
            "upgrade_path": "蓝图㊳ 等级 C（公开 screen-QA fixture 接入→B）"
                            "——真 OCR 引擎/真屏语料接入前超越主张挂起",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "㊳ 屏幕活动/视觉记忆口径（M7-G3-2，%s；冻结回放语料 %s dataset_sha=%s）："
        "机制层 src/memory_ecology/screenforensics.py——触发门控（三触发器显式"
        "枚举 tool-failure/poignancy-milestone/explicit，登记外 fail-closed 不截，"
        "优先级 explicit>poignancy>tool-failure）+ opt-in 默认关（.eco/screens/"
        "state.json 缺席=关，隐私治理）+ attachment 通道（OCR 宿主 hook 供/"
        "caption 入索引，retrieve 单源词面尺）+ 序列收口（%ds 窗内连续留帧成"
        "序列）+ V3 例外保留期清理（%d 天：附件二进制删/派生文本同清/门④ "
        "archive tombstone 每帧一行永留 + sys prune 汇总 + 哈希链在账）。"
        "判据：触发精度 ≥%.2f ∧ 漏触发 ≤%.2f（冻结回放语料 %d 行，硬负例判别力"
        "自证 naive 门精确率 %s）；screenqa ≥%.2f ∧ hit@1 ≥%.2f（%d 题，top-1 "
        "命中 ∧ 金句 covered）；默认关断言；V3 例外断言（附件删/账本 tombstone "
        "在/记忆红线不动）。规模轴速率由 G3-1 bench attachment_retention@20k "
        "出数（组级闸门判）。limit 不消费（无切片语义）。"
        % (CRITERIA_VERSION, DATASET_VERSION, _dataset_sha()[:12],
           screenforensics.SEQUENCE_GAP_SECONDS, screenforensics.RETENTION_DAYS,
           TH_PRECISION, TH_MISS, len(REPLAY),
           "%.4f" % naive if naive is not None else "-",
           TH_QA, TH_HIT1, len(QUESTIONS)))

    record = harness_judge.base_record(
        suite="screenqa", dataset="screenqa-replay",
        dataset_version=DATASET_VERSION, dataset_sha=_dataset_sha(),
        mode="screenqa:%s" % similarity.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结合成语料（合成替身）口径
    record["metrics"] = {
        "trigger_precision": criteria["trigger_precision"],
        "trigger_miss_rate": criteria["trigger_miss_rate"],
        "qa_accuracy": criteria["qa_accuracy"],
        "qa_hit_at_1": round(qa_hit1, 4),
        "replay_tp": tp, "replay_fp": fp, "replay_fn": fn, "replay_tn": tn,
        "frames_captured": len(capture_rows),
        "sequences": seq_total,
    }
    record["criteria"] = criteria
    record["replay"] = {
        "events": len(REPLAY),
        "positives": tp + fn, "negatives": fp + tn,
        "misses": misses,
        "naive_gate_precision": criteria["corpus_discrimination"],
    }
    record["qa"] = [{"qid": r["qid"], "hit1": r["hit1"], "covered": r["covered"],
                     "pass": r["pass"]} for r in qa_rows]
    record["v3"] = {
        "purged": cl["purged"], "purged_expected": len(old_keys),
        "old_keys": old_keys,
        "tombstones_gate4_archive": n_tomb1,
        "tombstones_after_replay": n_tomb2,
        "verify_chain_ok": chain.get("ok"),
        "idempotent_second_pass": cl2["purged"],
        "memories_untouched": [p.name for p in memories_after]
                              == [p.name for p in memories_files],
        # 老帧内容查询的残余命中（应不含已清理帧——fid 逐一比对 purge_no_index_pass）
        "stale_query_hits": [h["fid"] for h in stale_hits],
    }
    record["mechanism"] = {
        "default_off_pass": default_off_pass,
        "disable_pass": disable_pass,
        "roundtrip_pass": roundtrip_pass,
        "sequence_pass": sequence_pass,
        "sequence_shape": {"task-login": login_one, "task-db": db_two,
                           "task-refactor": refactor_one},
        "frames_before_vs_after_replay": [n_frames_before, n_frames_after],
        "frames_total": len(FRAMES),
        "retention_days": screenforensics.RETENTION_DAYS,
    }
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "screenqa")
    return {**record, "receipts_path": str(out)}


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:208-225 / evals/instinct.py 同款口径——tools 非 package、
    跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；排序按
    mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/screenqa.py）
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-screenqa-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        c = rec["criteria"]
        print("trigger precision=%s miss=%s naive=%s | qa=%s hit@1=%s"
              % (c["trigger_precision"], c["trigger_miss_rate"],
                 c["corpus_discrimination"], c["qa_accuracy"],
                 rec["metrics"]["qa_hit_at_1"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
