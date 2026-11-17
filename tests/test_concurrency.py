#!/usr/bin/env python3
"""多进程并发一致性验证（C1：唯一写者 / 只追加的硬证据）。

场景：
  1. 8 个进程**各自独立启动**（真进程，不是线程），并发投候选，每进程 5 条互不相同；
  2. 4 个进程并发跑门①（整合）；
  3. 断言：无丢写、无重复条目、候选文件逐行可解析、并发整合全部成功；
  4. 再跑一次整合 → 新增 0（幂等）；
  5. 备份文件名不冲突（同一秒连写多次不会同名覆盖）；
  6. 写探针不互相踩（pid 唯一）；
  7. 合并包（蓝图 ⑨ · M3-G2-2）：单事务两段式合并挂 sync_writes 屏障——
     崩溃注入（真进程 os._exit）无半合并态 + 跨批幂等（pytest 入口
     test_merge_pack_*，-k merge 可单独跑；脚本 main 场景[6] 同跑）；
  8. 路径锁（蓝图 ⑰ · M4-G2-2）：proclock EXACT/TREE 作用域泛化——锁作用
     域矩阵逐格断言 + 崩溃回收（真进程 kill 注入 + stale lease 清理，
     pytest 入口 test_path_lock_*，-k lock 可单独跑；脚本 main 场景[6]
     同跑——评审必改：pytest-only 用例对脚本门不存在，S33 同款重犯）。

**为什么必须是真进程**：线程共享 GIL 与文件描述符，测不出
"探针名固定 → 后到的进程被判成只读" 与 "临时名固定 → 写出半个文件" 这两类真实缺陷。

运行：python tests/test_concurrency.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
PY = sys.executable

WORKERS = 8
PER_WORKER = 5
MERGERS = 4

WORKER_CODE = r"""
import sys
sys.path.insert(0, sys.argv[1])
from memory_ecology.cli import main
root, wid, n = sys.argv[2], sys.argv[3], int(sys.argv[4])
ok = 0
for j in range(n):
    rc = main(['--root', root, 'deposit', '--session', 'w' + wid,
               '--text', '并发条目 w%s-%d：内容唯一的并发写入验证' % (wid, j),
               '--kind', 'semantic'])
    if rc == 0:
        ok += 1
print(ok)
"""

MERGER_CODE = r"""
import sys
sys.path.insert(0, sys.argv[1])
from memory_ecology.cli import main
print(main(['--root', sys.argv[2], 'gate', '1']))
"""


def env() -> dict:
    e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
         "PYTHONPATH": str(SRC)}
    e.pop("MEMORY_ECOLOGY_ROOT", None)
    return e


def cli(root: str, args: list[str]) -> dict:
    r = subprocess.run([PY, "-m", "memory_ecology", "--root", root, *args],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180, env=env())
    lines = (r.stdout or "").strip().splitlines()
    for line in reversed(lines):
        try:
            return json.loads(line)
        except ValueError:
            continue
    raise AssertionError("无 JSON 输出：%s / %s" % (args, (r.stderr or "")[:300]))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="eco-conc-"))
    root = str(tmp / "root")
    fails: list[str] = []

    def check(cond: bool, msg: str) -> None:
        print(("  ✓ " if cond else "  ✗ ") + msg)
        if not cond:
            fails.append(msg)

    try:
        init = cli(root, ["init"])
        assert init["ok"], init

        # ── 1) 并发投递（真进程）──
        print("\n[1] %d 进程 × %d 条并发投递" % (WORKERS, PER_WORKER))
        procs = []
        for w in range(WORKERS):
            procs.append(subprocess.Popen(
                [PY, "-c", WORKER_CODE, str(SRC), root, str(w), str(PER_WORKER)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                encoding="utf-8", errors="replace", env=env()))
        ok_counts = []
        for p in procs:
            out, err = p.communicate(timeout=300)
            try:
                ok_counts.append(int((out or "0").strip().splitlines()[-1]))
            except (ValueError, IndexError):
                ok_counts.append(0)
                print("    进程输出异常：%s / %s" % ((out or "")[-200:], (err or "")[-300:]))
        deposited = sum(ok_counts)
        expect = WORKERS * PER_WORKER
        check(deposited == expect, "投递 %d/%d 条（丢写即并发不安全）" % (deposited, expect))

        # 候选文件逐行可解析（并发写出半个行会在这里暴露）
        bad = 0
        pend = Path(root) / "memories" / "pending"
        for f in pend.rglob("*.md"):
            if not f.name.endswith(".md") or f.name.endswith(".done.md"):
                continue
            for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.strip() and not ln.strip().startswith("- ["):
                    bad += 1
        check(bad == 0, "候选文件逐行可解析（坏行 %d）" % bad)

        # ── 2) 并发整合 ──
        print("\n[2] %d 进程并发跑门①" % MERGERS)
        procs = [subprocess.Popen([PY, "-c", MERGER_CODE, str(SRC), root],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", errors="replace",
                                  env=env())
                 for _ in range(MERGERS)]
        codes = []
        for p in procs:
            out, err = p.communicate(timeout=600)
            codes.append(p.returncode)
            if p.returncode != 0:
                print("    失败进程 rc=%s out=%s err=%s"
                      % (p.returncode, (out or "")[-200:], (err or "")[-400:]))
        check(all(c == 0 for c in codes), "并发整合全部成功（退出码 %s）" % codes)

        st = cli(root, ["stats"])
        check(st["detail"] == expect, "条目数 = %d（期望 %d）" % (st["detail"], expect))

        cat = cli(root, ["catalog", "--limit", "999", "--max-chars", "0"])
        ids = [i["id"] for i in cat["items"]]
        check(cat["total"] == expect, "目录 total = %d" % cat["total"])
        check(len(set(ids)) == expect, "无重复 id（%d/%d）" % (len(set(ids)), expect))

        # ── 3) 幂等 ──
        print("\n[3] 幂等复跑")
        again = cli(root, ["gate", "1"])
        check(again["new"] == 0, "第二次整合新增 = %d（应 0）" % again["new"])

        # ── 4) 备份文件名不冲突 ──
        print("\n[4] 同秒连写 → 备份不覆盖")
        mem = Path(root) / "memories" / "MEMORY.md"
        mem.write_text("初始内容\n", encoding="utf-8")
        from importlib import import_module
        sys.path.insert(0, str(SRC))
        pk = import_module("memory_ecology.paths")
        made = []
        for i in range(6):
            mem.write_text("v%d\n" % i, encoding="utf-8")
            b = pk.backup_before_write(mem, tag="并发前", keep=0)
            if b:
                made.append(b)
        uniq = {b.name for b in made}
        check(len(made) == 6, "6 次写应各产生一个备份文件（实得 %d 个，0 = 备份功能整体失效）" % len(made))
        check(len(uniq) == len(made),
              "6 次连续备份产生 %d 个不同文件（同名覆盖 = 只剩一份）" % len(uniq))

        # ── 5) 写探针不互相踩 ──
        print("\n[5] 写探针 pid 唯一")
        probe_dir = Path(root) / ".eco"
        results = []
        # S34 修正：原来自己写探针再断言自己写的存在（恒真）。改为调用
        # paths.probe_writable 真实现——探针失败/残留都会真红。
        ok_probe = pk.probe_writable(Path(root))
        check(ok_probe, "probe_writable 在可写根上应返回 True")
        left = list(probe_dir.glob(".write-probe*"))
        check(left == [], "探针已清理（残留 %d）" % len(left))

        # ── 6) pytest 侧用例随脚本门补跑 ──
        # S33 教训的反向：合并包（M3-G2-2）与路径锁（M4-G2-2）的验收用例
        # 只有 pytest 入口（tmp_path fixture），main() 原本只跑场景[1]-[5]——
        # `python tests/test_concurrency.py` 门里这些断言不存在（评审必改：
        # 路径锁矩阵+崩溃回收零命中）。这里自供 tmp_path 逐个调用同文件
        # 函数，脚本门与 pytest 门覆盖同一断言集。
        print("\n[6] pytest 侧用例（合并包 7 + 路径锁 2，tmp_path 自供）")
        pt_cases = [test_merge_pack_crash_injection_no_half_merge,
                    test_merge_pack_ledger_failure_full_rollback,
                    test_merge_pack_cross_batch_idempotent,
                    test_merge_pack_rejects_unsafe_name_and_replay,
                    test_merge_pack_unserializable_payload_contract,
                    test_merge_pack_drain_failure_errors_and_sentinel,
                    test_replay_merges_noop_without_stage_table,
                    test_path_lock_scope_matrix,
                    test_path_lock_crash_recovery_stale_lease_sweep]
        # 清单↔收集面对账（评审必改）：手抄元组漏了后来新增的 tmp_path 型
        # 测试函数 = S33 假绿原样重犯且门不报。pytest 收集面 = 本模块全部
        # test_* 函数（test_concurrency_suite 是本 main() 的 pytest 包装，
        # 不在场景面里）；两侧不等即红。
        import inspect
        collected = sorted(n for n, v in globals().items()
                           if n.startswith("test_") and inspect.isfunction(v)
                           and n != "test_concurrency_suite")
        check(sorted(f.__name__ for f in pt_cases) == collected,
              "场景[6] 清单与 pytest 收集面对账（%d/%d）"
              % (len(pt_cases), len(collected)))
        for fn in pt_cases:
            d = Path(tempfile.mkdtemp(prefix="eco-conc-pt-"))
            try:
                fn(d)
                check(True, "%s 通过" % fn.__name__)
            except AssertionError as exc:
                check(False, "%s：%s" % (fn.__name__, str(exc)[:200]))
            except Exception as exc:   # 非断言异常同样落账为红，不炸出 main
                check(False, "%s：%s: %s" % (fn.__name__,
                                             type(exc).__name__,
                                             str(exc)[:160]))
            finally:
                shutil.rmtree(d, ignore_errors=True)

        print()
        if fails:
            print("❌ 失败 %d 项：" % len(fails))
            for f in fails:
                print("   - " + f)
            return 1
        print("✅ 全部通过：并发只追加 + 幂等 + 备份唯一 + 探针隔离")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ── 合并包（蓝图 ⑨ · M3-G2-2）：单事务两段式合并，全回滚 ────────────────
#
# 验收口径（ask 原文）：崩溃注入无半合并态 + 跨批幂等——挂上限表 ⑨ 单事务轴
# 与 ⑰。原语 = store.merge_pack（段① 账本段单事务全回滚 / 段② 文件段原子写 +
# sync_writes 屏障 + 排空）与 store.replay_merges（重启对账收敛），机制依据见
# store.py「合并包」注释块。崩溃注入与上方 CRASH_WORKER 同一纪律（os._exit(67)
# 跳过 atexit 的 sync_writes 屏障——注入的是"崩溃"，不是"正常收尾"）。

# 崩溃注入 worker（**必须模块级**：Windows spawn / -c 起进程，局部闭包不可达）。
# argv: src, root, mode, ops_json —— mode:
#   committed  死在段① 提交后、文件段第一笔写之前（账已落、文件未并的窗口正中）；
#   mid        死在段② 文件中途：第 1 笔写完、其余未写（盘上中途态 + 意图账在场）。
MERGE_CRASH_WORKER = r"""
import os, sys, json
sys.path.insert(0, sys.argv[1])
from memory_ecology import store
from memory_ecology.root import Root
root, mode, ops = sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
conn = Root(root).connect()
if mode == "committed":
    def boom(path, data):
        os._exit(67)
    store.paths.write_atomic = boom
else:
    n = 0
    orig = store.paths.write_atomic

    def boom(path, data):
        global n
        n += 1
        if n > 1:
            os._exit(67)   # 第 1 笔已写、其余未写——段② 中途崩溃
        orig(path, data)

    store.paths.write_atomic = boom
store.merge_pack(conn, root, ops)
os._exit(0)   # 不可达：boom 在段② 内必然先触发
"""


def _merge_env() -> dict:
    e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
         "PYTHONPATH": str(SRC)}
    e.pop("MEMORY_ECOLOGY_ROOT", None)
    return e


def _merge_fixtures(tmp: Path) -> tuple[str, list, list[str]]:
    """一个已 init 的根 + 3 条全局 detail 条目（m-alpha / m-beta / m-gamma）
    → (root, 折叠包 ops, 初始文件文本)。包语义：beta/gamma 折叠并入 alpha
    （alpha 印证 +2、beta/gamma fate=merged status=archived），账行 gate1
    MERGE ×1 + SUPERSEDE ×2——与门① 同源合并分支 / 门④ merge_candidate 的
    裁决形态同构。"""
    from memory_ecology import paths, store
    from memory_ecology.root import Root
    root = str(tmp / "mroot")
    r = Root(root).open(create=True)
    assert not r.readonly, r.reason
    names = ("m-alpha", "m-beta", "m-gamma")
    for i, nm in enumerate(names):
        fm = {"id": "mem-20261116-%02d" % i, "type": "semantic",
              "status": "active", "fate": "retained", "scope": "global",
              "created": paths.now(), "first_seen": paths.today(),
              "last_seen": paths.today(), "last_verified": paths.today(),
              "occurrences": "1", "session_count": "1", "fp": "", "source": ""}
        r.write_item(nm, fm, "折叠并入验证条目 %s：内容唯一 %s" % (nm, "z" * 20))
    items = {it["name"]: it for it in r.items()}
    tgt = items["m-alpha"]
    fm = dict(tgt["fm"])
    fm["occurrences"] = str(int(fm.get("occurrences") or "1") + 2)
    fm["last_seen"] = fm["last_verified"] = paths.today()
    ops = [{"name": "m-alpha", "fm": fm, "body": tgt["body"],
            "logs": [("gate1", "MERGE", "m-alpha", "折叠 m-beta/m-gamma")]}]
    for nm in ("m-beta", "m-gamma"):
        it = items[nm]
        fm2 = dict(it["fm"])
        fm2.update({"fate": "merged", "status": "archived",
                    "superseded_by": "m-alpha",
                    "superseded_reason": "折叠 m-beta/m-gamma",
                    "superseded_at": paths.today(), "invalid_from": ""})
        ops.append({"name": nm, "fm": fm2, "body": it["body"],
                    "logs": [("gate1", "SUPERSEDE", nm, "by=m-alpha 折叠")]})
    initial = [_detail_text(root, nm) for nm in names]
    return root, ops, initial


def _detail_text(root: str, name: str) -> str:
    p = Path(root) / "memories" / "detail" / (name + ".md")
    return p.read_text(encoding="utf-8") if p.exists() else ""


def _merge_log_count(root: str, action: str) -> int:
    from memory_ecology.root import Root
    conn = Root(root).connect_ro()
    try:
        return int(conn.execute(
            "SELECT count(*) FROM ledger_events WHERE action=?",
            (action,)).fetchone()[0])
    finally:
        conn.close()


def _stage_count(root: str) -> int:
    from memory_ecology.root import Root
    conn = Root(root).connect_ro()
    try:
        return int(conn.execute(
            "SELECT count(*) FROM merge_stage").fetchone()[0])
    finally:
        conn.close()


def test_merge_pack_crash_injection_no_half_merge(tmp_path) -> None:
    """崩溃注入 → 重启对账 → 无半合并态（⑨ 证明口径，真进程 os._exit 注入）。

    committed：死在段① 提交后、文件段第一笔写之前——盘上文件必须原状
    （账先行 ≠ 半合并：意图账在场、文件零改动，重放收敛）；mid：死在段②
    文件中途——盘上短暂中途态由意图账兜底，重放后终态 = 完整合并态 golden。
    两种模式的收敛态都必须与"不崩溃直跑"逐字节一致，且账行恰一份。"""
    import subprocess
    from memory_ecology import paths, store
    from memory_ecology.root import Root

    for mode in ("committed", "mid"):
        tmp = tmp_path / mode
        tmp.mkdir()
        root, ops, initial = _merge_fixtures(tmp)
        # golden 必须与 store 同一规范化口径（fm 键序经暂存载荷 sort_keys）——
        # 段② 直写与重放重写同串，「无半合并态 = 不崩溃直跑」的逐字节断言才真。
        golden = {op["name"]: store._merge_target(op) for op in ops}
        r = subprocess.run(
            [PY, "-c", MERGE_CRASH_WORKER, str(SRC), root, mode, json.dumps(ops)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=180, env=_merge_env())
        assert r.returncode == 67, (
            "worker 应死在窗口里（os._exit 67），实得 %s / %s"
            % (r.returncode, (r.stderr or "")[-300:]))

        # 崩溃现场：意图账（merge_stage）必须完整在场——收敛的凭据
        assert _stage_count(root) == 3, "段① 已提交，暂存行应 3 行"
        if mode == "committed":
            for nm, before in zip(("m-alpha", "m-beta", "m-gamma"), initial):
                assert _detail_text(root, nm) == before, (
                    "账先行的窗口里文件不得有改动（%s）" % nm)
        else:
            assert _detail_text(root, "m-alpha") == golden["m-alpha"], (
                "中途崩溃：已写的那笔应完整（原子写不产生半截文件）")
            assert _detail_text(root, "m-beta") == initial[1]

        # 重启对账：收敛到完整合并态（无半合并态的出口）
        conn = Root(root).connect()
        try:
            rep = store.replay_merges(conn, root)
            assert rep["errors"] == [], rep
            assert rep["staged"] == 3, rep
            assert rep["drained"] == 3, rep
            assert rep["replayed"] == (3 if mode == "committed" else 2), (
                "只重写未落盘的 op（已终态的只排空）：%s" % rep)
            for nm in ("m-alpha", "m-beta", "m-gamma"):
                assert _detail_text(root, nm) == golden[nm], (
                    "重放后必须等于不崩溃直跑的终态（%s）" % nm)
            # 重入幂等：第二遍重放零重写、暂存空
            rep2 = store.replay_merges(conn, root)
            assert (rep2["staged"], rep2["replayed"], rep2["drained"]) == \
                (0, 0, 0), rep2
        finally:
            conn.close()
        assert _merge_log_count(root, "MERGE") == 1, "账行恰一份（不重复记账）"
        assert _merge_log_count(root, "SUPERSEDE") == 2

        # 跨批幂等：同一裁决（同载荷）下一批重提 → 全量 skipped、零写零账
        conn = Root(root).connect()
        try:
            again = store.merge_pack(conn, root, ops)
            assert (again["ok"], again["applied"], again["skipped"],
                    again["staged"]) == (True, 0, 3, 0), again
            assert again["errors"] == [], again
        finally:
            conn.close()
        for nm in ("m-alpha", "m-beta", "m-gamma"):
            assert _detail_text(root, nm) == golden[nm]
        assert _merge_log_count(root, "MERGE") == 1, "跨批重提不得重复记账"


def test_merge_pack_ledger_failure_full_rollback(tmp_path) -> None:
    """段① 中途失败 → 全回滚：文件、账本、暂存三面保持合并前原状（现场无痕）。

    故障替身 = BEFORE INSERT 触发器 RAISE(ABORT)（第 2 行账起爆——第 1 行
    MERGE 已进未提交事务），与 test_write_pipeline 的 backfill_boom 同款：
    INSERT 只防约束冲突不防中途错，全回滚必须显式 rollback。"""
    import sqlite3
    from memory_ecology import paths, store
    from memory_ecology.root import Root

    root, ops, initial = _merge_fixtures(tmp_path)
    conn = Root(root).connect()
    try:
        conn.execute(
            "CREATE TRIGGER merge_boom BEFORE INSERT ON ledger_events "
            "WHEN NEW.action='SUPERSEDE' "
            "BEGIN SELECT RAISE(ABORT,'merge boom'); END;")
        before_rows = conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0]
        r = store.merge_pack(conn, root, ops)
        assert r["ok"] is False, r
        assert r["applied"] == 0 and r["staged"] == 0, r
        assert r["errors"] and r["errors"][0]["why"] == "ledger-transaction", r
        assert conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0] == before_rows, \
            "回滚后账本零残留（全回滚）"
        assert conn.execute("SELECT count(*) FROM merge_stage").fetchone()[0] == 0, \
            "回滚后暂存零残留（全回滚）"
        assert paths._PENDING_FSYNC == set(), \
            "屏障① 后 fsync 债必须清零（合并包不欠账）"
    finally:
        conn.close()
    for nm, before in zip(("m-alpha", "m-beta", "m-gamma"), initial):
        assert _detail_text(root, nm) == before, \
            "段① 失败文件必须原状（文件段不许先走）（%s）" % nm
    # 解除引爆器 → 同包重提成功收敛（故障是瞬态，不吞包）
    conn = Root(root).connect()
    try:
        conn.execute("DROP TRIGGER merge_boom")
        r2 = store.merge_pack(conn, root, ops)
        assert r2["ok"] and r2["applied"] == 3 and r2["staged"] == 0, r2
        for op in ops:
            assert _detail_text(root, op["name"]) == store._merge_target(op)
    finally:
        conn.close()


def test_merge_pack_cross_batch_idempotent(tmp_path) -> None:
    """跨批幂等（进程内）：同载荷重提全量 skipped 零账行；文件逐字节不动；
    sync_writes 屏障过后 fsync 债清零（屏障挂点钉死）。"""
    from memory_ecology import paths, store
    from memory_ecology.root import Root

    root, ops, _ = _merge_fixtures(tmp_path)
    golden = {op["name"]: store._merge_target(op) for op in ops}
    conn = Root(root).connect()
    try:
        r1 = store.merge_pack(conn, root, ops)
        assert (r1["ok"], r1["applied"], r1["skipped"], r1["staged"]) == \
            (True, 3, 0, 0), r1
        assert paths._PENDING_FSYNC == set(), \
            "段② 屏障必须把文件段 fsync 落尽（屏障② 挂点）"
        r2 = store.merge_pack(conn, root, ops)
        assert (r2["ok"], r2["applied"], r2["skipped"], r2["staged"]) == \
            (True, 0, 3, 0), r2
        rep = store.replay_merges(conn, root)
        assert (rep["staged"], rep["replayed"], rep["drained"]) == (0, 0, 0), rep
    finally:
        conn.close()
    for nm in golden:
        assert _detail_text(root, nm) == golden[nm]
    assert _merge_log_count(root, "MERGE") == 1
    assert _merge_log_count(root, "SUPERSEDE") == 2


def test_merge_pack_rejects_unsafe_name_and_replay(tmp_path) -> None:
    """名字安全下限：`../evil` / `a/b` / `C:evil`（盘符冒号，Windows 逐盘 cwd
    越出记忆根——2026-11-16 评审）整包拒绝（零文件零账）；重放侧对被篡改的
    暂存行同口径不写盘（`..` 越不出 detail，载荷损坏行留表逐轮报错）。"""
    from memory_ecology import store
    from memory_ecology.root import Root

    root, ops, initial = _merge_fixtures(tmp_path)
    conn = Root(root).connect()
    try:
        for bad in ("../evil", "a/b", "", ".hidden", "C:evil"):
            r = store.merge_pack(conn, root, [dict(ops[0], name=bad)])
            assert r["ok"] is False and r["errors"][0]["why"] == \
                "unsafe-entry-name", (bad, r)
        # 重放侧：手工注入越界名（含盘符冒号）+ 载荷损坏（坏 JSON / fm 非
        # dict 形）的暂存行（模拟账本被篡改）——坏行不写盘不排空、不拖垮
        # 整轮 replay（AttributeError 曾穿出，2026-11-16 评审二轮）。
        store._ensure_merge_stage(conn)
        conn.execute("INSERT INTO merge_stage VALUES ('p1',0,'../evil','{}')")
        conn.execute("INSERT INTO merge_stage VALUES ('p1',1,'C:evil','{}')")
        conn.execute("INSERT INTO merge_stage VALUES ('p1',2,'x','not-json')")
        conn.execute("INSERT INTO merge_stage VALUES ('p1',3,'x2',?)",
                     (json.dumps({"fm": "not-a-dict", "body": "b"}),))
        conn.commit()
        rep = store.replay_merges(conn, root)
        assert rep["staged"] == 4 and rep["replayed"] == 0 and \
            rep["drained"] == 0, rep
        whys = sorted(e["why"] for e in rep["errors"])
        assert whys == ["payload-corrupt", "payload-corrupt",
                        "unsafe-entry-name", "unsafe-entry-name"], rep
    finally:
        conn.close()
    for nm, before in zip(("m-alpha", "m-beta", "m-gamma"), initial):
        assert _detail_text(root, nm) == before, "拒绝包不得碰文件（%s）" % nm
    assert _merge_log_count(root, "MERGE") == 0
    escaped = [p for p in Path(root).parent.rglob("*.md")
               if "detail" not in p.parts or ".." in p.name]
    assert not escaped, "越出了 detail：%s" % escaped


def test_merge_pack_unserializable_payload_contract(tmp_path) -> None:
    """进包预检在失败合同内（2026-11-16 评审）：fm 夹带不可序列化值 →
    {ok=False, errors[why=unserializable-payload]}，不是异常穿出（曾从进包
    预检的 json.dumps 抛 TypeError 逃出函数），且零账行零文件零暂存。"""
    from memory_ecology import store
    from memory_ecology.root import Root

    root, ops, initial = _merge_fixtures(tmp_path)
    conn = Root(root).connect()
    try:
        r = store.merge_pack(conn, root,
                             [dict(ops[0], fm={"id": "x", "boom": object()})])
        assert r["ok"] is False and r["errors"][0]["why"] == \
            "unserializable-payload", r
        assert r["applied"] == 0 and r["skipped"] == 0 and r["staged"] == 0, r
    finally:
        conn.close()
    for nm, before in zip(("m-alpha", "m-beta", "m-gamma"), initial):
        assert _detail_text(root, nm) == before, "合同失败不得碰文件（%s）" % nm
    assert _merge_log_count(root, "MERGE") == 0


def test_merge_pack_drain_failure_errors_and_sentinel(tmp_path) -> None:
    """排空/计数的失败合同（2026-11-16 评审一④/二③）：连接替身（proxy conn，
    executemany 与 count 查询抛普通 Exception）下异常不穿出——归一
    {ok=True, errors=[drain-failed, staged-count-failed], staged=-1 哨兵}。
    staged=0 与「已收敛」同形是收敛误判窗口：-1 = 收敛态**未知**；文件已
    落盘（applied=1）、暂存行原样（真表里 1 行）待 replay_merges 收敛。"""
    from memory_ecology import store
    from memory_ecology.root import Root

    class DrainBoomConn:
        """真实连接的包装替身：只炸排空与计数，其余透传（段① 正常提交）。"""

        def __init__(self, real):
            self.real = real

        def execute(self, sql, *a):
            if sql.startswith("SELECT count(*)"):
                raise RuntimeError("count boom")
            return self.real.execute(sql, *a)

        def cursor(self, *a):
            return self.real.cursor(*a)   # 段① ledger.log 走连接级 cursor

        def executemany(self, sql, seq):
            raise RuntimeError("drain boom")

        def commit(self, *a):
            return self.real.commit(*a)

        def rollback(self, *a):
            return self.real.rollback(*a)

    root, ops, _ = _merge_fixtures(tmp_path)
    real = Root(root).connect()
    proxy = DrainBoomConn(real)
    try:
        r = store.merge_pack(proxy, root, ops)
        assert r["ok"] is True and r["applied"] == 3, r
        assert r["staged"] == -1, "计数失败必须置 -1 哨兵（0 = 假收敛）：%s" % r
        whys = sorted(e["why"] for e in r["errors"])
        assert whys == ["drain-failed", "staged-count-failed"], r
        assert _stage_count(root) == 3, "排空失败：暂存行原样留表（账为准）"
    finally:
        proxy.real.close()
    # 换真连接重放：暂存行幂等收敛（文件已在段② 落盘 → 只排空不重写；
    # drain-failed 不是死局）
    conn = Root(root).connect()
    try:
        rep = store.replay_merges(conn, root)
        assert (rep["staged"], rep["replayed"], rep["drained"], rep["errors"]) \
            == (3, 0, 3, []), rep
        assert _stage_count(root) == 0
    finally:
        conn.close()


def test_replay_merges_noop_without_stage_table(tmp_path) -> None:
    """旧库没有 merge_stage → 零成本 no-op，且**不建表**（不给只读连接/旧库
    建表的副作用，同 replay_pending 对 candidate_stage 的口径）。"""
    from memory_ecology import store
    from memory_ecology.root import Root

    root, _ops, _ = _merge_fixtures(tmp_path)
    conn = Root(root).connect()
    try:
        absent = conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' "
            "AND name='merge_stage'").fetchone()[0]
        assert absent == 0, "前提：只跑过门① 的库没有 merge_stage"
        rep = store.replay_merges(conn, root)
        assert (rep["staged"], rep["replayed"], rep["drained"],
                rep["errors"]) == (0, 0, 0, []), rep
        still_absent = conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' "
            "AND name='merge_stage'").fetchone()[0]
        assert still_absent == 0, "no-op 不得建表（DDL 副作用）"
    finally:
        conn.close()


# ── 路径锁（蓝图 ⑰ · M4-G2-2）：proclock EXACT/TREE 作用域泛化 ──────────
#
# 验收口径（ask 原文）：锁作用域矩阵测试 + 崩溃回收（stale lease 清理）——
# 挂上限表 ⑰ proclock 项。矩阵口径与意图槽位机制见 proclock.py「路径锁」
# 注释块。互斥断言的真值依据：字节锁系统级生效（本机实测：同进程第二句柄
# 同区间 LK_NBLCK 同样被挡），故矩阵格可在进程内断言；跨进程互斥与崩溃
# 回收走真进程（kill = 无 release 的崩溃注入，与 merge 崩溃注入同纪律）。

PATH_LOCK_WORKER = r"""
import os, sys, time
sys.path.insert(0, sys.argv[1])
from memory_ecology import proclock
root, path, scope, sentinel = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
r = proclock.acquire_path(root, path, scope)
if not r.get("ok"):
    print("LOCKED:" + r.get("reason", ""), flush=True)
    os._exit(70)
with open(sentinel, "w", encoding="utf-8") as f:
    f.write(str(os.getpid()))
time.sleep(120)   # 崩溃注入点：被父进程 kill（零 release），或超时自杀兜底
os._exit(0)
"""


def _wait_sentinel(p: Path, timeout: float = 60.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if p.exists():
            return
        time.sleep(0.05)
    raise AssertionError("worker 未在 %.0fs 内持锁到位（sentinel 缺失）" % timeout)


def test_path_lock_scope_matrix(tmp_path) -> None:
    """锁作用域矩阵（⑰ · M4-G2-2 验收①）：EXACT/TREE 两档 × 同径/祖先/
    子孙/兄弟路径逐格断言——互斥格必挡、并行格必并发双持；含 fail-closed
    （越界路径/未知档位）、同进程重入拒绝、放锁后可重入与 status_path
    证据口径翻转。矩阵口径见 proclock.py「路径锁」注释块。"""
    from memory_ecology import proclock

    root = str(tmp_path / "root")
    Path(root).mkdir(parents=True)
    F1, F2 = "memories/detail/a.md", "memories/detail/b.md"
    D, UP, SIB = "memories/detail", "memories", "memories/other"

    def ok(path, scope):
        r = proclock.acquire_path(root, path, scope)
        assert r.get("ok"), (path, scope, r)
        return r

    def blocked(path, scope, why="path-locked"):
        r = proclock.acquire_path(root, path, scope)
        assert not r["ok"] and r.get("locked") and \
            r["reason"] == why, (path, scope, r)

    def drop(path, scope):
        proclock.release_path(root, path, scope)

    # ── EXACT 行：同径互斥；兄弟/祖先-子孙异径并行 ──
    ok(F1, "exact")
    # 同径 EXACT × EXACT：同进程撞句柄表（跨进程同格走字节锁，见崩溃测试）
    blocked(F1, "exact", "already-held-in-process")
    blocked(F1, "tree")             # 同径 EXACT × TREE（P ∈ subtree(P)）
    blocked(D, "tree")              # 祖先 TREE 覆盖后代 EXACT
    ok(F2, "exact")                 # 兄弟 EXACT × EXACT 并行
    ok(UP, "exact")                 # 祖先 EXACT × 子孙 EXACT 并行（只锁自身）
    drop(F1, "exact"); drop(F2, "exact"); drop(UP, "exact")

    # ── TREE 行：同径/嵌套互斥；兄弟子树并行 ──
    ok(D, "tree")
    blocked(D, "tree", "already-held-in-process")   # 同径 TREE × TREE
    blocked(F1, "exact")            # 祖先 TREE 覆盖后代 EXACT
    blocked(F2, "exact")
    blocked(UP, "tree")             # 嵌套 TREE（祖先方向）
    ok(SIB, "tree")                 # 兄弟 TREE × TREE 并行（子树不相交）
    ok(UP, "exact")                 # 祖先 EXACT × 子孙 TREE 并行
    drop(D, "tree"); drop(SIB, "tree"); drop(UP, "exact")

    # 祖先 EXACT × 子孙 TREE：换持有方向再查（UP 持有方）
    ok(UP, "exact")
    ok(D, "tree")                   # 并行：EXACT 只锁 UP 本身，子树不相交
    blocked(UP, "tree")             # 同径 EXACT 在场 → TREE 必挡
    drop(UP, "exact"); drop(D, "tree")

    # ── root 自身即节点：TREE(root) = 全根互斥（path 空 → 解析到 root）──
    ok("", "tree")
    blocked(F1, "exact")            # 根 TREE 覆盖一切后代
    blocked("", "exact")
    drop("", "tree")

    # ── fail-closed：越界路径 / 未知档位 ──
    bad = os.pardir + os.sep + "outside"
    r = proclock.acquire_path(root, bad, "exact")
    assert r == {"ok": False, "reason": "path-outside-root", "path": bad}, r
    r = proclock.acquire_path(root, F1, "subtree")
    assert r["ok"] is False and r["reason"] == "bad-scope", r

    # ── junction 绕道（评审必改回归钉，锁身份取 realpath）：root 内 junction
    # 指向 root 外目录——经链接路径必须被 path-outside-root 拒绝（旧
    # abspath 口径下字面路径在 root 内 → ok:True，同一真实文件可持两把
    # 不冲突的锁）。junction 无需特权，建不了按环境缺失真红（S18-c 口径）。──
    if os.name == "nt":
        import _winapi
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "victim.txt").write_text("x", encoding="utf-8")
        try:
            _winapi.CreateJunction(str(outside), str(Path(root) / "link"))
        except OSError as exc:
            raise AssertionError("测试环境无法建 junction（%s）——本格无法验证"
                                 % exc)
        r = proclock.acquire_path(root, "link/victim.txt", "exact")
        assert not r["ok"] and r["reason"] == "path-outside-root", r

    # ── 重入 / 可重入 / status_path 证据口径 ──
    ok(F1, "exact")
    r = proclock.acquire_path(root, F1, "exact")
    assert not r["ok"] and r["reason"] == "already-held-in-process", r
    st = proclock.status_path(root, F1, "exact")
    assert st.get("held") is True and st.get("pid") == os.getpid(), st
    drop(F1, "exact")
    assert proclock.status_path(root, F1, "exact") == {"held": False}

    # ── release_path 状态面（评审必改）：scope 误用按 path 兜底、未持有
    # 如实报 not-held，绝不静默 no-op——旧行为 scope 拼错即静默返回，
    # 持锁条目泄漏成同进程 already-held-in-process 永久卡死。──
    ok(F1, "tree")
    r = proclock.release_path(root, F1)   # 缺省 exact ≠ 实持 tree → 兜底放锁
    assert r.get("ok") and r.get("scope") == "tree", r
    assert proclock.status_path(root, F1, "tree") == {"held": False}
    r = proclock.release_path(root, F1, "tree")   # 已放 → 如实报未持有
    assert not r["ok"] and r["reason"] == "not-held", r
    r = proclock.release_path(root, F1, "subtree")   # 未知档位 fail-closed
    assert not r["ok"] and r["reason"] == "bad-scope", r
    ok(F1, "tree")                # 兜底放锁确无泄漏：可重入
    drop(F1, "tree")
    ok(F1, "exact")                 # 放锁后可重入
    drop(F1, "exact")


def test_path_lock_crash_recovery_stale_lease_sweep(tmp_path) -> None:
    """崩溃回收（⑰ · M4-G2-2 验收②，真进程 kill 注入）：worker 持 TREE 锁
    后被杀（零 release）——(1) 存活期父进程跨进程拿锁必挡（真进程互斥）；
    (2) 崩溃后 OS 关句柄自解字节锁，同位重获成功；(3) 死者残留 holder.lock
    证据由 sweep 探锁清理（guard 空闲才删）；(4) 本进程活持有者的证据
    sweep 零误伤；(5) released 证据同回收，sweep 二遍幂等归零。"""
    from memory_ecology import proclock

    root = str(tmp_path / "root")
    Path(root).mkdir(parents=True)
    sentinel = tmp_path / "sentinel"
    p = subprocess.Popen(
        [PY, "-c", PATH_LOCK_WORKER, str(SRC), root, "memories", "tree",
         str(sentinel)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace", env=env())
    try:
        _wait_sentinel(sentinel)
        # (1) 活持有者在场：后代 EXACT / 同位 TREE 跨进程都必挡
        r = proclock.acquire_path(root, "memories/detail/a.md", "exact")
        assert r["ok"] is False and r["reason"] == "path-locked", r
        r = proclock.acquire_path(root, "memories", "tree")
        assert r["ok"] is False and r["reason"] == "path-locked", r
    finally:
        p.kill()   # 崩溃注入：无 release、无证据清理，直死
        p.wait(timeout=30)

    # (3) 先验残留：死者应留下 holder.lock 证据（观测面），sweep 探锁回收
    node = proclock._node_dir(
        root, proclock._norm_pair(root, "memories")[1])
    ev = node / "holder.lock"
    assert ev.exists(), "崩溃者应留下 holder.lock 证据（stale lease）"
    sw = proclock.sweep(root)
    assert sw["ok"] and sw["removed"] == 1 and sw["kept"] == 0, sw
    assert not ev.exists(), "死者的 stale lease 证据应被清理"

    # (2) 崩溃自解：同位 TREE 重获成功（互斥正确性不依赖 sweep）
    r = proclock.acquire_path(root, "memories", "tree")
    assert r["ok"] is True, r

    # (4) 活持有者零误伤：本进程持锁时 sweep 探锁必败、证据原样
    sw2 = proclock.sweep(root)
    assert sw2["removed"] == 0 and sw2["kept"] == 1, sw2
    assert ev.exists(), "活持有者的证据不得被 sweep 误删"
    proclock.release_path(root, "memories", "tree")

    # (5) released 证据同回收（已释放残留也是垃圾）；二遍幂等归零
    sw3 = proclock.sweep(root)
    assert sw3["removed"] == 1 and sw3["kept"] == 0, sw3
    sw4 = proclock.sweep(root)
    assert (sw4["removed"], sw4["kept"]) == (0, 0), sw4


def test_concurrency_suite() -> None:
    """S33：本文件是脚本式套件（main + sys.exit），pytest 曾收集 0 条——
    并发只追加的全部断言对任何 pytest CI 不存在，「167 passed」因此缺了这一块。
    包装入口让 pytest 收集并执行同一个 main()：失败 = 返回非 0，断言消息附
    完整输出。脚本直跑入口（if __name__）保持不变。
    """
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = main()
    assert rc == 0, "suite failed (exit=%d), output: %s" % (rc, buf.getvalue())


if __name__ == "__main__":
    sys.exit(main())
