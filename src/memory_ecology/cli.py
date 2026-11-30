"""cli —— 唯一对外接口（JSON 进 JSON 出，退出码分档）。

**为什么只有一条 CLI**：
  · dsh 插件（L2）、GUI（人类观测舱）、Hermes（只读挂载方）**都调它**，谁都不许自己
    实现领域逻辑——这是 GUI 与插件口径不漂移的机制保证（C6），不是约定。
  · 每命令成功输出**单行 JSON**；失败输出 `{ok:false,error}`，绝不 print 半截。

退出码（契约）：
  0 成功
  2 用法错误（argparse 自己抛）
  3 只读降级（根未初始化 / schema 不符 / 不可写）
  4 内部错误（**带 error 字段**，不是静默）
  5 校验失败（pack / 圈配置非法——可预期但不该成功的输入）

命令一览见 `python -m memory_ecology --help`。

工具面口径（M4-G2-3 · 上限表㉟ 判据「工具面 ≤15」）：
  对外披露的 agent/宿主工具面 = `TOOL_SURFACE`（15 个主工具，`--help` 尾部
  清单同源）；治理/运维通道（init/reconcile/gate/materialize/prune/
  bring-back/circles-write/pack/migrate-ledger）**不在工具面计数口径**——
  四道门、一次性迁移、备份归档等宿主侧治理命令，仍可调用（`eco <cmd>
  --help` 照常）但不是记忆工具。口径在 tests/test_tool_surface.py 钉死；
  对照 agentmemory 54 tools 同力面小 3.6×（54/15）。新协调原语并入既有
  工具的子动作（如 `handoff <step>`），不单开工具——上限是判据不是口号。
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from pathlib import Path

# gates/packs/proclock/ledger **惰性 import**（v3.4.2 热点 cli_startup_import_chain）：
# 这四个只有门/包/写账路径用（ledger 还拖着 sqlite3、gates 还拖着 similarity），
# 而 catalog/search/l1/circles/version 等高频命令不该为它们付 import 代价。
# 用法与 cmd_version 的 `from . import version as vmod` 同款——模块在函数体内
# 首次引用时才加载（sys.modules 缓存，重复调用无额外代价）。
from . import (__version__, config, inject, paths, pii, retrieve,
               root as rootmod, store)


def _emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _terminal_columns(fallback: int = 80) -> int:
    """终端列宽（shutil.get_terminal_size 的 columns 口径，免 import shutil）。

    argparse 3.13 每次构建 parser 都给 add_argument 新建一个 HelpFormatter 做
    metavar 校验，其 `width=None` 分支会惰性 `import shutil`——连带 bz2/lzma
    ~8ms（importtime 实测），而建 parser 是每条命令的必经之路。这里逐条复刻
    shutil 的取宽语义（COLUMNS 环境变量优先 → 问 sys.__stdout__ 终端 → 都拿
    不到退回 80），行为不变、只省掉那条 import 链。
    """
    try:
        columns = int(os.environ["COLUMNS"])
    except (KeyError, ValueError):
        columns = 0
    if columns <= 0:
        try:
            columns = os.get_terminal_size(sys.__stdout__.fileno()).columns or fallback
        except (AttributeError, ValueError, OSError):
            columns = fallback
    return columns


class _HelpFormatter(argparse.RawDescriptionHelpFormatter):
    """显式给 width（否则 HelpFormatter.__init__ 会 import shutil，见 _terminal_columns）。

    基类换 RawDescriptionHelpFormatter：epilog 的工具面清单按原文渲染——
    默认 formatter 会把多行段落回流成整段散文，清单随终端列宽漂移，
    tests/test_tool_surface.py 的帮助文本 golden 就钉不住了。只影响
    description/epilog 两块的排版，参数 help 行为不变（未钉、无消费方）。
    """

    def __init__(self, prog, indent_increment=2, max_help_position=24, width=None):
        if width is None:
            width = _terminal_columns() - 2
        super().__init__(prog, indent_increment, max_help_position, width=width)


class _Parser(argparse.ArgumentParser):
    """唯一 parser 类：add_subparsers 以 `type(self)` 建 parser_class，子命令自动同款。"""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("formatter_class", _HelpFormatter)
        super().__init__(*args, **kwargs)


def _open(args) -> rootmod.Root:
    return rootmod.Root(paths.resolve_root(args.root)).open(create=False)


# ── 各命令 ───────────────────────────────────────────────────────────

def cmd_init(root, args) -> dict:
    if (root.path / ".eco" / "root.json").is_file():
        fresh = False
        root.ensure_dirs()
        root.open(create=False)
    else:
        fresh = True
        root = rootmod.init_root(root.path)
    conn = root.connect()
    try:
        # 幂等：重复 init 不再写账本（否则账本被噪音淹没）——这里没有任何
        # 行级写；connect/open_rw 自带建表与补列，commit 只是把可能的结构
        # 变更落定（旧 `if not fresh: pass` 死分支已删）。
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "root": str(root.path), "root_id": root.meta.get("root_id"),
            "schema_version": rootmod.SCHEMA_VERSION, "fresh": fresh,
            "readonly": root.readonly, "version": __version__,
            "python": sys.version.split()[0]}


def _journal_target(root, rel) -> Path:
    """意图载荷里的目标文件解析（fail-closed）：意图行是盘上 JSON（手植/
    损坏与 manifest 面同 trust 边界——评审① 盘符段教训同源），replay 照着
    写之前先过这道闸：posix 形、无越界段、显式限定 memories/pending/ 之下、
    realpath 不出 pending 树（损伤窗 symlink/junction 同拒）。"""
    from pathlib import PurePosixPath
    rel = str(rel or "")
    p = PurePosixPath(rel)
    if (not rel or "\\" in rel or rel.startswith("/")
            or p.is_absolute() or ".." in p.parts or str(p) != rel
            or not rel.startswith("memories/pending/")):
        raise ValueError("journal file 不在 memories/pending/ 之下或形不合规：%r"
                         % rel[:80])
    f = root.path / Path(*p.parts)
    pend_real = os.path.realpath(root.path / "memories" / "pending")
    if not os.path.realpath(f).startswith(pend_real + os.sep):
        raise ValueError("journal 目标 realpath 越出 pending 树：%r" % rel[:80])
    return f


def _deposit_effect(root):
    """wal.deliver 的 deposit 执行器（幂等键接线，M5-G3 接线批）：按意图载荷
    里的 (file, line) 精确落行——**行已在场即 no-op**（窗口 B 重放重执行收敛，
    非幂等效果不得直挂本面是 wal 的硬契约）。目标先过 _journal_target 闸
    （手植意图不越 pending 树）；vault 形态自证在执行器内重验：损伤窗里目标
    翻成密文形态时炸响 fail-closed（fail 终结行落账，明文不落盘）。在场检查
    +append 是 check-then-act，跨进程竞态由 append_line 的 O_APPEND 语义兜底
    （重复行的代价 = 候选区同文行，门① 按 fp 去重，不产生双条目）。"""
    def _effect(payload):
        # **拒启复验（M5-G4 评审必改）**：执行器是投递/补执行动真格的最后一道
        # 阀——CLI 入口拒了（cmd_deposit/cmd_wal_replay 的只读阀）也可能被库内
        # 直调 wal.replay 绕开入口阀（评审实测：拒启根上 replay 曾把手植意图
        # 真写进 pending）。复验拒启状态 fail-closed 抛 ValueError：wal 面按
        # executor 异常落 fail 终结行 + errors 计数（不静默、不写成），与
        # vault 形态自证同一防御位置。
        if root.readonly:
            raise ValueError("root-refused:%s" % (root.reason or "readonly"))
        from . import vault
        f = _journal_target(root, payload.get("file"))
        line = str(payload.get("line") or "")
        if not line:
            raise ValueError("empty journal line")
        vault.assert_plain_target(root, f)
        if line not in (paths.read_text(f) or "").splitlines():
            paths.append_line(f, line)
            return {"appended": True}
        return {"appended": False}
    return _effect


def cmd_deposit(root, args) -> dict:
    if root.readonly:
        return root.readonly_payload()
    text = paths.norm_text(args.text)[:store.BODY_MAX]
    if not text:
        return {"ok": False, "error": "empty-text"}
    # **圈名塌缩拒绝**（安全测试探测 1）：携带字母/数字的 scope 被归一剥成
    # 空串 → 静默落进可见面最宽的 global，成功回执毫无警示。机密意图不能这样
    # 被"放宽"——fail-closed。纯标点塌缩（"."、".."、"—"）不在此列：那是
    # test_compat 钉住的安全阀（恶意名安全碰撞，不产生穿越）。
    raw_scope = str(getattr(args, "scope", "") or "").strip()
    scope = store.norm_scope(raw_scope)
    warn = ""
    if (raw_scope and raw_scope.lower() != "global" and scope in ("", "global")
            and any(ch.isalnum() for ch in raw_scope)):
        return {"ok": False, "error": "scope-collapsed-to-global", "exit": 5,
                "detail": ("圈名 %r 归一后为空（携带字母/数字的圈名被整段剥掉，"
                           "内容会静默落进可见面最宽的 global）。"
                           "请用 [a-z0-9._-] 组成的圈名。") % raw_scope[:40]}
    # 部分塌缩警示（漏洞扫描低#11）：混合名 `机密圈X` 归一成 `x`——内容照投，
    # 但回执里必须让投递方看见改名这一步。
    if raw_scope and scope and scope != "global" and scope != raw_scope:
        warn = "圈名 %r 被归一为 %r" % (raw_scope[:40], scope)
    ctype = store.norm_type(args.kind)
    if store.circle_readonly(root.path, scope):
        return {"ok": False, "readonly": True, "reason": "circle-readonly:%s" % scope}
    # **写入面高危凭据拒收**（V7/⑯，2026-11-18 评审补挂）：WritePipeline.deposit
    # 原语与 gates.integrate 已挂（M5-G1-1），但本 CLI 直写 pending 路径此前
    # 未经管线——eco deposit 投凭据 ok:true 落进候选区，与 CHANGELOG"deposit
    # 凭据类输入默认被拒"的声明不符。挂在 append_line 之前（fail-closed：
    # 内容不进候选区），回执形状与管线拒收同款；PII_WRITE_REJECT=false 显式
    # 关闭 → 逐字节旧行为（write_reject 内部处理）。
    # **阀序口径（二轮评审必改登记，如实注记不静默）**：本面阀序 = 圈阀
    # （塌缩/只读）在前、pii 拒收在后；store.deposit 相反（pii 探针先于圈
    # 阀）。同输入（凭据 × 只读圈/塌缩圈名）两面回执 reason 与隔离副作用
    # 因此不对称——CLI 先拒圈（凭据原文零隔离副本），store 先拒 pii（凭据
    # 进隔离区留账后圈阀才有机会拒）。两向都 fail-closed（内容都不进管线、
    # 无泄漏面），单源化留待阀序接线批，机制不为此改动（改动会动 sa golden
    # 回执序）。
    vr = pii.write_reject(root, text, "deposit", source="cli")
    if vr.get("rejected"):
        # ledger_unavailable 旗标透传（评审必改 2026-11-21）：与 store 管线
        # 回执同款——拒收成立而 QUARANTINE 审计账行没写成（pii.write_reject
        # 的 fail-open 收账）时必须在回执现身，不静默吞。
        return {"ok": False, "error": "pii-credential-reject",
                "rules": vr["rules"], "quarantined": vr.get("quarantined", ""),
                **({"duplicate": True} if vr.get("duplicate") else {}),
                **({"quarantine_error": vr["quarantine_error"]}
                   if vr.get("quarantine_error") else {}),
                **({"ledger_unavailable": True}
                   if vr.get("ledger") == "unavailable" else {})}
    day = paths.today().replace("-", "")
    folder = root.pending if scope == "global" else (root.pending / scope)
    safe_sess = "".join(ch if ch.isalnum() or ch in "._-" else "_"
                        for ch in (args.session or "anon"))[:40] or "anon"
    f = folder / ("cand-%s-%s.md" % (day, safe_sess))
    line = "- [%s] %s\n" % (ctype, text)
    receipt = {"ok": True, "file": f.name, "kind": ctype, "scope": scope,
               "chars": len(text), **({"warn": warn} if warn else {})}
    key = str(getattr(args, "key", "") or "").strip() or None
    if key:
        # **幂等键进 deposit 契约**（蓝图⑰ 机制行，M5-G3 接线批）：--key 走
        # wal.deliver 先日志后执行——意图行 fsync → append_line → done 行终结；
        # 窗口内同键同载荷去重原样返还首次回执，崩溃窗由 replay（eco
        # wal-replay）补执行收敛（执行器按 (file,line) 在场即 no-op，幂等）。
        # 无 --key 走直写路径（逐字节旧行为，sa golden 安全）。
        from . import wal
        payload = {"file": f.relative_to(root.path).as_posix(), "line": line}
        wr = wal.deliver(root.path, "deposit", payload, _deposit_effect(root),
                         key=key)
        if not wr.get("ok"):
            return wr   # key-pending / key-mismatch / wal-log-unavailable（带
                        # retry_hint）/ executor-failed——fail-closed 原样上抛
        out = {**receipt, "appended": (wr.get("receipt") or {}).get("appended"),
               "wal": {"id": wr.get("id"), "key": key}}
        if wr.get("duplicate"):
            out["wal"]["duplicate"] = True
            out["first_ts"] = wr.get("first_ts")
            out["appended"] = False   # 本笔没写（去重返还首次回执），不借首次的实况
        return out
    # 形态自证（2026-11-20 评审必改 2，与 store.md_write/_md_append 同形）：
    # 本 CLI 直写 pending 路径不经管线——vault 根 + mode fail-open（root.json
    # 缺 mode 键/损坏）时，盘上候选文件已是密文形态而本面按明文 append =
    # 明文行拼上密文毁真相源。炸响 fail-closed（与 store 面同款 VaultModeDrift，
    # 不回执化——根声明与盘面二义须人工裁决）。（--key 档的自证在 wal 执行器
    # 内做——损伤窗的重放路径同样受检。）
    from . import vault
    vault.assert_plain_target(root, f)
    try:
        paths.append_line(f, line)
    except OSError as exc:
        return {"ok": False, "error": "append-failed", "detail": str(exc)[:200]}
    return receipt


def cmd_reconcile(root, args) -> dict:
    if root.readonly:
        return root.readonly_payload()
    from . import gates, ledger, proclock
    # 门① 的第二个入口也必须持进程锁（质量门①审查 P2）：插件每 3 分钟调它，
    # 与另一进程的 `gate all` 并发写同一 root 的场景与 `gate` 完全同构。
    lock = proclock.acquire(root.path, "gate")
    if not lock.get("ok"):
        try:
            conn = root.connect()
            try:
                ledger.event(conn, "gate.lock-blocked", "reconcile",
                             "holder pid=%s ts=%s" % ((lock.get("holder") or {}).get("pid"),
                                                      (lock.get("holder") or {}).get("ts")))
                conn.commit()
            finally:
                conn.close()
        except Exception:  # noqa: BLE001
            pass
        return {"ok": False, "locked": True, "gate": "1",
                "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        return gates.integrate(root, archive=not args.no_archive, dry_run=args.dry_run)
    finally:
        proclock.release(root.path, "gate")


def cmd_gate(root, args) -> dict:
    if root.readonly:
        return root.readonly_payload()
    from . import gates, ledger, proclock
    which = args.gate
    if which not in ("1", "2", "3", "4", "all"):
        return {"ok": False, "error": "unknown-gate", "gate": which}
    # ---- 进程级锁（v17 对照 · 缺口 3）：门可能被 hermes cron、插件维护、
    # 人手 CLI 同时拉起。四门幂等，但并发写同一个 root 仍可能交错出脏状态。
    # 规则：<30 分钟持锁 → 立即退出报 locked（被挡的一次落账，health 能报）；
    # >30 分钟 → 判持有进程已死，清掉重跑。锁文件写不了 → fail-open 放行。
    lock = proclock.acquire(root.path, "gate")
    if not lock.get("ok"):
        holder = lock.get("holder") or {}
        try:
            conn = root.connect()
            try:
                ledger.event(conn, "gate.lock-blocked", "gate:%s" % which,
                             "holder pid=%s ts=%s age_min=%s"
                             % (holder.get("pid"), holder.get("ts"), lock.get("age_min")))
                conn.commit()
            finally:
                conn.close()
        except Exception:  # noqa: BLE001 - 落账失败不能盖过 locked 本身
            pass
        return {"ok": False, "locked": True, "gate": which, "holder": holder,
                "age_min": lock.get("age_min"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    if lock.get("stale_cleared") or lock.get("degraded"):
        try:
            conn = root.connect()
            try:
                if lock.get("stale_cleared"):
                    ledger.event(conn, "gate.lock-stale-cleared", "gate:%s" % which,
                                 "前任 pid=%s ts=%s" % ((lock.get("holder") or {}).get("pid"),
                                                        (lock.get("holder") or {}).get("ts")))
                if lock.get("degraded"):
                    ledger.event(conn, "gate.lock-degraded", "gate:%s" % which,
                                 str(lock.get("degraded")))
                conn.commit()
            finally:
                conn.close()
        except Exception:  # noqa: BLE001
            pass
    try:
        if which == "1":
            return gates.integrate(root, archive=True, dry_run=args.dry_run)
        if which == "2":
            return gates.quota(root, dry_run=args.dry_run)
        if which == "3":
            return gates.distill(root, dry_run=args.dry_run)
        if which == "4":
            return gates.review(root, dry_run=args.dry_run)
        return gates.maintain(root, dry_run=args.dry_run)
    finally:
        proclock.release(root.path, "gate")


def cmd_bring_back(root, args) -> dict:
    """把休眠/归档的条目显式恢复成 active（回目录）。

    **为什么必须有 CLI 入口**：`gates.bring_back()` 一直存在，但没有任何命令
    能调到它——等于"文档说有恢复通道，用户实际没有"。门④ 一旦真正运行
    （H1 修复后），降级就是会发生的常态，没有恢复通道等于单向丢目录。
    """
    if root.readonly:
        return root.readonly_payload()
    from . import gates
    return gates.bring_back(root, args.name, reason=args.reason or "")


def cmd_memory_trace(root, args) -> dict:
    """memory_trace CLI（R9 §3.2，蓝图 §4③）：一个条目的来龙去脉——上游来源链
    （up=指向它的边，方向对读 rel 五边：superseded_by src=旧、dst=新，dst=ident
    时 other=它取代的旧版本；derived_from src=新、dst=来源，dst=ident 时
    other=演化自它的新版本）+ 下游影响面（down=它发出的边，两个方向对读）。

    数据单源 = ``rel.trace``（rel 是账本的物化视图，本命令零写）。**只读观测**：
    不进 hit 账（谱系查看不是检索命中，口径同 l1_search_hits 的「观测不算使用
    证据」）。id/name 双身份合并去重：superseded_by 边的 src 存文件名（gate_log
    target=old["name"]），条目面可能只认 fm.id——单查一个身份会漏边（
    store.items_true_at 同款双查纪律）。rel 表不在场/连接只读 → 空边返回
    （fail-open，同 rel.trace 契约）；缺席形态出 ``rel_available=false`` +
    ``reason`` 旗（2026-11-16 评审：fail-open 空边与「真没有谱系」不可区分，
    排障时账面不可信——缺席不假装）。``--limit`` 是**单身份**边数上限（rel.trace
    逐身份生效），双身份合并去重后至多 2×limit。"""
    it = root.item(args.id)
    if it is None:
        return {"ok": False, "error": "not-found", "id": args.id}
    import sqlite3
    from . import rel
    conn = root.connect_ro()
    try:
        # rel 表在场探测（sqlite_master 只读元查询，只读连接可执行）：rel 缺席
        # 时 rel.trace/true_at 全部 fail-open——空边 + valid_now=True 与「真没有
        # 谱系」不可区分，出旗分开两种形态。
        try:
            rel_available = conn is not None and conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='rel'"
            ).fetchone() is not None
        except sqlite3.Error:
            rel_available = False
        merged = {"up": [], "down": []}
        seen = set()
        idents = [w for w in dict.fromkeys([str(it.get("name") or ""),
                                            str(it["fm"].get("id") or "")]) if w]
        for who in idents:
            t = rel.trace(conn, who, limit=args.limit)
            for side in ("up", "down"):
                for e in t[side]:
                    # 去重键含双时态全维度（valid_at/invalid_at）：同秒
                    # SUPERSEDE→RESTORE→再 SUPERSEDE 会产同 (kind, other, ts)、
                    # 不同 invalid_at 的边——丢维度会吞掉「回滚后再取代」的边
                    # （2026-11-16 评审）。
                    key = (e["kind"], side, e["other"], e["ts"],
                           e["valid_at"], e["invalid_at"])
                    if key not in seen:
                        seen.add(key)
                        merged[side].append(e)
        valid_now = all(rel.true_at(conn, who, paths.today()) for who in idents)
    finally:
        if conn is not None:
            conn.close()
    fm = it["fm"]
    return {"ok": True, "id": fm.get("id") or it["name"], "name": it["name"],
            "kind": it.get("type"), "status": it.get("status"), "fate": fm.get("fate"),
            "valid_now": valid_now,
            "rel_available": rel_available,
            "reason": ("" if rel_available else
                       "rel 表不在场（库未跑过 rel.ensure）——up/down/valid_now "
                       "是 fail-open 空值/缺省，不代表没有谱系"),
            "up": merged["up"], "down": merged["down"],
            "edges": len(merged["up"]) + len(merged["down"])}


def cmd_handoff(root, args) -> dict:
    """`eco handoff <action>` —— 跨会话交接协议工具面（M4-G2-3，蓝图⑱/㉟）。

    机制单源在 handoff.py（M4-G1 交付：四步全落 sys 账 + rel 边，Report 只读
    投影）——本命令只做参数翻译，不复制任何协议逻辑。六动作一个工具：
    写面 contract/prepare/ack/outcome + 只读投影 report/pending。claim-once
    由库层唯一索引兜底（第二个 ack 落不了账），不在这里再造锁——蓝图㉟
    「工具面 ≤15」的兑现方式就是多原语共享一个入口，新原语照此并入。
    写步落账失败（前驱未落/步已落/账本 CHECK 世代拒收）按可预期校验失败
    回 exit 5（handoff._land 的 ValueError 已把三种拒绝分开译码，不吞）；
    rel 边落不成的 RuntimeError 上浮走 internal（exit 4）——假交付必须响。
    """
    from . import handoff
    act = args.action
    if act in ("report", "pending"):
        conn = root.connect_ro()
        try:
            if act == "report":
                rep = handoff.report(conn, task=args.task or None)
                return {"ok": True, "action": act, **rep}
            tasks = handoff.report(conn, task=args.task or None)["tasks"]
            rows = [t for t in tasks if t["status"] == "prepared"]
        finally:
            if conn is not None:
                conn.close()
        return {"ok": True, "action": act, "count": len(rows), "tasks": rows}
    if root.readonly:
        return root.readonly_payload()
    if not (args.task or "").strip() or not (args.session or "").strip():
        return {"ok": False, "error": "missing-id", "detail":
                "写步必须给 --task 与 --session（协议四步都有主语，空 id 不落账）",
                "exit": 5}
    if act == "outcome" and not (args.result or "").strip():
        return {"ok": False, "error": "missing-result", "detail":
                "outcome 必须给 --result（completed|failed|abandoned，枚举封死）",
                "exit": 5}
    conn = root.connect()
    try:
        if act == "contract":
            r = handoff.contract(conn, args.task, args.session,
                                 text=args.text, note=args.note)
        elif act == "prepare":
            r = handoff.prepare(conn, args.task, args.session,
                                text=args.text, note=args.note)
        elif act == "ack":
            r = handoff.ack(conn, args.task, args.session, note=args.note)
        else:
            r = handoff.outcome(conn, args.task, args.session, args.result,
                                note=args.note)
        conn.commit()
        return {"ok": True, "action": act, **r}
    except ValueError as exc:
        conn.rollback()
        return {"ok": False, "error": "handoff-rejected",
                "detail": str(exc)[:300], "exit": 5}
    finally:
        conn.close()


def cmd_catalog(root, args) -> dict:
    # effective scope **一次归一**，预算/过滤/回显同一口径：条目落库时 scope 已
    # 归一（norm_scope），旧实现过滤用原值、--role 回显用 norm_scope——传
    # "Proj Demo" 这类非归一 --scope 时两套口径对不上（预算查不到圈、条目过滤
    # 不到）。None（不带 --scope）语义不变 = 不按圈过滤。
    scope = store.norm_scope(args.scope) if args.scope else None
    budget, limit = store.circle_budget(root.path, scope or "global")
    payload = retrieve.catalog_payload(
        root.items(), limit=args.limit or limit, scope=scope,
        budget_chars=args.max_chars if args.max_chars is not None else budget,
        stats=retrieve.hit_stats(root.connect_ro()),
        l1=retrieve.l1_resident(root, mask=pii.inject_mask_enabled(root)),
        mask=pii.inject_mask_enabled(root))
    payload["ok"] = True
    if getattr(args, "role", None):
        # sa 兼容 P0：--role 时顶层回显 scope（与上面过滤/预算同一变量）。
        # items[] 七键与不带 --role 的顶层键序不动。
        payload["scope"] = scope or "global"
    if args.log_chars is not None and not root.readonly:
        from . import ledger
        conn = root.connect()
        try:
            ledger.log(conn, "inject_event", {
                "ts": paths.now(), "session": args.session or "", "source": "eco-catalog",
                "form": "catalog", "items": payload["count"],
                "chars": args.log_chars, "tokens": args.log_chars // 2,
                "ids": ",".join(i["id"] for i in payload["items"])[:500]})
            conn.commit()
        finally:
            conn.close()
    return payload


def cmd_load(root, args) -> dict:
    it = root.item(args.id)
    if it is None:
        return {"ok": False, "error": "not-found", "id": args.id}
    # **控制字符/ANSI 转义清洗**（M1-G3 评审必改）：root.item 直读文件不走
    # load_detail 的清洗，load 输出是注入 wire 面——\x1b（ESC ANSI）/\x02 等
    # 不可见字符原样透传就能在会话正文里夹带或混淆 payload。换行保留
    # （正文合法多行，口径与 load_detail 同一 strip_ctrl）。
    body = paths.strip_ctrl(it["body"])
    # **注入面掩码网关**（V7/⑯，2026-11-18 评审必改补挂）：load 是注入 wire
    # 面且目录行明文引导宿主"正文用 memory_load(id) 取"（charter 法则行）——
    # 只掩 inject 载荷不掩 load，掩码被自己指的路旁路。与 inject.assemble
    # 同一把 pii.mask（FS 真相源逐字节不动；掩码在截断前做，截断不回吐明文）。
    if pii.inject_mask_enabled(root):
        body, _mask_rules = pii.mask(body)
    # **正文硬上限**（二轮安全测试：15.8MB 手植 detail 一次 load 打爆上下文——
    # BODY_MAX 只约束门①整合通道，load 直读必须自带上限）
    try:
        load_cap = int(config.get(root.path, "LOAD_MAX_CHARS", config.LOAD_MAX_CHARS))
    except (TypeError, ValueError):
        load_cap = config.LOAD_MAX_CHARS
    truncated = False
    if len(body) > load_cap:
        body = body[:load_cap] + "\n…（超上限截断，全文在 detail/%s.md）" % it["name"]
        truncated = True
    out = {"ok": True, "id": it["fm"].get("id") or it["name"],
           "kind": it.get("type"), "scope": it.get("scope"),
           "status": it.get("status"), "body": body, "chars": len(body),
           "truncated": truncated}
    if not root.readonly:
        from . import ledger
        conn = root.connect()
        try:
            conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                         (paths.now(), out["id"], out["kind"], "load"))
            # 跨圈命中：routed 圈会话里 load 了另一圈的条目（设计文档 §6）
            it_scope = store.norm_scope(out.get("scope") or "global")
            routed = store.norm_scope(getattr(args, "routed", "") or "")
            if routed and it_scope and it_scope != "global" and it_scope != routed:
                ledger.circle_hit_log(conn, routed, it_scope, [out["id"]], "load")
            ledger.log(conn, "inject_event", {
                "ts": paths.now(), "session": args.session or "", "source": "eco-load",
                "form": "load", "items": 1, "chars": len(body),
                "tokens": len(body) // 2, "ids": out["id"]})
            conn.commit()
        finally:
            conn.close()
    return out


def cmd_search(root, args) -> dict:
    conn = root.connect_ro()
    stats = retrieve.hit_stats(conn) if conn is not None else {}
    if conn is not None:
        conn.close()
    # **L1 行也参与命中判定**（修复"L1 无人读"）：detail 命中先取一个大池子，
    # 与 L1 命中按分数合并排序后再截到 limit——否则池子先截断会让 L1 命中
    # 永远挤不进结果（或反过来）。
    pool = max(1, args.limit, 32)
    meta: dict = {}
    hits = retrieve.search(root.items(), args.query, limit=pool,
                           scope=args.scope, hit_stats=stats, meta=meta)
    # **注入面掩码网关**（V7/⑯，2026-11-18 评审必改补挂；2026-11-19 评审
    # 必改 7 修两处）：① 旗标显式传 `l1_resident`——缺省 True 会让
    # PII_INJECT_MASK=false 显式关闭对 L1 影子命中面不生效；② 同文去重键
    # **统一掩码口径**——mask 开时 L1 影子行是掩码文本、detail 侧键若用
    # 原文则同文键不匹配 → 去重失效、同段 promote 文本重复两行挤占注入
    # 预算（评审实测 dedup broken: True）。两侧同一把掩码后再取键；旗标
    # 关闭 = 原文键 = 逐字节旧行为。**掩码序（口径如实登记，二轮评审必改
    # ——原注释写反了）**：出 wire 的 line 掩码在去重之后、hit/inject_event
    # 记账**之前**（下方 mask 循环先行）——记账面按**掩码后文本**计
    # （inject_event 的 chars/tokens 是掩码后长度；掩码是确定性缩短替换，
    # 账面口径恒定，FS 真相源与 detail 命中行逐字节不动）。
    mask_on = pii.inject_mask_enabled(root)
    l1_hits = retrieve.l1_search_hits(
        retrieve.l1_resident(root, mask=mask_on), args.query)
    if l1_hits:
        # **同文去重**（漏洞扫描低#9）：promote 条目同时存在于 detail 与
        # MEMORY.md，两路都命中会让同一段文本出现两次（还挤占注入预算）。
        # 保留 detail 侧（可 load、有 hit 记账），丢弃 L1 影子命中。
        def _dk(line: str) -> str:
            return paths.norm_key(
                (pii.mask(line)[0] if mask_on else line) or "")[:30]
        detail_keys = {_dk(h.get("line") or "") for h in hits}
        l1_hits = [h for h in l1_hits if _dk(h.get("line") or "")
                   not in detail_keys]
        hits = sorted(hits + l1_hits, key=lambda x: -x["score"])
    # **截断无条件执行**（质量门①审查 P2）：L1 无命中时旧写法漏截，
    # `--limit 8` 会返回最多 32 条（pool 口径），注入账跟着虚增
    hits = hits[:max(1, args.limit)]
    if mask_on and hits:
        for h in hits:
            h["line"], _rules = pii.mask(h["line"])
    if hits and not root.readonly:
        from . import ledger
        conn = root.connect()
        try:
            # L1 命中没有可 load 的 id，也不构成"使用证据"——不进 hit 记账
            # 跨圈命中（circle_hit）：routed 圈 A 的会话命中了另一圈 B 的条目
            # ——驯化/桥接的唯一数据源（设计文档 §6）。global 条目不算跨圈。
            routed = store.norm_scope(getattr(args, "routed", "") or "")
            cross: dict[str, list] = {}
            for h in hits:
                if h.get("source") == "L1":
                    continue
                conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                             (paths.now(), h["id"], h["kind"], args.query[:120]))
                hsc = store.norm_scope(h.get("scope") or "global")
                if (routed and hsc and hsc != "global"
                        and hsc != store.norm_scope(routed)):
                    cross.setdefault(hsc, []).append(h["id"])
            for hsc, hit_ids in cross.items():
                ledger.circle_hit_log(conn, routed, hsc, hit_ids, "search")
            ledger.log(conn, "inject_event", {
                "ts": paths.now(), "session": args.session or "", "source": "eco-search",
                "form": "search", "items": len(hits),
                "chars": sum(len(h["line"]) for h in hits),
                "tokens": sum(len(h["line"]) for h in hits) // 2,
                "ids": ",".join(h["id"] for h in hits)[:500]})
            conn.commit()
        finally:
            conn.close()
    # 检索账上输出面（评审必改：此前「cmd_search 经 LAST_SEARCH 读账」的声明
    # 与实现不符——degraded/channels/channel_errors 到不了 eco search 输出面）。
    # 直传 meta 取账，**不读模块级 LAST_SEARCH**（serve 的 ThreadingHTTPServer
    # 下 clear/update 非原子，读全局会把潜伏竞态变真竞态）。五键恒在 +
    # channel_errors 仅扩展通道失败时出现的条件键，消费方按未知字段忽略即可。
    return {"ok": True, "query": args.query, "count": len(hits), "items": hits,
            "terms": retrieve.terms(args.query)[:8],
            "backend": meta["backend"], "channels": meta["channels"],
            "degraded": meta["degraded"], "reason": meta["reason"],
            "ms": meta["ms"],
            **({"channel_errors": meta["channel_errors"]}
               if meta.get("channel_errors") else {})}


def cmd_circles(root, args) -> dict:
    # **detail 只读一次**（热点 cmd_circles_perscope_full_reread）：旧写法每圈
    # `catalog_payload(root.items(), …)` 把全部 detail 重读解析一遍，O(圈数×条数)
    # ——一次读入后逐圈复用同一份（catalog_payload 不改 items，只是过滤排序）。
    all_items = root.items()
    counts: dict[str, int] = {}
    for it in all_items:
        if it.get("status") != "active":
            continue
        sc = it.get("scope") or "global"
        counts[sc] = counts.get(sc, 0) + 1
    cfg = store.load_circles(root.path)
    limit_idx = {store.norm_scope(c.get("id")): c for c in cfg.get("circles", [])}
    conn = root.connect_ro()
    stats = retrieve.hit_stats(conn) if conn is not None else {}
    if conn is not None:
        conn.close()
    items = []
    # 注入面掩码旗标一次读取（逐圈传给 catalog_payload，目录行 wire 面同款）
    mask_on = pii.inject_mask_enabled(root)
    for sc, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        budget, limit = store.circle_budget_from(cfg, sc)
        # **必须带真实 hit 统计**：空 stats 会让目录排序与 `catalog` 不同，
        # 于是这里算出的"目录占用"与插件真正注入的字符数对不上（实测差 58 字符）。
        payload = retrieve.catalog_payload(all_items, limit=limit, scope=sc,
                                           budget_chars=budget, stats=stats,
                                           mask=mask_on)
        items.append({
            "id": sc, "count": n,
            "declared": sc in limit_idx,
            "budget_chars": budget, "catalog_limit": limit,
            "catalog_count": payload["count"], "catalog_chars": payload["used_chars"],
            "readonly": store.circle_readonly_from(cfg, sc),
            "sources": (limit_idx.get(sc, {}) or {}).get("sources", []),
            "match": (limit_idx.get(sc, {}) or {}).get("match", {}),
            "display_name": (limit_idx.get(sc, {}) or {}).get("display_name", ""),
        })
    # 声明了但还没有条目的圈也要出现（否则 GUI 看不见"空圈"）
    for cid, c in limit_idx.items():
        if cid not in counts:
            budget, limit = store.circle_budget_from(cfg, cid)
            items.append({"id": cid, "count": 0, "declared": True,
                          "budget_chars": budget, "catalog_limit": limit,
                          "catalog_count": 0, "catalog_chars": 0,
                          "readonly": bool(c.get("readonly", False)),
                          "sources": c.get("sources", []),
                          "match": c.get("match", {}),
                          "display_name": c.get("display_name", "")})
    return {"ok": True, "count": len(items), "items": items,
            "global_budget_chars": cfg.get("global_budget_chars"),
            # 读侧降级必须可见（二轮安全测试：手改坏配置的用户看不到截断/损坏
            # 警示，命令输出装作"一切正常"）
            **({"warn": cfg["warn"]} if cfg.get("warn") else {}),
            **({"error": cfg["error"]} if cfg.get("error") else {}),
            # 尾段总闸的唯一权威出口（设计文档 §8）：插件从这里读，
            # **不许在 JS 里自定预算**——否则与核心口径漂移（条数/字符数的老坑）。
            "tail_max_chars": config.get(root.path, "CIRCLE_TAIL_MAX_CHARS",
                                         config.CIRCLE_TAIL_MAX_CHARS)}


def cmd_route(root, args) -> dict:
    role = getattr(args, "role", None)
    scope = store.route_circle(root.path, args.cwd, role=role) if args.cwd else "global"
    out = {"ok": True, "cwd": args.cwd or "", "scope": scope}
    if role:
        # sa 兼容 P0：--role 时回显 role（键在 scope 之后——不带 --role 的
        # 输出仍是 {ok,cwd,scope}，与基线逐字节一致）
        out["role"] = role
    return out


def cmd_charter(root, args) -> dict:
    """主圈物理法则段（多生态圈 · 设计文档 §2/§8）。

    三层常驻内容里**只有物理法则进这个命令**：气候（USER.md 摘要）与基础物种
    （MEMORY.md/全局目录）走既有 L1 pre-step 与目录段——它们随使用演化，
    进前缀会让字节稳定铁律破产。charter 文本 = 配置规则列表的确定性拼装，
    **同 root 同配置下字节恒定**（前缀缓存友好的前提）；改规则 = 改 eco.toml
    `[charter] charter_rules = [...]`（toml 短名归一要求键名自带 `charter_`
    前缀——写 `[charter] rules` 会静默无效，正是"死配置"教训的形态），
    代价一次重 prefill，由配置变更者有意承担。文本单源在 inject.charter_text
    （M1-G3-2 起注入两通道组装共用同一段 charter，杜绝两处拼装漂移）。
    """
    data = inject.charter_text(root)
    return {"ok": True, "schema": 1, "source": "charter",
            "text": data["text"], "chars": data["chars"],
            "rules": data["rules"], "version": __version__}


def cmd_inject(root, args) -> dict:
    """`eco inject` —— 注入两通道组装（M1-G3-2，蓝图 §3/§4㉚/㉔）。

    稳定前缀（charter+目录段）+ append-only 尾段（按需披露）+ 预算路由器 +
    四档披露（catalog 行→abstract→overview→全文）的 CLI 出口；机制与口径单源
    在 inject.assemble（模块 docstring 挂着 V4/㉚/㉔ 判据的对应关系）。
    `--query` 给出时宇宙排序走检索路径（与 `eco search` 同一条路）；不带时按
    目录排序（hits 降序→新近降序）。**写面只有 inject_event 一行**（同
    search/load 的落账款，随 INJECT_KEEP_DAYS 水位归档）——此前注"只读命令"
    是账面撒谎（评审 R2 指出）；只读探测用 --no-log。readonly 根不落账照常
    出载荷。
    `--prefix-manifest`：上一轮载荷的 inject.seal() 封存账（JSON 串；serve 的
    params 原生传 dict 亦认）——给出时前缀逐段核对封存 hash，变了/新的段降
    尾段（V4 回路的 CLI/serve 可达出口）。
    """
    manifest = getattr(args, "prefix_manifest", None)
    if isinstance(manifest, str):
        try:
            manifest = json.loads(manifest) if manifest.strip() else None
        except ValueError as exc:
            return {"ok": False, "error": "invalid",
                    "detail": "--prefix-manifest 不是合法 JSON：%s" % exc}
    if manifest is not None and not isinstance(manifest, dict):
        # 合法 JSON 但不是对象（[1,2]/"x"/5）：坏在类型层，与非法 JSON 同归
        # invalid——漏进 assemble 的 .get() 就是 internal+trace，错型分层
        # 不一致。serve 的 params 原生传非 dict 同经此处，一条校验两通道覆盖。
        return {"ok": False, "error": "invalid",
                "detail": "--prefix-manifest 必须是 JSON 对象（inject.seal 的"
                          "封存账 {key: hash}），实得 %s" % type(manifest).__name__}
    return inject.assemble(
        root, scope=getattr(args, "scope", None), query=args.query or "",
        budget_tokens=args.budget_tokens,
        session=args.session or "", prefix_manifest=manifest,
        log_event=not args.no_log)


def cmd_circle_attach(root, args) -> dict:
    """挂载圈（agent 主导激活的服务端，设计文档 §4）。

    **校验 fail-closed**：未声明的圈、`attachable: false` 的圈一律拒绝——
    attach 是跨圈可见性的授权动作，必须显式声明在案。成功 = 落账
    （`circle.attach`）+ 返回该圈目录载荷（该圈 + global，绝不含第三圈）。
    """
    if root.readonly:
        return root.readonly_payload()
    from . import ledger
    cid = store.norm_scope(getattr(args, "circle", ""))
    if not cid or cid == "global":
        return {"ok": False, "error": "invalid-circle", "circle": cid,
                "detail": "global 无需挂载（对所有圈可见）", "exit": 5}
    declared = {store.norm_scope(c.get("id")): c
                for c in store.load_circles(root.path).get("circles", [])}
    c = declared.get(cid)
    if c is None:
        return {"ok": False, "error": "undeclared-circle", "circle": cid,
                "detail": "未在 circles.json 声明的圈不可挂载（没声明就不猜）", "exit": 5}
    if c.get("attachable") is False:
        return {"ok": False, "error": "not-attachable", "circle": cid,
                "detail": "该圈声明了 attachable: false（只可写不可挂）", "exit": 5}
    routed = store.norm_scope(getattr(args, "routed", "") or "")
    conn = root.connect()
    try:
        ledger.event(conn, "circle.attach", cid,
                     "routed=%s session=%s" % (routed or "-",
                                               getattr(args, "session", "") or "-"))
        conn.commit()
    finally:
        conn.close()
    budget, limit = store.circle_budget(root.path, cid)
    conn = root.connect_ro()
    stats = retrieve.hit_stats(conn) if conn is not None else {}
    if conn is not None:
        conn.close()
    payload = retrieve.catalog_payload(root.items(), limit=limit, scope=cid,
                                       budget_chars=budget, stats=stats,
                                       mask=pii.inject_mask_enabled(root))
    return {"ok": True, "circle": cid,
            "declared": True, "attachable": True, "routed": routed,
            "readonly": store.circle_readonly(root.path, cid),
            "count": payload["count"], "total": payload["total"],
            "items": payload["items"],
            "text": retrieve.render_catalog_text(payload, limit=limit)}


def cmd_circle_detach(root, args) -> dict:
    """分离圈：落账（`circle.detach`）。分离不撤回历史注入——append-only，
    旧消息随 compaction 自然滚出（设计文档 §4）。"""
    if root.readonly:
        return root.readonly_payload()
    from . import ledger
    cid = store.norm_scope(getattr(args, "circle", ""))
    if not cid:
        return {"ok": False, "error": "invalid-circle", "circle": "", "exit": 5}
    conn = root.connect()
    try:
        ledger.event(conn, "circle.detach", cid,
                     "session=%s" % (getattr(args, "session", "") or "-"))
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "circle": cid}


def cmd_circles_stats(root, args) -> dict:
    """跨圈命中聚合（驯化/桥接的数据源，设计文档 §6）。

    按 (routed, scope) 聚合 `circle_hit`：A 圈会话里命中了 B 圈条目多少次。
    `count ≥ CIRCLE_ATTACH_SUGGEST_AFTER` → `suggest=true`——宇宙泡的
    "泡间桥接"与未来的驯化建议都从这里取数。只读。
    """
    conn = root.connect_ro()
    try:
        threshold = int(config.get(root.path, "CIRCLE_ATTACH_SUGGEST_AFTER",
                                   config.CIRCLE_ATTACH_SUGGEST_AFTER))
    except (TypeError, ValueError):
        threshold = config.CIRCLE_ATTACH_SUGGEST_AFTER
    # 阈值毒性下限（二轮安全测试：配 0 → 全部行 suggest:true 刷社工信号）
    if threshold < 1:
        threshold = 1
    rows, rows_err = [], ""
    if conn is not None:
        try:
            # suggest 按 **distinct id** 计数（二轮安全测试：同一 id 反复检索
            # 能把 hits 刷到 1200 伪造"建议挂载"——去重后的"真看过几条"才有资格建议）
            raw = conn.execute(
                "SELECT routed, scope, count(*), count(DISTINCT id), max(ts) "
                "FROM circle_hit GROUP BY routed, scope ORDER BY 3 DESC").fetchall()
            for routed, scope, n, distinct, last_ts in raw:
                rows.append({"routed": str(routed or ""), "scope": str(scope or ""),
                             "hits": int(n or 0), "distinct": int(distinct or 0),
                             "last_ts": str(last_ts or ""),
                             "suggest": int(distinct or 0) >= threshold})
        except Exception as exc:  # noqa: BLE001 - 坏表不该让快照崩
            rows, rows_err = [], str(exc)[:120]
        finally:
            conn.close()
    else:
        rows_err = "no-ledger"
    total = len(rows)
    # **limit 语义修正**（漏洞扫描低#4）：负数 limit 走 Python 负切片、
    # count 不随截断变——count = 截断后行数，total = 聚合总行数。
    try:
        limit = max(0, int(getattr(args, "limit", 0) or 0) or 50)
    except (TypeError, ValueError):
        limit = 50
    rows = rows[:limit]
    return {"ok": True, "count": len(rows), "total": total, "rows": rows,
            "suggest_after": threshold,
            **({"warn": rows_err} if rows_err else {})}


def cmd_l1(root, args) -> dict:
    """L1 常驻段载荷 + 插件首轮注入文本（唯一出口，§ 语义不进 JS）。

    预算默认 `L1_INJECT_BUDGET_CHARS`（1500）：目录段是 600 字符口径，
    L1 是常驻层、配额由门② 管，注入预算单独给。超限按 § 段截断并标注
    （retrieve.render_l1_injection）。**只读**——L1 的写入只属于四道门。
    """
    l1 = retrieve.l1_resident(root, mask=pii.inject_mask_enabled(root))
    try:
        budget = int(args.budget) if getattr(args, "budget", 0) else \
            int(config.get(root.path, "L1_INJECT_BUDGET_CHARS",
                           config.L1_INJECT_BUDGET_CHARS))
    except (TypeError, ValueError):
        budget = config.L1_INJECT_BUDGET_CHARS
    # sa 兼容 P1：--role 时注入文本按角色分野（Router 气候段先进前缀）；
    # memory/user 两键归属语义与 sections[] 的 text/hash 载体不动——
    # 插件 {file}:{hash} 增量指纹账靠它们（plugin/index.js:722-830）
    text, truncated, omitted = retrieve.render_l1_injection(
        l1, max(60, budget), role=getattr(args, "role", None))
    return {"ok": True, "budget_chars": max(60, budget),
            "inject_text": text, "truncated": truncated, "omitted_sections": omitted,
            "memory": l1["memory"], "user": l1["user"],
            "total_chars": l1["total_chars"]}


def cmd_materialize(root, args) -> dict:
    if root.readonly:
        return root.readonly_payload()
    return retrieve.materialize(root, limit=args.limit or 0,
                                budget_chars=args.max_chars or 0)


def cmd_stats(root, args) -> dict:
    items = root.items()
    by_status: dict[str, int] = {}
    by_scope: dict[str, int] = {}
    for it in items:
        by_status[it.get("status", "?")] = by_status.get(it.get("status", "?"), 0) + 1
        by_scope[it.get("scope", "global")] = by_scope.get(it.get("scope", "global"), 0) + 1
    out = {"ok": True, "root": str(root.path), "readonly": root.readonly,
           "version": __version__, "detail": len(items),
           "pending": sum(1 for _ in store.iter_candidates(root.pending)),
           "by_status": by_status, "by_scope": by_scope}
    conn = root.connect_ro()
    if conn is not None:
        try:
            for t, key in (("gate_log", "gate1"), ("quota_log", "gate2"),
                           ("distill_log", "gate3"), ("review_log", "gate4")):
                out[key] = conn.execute("SELECT count(*) FROM %s" % t).fetchone()[0]
            out["injects"] = conn.execute("SELECT count(*) FROM inject_event").fetchone()[0]
            out["hits"] = conn.execute("SELECT count(*) FROM hit").fetchone()[0]
            out["packs"] = conn.execute("SELECT count(*) FROM pack").fetchone()[0]
        except Exception:  # noqa: BLE001 - 只读口径，缺表不算错
            pass
        finally:
            conn.close()
    return out


# **health 的 detail 快照**（v3.4.2 热点 health_double_read_detail 第二刀）：
# 实测分解（bench 读侧沙盒 300 条）：load_detail 一遍 ≈ 84ms ≈ health 全命令，
# 其中仅 read_text×300 ≈ 36ms——Windows 逐文件 open/close 的固定税，解析压到零
# 也过不了线。GUI 健康面板**轮询**这条命令（GUI-G2），两次轮询之间 detail 通常
# 纹丝不动 → 把「逐文件重读解析」换成「scandir 签名校验」：签名 = 目录路径 +
# (文件名, 大小, mtime_ns)，全部一致才复用上次的 (items, damaged)。仓库写路径
# 全部走 write_atomic（os.replace）→ mtime 必变；手改/半截写同理——H2 的
# "损坏必须可见"不受影响。实测签名校验 ≈ 1ms/300 条（scandir 的 stat 取目录
# 枚举自带元数据，不逐个打开文件）；冷路径（首次/有变更）照旧全量读一遍。
# **只服务 health 的轮询面**——门/检索等必须见 fresh 的读路径不经过这里。
_HEALTH_SNAP: dict = {"key": None, "items": [], "damaged": []}


def _detail_snapshot(root) -> tuple[list[dict], list[dict]]:
    """cmd_health 专用的 detail 快照：签名一致即复用，否则全量重读并记住。

    文件名过滤用 fnmatch 对齐 `glob("*.md")` 的平台大小写语义；目录内 symlink
    不在写路径形态里（stat 取 link 自身、read_text 取目标——有 symlink 就别用
    它装 detail）。scandir 失败（目录不存在等）不缓存，交回全量路径原口径处理。
    """
    d = root.detail
    try:
        entries = []
        with os.scandir(d) as it:
            for e in it:
                if fnmatch.fnmatch(e.name, "*.md"):
                    st = e.stat(follow_symlinks=False)
                    entries.append((e.name, st.st_size, st.st_mtime_ns))
        entries.sort()
    except OSError:
        return store.load_detail(d)
    key = (str(d), tuple(entries))
    if _HEALTH_SNAP["key"] == key:
        return _HEALTH_SNAP["items"], _HEALTH_SNAP["damaged"]
    damaged: list[dict] = []
    items = store.load_detail(d, damaged)
    _HEALTH_SNAP.update(key=key, items=items, damaged=damaged)
    return items, damaged


def cmd_health(root, args) -> dict:
    """健康快照。**任何单项失败都不能让整个快照失败**（GUI 会白屏）。"""
    from . import gates, ledger, proclock
    notes: list[str] = []
    conn = None
    recon = None
    lock_state: dict = {"held": False}
    last_blocked = None
    try:
        conn = root.connect_ro()
    except Exception as exc:  # noqa: BLE001 - 坏库不该让 health 崩
        notes.append("账本读不了：%s" % str(exc)[:120])
    try:
        try:
            gate = ledger.gate_status(conn, stale_days=config.effective_gate_stale_days())
        except Exception as exc:  # noqa: BLE001
            notes.append("四门判定失败：%s" % str(exc)[:120])
            gate = ledger.gate_status(None)
        try:
            inject = ledger.inject_summary(conn) if conn is not None else {}
        except Exception as exc:  # noqa: BLE001
            notes.append("注入账读取失败：%s" % str(exc)[:120])
            inject = {}
        try:
            cost = ledger.cost_summary(conn) if conn is not None else {"rows": []}
        except Exception as exc:  # noqa: BLE001
            notes.append("成本账读取失败：%s" % str(exc)[:120])
            cost = {"rows": []}
        # **L1 消费端对账**（v17 对照 · 第 10 步）：账本声称 promote 进 L1 的
        # 条目必须"还在 L1 或有挤出账"。L1 无人读修好之后，这是 L1 唯一剩下的
        # 失真通道——写了、账上有、读者读不到，没有这道核对谁也不会发现。
        try:
            recon = gates.l1_reconcile(root, conn) if conn is not None else None
        except Exception as exc:  # noqa: BLE001
            notes.append("L1 对账失败：%s" % str(exc)[:120])
            recon = None
        # **门锁可见性**：当前持锁（并发会被挡）+ 上次被锁挡的记录（24h 内才报，
        # 否则一次历史阻塞永久挂在高频快照里）。
        try:
            lock_state = proclock.status(root.path, "gate")
            last_blocked = (ledger.last_event(conn, "gate.lock-blocked")
                            if conn is not None else None)
        except Exception as exc:  # noqa: BLE001
            notes.append("锁状态读取失败：%s" % str(exc)[:120])
            lock_state, last_blocked = {"held": False}, None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
    # **H2：损坏的 detail 必须可见**。它们已被排除在目录/检索/门外（不再以
    # 「scope=global」身份泄漏），但"看不见"不等于"没发生"——不报出来就永远修不好。
    # items 与损坏清单同源于一次读取传递；轮询面上再叠 _detail_snapshot 的
    # 签名快照——GUI 反复轮询之间 detail 不变时不逐文件重读（首次照旧全量）。
    try:
        items, damaged = _detail_snapshot(root)
    except Exception as exc:  # noqa: BLE001
        notes.append("detail 读取失败：%s" % str(exc)[:120])
        items, damaged = [], []
    if damaged:
        notes.append("%d 条 detail 损坏（已隔离，不进目录/检索）：%s"
                     % (len(damaged), "、".join(d["id"] for d in damaged[:5])))
    status = "ok"
    # **R4 迁移窗口标记**（评审必改）：四门计数走 ledger_events，旧库在迁移前
    # 读侧全零是「待迁移」不是「真死」——needs_migrate 由 gate_status 带出，
    # 这里透传到输出并落一条 note，运维据此先跑 `eco migrate-ledger`。
    # 键同样条件出现（仅旧形态库）：health 的输出被 sa 契约 golden 逐字节
    # 钉住（tests/test_sa_contract.py golden[4]），统一形态不得多键。
    needs_migrate = bool(gate.get("needs_migrate"))
    if needs_migrate:
        notes.append("账本仍是旧五表形态（未迁移）：ledger_events 尚空，四门读侧"
                     "计数全零不代表门真死——跑 `eco migrate-ledger` 完成一次性迁移")
    for g in gate["gates"]:
        if g["dead"]:
            status = "warn"
            notes.append("%s 空转：%s" % (g["name"], g["reason"]))
    if damaged:
        status = "warn"
    # M5-G4-1 授权（dwfq-4bd60d02-1），healthy 输出逐字节冻结：损伤可见性收口
    # ——⑮ 启动校验器拒启（root.damage：registry/acl 四类损毁）与 ⑥
    # circles.json 损坏（load_circles 的 damaged 标记）在此亮 warn；健康根
    # 两个条件都不成立，本块零输出，health 与旧版逐字节一致（sa golden 前提）。
    try:
        circ = store.load_circles(root.path)
    except Exception:  # noqa: BLE001 - 坏圈配置不该让 health 崩
        circ = {}
    damage = list(getattr(root, "damage", None) or [])
    if circ.get("damaged"):
        damage.append({"file": "circles.json", "cls": 0,
                       "why": str(circ.get("error") or circ.get("warn") or "corrupt")})
    if damage:
        status = "warn"
        notes.append("根配置损伤（写阀/启动校验已 fail-closed，修复后自动解除）：%s"
                     % "、".join("%s:%s" % (d["file"], d["why"]) for d in damage))
    if recon is not None and not recon.get("ok"):
        # 对账没跑成（坏库/查询失败）必须可见，但 warn 与否交给既有坏库告警——
        # 这里只落 note，不重复报警。
        notes.append("L1 对账没跑成：%s" % recon.get("why"))
    elif recon is not None and recon.get("missing"):
        status = "warn"
        notes.append("L1 对账：%d 条 promote 声称进 L1，但既不在 MEMORY.md 也无挤出账"
                     "（手改/丢失？重跑门②可回填）：%s"
                     % (len(recon["missing"]),
                        "、".join(m["id"] for m in recon["missing"][:5])))
    if lock_state.get("held"):
        notes.append("四门锁当前被持有（pid=%s，%s 分钟）——此期间的并发门运行会被挡"
                     % (lock_state.get("pid"), lock_state.get("age_min")))
    if last_blocked:
        age = paths.days_between(last_blocked.get("ts") or "")
        if age is not None and age <= 1.0:
            notes.append("上次四门被锁挡：%s（%s）"
                         % (last_blocked.get("ts"),
                            last_blocked.get("target") or last_blocked.get("detail")))
    try:
        mat = retrieve.read_materialized(root, "global")
    except Exception:  # noqa: BLE001
        mat = None
    if mat is None and items:
        notes.append("物化视图缺失或过期（.eco/catalog/global.json）——插件会注入不到目录")
        status = "warn" if status == "ok" else status
    return {"ok": True, "root": str(root.path), "version": __version__,
            "readonly": root.readonly, "status": status, "notes": notes,
            "gates": gate, "inject": inject, "cost": cost,
            "detail": len(items),
            # **增量字段，不改既有结构**：GUI 侧照旧读 detail/status/notes，
            # 需要细看时再读 damaged[]。H2 的"隔离"在这里是**可观测的**。
            "damaged": damaged,
            "materialized": mat is not None,
            "l1_reconcile": recon,
            "gate_lock": {**lock_state, "last_blocked": last_blocked},
            # R4 迁移窗口标记：仅旧形态库出现（顶层直读位）；统一形态不带键，
            # sa 契约 golden（golden[4]）逐字节不动。
            **({"needs_migrate": True} if needs_migrate else {}),
            # M5-G4-1 授权（dwfq-4bd60d02-1）：损伤明细仅拒启/损坏根出现
            # （registry/acl 四类 + circles damaged），健康根不带键。
            **({"damage": damage} if damage else {}),
            "schema": rootmod.SCHEMA_VERSION}


def cmd_version(root, args) -> dict:
    """版本自检：**八处**版本位必须一致（A2A §B5 从纪律变成检查）。"""
    from . import version as vmod
    return vmod.report(root)


def cmd_circles_write(root, args) -> dict:
    """圈配置写入口（GUI G4 唯一通道）。

    **读不到就给错误，不要 fail-open 成空配置**：
    旧写法 `json.loads(read_text(file) or "{}")` 在文件不存在/不可读时得到 `{}`，
    于是"改一个不存在的文件"会**把全部圈配置静默清空**（有 .bak 可回滚，但调用方
    收到的信号是成功——这类"成功其实是清空"的 API 迟早会吃掉人的配置）。
    显式空对象也不接受：空配置不是合法意图，改成 `--json '{}'` 才会（那至少是明确的）。
    """
    from . import ledger
    if root.readonly:
        return root.readonly_payload()
    if args.file:
        fp = Path(args.file)
        if not fp.is_file():
            return {"ok": False, "error": "file-unreadable",
                    "detail": "文件不存在：%s" % fp, "exit": 5}
        raw = paths.read_text(fp)
        if not raw.strip():
            return {"ok": False, "error": "file-empty",
                    "detail": "文件为空：%s" % fp, "exit": 5}
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            # RecursionError：深嵌套爆栈也归 invalid rc=5（二轮安全测试 R6 小疵：
            # 落成 internal rc=4 会误导成"程序坏了"——这是可预期的坏输入）
            return {"ok": False, "error": "bad-json", "detail": str(exc)[:200], "exit": 5}
    else:
        if not (args.json or "").strip():
            return {"ok": False, "error": "no-input",
                    "detail": "必须给 --file 或 --json（不写就是不写，别猜）", "exit": 5}
        try:
            data = json.loads(args.json)
        except (ValueError, RecursionError) as exc:
            return {"ok": False, "error": "bad-json", "detail": str(exc)[:200], "exit": 5}
    if not isinstance(data, dict):
        return {"ok": False, "error": "invalid", "detail": "顶层必须是对象", "exit": 5}
    errs = store.validate_circles(data)
    if errs:
        return {"ok": False, "error": "invalid", "errors": errs, "exit": 5}
    p = store.save_circles(root.path, data)
    conn = root.connect()
    try:
        ledger.event(conn, "circles.write", str(p), "n=%d" % len(data.get("circles", [])))
        conn.commit()
    finally:
        conn.close()
    retrieve.materialize(root)
    return {"ok": True, "path": str(p), "circles": len(data.get("circles", []))}


def cmd_pack(root, args) -> dict:
    from . import packs
    if args.action == "list":
        return packs.list_packs(root, verify=not args.no_verify)
    if root.readonly:
        return root.readonly_payload()
    if args.action == "install":
        if not args.dir:
            return {"ok": False, "error": "install 需要 --dir"}
        res = packs.install(root, args.dir, mode=args.mode, enable=not args.disabled)
        return res if res.get("ok") else dict(res, exit=5)
    if args.action in ("enable", "disable"):
        if not args.id:
            return {"ok": False, "error": "%s 需要 --id" % args.action}
        return packs.enable(root, args.id, args.action == "enable")
    if args.action == "uninstall":
        if not args.id:
            return {"ok": False, "error": "uninstall 需要 --id"}
        return packs.uninstall(root, args.id)
    if args.action == "mounted":
        return {"ok": True, "entries": packs.mounted_entries(root, args.scope)}
    return {"ok": False, "error": "unknown-pack-action"}


def cmd_prune(root, args) -> dict:
    if root.readonly:
        return root.readonly_payload()
    from . import ledger, wal
    conn = root.connect()
    try:
        n = ledger.prune_hit(conn, keep_days=int(
            config.get(root.path, "HIT_KEEP_DAYS", config.HIT_KEEP_DAYS)))
        n2 = ledger.prune_circle_hit(conn, keep_days=int(
            config.get(root.path, "CIRCLE_HIT_KEEP_DAYS", config.CIRCLE_HIT_KEEP_DAYS)))
        n3 = ledger.prune_inject_event(conn, keep_days=int(
            config.get(root.path, "INJECT_KEEP_DAYS", config.INJECT_KEEP_DAYS)))
        moved = 0
        for target in (root.memory_md, root.user_md):
            moved += len(paths.prune_backups(target, config.BACKUP_KEEP))
        ledger.event(conn, "prune", "hit",
                     "deleted=%d circle_hit=%d inject_event=%d moved_backups=%d"
                     % (n, n2, n3, moved))
        conn.commit()
    finally:
        conn.close()
    # WAL 意图账压缩（M5-G3 接线批接线第三原语）：保留在途意图 + 窗口内带 key
    # 凭据，其余裁掉——收账与 pii ledger 旗标同款纪律：失败不炸主账归档，
    # 缺口以 wal_prune_error 旗标现身不静默。
    out = {"ok": True, "hit_rows_deleted": n, "circle_hit_rows_deleted": n2,
           "inject_event_rows_deleted": n3, "backups_archived": moved}
    wp = wal.prune(root.path)
    out["wal_kept"] = wp.get("kept")
    out["wal_dropped"] = wp.get("dropped")
    out["wal_torn"] = wp.get("torn")
    if not wp.get("ok"):
        out["wal_prune_error"] = str(wp.get("detail") or wp.get("error"))[:200]
    return out


# ── M5-G3 数据安全接线批（蓝图⑰ 机制行字面主体的 CLI 面）────────────────
# backup/restore（恢复演练）、chain-verify（审计链验证必红的运维消费点）、
# wal-replay（意图账重启对账）——全部是治理/运维通道（OPS_FACE，不在工具面
# 计数口径），机制单源在 backup.py / ledger.py / wal.py，这里只做 CLI 出口。

def cmd_backup(root, args) -> dict:
    from . import backup
    if getattr(args, "drill", False):
        # 恢复演练（蓝图⑰「eco backup/restore 演练」）：真根只读复制沙盒跑
        # 完整周期，回执 ok=True 即「恢复演练 diff 为空」达成；沙盒保留，
        # 路径在回执 sandbox 字段。
        return backup.drill(root.path)
    return backup.snapshot(root)


def cmd_restore(root, args) -> dict:
    from . import backup
    return backup.restore(root, args.snapshot)


def cmd_chain_verify(root, args) -> dict:
    """审计链读侧验证的运维消费点（M5-G3-1「链验证必红」从库内原语走到
    运维面）：verify_chain 回执原样上报，ok=False → exit 4 红。"""
    from . import ledger
    db = root.db
    if not db.is_file():
        # 从未落账的根没有可验证的链：如实报 0 覆盖，不假装验证也不误红
        # （verify_chain 的 conn 不可用=ok False 是「账在而验不了」的口径）。
        return {"ok": True, "covered": 0, "uncovered": 0, "orphaned": 0,
                "broken": 0, "genesis": None, "head": None,
                "reason": "db-missing-no-ledger", "db": str(db)}
    conn = ledger.open_ro(db)
    try:
        return ledger.verify_chain(conn)
    finally:
        if conn is not None:
            conn.close()


def cmd_wal_replay(root, args) -> dict:
    """意图账重启对账（M5-G3-2 的零丢失出口走到运维面）：在途意图按账序补
    执行（当前注册面 = deposit 执行器，未知动作留账计数上报）。errors 在场
    = 有意图没收敛成 → ok 折叠 False（exit 4 红）——wal.replay 自身的
    ok:True 是「对账跑完」不是「全部收敛」，CLI 面按运维语义折叠。"""
    # **拒启阀（M5-G4 评审必改）**：补执行也是写命令——拒启根上 replay 曾绕过
    # 只读阀把在途意图真写进 pending（沙盒实证手植意图 replayed=1）。与既有
    # 写命令同一只读阀出口（exit 3 + damage 明细），修复通道照旧。
    if root.readonly:
        return root.readonly_payload()
    from . import wal
    out = wal.replay(root.path, {"deposit": _deposit_effect(root)})
    if out.get("errors"):
        out["ok"] = False
    return out


# ── ⑬ 技能蒸馏闭环（M7-G1-1；蓝图 §4⑬ 机制行的 CLI 面）────────────────
# distill（挖掘一班）/list（review inbox 清单）/recall（相似任务召回）/review
# （人审 approve+投影 / reject 留档）——机制单源在 skills.py，这里只做 CLI
# 出口。治理/运维通道（OPS_FACE，不在工具面计数口径；授权 dwfq-83f5e66e-1，
# CHANGELOG「CLI 新增 skills 子命令」条目是 golden 更新的合法性来源）。

def cmd_skills(root, args) -> dict:
    from . import skills
    action = args.action
    if action in ("distill", "review") and root.readonly:
        # 写面入口只读阀先答（distill 落草案、review 裁决+投影）；list/recall
        # 是读面，拒启根按「体检而非毁库」设计照常可查。
        return root.readonly_payload()
    if action == "distill":
        out = skills.distill(
            root,
            sessions=Path(args.sessions) if args.sessions else None,
            # is not None 判空（truthy 判定把 --min-support 0 静默吞成缺省）+
            # 负值钳 1（cluster 支持度过滤对负值恒真=每个跨 2 会话窗口都落
            # 草案，大日志写爆——2026-11-23 三轮评审必改；distill 机制侧同款
            # 钳制防程序化调用直通）
            min_support=(max(1, int(args.min_support))
                         if args.min_support is not None
                         else skills.MIN_SUPPORT))
        return out if out.get("ok") else dict(out, exit=3)
    if action == "list":
        out = skills.list_skills(root, status=args.status)
        return out if out.get("ok") else dict(out, exit=2)
    if action == "recall":
        if not str(args.query or "").strip():
            return {"ok": False, "error": "invalid",
                    "detail": "recall 需要 --query（任务描述）", "exit": 2}
        return {"ok": True, "query": args.query,
                "hits": skills.recall(root, args.query, k=args.k)}
    if action == "review":
        if not args.id or not args.decision:
            return {"ok": False, "error": "invalid",
                    "detail": "review 需要 --id 与 --decision（approve|reject）",
                    "exit": 2}
        out = skills.review(root, args.id, args.decision,
                            reviewer=args.reviewer, note=args.note)
        return out if out.get("ok") else dict(out, exit=out.get("exit", 4))
    return {"ok": False, "error": "unknown-skill-action"}


def cmd_attach(root, args) -> dict:
    """`eco attach` —— 附件摄取（蓝图 §4⑫ · M7-G3-1）：sha256 内容寻址+六模态
    统一管线+caption/OCR 入 FTS5 索引+门① provenance=attach。机制单源
    attachment.py；写面入口只读阀先答。attachment 惰性 import（错峰合入，
    cli_startup_import_chain 同款口径——attach 不进高频命令的 import 链）。"""
    from . import attachment   # 惰性（错峰）：同 gates/packs/ledger 的懒取惯例
    if root.readonly:
        return root.readonly_payload()
    try:
        out = attachment.ingest(root, Path(args.path), modality=args.modality,
                                caption=args.caption or "", ocr=args.ocr,
                                session=args.session, scope=args.scope,
                                failed=args.failed)
    except ValueError as exc:   # 未知模态等词汇表违约（exit 5 校验失败档）
        return {"ok": False, "error": "invalid", "detail": str(exc)[:200],
                "exit": 5}
    return out if out.get("ok") else dict(out, exit=4)


def cmd_models(root, args) -> dict:
    """`eco models` —— 模型管理器（蓝图 §4㉛ · M7-G4-1）：pull/verify/status
    三动作。机制单源 models.py；models/http.client 惰性 import（错峰合入，
    cli_startup_import_chain 同款口径——models 不进高频命令的 import 链；
    http.client 原在模块顶层，仅 cmd_models 异常捕获用到却让全部高频命令
    陪付启动税——评审必改 2026-11-27 挪进函数体）。"""
    from . import models   # 惰性（错峰）：同 attachment/gates 的懒取惯例
    import http.client   # 惰性（仅本命令异常捕获面用，同上口径）
    action = args.action
    if action == "pull":
        # 写面入口只读阀先答（pull 落权重+清单/锁定/旗标三件）；status/verify
        # 是读/体检面，拒启根按「体检而非毁库」设计照常可查。
        if root.readonly:
            return root.readonly_payload()
        if not str(args.manifest or "").strip():
            return {"ok": False, "error": "invalid", "exit": 2,
                    "detail": "pull 需要 --manifest（模型清单 json 路径/"
                              "URL）——显式拉取不做静默下载"}
        try:
            spec = models.read_manifest_spec(args.manifest)
        except ValueError as exc:   # 清单缺失/坏 json/校验不过（exit 2 用法档）
            return {"ok": False, "error": "invalid",
                    "detail": str(exc)[:200], "exit": 2}
        except http.client.HTTPException as exc:   # https 清单半截流（评审必改
            # 2026-11-24 ⑧b：非 OSError 子类，读面同要回执不要 traceback）
            return {"ok": False, "error": "io-error",
                    "detail": str(exc)[:200], "exit": 4}
        try:
            out = models.pull(root, spec, source=args.from_src, force=args.force)
        except (OSError, http.client.HTTPException) as exc:   # 盘满/权限等 IO
            # 面 + 弱网半截流（评审必改 2026-11-24：CLI 出口要回执不要
            # traceback——pull 回执合同 {ok:false,error,exit}）
            return {"ok": False, "error": "io-error",
                    "detail": str(exc)[:200], "exit": 4}
        return out if out.get("ok") else dict(out, exit=out.get("exit", 4))
    if action == "verify":
        try:
            out = models.verify(root, tier=args.tier)
        except OSError as exc:   # 权重件被占/权限（_hash_verdicts p.open 面）
            return {"ok": False, "error": "io-error",
                    "detail": str(exc)[:200], "exit": 4}
        return out if out.get("ok") else dict(out, exit=out.get("exit", 4))
    if action == "status":
        try:
            out = models.status(root)
        except OSError as exc:   # 同 verify：体检面 io-error 收回执不裸穿
            return {"ok": False, "error": "io-error",
                    "detail": str(exc)[:200], "exit": 4}
        return out if out.get("ok") else dict(out, exit=4)
    return {"ok": False, "error": "unknown-model-action"}


# ── ⑲ 记忆编辑与人工修正（M8-G2-4；蓝图 §4⑲ 机制行的 CLI 面）──────────
# propose（编辑提案入队）/inbox（统一清单）/decide（人审裁决：CAS+terminal+
# 高危强制人审+延迟窗）——机制单源在 review.py，这里只做 CLI 出口。治理/
# 运维通道（OPS_FACE，不在工具面计数口径；授权随组提交的 CHANGELOG 条目，
# skills/attach/models 先例）。inbox/decide 的只读阀口径：inbox 是读面，
# 拒启根照常可查（体检而非毁库）；propose/decide 是写面，readonly 先答。

def cmd_review(root, args) -> dict:
    from . import review   # 惰性（错峰合入，cli_startup_import_chain 同款口径）
    action = args.action
    if action in ("propose", "decide") and root.readonly:
        # 写面入口只读阀先答（propose 落提案、decide 裁决+生效）；inbox 是
        # 读面，拒启根按「体检而非毁库」设计照常可查。
        return root.readonly_payload()
    if action == "propose":
        if not str(args.id or "").strip():
            return {"ok": False, "error": "invalid",
                    "detail": "propose 需要 --id（detail 条目名）", "exit": 2}
        patch: dict = {}
        if str(args.set or "").strip():
            # --set k=v,k2=v2（fm_patch 的 CLI 面；v 里的 '=' 归首段后原文——
            # 值面是自由文本）
            for kv in str(args.set).split(","):
                if "=" not in kv:
                    return {"ok": False, "error": "invalid",
                            "detail": "--set 须为 k=v 逗号列（缺 '='：%r）"
                                      % kv[:40], "exit": 2}
                k, v = kv.split("=", 1)
                patch[k.strip()] = v.strip()
        if not str(args.text or "").strip() and not patch:
            return {"ok": False, "error": "invalid",
                    "detail": "propose 需要 --text（新正文）或 --set k=v"
                              "（frontmatter 键值变更）", "exit": 2}
        try:
            out = review.propose(root, args.id,
                                 body=args.text if str(args.text or "").strip()
                                 else None,
                                 fm_patch=patch or None,
                                 reason=args.reason or "", editor=args.editor)
        except OSError as exc:   # 提案落盘 IO 面（盘满/权限）——CLI 出口要
            # 回执不要 traceback（cmd_models 同批先例：pull/verify/status
            # 同款 {ok:false,error,exit} 合同）
            return {"ok": False, "error": "io-error",
                    "detail": str(exc)[:200], "exit": 4}
        return out if out.get("ok") else dict(out, exit=out.get("exit", 4))
    if action == "inbox":
        out = review.inbox(root, status=args.status)
        return out if out.get("ok") else dict(out, exit=2)
    if action == "decide":
        if not args.proposal or not args.decision:
            return {"ok": False, "error": "invalid",
                    "detail": "decide 需要 --proposal 与 --decision"
                              "（approve|reject）", "exit": 2}
        try:
            out = review.decide(root, args.proposal, args.decision,
                                reviewer=args.reviewer, note=args.note)
        except OSError as exc:   # 条目重写/提案翻终态的落盘 IO 面（root.
            # write_item、提案 write_atomic）——同 propose：回执不裸穿
            return {"ok": False, "error": "io-error",
                    "detail": str(exc)[:200], "exit": 4}
        return out if out.get("ok") else dict(out, exit=out.get("exit", 4))
    return {"ok": False, "error": "unknown-review-action"}


# ── R4 一次性迁移（蓝图 §5 M2a；M1-G1-2）──────────────────────────────
# 旧库（五账还是实体表的形态）→ 统一账表 ledger_events 的显式搬数。与 M1-G1-1
# 的分工（ledger._LEGACY_VIEWS 注）：老库上同名视图建不出来，保持旧形态等这里
# 显式迁移——本命令是**唯一**把旧形态翻成新形态的通道：五表账行逐行搬进
# ledger_events（列映射与兼容视图的投影逐列对应，见 _MIGRATE_SOURCES）→ chain
# 重建（ledger_events.chain 是 M1-G1-1 专为迁移预占的列）→ **事件数守恒断言**
# （commit 前逐表对账）→ 旧五表摘除、立成兼容视图（账形统一收口）。
# 单事务：任何一步失败整体回滚，旧形态原样保留、重跑即完整重来，绝不带病提交。

# 旧五表 → (gate, 源行→(action, target, subject_id, note, evidence))。具名列 SELECT
# 的列序与旧实体表 DDL 同列序（老库 DDL 就是 v3.4.x 的 ledger._SCHEMA）——**唯
# gate_log 例外**：老 DDL 是 (ts, fingerprint, action, target, note)，SELECT 把
# fingerprint 挪到末列（本就不搬，见下注），mapper 按位取 r[1..3]（action/target/
# note）自洽。五表里就这一处列序错位，动 SELECT 列序前先逐表对一遍 DDL。映射
# 与 ledger._LEGACY_VIEWS 的投影逐列对齐——搬运后经视图读回应与旧表等价
# （test_r4_migrate 钉住）。旧
# gate_log.fingerprint 不搬：M1-G1-1 已实证 (action,target) 可重算、全仓无读方，
# 统一形态由 subject_id 承担机器可查身份（视图把 subject_id 投回 fingerprint 列）。
# 表名全是本模块字面量（ledger._TABLE_NAME_RE 同款白名单纪律），SELECT 不拼外部
# 输入；inject_event/hit/candidate/pack/cost/circle_hit 不在搬运面——它们仍是
# 统一账形里的实体表（ledger._SCHEMA），各归其位（遥测/状态/数值快照）。
_MIGRATE_SOURCES = (
    ("gate_log", "gate1",
     "SELECT ts, action, target, note, fingerprint FROM gate_log",
     lambda r: (r[1] or "", r[2] or "", r[2] or "", r[3] or "", "")),
    ("quota_log", "gate2",
     "SELECT ts, action, slug, l1_preview, reason FROM quota_log",
     lambda r: (r[1] or "", "", r[2] or "", r[4] or "", r[3] or "")),
    ("distill_log", "gate3",
     "SELECT ts, action, target, note FROM distill_log",
     lambda r: (r[1] or "", r[2] or "", r[2] or "", r[3] or "", "")),
    ("review_log", "gate4",
     "SELECT ts, action, slug, reason FROM review_log",
     lambda r: (r[1] or "", "", r[2] or "", r[3] or "", "")),
    ("event", "sys",
     "SELECT ts, kind, target, detail FROM event",
     lambda r: (r[1] or "", r[2] or "", "", r[3] or "", "")),
)

# **真库 legacy 动作 → 枚举动作**：搬运要走 ledger_events 的 CHECK（M1-G1-1 的
# ACTIONS），而真库带着比现行枚举更老的词汇（实测生产库 hermes/eco.db 的
# distinct action——本仓历史没有这些写入点，是旧项目一代的遗留）。归一原则：
# ①枚举内的原样搬运；②语义同族/等价的映过去；③原动作字节保留在 note 前缀
# （[legacy:NOOP] …）——动作列归枚举管，人读信息一个字节不丢；④枚举+映射都
# 装不下的动作 → 整体报错停下（fail-closed，绝不静默改写或丢行）。归一不改变
# 任何门语义：NOOP/SELFCHECK_FAIL/idle 同落非有效动作（gate_status 的 total 照
# 计、effective 不动），mark_dormant/refresh_lv 落各自族里的对应动作。
_MIGRATE_LEGACY_ACTION = {
    ("gate_log", "NOOP"): "idle",              # 旧一代心跳空转 ≡ idle
    ("gate_log", "SELFCHECK_FAIL"): "idle",    # 自检记录（非动作）；fail 字样在 note 前缀里
    ("review_log", "idle"): "bring_back",      # 旧复核心跳；与 revive 同为枚举内、effective 外的动作
    ("review_log", "mark_dormant"): "demote",  # 标记休眠 = 降级族
    ("review_log", "refresh_lv"): "verify",    # 刷新水位 = 复核族
}


def _migrate_form(conn) -> dict[str, str]:
    """旧五表的当前形态：'table'（待迁移）/ 'view'（已迁移）/ ''（不存在）。"""
    form = {}
    for table, _gate, _sql, _mapper in _MIGRATE_SOURCES:
        row = conn.execute("SELECT type FROM sqlite_master WHERE name=?",
                           (table,)).fetchone()
        form[table] = str(row[0]) if row else ""
    return form


def _migrate_source_rows(conn, form: dict[str, str]) -> tuple[list, dict]:
    """逐实体表快照 → ([(ts, 源表次序, 源rowid, gate, 五字段)], {表: 行数})。

    快照即「迁移前」的守恒计数口径；视图形态的表按 0 行算（行已在统一表里）。
    动作归一在这里做——枚举装不下又没映射的动作抛 ValueError，上层转
    fail-closed 报错：一个字节都不落。
    """
    from . import ledger
    rows: list[tuple] = []
    before: dict = {}
    for rank, (table, gate, sql, mapper) in enumerate(_MIGRATE_SOURCES):
        n = 0
        if form.get(table) == "table":
            for rid, row in enumerate(conn.execute(sql)):
                action, target, subject_id, note, evidence = mapper(row)
                if action not in ledger.ACTIONS.get(gate, ()):
                    mapped = _MIGRATE_LEGACY_ACTION.get((table, action))
                    if mapped is None:
                        raise ValueError(
                            "旧表 %s 含动作枚举 (gate=%s) 不认识且无归一映射的动作 %r"
                            "——请先在 _MIGRATE_LEGACY_ACTION 给它定映射"
                            % (table, gate, action))
                    note = "[legacy:%s] %s" % (action, note)
                    action = mapped
                rows.append((str(row[0] or ""), rank, rid, gate,
                             action, target, subject_id, note, evidence))
                n += 1
        before[table] = n
    return rows, before


def _ledger_chain_rebuild(conn) -> int:
    """chain 重建（M2a「chain 重建」的本体）。

    统一表的 chain 列是**事件链指针**（M1-G1-1 预占，注释原文「随 migrate-ledger
    一次性迁移重建」）：指向同账同主语 (gate, subject_id) 的前一行 rowid——⑩
    「溯源到账本行号级」的行号链，SUPERSEDE→RESTORE 这类前后环由它串起。行序
    (ts, rowid)：同秒并列由 rowid 打破（与 gate_status 的同秒口径一致）；升级期
    先落的新账行（ts 更新、rowid 更小）与后搬的旧账行按 ts 排回因果序。
    subject_id 为空的行（sys 事件、心跳）不进链。返回拿到指针的行数。此后新
    落账行的 chain 接续是写侧工作（M1-G1-1「本项先占列」的后续），不归本命令。
    """
    prev: dict[tuple, int] = {}
    linked = 0
    for rid, gate, subject in conn.execute(
            "SELECT rowid, gate, subject_id FROM ledger_events ORDER BY ts, rowid"):
        if not subject:
            continue
        key = (gate, subject)
        if key in prev:
            conn.execute("UPDATE ledger_events SET chain=? WHERE rowid=?",
                         (str(prev[key]), rid))
            linked += 1
        prev[key] = rid
    return linked


def _mixed_form_payload(form: dict[str, str], dry_run: bool) -> dict:
    """半迁移态拒绝载荷：dry-run 预判与实跑回同一 error/详文（错误分类学两路
    逐字段一致，test_r4_migrate 钉住）——字符串只此一份，防两路口径漂移。"""
    out = {"ok": False, "error": "mixed-form",
           "detail": "旧五表形态不一致（%s）——半迁移态不自动收拾，"
                     "先人工核对" % form, "form": form}
    if dry_run:
        out["dry_run"] = True
    return out


def cmd_migrate_ledger(root, args) -> dict:
    """`eco migrate-ledger` —— R4 五账一形的一次性迁移（蓝图 §5 M2a）。

    旧五表（gate_log/quota_log/distill_log/review_log/event）账行逐行搬进
    ledger_events，chain 重建；**守恒断言**（每表实插行数 == 快照行数 == 源表
    现数，搬运途中有人插行即 raced 回滚）全过才摘旧表立视图、提交。持 gate
    进程锁与四门互斥；插件命令不被锁，撞上即回滚重跑。`--dry-run` 只读：报
    各表行数与库形态，不写任何东西，错误分类学与实跑同口径（半迁移态在行级
    扫描前即报 mixed-form，不把注定失败的迁移预判成可执行）。已迁移的库重跑
    只报现状（一次性，不重搬）。
    库文件缺失或五账名全缺的形态输出带 `no_db: true`——「库没了」不与「已迁移」
    混同（already 的空洞真值仍在，运维按 no_db 分流；robustness 探针 C）。
    """
    if root.readonly:
        return root.readonly_payload()
    from . import ledger, proclock
    if args.dry_run:
        conn = root.connect_ro()
        try:
            form = _migrate_form(conn) if conn is not None else {}
            # 与实跑同款的半迁移态检查（实跑：_ledger_migrate_run 之前拒
            # mixed-form），且必须放在行级扫描**之前**——实跑在混合形态下根本
            # 进不了 _migrate_source_rows，dry-run 若先做行扫描，legacy-action
            # -unmapped 与 mixed-form 谁先命中就会与实跑分叉；漏掉这一步则按
            # ok/already 分流的自动化会把注定失败的迁移预判成可执行。
            pending = [t for t, f in form.items() if f == "table"]
            if 0 < len(pending) < len(_MIGRATE_SOURCES):
                return _mixed_form_payload(form, dry_run=True)
            try:
                _rows, before = _migrate_source_rows(conn, form) if conn is not None \
                    else ([], {t: 0 for t, *_ in _MIGRATE_SOURCES})
            except ValueError as exc:   # 与实跑同口径：未知 legacy 动作 → 同一错误码
                return {"ok": False, "dry_run": True, "error": "legacy-action-unmapped",
                        "detail": str(exc)[:300]}
            # 库缺失/全空形态单独给 no_db 标记（robustness 探针 C）：库文件缺失时
            # connect_ro 返回 None → form 为空 dict；库在而五账名全缺 → form 全是
            # ""。这两种形态下 already 的「没旧表可搬」是空洞真值——「已迁移」和
            # 「库没了」必须可分辨，丢库事故不能报成已迁移。
            no_db = all(v == "" for v in form.values())
            out = {"ok": True, "dry_run": True, "form": form,
                   "already": "table" not in form.values(),
                   "tables": before, "total": sum(before.values()),
                   **({"no_db": True} if no_db else {})}
            if conn is not None and conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' "
                    "AND name='ledger_events'").fetchone():
                out["ledger_events_rows"] = int(conn.execute(
                    "SELECT count(*) FROM ledger_events").fetchone()[0] or 0)
            return out
        finally:
            if conn is not None:
                conn.close()
    lock = proclock.acquire(root.path, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        # 库文件缺失（root.json 在、eco.db 被删）要在 connect 前探明——connect
        # 会凭空建出带兼容视图的空库，之后 form 全是 view，「丢库」与「已迁移」
        # 在输出上就再也分不开了（robustness 探针 C；与 dry-run 的 no_db 同口径）。
        no_db = not root.db.is_file()
        conn = root.connect()
        try:
            form = _migrate_form(conn)
            pending = [t for t, f in form.items() if f == "table"]
            if not pending:
                # 已是统一形态（新库自始如此，或迁移跑过）：重跑只报现状。
                tables = {t: int(conn.execute(
                    "SELECT count(*) FROM ledger_events WHERE gate=?",
                    (gate,)).fetchone()[0] or 0)
                    for t, gate, _sql, _mapper in _MIGRATE_SOURCES}
                return {"ok": True, "already": True, "conserved": True,
                        "form": form, "tables": tables,
                        "total": sum(tables.values()),
                        **({"no_db": True} if no_db else {})}
            if len(pending) != len(_MIGRATE_SOURCES):
                return _mixed_form_payload(form, dry_run=False)
            return _ledger_migrate_run(conn, form)
        finally:
            conn.close()
    finally:
        proclock.release(root.path, "gate")


def _ledger_migrate_run(conn, form: dict[str, str]) -> dict:
    """搬运本体：快照 → 排序落库 → 守恒断言 → chain 重建 → 摘表立视图 → commit。"""
    from . import ledger
    try:
        rows, before = _migrate_source_rows(conn, form)
    except ValueError as exc:   # 未知 legacy 动作：fail-closed，一个字节都不落
        return {"ok": False, "error": "legacy-action-unmapped",
                "detail": str(exc)[:300]}
    import sqlite3
    pre_max = int(conn.execute(
        "SELECT coalesce(max(rowid), 0) FROM ledger_events").fetchone()[0] or 0)
    rows.sort(key=lambda r: (r[0], r[1], r[2]))   # ts → 源表固定次序 → 源 rowid
    try:
        for ts, _rank, _rid, gate, action, target, subject_id, note, evidence in rows:
            conn.execute("INSERT INTO ledger_events(ts, gate, action, target, "
                         "subject_id, note, evidence, chain) "
                         "VALUES (?,?,?,?,?,?,?,?)",
                         (ts, gate, action, target, subject_id, note, evidence, ""))
        # ---- 守恒断言（摘表之前、commit 之前；任何一条不过 → 整体回滚）----
        for table, gate, _sql, _mapper in _MIGRATE_SOURCES:
            fresh = int(conn.execute("SELECT count(*) FROM %s" % table).fetchone()[0] or 0)
            if fresh != before[table]:
                conn.rollback()
                return {"ok": False, "error": "conservation-failed",
                        "detail": "源表 %s 在搬运途中从 %d 行变 %d 行（raced，拒绝带病提交）"
                                  % (table, before[table], fresh)}
            got = int(conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate=? AND rowid > ?",
                (gate, pre_max)).fetchone()[0] or 0)
            if got != before[table]:
                conn.rollback()
                return {"ok": False, "error": "conservation-failed",
                        "detail": "守恒失败：%s 快照 %d 行 ↔ ledger_events 实插 %d 行"
                                  % (table, before[table], got)}
        linked = _ledger_chain_rebuild(conn)
        # 形态收口：摘掉已搬运的旧实体表，立起 M1-G1-1 的同列兼容视图（裸 SQL
        # 读方/旧种子从此经视图走统一表）。DROP 与建视图同事务，回滚即复原。
        for table, _gate, _sql, _mapper in _MIGRATE_SOURCES:
            conn.execute("DROP TABLE %s" % table)
        ledger._ensure_unified_views(conn)
        conn.commit()
    except sqlite3.Error:
        # 显式整体回滚——docstring「任何一步失败整体回滚」在结构上兑现，不依赖
        # 上层 close() 的隐式回滚语义：INSERT 循环、chain 重建、摘表立视图、commit
        # 各段失败都兜在同一段 try 里（磁盘满/锁超时这类真库中途失败，robustness
        # 注入探针口径）。守恒断言不过不经这里：那是显式 rollback + 返回
        # conservation-failed 的非异常路径。动作枚举拒绝到不了这段：
        # _migrate_source_rows 已在 INSERT 前对每行做枚举归一/拒绝
        # （legacy-action-unmapped），re-raise 交 main 转 internal（exit 4，
        # 明确失败不静默）。
        conn.rollback()
        raise
    return {"ok": True, "already": False, "conserved": True, "chain_linked": linked,
            "tables": before, "total": sum(before.values())}


# ── 工具面口径（M4-G2-3 · 上限表㉟「工具面 ≤15」）─────────────────────
# 计数口径（披露）：agent/宿主工具面 = TOOL_SURFACE（15 个主工具）——agent
# 会话与宿主插件实际调用的记忆工具。治理/运维通道 OPS_FACE（四道门、一次性
# 迁移、备份归档、建根、圈配置写入等宿主侧命令）与兼容面 _COMPAT_FACE（旧名/
# 别名，行为同原命令）**不在计数口径**——仍可调用，`--help` 尾部如实披露。
# 对照：agentmemory 54 tools 同力面小 3.6×（54/15）。新协调原语并入既有工具
# 的子动作（如 `handoff <step>`），不单开工具；三张表与 `--help` 清单及
# _DISPATCH 的漂移由 tests/test_tool_surface.py 钉死。
TOOL_SURFACE = (
    "deposit", "search", "catalog", "load", "inject", "l1", "charter",
    "circles", "circles-stats", "route", "handoff", "memory-trace",
    "stats", "health", "version",
)
OPS_FACE = (
    "init", "reconcile", "gate", "materialize", "prune", "bring-back",
    "circles-write", "pack", "migrate-ledger",
    "backup", "restore", "chain-verify", "wal-replay", "skills", "attach",
    "models", "review",
)
_COMPAT_FACE = ("circle-attach", "circle-detach", "memory_trace")


def _tool_epilog() -> str:
    """`--help` 尾部的工具面清单：单源 = 上面的三张表（名字从元组拼装，
    不另抄一份）。计数口径与三段披露同块输出；RawDescriptionHelpFormatter
    下按原文渲染，不随终端列宽回流（golden 稳定，tests/test_tool_surface.py）。
    """
    def _wrap(names, per_line=5):
        return "\n".join("  " + " ".join(names[i:i + per_line])
                         for i in range(0, len(names), per_line))
    return ("工具面（%d 个 · 上限表㉟「工具面 ≤15」；agentmemory 54 tools "
            "同力面小 3.6×；详情 `eco <cmd> --help`）：\n%s\n\n"
            "运维/治理面（宿主侧治理命令，不在工具面计数口径，调用方式不变）：\n%s\n\n"
            "兼容面（旧名/别名，行为同原命令，不另计）：\n%s"
            % (len(TOOL_SURFACE), _wrap(TOOL_SURFACE), _wrap(OPS_FACE),
               _wrap(_COMPAT_FACE)))


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="eco", description="记忆生态核心 CLI（v%s）" % __version__,
                epilog=_tool_epilog())
    p.add_argument("--root", default=None,
                   help="数据根（默认：MEMORY_ECOLOGY_ROOT > ~/.dsh/memory-eco-root > 布局派生）")
    p.add_argument("--subject", default=None,
                   help="调用主体身份（per-root ACL 的 subject，⑮；全局旗标，"
                        "置于子命令之前）：ACL 在场时按 deny 优先/默认拒绝评估；"
                        "不带 = 匿名（显式声明模式下默认拒绝。子命令既有 "
                        "--role 同口径回退）")
    p.add_argument("--version", action="version", version=__version__)
    # metavar="TOOL"：usage 行不再展开全部命令名的花括号串（工具面三段披露
    # 在 epilog，单源 _tool_epilog）；未知命令的报错仍逐名列出 choices，
    # 运维/兼容命令的可发现性不因收敛而丢。
    sub = p.add_subparsers(dest="cmd", required=True, metavar="TOOL",
                           help="子命令（工具面/运维面/兼容面三段披露见下）")

    sub.add_parser("init", help="建根（幂等）")

    d = sub.add_parser("deposit", help="投一条候选")
    d.add_argument("--session", default="anon")
    d.add_argument("--text", default=None)
    d.add_argument("--kind", default="semantic")
    d.add_argument("--scope", default="global")
    d.add_argument("--key", default=None,
                   help="幂等键（168h 窗口内同键同载荷去重；走 WAL 先日志后"
                        "执行，崩溃窗由 wal-replay 补执行收敛）")

    r = sub.add_parser("reconcile", help="门①：候选 → detail")
    r.add_argument("--no-archive", action="store_true")
    r.add_argument("--dry-run", action="store_true")

    g = sub.add_parser("gate", help="跑某一门（1|2|3|4|all）")
    g.add_argument("gate")
    g.add_argument("--dry-run", action="store_true")

    c = sub.add_parser("catalog", help="目录载荷")
    c.add_argument("--limit", type=int, default=0)
    c.add_argument("--scope", default=None)
    c.add_argument("--role", default=None,
                   help="宿主角色：带上时顶层回显 scope（不带 --role 输出不动）")
    c.add_argument("--max-chars", type=int, default=None, dest="max_chars")
    c.add_argument("--log-chars", type=int, default=None, dest="log_chars")
    c.add_argument("--session", default="")

    ld = sub.add_parser("load", help="读正文")
    ld.add_argument("id")
    ld.add_argument("--session", default="")
    ld.add_argument("--routed", default="", help="会话的 routed 圈（跨圈命中账用）")

    s = sub.add_parser("search", help="词面检索")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=config.SEARCH_LIMIT)
    s.add_argument("--scope", default=None)
    s.add_argument("--session", default="")
    s.add_argument("--routed", default="", help="会话的 routed 圈（跨圈命中账用）")

    sub.add_parser("circles", help="列圈")
    rt = sub.add_parser("route", help="cwd → 圈")
    rt.add_argument("--cwd", default="")
    rt.add_argument("--role", default=None,
                    help="宿主角色（Router/Worker/…）：只在对该角色开放的圈里匹配"
                         "（圈 roles 空/缺=全角色开放；不带 --role 语义不变）")

    l1p = sub.add_parser("l1", help="L1 常驻段（MEMORY.md/USER.md）载荷与注入文本")
    l1p.add_argument("--budget", type=int, default=0,
                     help="注入文本字符预算（默认 L1_INJECT_BUDGET_CHARS=1500）")
    l1p.add_argument("--role", default=None,
                     help="宿主角色（Router/Worker）：注入文本按角色分野"
                          "（Router 气候段在前；不带 --role 拼装次序不变）")

    sub.add_parser("charter", help="主圈物理法则段（前缀字节稳定层）")

    ij = sub.add_parser("inject",
                        help="注入两通道组装（稳定前缀+append-only 尾段，"
                             "四档披露+预算路由器）")
    ij.add_argument("--scope", default=None, help="圈（默认 global 语义不过滤）")
    ij.add_argument("--query", default="",
                    help="检索排序（给出时宇宙按混合检索序；缺省按目录序）")
    ij.add_argument("--budget-tokens", type=int, default=None, dest="budget_tokens",
                    help="总 token 预算（缺省 %d；≤0 = 关闭预算路由器）"
                         % inject.DEFAULT_BUDGET_TOKENS)
    ij.add_argument("--session", default="")
    ij.add_argument("--no-log", action="store_true", dest="no_log",
                    help="不落 inject_event（只读探测用）")
    ij.add_argument("--prefix-manifest", default=None, dest="prefix_manifest",
                    help="上轮载荷的 inject.seal() 封存账（JSON 串）：给出时"
                         "前缀逐段核对封存 hash，变了/新的段降尾段（V4 回路）")

    ca = sub.add_parser("circle-attach", help="挂载圈（校验 fail-closed + 落账 + 返回圈目录）")
    ca.add_argument("--circle", required=True)
    ca.add_argument("--routed", default="", help="当前会话的 routed 圈（落账用）")
    ca.add_argument("--session", default="")

    cd = sub.add_parser("circle-detach", help="分离圈（落账）")
    cd.add_argument("--circle", required=True)
    cd.add_argument("--session", default="")

    cs = sub.add_parser("circles-stats", help="跨圈命中聚合（驯化/桥接数据源）")
    cs.add_argument("--limit", type=int, default=0)

    m = sub.add_parser("materialize", help="物化目录到 .eco/catalog/")
    m.add_argument("--limit", type=int, default=0)
    m.add_argument("--max-chars", type=int, default=0, dest="max_chars")

    sub.add_parser("stats", help="统计")
    sub.add_parser("health", help="健康快照（GUI/G2 用）")
    sub.add_parser("version", help="版本八处对齐自检")
    sub.add_parser("prune", help="账本/备份归档（不做物理删除记忆）")

    bb = sub.add_parser("bring-back", help="把休眠/归档的条目恢复成 active（回目录）")
    bb.add_argument("name", help="条目 id 或文件名")
    bb.add_argument("--reason", default="", help="恢复原因（写进复核账）")

    mt = sub.add_parser("memory-trace", aliases=("memory_trace",),
                        help="条目来龙去脉（rel 图谱系：R9 §3.2 memory_trace）")
    mt.add_argument("id", help="条目 id 或文件名")
    mt.add_argument("--limit", type=int, default=200,
                    help="单身份边数上限（默认 200；id/name 双身份合并去重后"
                         "至多 2×limit）")

    hd = sub.add_parser("handoff",
                        help="跨会话交接协议（contract/prepare/ack/outcome 四步 "
                             "claim-once + report/pending 只读投影；M4 · ㉟）")
    hd.add_argument("action",
                    choices=("contract", "prepare", "ack", "outcome",
                             "report", "pending"),
                    help="写步四选一；report=全量投影，pending=待领清单")
    hd.add_argument("--task", default="",
                    help="任务 id（report 不带 = 投影全部任务）")
    hd.add_argument("--session", default="",
                    help="会话 id（写步必给：A 立契/B 领走，落账 target 位）")
    hd.add_argument("--text", default="",
                    help="契约/预备交接原文（contract/prepare 走 evidence 位）")
    hd.add_argument("--result", default="",
                    help="outcome 终态（必给：completed|failed|abandoned）")
    hd.add_argument("--note", default="",
                    help="备注（写进该步账行 note 位）")

    cw = sub.add_parser("circles-write", help="写圈配置（GUI G4 通道）")
    cw.add_argument("--file", default=None, help="从文件读 JSON")
    cw.add_argument("--json", default=None, help="内联 JSON")

    pk = sub.add_parser("pack", help="记忆包（mount/integrate）")
    pk.add_argument("action", choices=("list", "install", "enable", "disable",
                                       "uninstall", "mounted"))
    pk.add_argument("--dir", default=None)
    pk.add_argument("--id", default=None)
    pk.add_argument("--mode", default="mount", choices=("mount", "integrate", "both"))
    pk.add_argument("--disabled", action="store_true")
    pk.add_argument("--scope", default=None)
    pk.add_argument("--no-verify", action="store_true", dest="no_verify")

    ml = sub.add_parser("migrate-ledger",
                        help="R4 一次性迁移：旧账事件表逐行搬入 ledger_events"
                             "（chain 重建+事件数守恒断言）")
    ml.add_argument("--dry-run", action="store_true")
    b = sub.add_parser("backup",
                       help="全根快照到 .eco/backups/<stamp>/（--drill 跑恢复演练）")
    b.add_argument("--drill", action="store_true",
                   help="跑恢复演练（沙盒 snapshot→三形损伤→restore→diff），"
                        "真根零写入")
    rs = sub.add_parser("restore",
                        help="从快照整根恢复（写前五道预检 fail-closed，幂等收敛）")
    rs.add_argument("snapshot", help="快照目录（eco backup 回执的 dir）")
    sub.add_parser("chain-verify",
                   help="哈希链审计账读侧验证（篡改必红；exit 4 = 链不连续）")
    sub.add_parser("wal-replay",
                   help="WAL 意图账重启对账（在途意图补执行；errors 在场 exit 4）")
    sk = sub.add_parser("skills",
                        help="技能蒸馏闭环（distill/list/recall/review 四步；M7 · ⑬）")
    sk.add_argument("action",
                    choices=("distill", "list", "recall", "review"),
                    help="distill=挖掘一班（聚类重复工具序列→skill md 草案）；"
                         "list=资产清单；recall=相似任务召回；review=人审裁决")
    sk.add_argument("--sessions", default=None, dest="sessions",
                    help="distill：会话日志目录/文件（缺省 = DSH_HOME 会话源）")
    sk.add_argument("--min-support", type=int, default=None, dest="min_support",
                    help="distill：提案支持度阈（缺省 skills.MIN_SUPPORT）")
    sk.add_argument("--status", default=None,
                    help="list：按状态过滤（pending/approved/rejected/retired；"
                         "缺省全部）")
    sk.add_argument("--k", type=int, default=None, dest="k",
                    help="recall：返回条数（缺省 3）")
    sk.add_argument("--query", default="",
                    help="recall：任务描述（相似任务召回的查询面）")
    sk.add_argument("--id", default=None,
                    help="review：技能 id（list 输出里的 id 位）")
    sk.add_argument("--decision", default=None,
                    help="review：approve（置 approved+procedural 投影）| "
                         "reject（置 rejected 留档）")
    sk.add_argument("--reviewer", default="",
                    help="review：审核人（缺省 human）")
    sk.add_argument("--note", default="",
                    help="review：裁决备注（进 frontmatter review_note 位）")
    at = sub.add_parser("attach",
                        help="附件摄取（sha256 内容寻址+六模态统一管线+caption "
                             "入 FTS5 索引+门① provenance=attach；M7 · ⑫）")
    at.add_argument("path", help="附件文件路径")
    at.add_argument("--modality", default=None,
                    help="模态（text/pdf/image/audio/video/tool-trace；缺省按"
                         "后缀推断，推断不出落 text 并在回执注记）")
    at.add_argument("--caption", default="",
                    help="caption/OCR 文本（宿主供给或 eco[vision] 档生成；"
                         "入 FTS5 索引并走门① 派生条目）")
    at.add_argument("--ocr", action="store_true",
                    help="caption 来自 OCR（provenance 注记）")
    at.add_argument("--session", default="attach",
                    help="会话 id（候选投递与 cost 桥接键；缺省 attach）")
    at.add_argument("--scope", default="global",
                    help="caption 派生条目的圈（缺省 global）")
    at.add_argument("--failed", action="store_true",
                    help="tool-trace：记录失败事件（cost 账本桥 → poignancy "
                         "tool-failure 规则）")
    mo = sub.add_parser("models",
                        help="模型管理器（pull/verify/status 三动作；M7 · ㉛）")
    mo.add_argument("action", choices=("pull", "verify", "status"),
                    help="pull=显式拉取（--manifest 清单，digest 校验+tier "
                         "锁定+license 审计）；verify=已装权重逐件重算 "
                         "sha256 对账；status=清单/锁定/能力流旗标体检")
    mo.add_argument("--manifest", default=None,
                    help="pull：模型清单 json（本地路径或 https:// URL）——"
                         "源/digest/license 全在此声明，显式拉取不做静默下载")
    mo.add_argument("--from", default=None, dest="from_src",
                    help="pull：覆盖清单 url 的取件源（本地文件或 URL；"
                         "离线镜像/测试档用）")
    mo.add_argument("--tier", default=None,
                    help="verify：只验某一档（embed/rerank/decide；缺省全档）")
    mo.add_argument("--force", action="store_true",
                    help="pull：解除 tier 锁定换件（换装必显式）")
    rv = sub.add_parser("review",
                        help="记忆编辑与人审（propose/inbox/decide 三步；"
                             "M8 · ⑲：expected_version CAS+terminal states+"
                             "高危强制人审+延迟选项）")
    rv.add_argument("action",
                    choices=("propose", "inbox", "decide"),
                    help="propose=编辑提案入队（统一入口的写面之一）；"
                         "inbox=提案统一清单；decide=人审裁决（唯一生效点）")
    rv.add_argument("--id", default=None,
                    help="propose：目标 detail 条目名（catalog/load 输出的 id 位）")
    rv.add_argument("--text", default=None, dest="text",
                    help="propose：新正文（与 --set 二选一或同给）")
    rv.add_argument("--set", default="", dest="set",
                    help="propose：frontmatter 键值变更（k=v 逗号列，如 "
                         "--set topic=端口,priority=high）")
    rv.add_argument("--reason", default="",
                    help="propose：为什么改（人读，落提案文件与账行）")
    rv.add_argument("--editor", default="",
                    help="propose：提案人（缺省 agent——机器提案形态；裁决面"
                         "才强制人审身份）")
    rv.add_argument("--status", default=None,
                    help="inbox：按状态过滤（pending/approved/rejected；"
                         "缺省全部）")
    rv.add_argument("--proposal", default=None,
                    help="decide：提案 id（inbox 输出的 id 位）")
    rv.add_argument("--decision", default=None,
                    help="decide：approve（CAS 对账后应用编辑）| "
                         "reject（驳回留档，零删除）")
    rv.add_argument("--reviewer", default="",
                    help="decide：审核人（高危提案 approve 必须显式给出）")
    rv.add_argument("--note", default="",
                    help="decide：裁决备注（进提案 review_note 位）")
    return p


_DISPATCH = {
    "init": cmd_init,
    "deposit": cmd_deposit,
    "reconcile": cmd_reconcile,
    "gate": cmd_gate,
    "catalog": cmd_catalog,
    "load": cmd_load,
    "search": cmd_search,
    "circles": cmd_circles,
    "route": cmd_route,
    "l1": cmd_l1,
    "charter": cmd_charter,
    "circle-attach": cmd_circle_attach,
    "circle-detach": cmd_circle_detach,
    "circles-stats": cmd_circles_stats,
    "materialize": cmd_materialize,
    "stats": cmd_stats,
    "health": cmd_health,
    "version": cmd_version,
    "prune": cmd_prune,
    "bring-back": cmd_bring_back,
    "circles-write": cmd_circles_write,
    "pack": cmd_pack,
    "migrate-ledger": cmd_migrate_ledger,
    "inject": cmd_inject,
    "memory-trace": cmd_memory_trace,
    "memory_trace": cmd_memory_trace,   # R9 §3.2 原名别名（argparse 归一行为
                                        # 随版本有差，两键都登记，查谁都不落空）
    "handoff": cmd_handoff,
    "backup": cmd_backup,
    "restore": cmd_restore,
    "chain-verify": cmd_chain_verify,
    "wal-replay": cmd_wal_replay,
    "skills": cmd_skills,
    "attach": cmd_attach,
    "models": cmd_models,
    "review": cmd_review,
}

# per-root ACL 操作面（⑮ 接线批，2026-11-21 评审必改②——原语在 root.py 落库
# 后零调用方的欠账在此收口）：命令 → ACL action 白名单（root.ACL_ACTIONS
# read|write|admin）。强制点为**两入口**（2026-11-21 四轮评审必改①：serve
# 直调 dispatch handler 曾绕开 main() 的阀=第二入口，serve.py handle_request
# 的 _acl_denial 消费同一张表、同一评估语义，serve 面不再在 ACL 轴外）：
#   · main()：_open 之后、dispatch 之前；
#   · serve.handle_request：params 归一之前（subject 走 params.subject 传输层
#     身份参数，缺席=匿名）。
#   · acl.json 缺席 = 存量根全放行（root.acl_allows 向后兼容档）——plain 根/
#     既有调用方逐字节零变化（sa golden 安全）；
#   · acl.json 在场 = 显式声明模式（deny 优先 + 默认拒绝，评估语义单源在
#     root.acl_allows，本表不复制判定）；
#   · subject 来源 = 全局 --subject 旗标（唯一无子命令碰撞的身份入口）或
#     子命令既有 --role（catalog/route/l1 的角色位，同口径回退）；都不带 =
#     匿名（显式模式下默认拒绝）；
#   · init/version 不设面：init 是 bootstrap（root 未自证前无 ACL 语义），
#     version 是静态版本自检不触根数据。
#   · **阀序：根自证阀（readonly）优先**——拒启根上 ACL 文件可能是损毁物，
#     拿它做授权判定会掩盖 damage 真因（exit 3 readonly 阀先答）。
#   · **ACL 无库层复验是有意的**（四轮评审必改⑤如实注记，防误读为漏洞）：
#     与 readonly 阀「入口拒 + 执行器级复验（_deposit_effect）」的防御纵深
#     不对称——ACL 的威胁模型是 --role/--subject 自声明身份（root.py:267
#     同口径），自声明身份在库层复验无从锚定（没有密钥/凭据可验），纵深只
#     到入口层；真凭据面归 keyring/vault 批。
# 面的口径：内容/配置面的读写权限；纯记账物（hit_agg/inject_event 注入账）
# 不抬面——search/inject 落账但归 read；gate 非dry 动作改内容（archive/
# supersede）、handoff 写面动作为主，混合面取强闸（收窄方向不扩权）。
_ACL_FACES = {
    # read（查询/读取面）
    "catalog": "read", "load": "read", "search": "read", "circles": "read",
    "route": "read", "l1": "read", "charter": "read", "inject": "read",
    "circles-stats": "read", "stats": "read", "health": "read",
    "chain-verify": "read", "memory-trace": "read", "memory_trace": "read",
    # write（内容写面；gate/handoff 混合面取强闸）
    "gate": "write", "handoff": "write", "deposit": "write",
    "reconcile": "write", "bring-back": "write", "materialize": "write",
    "prune": "write", "wal-replay": "write",
    # admin（管理/配置面）
    "circles-write": "admin", "circle-attach": "admin",
    "circle-detach": "admin", "pack": "admin", "backup": "admin",
    "restore": "admin", "migrate-ledger": "admin",
    # skills（⑬ M7-G1-1）：distill/review 写面 + list/recall 读面的混合面——
    # 同 gate/handoff 取强闸（收窄方向不扩权），不因子命令拆面扩表。
    "skills": "write",
    # attach（⑫ M7-G3-1）：附件摄取写面（二进制落盘+账行+候选投递单发口）。
    "attach": "write",
    # models（㉛ M7-G4-1）：pull 是管理/配置面（权重 ~100-150MB 落根+锁定/
    # 旗标三件改写），verify/status 是读/体检面——混合面取强闸（收窄方向
    # 不扩权，skills 同款），归 admin。
    "models": "admin",
    # review（⑲ M8-G2-4）：propose/decide 写面 + inbox 读面的混合面——
    # 收窄方向取强闸（skills 同款），归 write。
    "review": "write",
}


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
        pass
    args = build_parser().parse_args(argv)
    root = _open(args)
    if args.cmd in ("deposit",) and getattr(args, "text", None) is None:
        # 支持从 stdin 读（避免超长正文进命令行）
        args.text = sys.stdin.read()
    # per-root ACL 入口强制（⑮ 接线批，面表见 _ACL_FACES；serve 入口的同阀
    # 强制在 serve.handle_request/_acl_denial——两入口消费同一张表）：拒在
    # dispatch 之前——任何命令函数体都还没跑，内容零落盘零副作用
    # （fail-closed）。
    # **阀序：根自证阀（readonly）优先于 ACL 阀**——拒启根（root.json/
    # registry/acl 损毁）上 ACL 文件本身可能就是损毁物，拿它做授权判定会
    # 把 damage 真因掩盖成 acl-denied；拒启根的写阀由各命令的 readonly
    # 阀以真实 damage 理由拒绝（exit 3），读面按「体检而非毁库」设计放行。
    action = _ACL_FACES.get(args.cmd)
    if action is not None and not root.readonly:
        subject = getattr(args, "subject", None) or getattr(args, "role", None)
        if not rootmod.acl_allows(root, subject, action):
            _emit({"ok": False, "error": "acl-denied", "action": action,
                   "subject": subject, "exit": 5,
                   "detail": "per-root ACL 拒绝 %s 面（主体 %r）：deny 优先/"
                             "默认拒绝；带 --subject 身份或修 .eco/acl.json"
                             % (action, subject)})
            return 5
    try:
        out = _DISPATCH[args.cmd](root, args)
    except OSError as exc:
        out = {"ok": False, "error": "io-error", "detail": str(exc)[:300]}
    except ValueError as exc:
        out = {"ok": False, "error": "invalid", "detail": str(exc)[:300]}
    except Exception as exc:  # noqa: BLE001 - 明确失败，不静默
        import traceback
        out = {"ok": False, "error": "internal", "detail": "%s: %s" % (type(exc).__name__, exc),
               "trace": traceback.format_exc()[-800:]}
    _emit(out)
    if out.get("ok"):
        return 0
    if out.get("readonly"):
        return 3
    if out.get("exit"):
        return int(out["exit"])
    if out.get("error") in ("unknown-gate", "unknown-pack-action"):
        return 2
    return 4


# 兼容入口名：bench/eval/回归组惯用 `from memory_ecology.cli import main as
# cli_main` 这个本地别名；外部探针也存在把 cli_main 当**模块级名字**直接
# from-import 的用法（终局确定性闸门的版本自检探针即此形）——落成模块级
# 符号（同一函数对象，非第二份实现），这类调用面免改。
cli_main = main


if __name__ == "__main__":
    sys.exit(main())
