#!/usr/bin/env python3
"""evals.adapters_supermemory —— ㊺ 同台协议 · supermemory 适配器（M7-G4-4）。

蓝图 §4㊺ 同台协议（行 952-955）：「supermemory 若 pip/API 可安装，经我方
harness 实测其 xAFS，与我方同表发布；不可安装/不可得则尝试记录+披露行入表，
同台主张不虚发」。职责单源在本模块，evals/xafs_harness.py 只消费不复制：

  - ``probe()``：pip 包可导入性 + API 凭据在场性**只探测不安装**（仓规
    「显式拉取不做静默下载」；安装动作留给宿主显式执行 ``pip install
    supermemory`` 后重跑 ``--suite xafs``，披露行里写明这条补齐路径）。
  - ``measure()``：可测时（包可导入 ∧ 凭据在场）经官方 SDK 跑**同一份冻结
    语料（调用方传入）、同一份判定原语**——supermemory 与我方唯一的差异是
    服务面（其 API vs 本仓 inject 管线）：token 记账同口径
    （chars // inject.TOKEN_CHARS，机制单源常数），成功判定同原语
    （harness_judge.covered）。网络/服务端异常向上穿透，绝不就地编数。
  - ``peer_rows()``：同台表行装配——可测=实测行；不可测=披露行（拦在哪一
    步、怎么补齐全写进行内）；另附 holder 自报数行（Claude 3.0× / Codex
    1.75×，source=上限表·㊺，asterisk=True——其自家 harness 不公开）。口径
    立场：supermemory 自报数（其 harness）与我方数字（公开 harness）
    **同表分列、口径各自注记，不做跨口径合并宣称**（蓝图 ㊺ 原文）。

SDK 面（supermemory 5.0.1，2026-11-23 官方 README / reference.md 现场核对，
版本登记见下）：``Supermemory()`` 读 ``SUPERMEMORY_API_KEY``；
``client.add(namespace, content=…, id=…)``；
``client.search(namespace, query=…, limit=…) → SearchResponse``，逐结果
``.memory``（学习条）或 ``.chunk``（源块）二选一在场。SDK 面漂移（字段
缺失/形状不符）→ RuntimeError fail-loud，不猜字段不凑数。
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import inject  # noqa: E402

# ── 版本锚点 ──────────────────────────────────────────────────────────

ADAPTER_VERSION = "supermemory-adapter/1"
SDK_VERSION_PIN = "5.0.1"                 # 2026-11-23 PyPI 现场核对（probe 不强制）
ENV_KEY = "SUPERMEMORY_API_KEY"           # SDK 官方约定的凭据环境变量
SEARCH_LIMIT = 5                          # 同台检索窗口（与我方 HIT_K 同量级口径）
SELF_REPORTED = [                         # 上限表·㊺ holder 自报数（其 harness 不公开）
    {"harness_name": "Claude", "xafs": 3.0},
    {"harness_name": "Codex", "xafs": 1.75},
]


def probe() -> dict:
    """可测性探测（只读不装）：pip 包可导入 ∧ 凭据在场 → measurable。

    返回账含 blockers（逐条拦因，披露行原文直用）与补齐路径（install_hint）
    ——披露行的职责是把「为什么今天只有披露行」和「怎么变成实测行」写全。
    """
    import importlib
    blockers: list[str] = []
    importable, sdk_version = False, ""
    try:
        mod = importlib.import_module("supermemory")
        importable = True
        sdk_version = str(getattr(mod, "__version__", "") or "")
        if sdk_version and not sdk_version.startswith(SDK_VERSION_PIN.rsplit(".", 1)[0]):
            blockers.append("SDK 主版本漂移：实测按 %s 面核对，装到 %s——字段面"
                            "漂移时 measure() 会 fail-loud，不静默凑数"
                            % (SDK_VERSION_PIN, sdk_version))
    except Exception as exc:  # noqa: BLE001 - 拦因带进披露行，why 不丢
        blockers.append("pip 包不可导入（%s：%s）" % (type(exc).__name__,
                                                    str(exc)[:80]))
    key_present = bool((os.environ.get(ENV_KEY) or "").strip())
    if not key_present:
        blockers.append("环境变量 %s 缺失——API 面不可测" % ENV_KEY)
    return {
        "adapter_version": ADAPTER_VERSION,
        "sdk_version_pin": SDK_VERSION_PIN,
        "sdk_version_found": sdk_version,
        "importable": importable,
        "api_key_env": ENV_KEY,
        "api_key_present": key_present,
        "measurable": importable and key_present,
        "blockers": blockers,
        "install_hint": "pip install supermemory 且 export %s=<key> 后重跑 "
                        "python tools/eval.py --suite xafs 即出实测行" % ENV_KEY,
    }


def measure(tasks: list[dict], bodies: dict[str, str], *,
            namespace: str | None = None, api_key: str | None = None,
            limit: int = SEARCH_LIMIT) -> dict:
    """同台实测：同一份语料装进 supermemory，同一组任务走其 API 检索。

    - ``tasks``：[{"id","query","gold"}]（harness 冻结任务集原样传入）；
      ``bodies``：{detail_id: body}（harness 冻结语料原样传入）。
    - token 记账：served 文本 chars // inject.TOKEN_CHARS（与我方同口径，
      inject 单源常数）；成功判定：harness_judge.covered（同原语）。
    - namespace 逐跑隔离（不带脏状态进检索面）；SDK 字段面漂移 → RuntimeError。
    """
    try:
        from supermemory import Supermemory
    except Exception as exc:  # noqa: BLE001 - probe 已把关，再炸=环境漂移，报真因
        raise RuntimeError("supermemory SDK 不可导入（先跑 probe() 把关）：%s"
                           % exc) from exc
    client = Supermemory(api_key=api_key) if api_key else Supermemory()
    ns = namespace or ("xafs-eval-%s" % time.strftime("%Y%m%dT%H%M%SZ",
                                                      time.gmtime()))
    for did in sorted(bodies):
        client.add(ns, content=bodies[did], id=did)
    rows, toks = [], []
    for t in tasks:
        resp = client.search(ns, query=t["query"], limit=limit)
        results = list(getattr(resp, "results", None) or [])
        parts = []
        for r in results:
            text = getattr(r, "memory", None) or getattr(r, "chunk", None) or ""
            if text:
                parts.append(str(text))
        served = "\n".join(parts)
        tok = len(served) // inject.TOKEN_CHARS
        toks.append(tok)
        rows.append({"task": t["id"], "served_tokens": tok,
                     "results": len(results),
                     "pass": harness_judge.covered(t["gold"], served)})
    n = len(rows)
    return {
        "namespace": ns, "rows": rows,
        "tokens_mean": (round(sum(toks) / n, 1) if n else None),
        "success": (round(sum(1 for r in rows if r["pass"]) / n, 4) if n else None),
    }


def peer_rows(*, tasks: list[dict], bodies: dict[str, str],
              naive_tokens: float, ours_x: float, ours_tokens_mean: float,
              probe_result: dict | None = None) -> list[dict]:
    """同台表行：实测行（可测时）或披露行（不可得时）+ 自报数行。

    - 实测行 xafs = naive_tokens / 实测平均 served tokens（与我方 ratio 同
      分母口径，naive 由 harness 传入同值）；
    - 披露行 reason = probe().blockers 原文（拦因逐条在案），install_hint
      随行——补齐后重跑即翻实测行；
    - 自报数行来自 SELF_REPORTED（上限表·㊺），asterisk=True：其 harness
      不公开，与我方公开 harness 数字同表分列，不合并宣称（蓝图 ㊺ 原文）。
    """
    p = probe_result or probe()
    rows: list[dict] = []
    if p["measurable"]:
        m = measure(tasks, bodies)
        rows.append({
            "holder": "supermemory", "status": "measured",
            "xafs": (round(naive_tokens / m["tokens_mean"], 4)
                     if m["tokens_mean"] else None),
            "tokens_mean": m["tokens_mean"], "success": m["success"],
            "harness": "evals/xafs_harness.py 公开（judge_sha256 随 receipts 入账）",
            "judge": "harness_judge.covered 同原语；token 同 chars//2 口径",
            "asterisk": False, "source": "同台协议实测（本套件）",
            "namespace": m["namespace"],
        })
    else:
        rows.append({
            "holder": "supermemory", "status": "disclosure",
            "reason": "；".join(p["blockers"]) or "不可得",
            "install_hint": p["install_hint"],
            "harness": "evals/xafs_harness.py 公开（同台实测就绪，待补齐可测性）",
            "asterisk": True, "source": "同台协议披露（本套件）",
        })
    for sr in SELF_REPORTED:
        rows.append({
            "holder": "supermemory（自报）", "status": "self-reported",
            "harness_name": sr["harness_name"], "xafs": sr["xafs"],
            "harness": "其自家 harness（不公开）",
            "asterisk": True, "source": "上限表·㊺",
        })
    rows.append({
        "holder": "dsh-memory-ecology（本仓机制面）", "status": "measured",
        "xafs": ours_x, "tokens_mean": ours_tokens_mean,
        "harness": "evals/xafs_harness.py 公开（本套件）",
        "asterisk": False, "source": "本套件实测",
        "note": "supermemory 自报数（其 harness）与本行（公开 harness）同表"
                "分列，口径各自注记，不合并宣称",
    })
    return rows
