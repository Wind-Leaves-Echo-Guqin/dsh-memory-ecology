"""wal —— 先日志后执行的意图账 + 幂等键（蓝图 §4⑰ / 上限表⑰，M5-G3-2）。

蓝图 ⑰「数据安全与防写坏」目标行（等级 B）：**WAL 日志+幂等键（168h）**，
机制行：「幂等键进 deposit 契约；**WAL=先日志后执行**」。验收口径：崩溃注入
重放零丢失 + 幂等键重复投递去重。本模块落**原语面**（deliver/replay/prune/
status，与 proclock/keyring 同型：机制层自包含，接线随后续批）。

## 意图账（先日志后执行）

`deliver(root, action, payload, executor, key=...)` 的顺序是硬契约：

    ① 意图行 append + **fsync**（持久点；「断电也不丢账」对**首建** log.jsonl
      在 POSIX 上过强：目录项持久化需另 fsync 父目录，本面未做——最坏形态 =
      整文件缺席，账面回到空、replay 无从重放也**绝不双重执行**（fail-closed
      方向，评审必改 2026-11-21 如实注记）；「效果已做而账缺席」的残余窗不
      在幂等执行器契约的覆盖面，与 fsync 失败档同向由调用方裁决）
    ② executor(payload) 执行效果
    ③ done 行 append + fsync（终结标记 + 幂等键凭据）

两段崩溃窗口的走向（tests/test_wal.py 真子进程 os._exit 注入逐窗钉住）：
  · 窗口 A（①后②前坠）：意图在盘、效果未发生 → replay 补执行，**零丢失**；
  · 窗口 B（②后③前坠）：效果已发生、无终结标记 → replay **重执行**一次，
    由**幂等执行器**收敛成同一终态（at-least-once + 幂等 = exactly-once 效果）。
这是 WAL 的标准语义，如实登记为调用方契约：**非幂等效果不得直挂本面**——
「先日志后执行」把崩溃窗口从「效果已发生而无账」（丢失，不可收敛）收窄到
「效果可能重复」（重放收敛），重复的消除靠执行器幂等，不靠本面。

**日志先于执行是 fail-closed 的**：意图行 fsync 失败（OSError）→ 不执行、
回执 ok:False error=wal-log-unavailable（带 retry_hint 指引）——「没记上账
就不许动效果」。fsync 失败时意图行可能已进页缓存（未持久），调用方**持同一
key 重试**即可：在途同 key 意图会命中 key-pending 拒绝，绝不双重执行；
**keyless 重投**在此窗可双重执行（页缓存行恢复成在途意图时 key-pending 挡，
未恢复时两笔都跑）——指引字段只指 key 档，契约不靠调用方自觉。

executor 异常（非崩溃）：落 fail 终结行、回执 ok:False——确定性失败不重试
是默认档（replay 不再碰 fail 终结的意图）；瞬时故障的重试 = 调用方持同 key
再投（fail 终结的键不进去重凭据，重投即重执行）。与全仓「错误一律回执」
契约同款，本面绝不外抛。

## 幂等键（168h）

`key` 非空时 deliver 先查账：同 key 的 done 行在 **168h 窗口内**（蓝图 ⑰
字面口径）且 (action, psha) 一致 → **去重**：不落新意图、不执行，原样返还
首次回执 + `duplicate:True`。三向 fail-closed：
  · 同 key 在途意图（无终结标记）→ key-pending 拒绝（先 replay 收敛再投，
    否则重放会双重执行——拒绝方向 = 零重复）；
  · 同 key 而 action 或载荷哈希（psha=sha256(载荷 canonical json)）不一致
    → key-mismatch 拒绝（键是投递身份，复用旧键投新货 = 调用方 bug，照
    Stripe 幂等键语义 fail-closed）；
  · done 行 ts 解析失败或 **ts 在未来**（负 days）→ 视为无凭据放行重执行
    （零丢失方向：宁滥勿缺，重执行由幂等执行器兜底；prune 对垃圾行保留不删，
    同方向。未来 ts 恒过 168h 判据会把它当成永久 fresh 凭据——需持账写权才
    造得出，与哈希链同信任域，但防御方向一致：可疑凭据不放去重，评审必改
    2026-11-21）。
窗口过期（>168h）→ 键失效，照常执行新投递。

## 记录形（JSONL 单文件，`<root>/.eco/wal/log.jsonl`）

    {"t":"i","id":…,"ts":…,"action":…,"psha":…,"payload":…}   意图（key 可选）
    {"t":"d","ref":…,"ts":…,"receipt":…,"action":…,"psha":…,"key"?}   终结：成
    {"t":"f","ref":…,"ts":…,"error":…}                         终结：败

done 行**自带** action/psha/key（自包含）：prune 裁掉意图行后去重凭据不丢。
单写者不变式（仓库纪律）下追加-only、解析容忍：坏行计 torn 跳过——撕尾行
只可能是「崩溃于 ① 的 fsync 返回之前」，此刻 executor 必未运行（② 在 fsync
之后），忽略它不丢不重；mid-file 撕行（外力损坏）若吞掉的是终结标记，后果
= 意图被重放重执行，同样落进幂等执行器契约的兜底（与窗口 B 同向，不另设
防线，如实登记）。

**明文面登记（2026-11-21 评审必改三选一之③）**：意图行 payload 明文落盘
（.eco/wal/log.jsonl 在 .eco 协调区，不经 vault 解密挂点）——vault 根上
payload 含候选行正文，信任域与目的地 pending 候选面一致（同笔字节；加密账
不加密目的地=p不对称防护、psha+引用档破坏窗口 A 零丢失语义，均不取），
随 pending 挂点批一并收口；登记全文见 vault.py 模块 docstring「未挂
（.eco 协调区）」段与 _UNHOOKED_FACES 注。

## prune（压缩）与边界

账行是**协调物**（.eco/ 下，非 memories 树——红线 1 管内容不管协调账，
paths._append_lock 对锁文件的定性同款）：prune 重写文件保留 **在途意图**
（全部，无龄限——零丢失）+ **窗口内带 key 的 done 行**（去重凭据），其余
（无 key 的 done、fail 行、过期 key、垃圾行）裁掉。重写走 write_atomic
（tmp+os.replace，读者只见整旧或整新；断电回退 = 旧文件在场，是保留集的
超集，语义不变）。每 deliver 全文件扫描 O(账长)：原语面规模下可接受，
热路径接线（deposit 契约）若实测成热点再上内存索引——**不预优化**，代价
如实登记。窗口常量 `IDEMPOTENCY_WINDOW_HOURS=168`（蓝图字面），消费点 =
deliver 去重判定 + prune 保留判定。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import paths

IDEMPOTENCY_WINDOW_HOURS = 168   # 幂等键窗口（蓝图 ⑰ 字面：168h = 7 天）

# 意图 id 生成（dream._CLAIM_SEQ 同款：stamp_ms 毫秒+pid 分进程，进程内
# 单调序号分快调——两次 deliver 间隔 <1ms 时毫秒段撞车，靠序号位分开）。
_SEQ = 0


def log_path(root) -> Path:
    """意图账文件（.eco 协调区，与 locks/catalog/keyring 同区）。"""
    return Path(root) / ".eco" / "wal" / "log.jsonl"


def _next_id() -> str:
    global _SEQ
    _SEQ += 1
    return "wal-%s-%06d" % (paths.stamp_ms(), _SEQ)


def _canonical(payload) -> str:
    """载荷 canonical JSON（sort_keys 稳定键序——psha 才能跨进程比对）。"""
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def _psha(canonical: str) -> str:
    import hashlib
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _append_record(path: Path, rec: dict) -> None:
    """追加一行并 fsync（意图账的持久点）。append_line 管并发安全（Windows
    seek+write 竞态），fsync 管**断电**——先日志后执行的「先」必须落在
    持久层，页缓存不算数。"""
    line = json.dumps(rec, ensure_ascii=False) + "\n"
    paths.append_line(path, line)
    ob = getattr(os, "O_BINARY", 0)
    fd = os.open(str(path), os.O_WRONLY | ob)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _scan(path: Path) -> dict:
    """全文件扫描 → {pending: [意图行, 账序], keys: {key: done 行（后行覆盖
    = 最新凭据）}, torn, lines}。坏行（JSON 撕裂/形状不对/缺 id-ref）计 torn
    跳过——语义见模块 docstring「撕尾行」段：忽略不丢不重，重放兜底在幂等
    执行器契约里。文件缺失 = 空账（read_text 缺失返回 ""）。"""
    pending: list[dict] = []
    done_refs: set = set()
    fail_refs: set = set()
    keys: dict = {}
    torn = 0
    lines = 0
    for ln in paths.read_text(path).splitlines():
        ln = ln.strip()
        if not ln:
            continue
        lines += 1
        try:
            rec = json.loads(ln)
        except ValueError:
            torn += 1
            continue
        if not isinstance(rec, dict):
            torn += 1
            continue
        t = rec.get("t")
        if t == "i" and rec.get("id"):
            pending.append(rec)
        elif t == "d" and rec.get("ref"):
            done_refs.add(rec["ref"])
            if rec.get("key"):
                keys[str(rec["key"])] = rec
        elif t == "f" and rec.get("ref"):
            fail_refs.add(rec["ref"])
        else:
            torn += 1
    pending = [it for it in pending
               if it["id"] not in done_refs and it["id"] not in fail_refs]
    return {"pending": pending, "keys": keys, "torn": torn, "lines": lines}


def _window_hit(hit: dict, action: str, psha: str) -> tuple[str, object]:
    """done 凭据 → (判定, 回执)。判定 ∈ {"fresh", "expired", "invalid",
    "mismatch"}：fresh=窗口内去重；expired=键失效放行；invalid=凭据残缺
    （ts 解析不出/在未来——负 days 恒过 168h 判据，不放去重）按零丢失方向
    放行——重执行由幂等执行器兜底（模块 docstring「三向 fail-closed」末条）；
    mismatch=同键异货，调用方裁决。"""
    if hit.get("action") != action or hit.get("psha") != psha:
        return "mismatch", None
    days = paths.days_between(str(hit.get("ts") or ""))
    if days is None or days < 0:
        return "invalid", None
    if days * 24.0 < IDEMPOTENCY_WINDOW_HOURS:
        return "fresh", hit.get("receipt")
    return "expired", None


def deliver(root, action: str, payload, executor, key=None) -> dict:
    """先日志后执行的单笔投递（幂等键可选）。

    → {"ok":True, "id", "receipt"} 正常 / {"ok":True,"duplicate":True,
    "receipt", "key"} 窗口内同键去重 / {"ok":False,"error":…} 各 fail-closed
    档（bad-action / payload-not-json / key-pending / key-mismatch /
    wal-log-unavailable / executor-failed）。**绝不抛**（「错误一律回执」）。
    executor 必须幂等（窗口 B 重放重执行的兜底，见模块 docstring）。
    """
    p = log_path(root)
    action = str(action or "").strip()
    if not action:
        return {"ok": False, "error": "bad-action"}
    try:
        canonical = _canonical(payload)
    except (TypeError, ValueError):
        # 载荷落不了账 = 意图都写不出，先日志后执行无从谈起——fail-closed
        # 且零副作用（此时尚未动文件）。
        return {"ok": False, "error": "payload-not-json"}
    psha = _psha(canonical)
    key = str(key) if key else None
    scan = _scan(p)
    if key:
        for it in scan["pending"]:
            if it.get("key") == key:
                return {"ok": False, "error": "key-pending", "key": key,
                        "detail": "在途同键意图未终结（id=%s）——先 replay 收敛"
                                  % it.get("id")}
        hit = scan["keys"].get(key)
        if hit:
            verdict, receipt = _window_hit(hit, action, psha)
            if verdict == "mismatch":
                return {"ok": False, "error": "key-mismatch", "key": key,
                        "detail": "同键的 action/载荷与首次投递不一致"}
            if verdict == "fresh":
                return {"ok": True, "duplicate": True, "key": key,
                        "id": hit.get("ref"), "receipt": receipt,
                        "first_ts": hit.get("ts")}
            # expired / invalid：键失效或凭据残缺 → 放行新投递
    rec = {"t": "i", "id": _next_id(), "ts": paths.now(), "action": action,
           "psha": psha, "payload": payload}
    if key:
        rec["key"] = key
    try:
        _append_record(p, rec)
    except OSError as exc:
        # fail-closed：账没记上（或没记牢）就不许动效果。意图行可能已在页
        # 缓存——调用方持同 key 重试会命中 key-pending，不双重执行；keyless
        # 重投此窗可双重执行，retry_hint 只指 key 档（契约不靠调用方自觉，
        # 评审必改 2026-11-21 接线批前置字段）。
        return {"ok": False, "error": "wal-log-unavailable",
                "detail": str(exc)[:200],
                "retry_hint": "持同一幂等键（key=）重投；keyless 重投在 fsync "
                              "失败窗可双重执行（模块 docstring「日志先于执行"
                              "是 fail-closed 的」）"}
    try:
        receipt = executor(payload)
    except Exception as exc:
        fr = {"t": "f", "ref": rec["id"], "ts": paths.now(),
              "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}
        try:
            _append_record(p, fr)
        except OSError:
            # fail 终结行落不下：意图留 in-flight，replay 会重试——与
            # 「确定性失败不重试」的默认档相反方向（零丢失优先），如实标注。
            return {"ok": False, "error": "executor-failed", "id": rec["id"],
                    "detail": fr["error"], "wal-uncommitted": True}
        return {"ok": False, "error": "executor-failed", "id": rec["id"],
                "detail": fr["error"]}
    try:
        receipt_json = json.dumps(receipt, ensure_ascii=False)
    except (TypeError, ValueError):
        receipt_json = None
    dr = {"t": "d", "ref": rec["id"], "ts": paths.now(), "action": action,
          "psha": psha, "receipt": receipt}
    if receipt_json is None:
        # 回执序列化不了：效果已发生，done 终结行必须落（窗口 B 收敛凭据），
        # 回执降级为 repr 存证并如实标注 lossy——不为存证完整性重试执行。
        dr["receipt"] = {"_receipt_repr": repr(receipt)[:300]}
        dr["receipt_lossy"] = True
    if key:
        dr["key"] = key
    try:
        _append_record(p, dr)
    except OSError as exc:
        # 窗口 B 收口失败（done 未持久）：效果已发生无法收回，崩溃会重放
        # 重执行——回执如实带 wal-uncommitted，不谎报完整。
        return {"ok": True, "id": rec["id"], "receipt": dr["receipt"],
                "wal-uncommitted": True, "detail": str(exc)[:200]}
    return {"ok": True, "id": rec["id"], "receipt": dr["receipt"]}


def replay(root, executors: dict, now=None) -> dict:
    """重启对账：在途意图按账序补执行（零丢失出口）。

    `executors` = {action: fn(payload)}。未知动作的意图**留账不删**并计数
    上报——升级后的宿主注册执行器后下一轮 replay 收敛（删了才是真丢）。
    补执行与 deliver 走同一落账序（done/fail 终结行同形）；失败意图落 fail
    行不再重试（与 deliver 的确定性失败档同语义）。now 参数保留（测试缝，
    与 coord.reclaim 同款）。重放重入幂等：终结过的意图第二遍 replayed=0。
    """
    p = log_path(root)
    scan = _scan(p)
    replayed = failed = unknown = 0
    errors: list = []
    for it in scan["pending"]:
        fn = executors.get(str(it.get("action") or ""))
        if fn is None:
            unknown += 1
            continue
        lossy = False
        try:
            receipt = fn(it.get("payload"))
        except Exception as exc:
            failed += 1
            errors.append({"id": it.get("id"), "action": it.get("action"),
                           "error": "%s: %s" % (type(exc).__name__,
                                                str(exc)[:300])})
            try:
                _append_record(p, {"t": "f", "ref": it["id"],
                                   "ts": paths.now(),
                                   "error": "%s: %s" % (type(exc).__name__,
                                                        str(exc)[:300])})
            except OSError:
                errors.append({"id": it.get("id"),
                               "error": "fail-marker-unwritable"})
            continue
        try:
            json.dumps(receipt, ensure_ascii=False)
        except (TypeError, ValueError):
            # 回执序列化不了：复用 deliver 的 lossy-repr 降级（repr 存证 +
            # lossy 标注）——效果已发生，done 终结行必须落账（窗口 B 收敛
            # 凭据），绝不因回执形状外抛 TypeError 中断本轮后续在途意图
            # （模块 docstring「本面绝不外抛」；deliver 同款先例）。
            receipt = {"_receipt_repr": repr(receipt)[:300]}
            lossy = True
        dr = {"t": "d", "ref": it["id"], "ts": paths.now(),
              "action": str(it.get("action") or ""),
              "psha": str(it.get("psha") or ""), "receipt": receipt}
        if lossy:
            dr["receipt_lossy"] = True
        if it.get("key"):
            dr["key"] = it["key"]
        try:
            _append_record(p, dr)
            replayed += 1
        except OSError as exc:
            errors.append({"id": it.get("id"),
                           "error": "done-marker-unwritable:%s"
                                    % str(exc)[:120]})
    return {"ok": True, "pending": len(scan["pending"]),
            "replayed": replayed, "failed": failed, "unknown": unknown,
            "torn": scan["torn"], "errors": errors}


def prune(root, now=None) -> dict:
    """压缩协调账：保留 在途意图（全部，零丢失）+ 窗口内带 key 的 done 行
    （去重凭据），其余裁掉。write_atomic 重写（整旧/整新，断电回退 = 超集
    在场，语义不变）。账行是协调物（.eco/），不在红线 1 的 memories 树内。
    ts 垃圾的 done 行保留不删（宁滥勿缺，与 _window_hit 同向）。"""
    p = log_path(root)
    scan = _scan(p)
    keep: list = [dict(it, t="i") for it in scan["pending"]]
    for hit in scan["keys"].values():
        days = paths.days_between(str(hit.get("ts") or ""))
        if days is None or days * 24.0 < IDEMPOTENCY_WINDOW_HOURS:
            keep.append(dict(hit))
    before = p.stat().st_size if p.exists() else 0
    if not scan["lines"]:
        return {"ok": True, "kept": 0, "dropped": 0, "torn": 0,
                "bytes_before": 0, "bytes_after": 0}
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep)
    try:
        paths.write_atomic(p, text)
    except OSError as exc:
        return {"ok": False, "error": "prune-unavailable",
                "detail": str(exc)[:200]}
    after = p.stat().st_size
    return {"ok": True, "kept": len(keep),
            "dropped": scan["lines"] - len(keep) - scan["torn"],
            "torn": scan["torn"], "bytes_before": before, "bytes_after": after}


def status(root) -> dict:
    """账面现状（health 只读用）：计数 + 在途明细。零写入。"""
    p = log_path(root)
    scan = _scan(p)
    try:
        size = p.stat().st_size
    except OSError:
        size = 0
    return {"ok": True, "file": str(p), "bytes": size,
            "lines": scan["lines"], "pending": len(scan["pending"]),
            "torn": scan["torn"], "keys_active": len(scan["keys"]),
            "window_hours": IDEMPOTENCY_WINDOW_HOURS,
            "pending_ids": [it.get("id") for it in scan["pending"]]}
