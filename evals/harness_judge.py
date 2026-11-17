"""harness_judge —— 三套件（longmemeval-s / longmemeval-v2 / halumem）共享的
零 LLM 判定与 receipts 装配（M1-G4-2；蓝图 ① 行：金证据子集分母 + abstention
单列 + 版本/sha 双锚）。

口径立场（与 evals/__init__.py 的 M0 注记同源，不复制其清单）：
  - **数据集是真实的**（一批审计钉定语料，sha256 现场复算），**答题者仍是合成
    替身**——本判定器全程脚本判定（词面/名次/覆盖），零模型调用，receipts 如实
    带 placeholder 标。接真答题模型后只换 abstention 与 QA 判定两处。
  - **金证据子集分母**（蓝图 §4 ① 钉 1）：hit@k 只在有金证据位置的题上计；
    abstention 题（无 ground truth 位置）单列 abstention accuracy——两个指标
    永不混算。LongMemEval 官方口径同款（retrieval eval 明文 skip 30 abstention）。
  - **abstention 判据 = 空结果代理（judge/2）**：零 LLM 无「拒答」行为可判，
    代理判据 = 检索零命中（空结果 → 判 abstain）。旧 judge/1 的「top-1 名次
    深于阈值」在数学上不可实现——单通道 RRF 下 top-1 融合分恒为
    1/(RRF_K+1)（significance≥1 只增不减），阈值永远够不着，三套件实测
    abstention_accuracy 全为 0.0（信号为零的占位指标）。judge/2 如实降格为
    可实现判据，口径随行注记，不因跑分好坏调整；接真答题模型后此处换真
    拒答行为判定。
  - **版本/sha 双锚**（钉 2）：dataset_version 命中 schema.json version_anchors，
    dataset_sha256 为语料文件现场复算值；对表 holder（ai-memory 0.951）版本与
    分母口径未公开 → receipts 必带非空 asterisk（schema asterisk_rule）。

模块只 stdlib + 本仓 evals/memory_ecology；三个套件模块都从这里取判定原语与
receipts 落盘纪律，判定口径改动必须 bump ``JUDGE_VERSION``。
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

import evals  # noqa: E402
from evals import receipts as receipts_contract  # noqa: E402

# ── 版本锚点（判定口径改动必 bump）────────────────────────────────────

JUDGE_VERSION = "judge/2"        # 判定口径（词面覆盖/名次判定/abstention 空结果代理；
                                 # judge/1 的名次阈值判据数学退化，见模块 docstring）
CAPTURE_TAU = 0.6                # 词面覆盖阈：金句 token 被正文覆盖 ≥ 此值计捕获
HIT_K = 5                        # 蓝图 ① 主张轴判定窗口：hit@5（另报 hit@1）


def abstained(top_score: float | None) -> bool:
    """零 LLM abstention 代理（judge/2）：检索空结果 → 判 abstain。

    这也是替身答题者唯一的可实现「拒答行为」：没有任何候选就不答。有候选即不
    判 abstain——judge/1 曾试图按 top-1 融合分与名次阈值切「自信命中」，但
    单通道 RRF 下 top-1 分恒为 1/(RRF_K+1)×significance（≥1/61≈0.0164），任何
    钉死的阈值都够不着（判据不可实现，实测三套件信号恒 0）。top_score=None
    即空结果（套件侧传 ``hits[0]["score"] if hits else None``）。
    """
    return top_score is None


def mode_from_rows(*passes: list[dict]) -> str:
    """逐题实跑账 → 回执 mode（tools/eval.py build_receipts 同款推导，套件侧
    对称执行，评审必改：三套件曾硬钉 mode="fts"，与实跑档位脱钩——FTS 通道
    异常静默降级 scan 时回执谎报档位）：单档如实记；混档（同跑内逐题不同档）
    显式标 mixed 不挑一个谎报；全空（meta 契约出口失守）→ ""，由
    validate_receipts 按缺必填拦下，绝不静默发布坏回执。"""
    backends = sorted({r["backend"] for rows in passes for r in rows
                       if r.get("backend")})
    if len(backends) == 1:
        return backends[0]
    if backends:
        return "mixed:" + "+".join(backends)
    return ""


def degraded_count(*passes: list[dict]) -> int:
    """降级查询计数（meta["degraded"] 逐题真值求和；None 视作未降级）——
    caliber_notes「降级查询 %d 次」的单一来源（halumem / longmemeval_v2 与
    longmemeval 对齐用）。"""
    return sum(1 for rows in passes for r in rows if r.get("degraded"))


# ── 文本规范化与词面覆盖 ─────────────────────────────────────────────

_PUNCT = re.compile(r"[^\w\s]+", re.UNICODE)
_WS = re.compile(r"\s+")


def norm_phrase(text: str, *, lower: bool = True, normalize_hyphen: bool = True,
                strip_punct: bool = True) -> str:
    """短语规范化（V2 eval_function 的 lower/normalize_hyphen/strip_punct 三旗标
    同名同义；harness 的覆盖判定与 V2 判分共用这一份实现）。"""
    s = text or ""
    if normalize_hyphen:
        s = s.replace("-", " ")
    if strip_punct:
        s = _PUNCT.sub(" ", s)
    s = _WS.sub(" ", s).strip()
    if lower:
        s = s.lower()
    return s


def token_set(text: str) -> frozenset[str]:
    """规范化文本 → token 集（拉丁词 ≥2 字符；数字串保留）。"""
    return frozenset(w for w in re.findall(r"[a-z0-9]{2,}", norm_phrase(text))
                     if not w.isdigit() or len(w) >= 4)


def covered(gold: str, body: str, tau: float = CAPTURE_TAU) -> bool:
    """金句是否被正文词面覆盖：规范化子串命中，或 gold token 覆盖率 ≥ tau。

    覆盖率分母取 gold 侧（「金句被正文说全」），不罚正文更长——这是记忆完整性
    （recall 向）的判据方向，与精确率判据分开。
    """
    g, b = norm_phrase(gold), norm_phrase(body)
    if len(g) >= 8 and g in b:
        return True
    gt, bt = token_set(gold), token_set(body)
    if not gt:
        return False
    return len(gt & bt) / len(gt) >= tau


def hit_in_top(ids: list[str], gold: set[str], k: int = HIT_K) -> bool:
    """前 k 名里是否出现任一金条目（名次判定，无词面模糊）。"""
    return any(i in gold for i in ids[:k])


# ── receipts 装配与落盘 ──────────────────────────────────────────────

def commit_probe() -> dict:
    """仓库 commit（sha + 脏区标记）——与 tools/eval.py _commit 同口径的独立实现
    （tools 不是包，不 import；两边都只调 git rev-parse/status，语义漂移面为零）。
    git 不可得 → RuntimeError（commit 是 schema 必填，fail-fast 不让 N 题白跑）。
    显式 encoding="utf-8"（run_tests.py 子进程同款）：GBK locale 主机上含中文
    脏路径的 git status 输出按缺省码页解码即 UnicodeDecodeError——stdout 变
    None 被误报成「git 不可得」，13 个 eval 套件的 fail-fast 出口一起炸。"""
    try:
        sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True,
                             timeout=30,
                             encoding="utf-8", errors="replace").stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"],
                                    capture_output=True, text=True, check=True,
                                    timeout=30,
                                    encoding="utf-8", errors="replace").stdout.strip())
        return {"sha": sha, "dirty": dirty}
    except Exception as exc:  # noqa: BLE001 - why 带回给 fail-fast 报真实原因
        raise RuntimeError("git 不可得，receipts 必填字段 commit 无法填：%s"
                           % str(exc)[:120]) from exc


def hardware_string() -> str:
    import os
    import platform
    return "%s-%s %s cpu=%s" % (platform.system(), platform.release(),
                                platform.machine(), os.cpu_count())


def dataset_sha256(path: Path) -> str:
    """语料文件 sha256 现场复算（全溯源钉 2：pinned 下载脚本可复算同值）。"""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        while block := fh.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def base_record(*, suite: str, dataset: str, dataset_version: str,
                dataset_sha: str, mode: str, caliber_notes: str,
                commit: dict) -> dict:
    """契约必填 12 字段的公共装配（单源 = evals/schema.json；扩展字段各套件自加）。

    答题模型锚点沿用 evals.ANSWER_MODEL（M0 合成替身）——判定器零模型调用，
    placeholder 恒真；dataset 是真实公开语料，dataset_placeholder=False 如实区分。
    """
    return {
        "schema_version": receipts_contract.load_schema()["schema_version"],
        "suite": suite,
        "dataset": dataset,
        "dataset_version": dataset_version,
        "dataset_sha256": dataset_sha,
        "commit": commit["sha"],
        "hardware": hardware_string(),
        "mode": mode,
        "answering_model": evals.ANSWER_MODEL,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metrics": {},                # 各套件填（非空由 validate 把关）
        "caliber_notes": caliber_notes,
        # ── 扩展字段 ──
        "judge_version": JUDGE_VERSION,
        "parser_version": JUDGE_VERSION,
        "prompt_version": evals.PROMPT_VERSION,   # 原题直查，与 prompt/1 同口径
        "dataset_placeholder": False,
        "answering_model_placeholder": True,      # 零 LLM：脚本判定替身
        "commit_dirty": commit["dirty"],
        "hit_k": HIT_K,
    }


def write_receipt(record: dict, out_dir: Path, suite: str) -> Path:
    """契约自证 + 原子落盘。不过 validate_receipts 的回执不落地（不许静默发布
    坏回执，同 tools/eval.py 纪律）；契约违约是 RuntimeError，不让坏数出门。"""
    errors = receipts_contract.validate_receipts(record)
    if errors:
        raise RuntimeError("receipts 违反契约（evals/schema.json）：\n  - "
                           + "\n  - ".join(errors))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    from memory_ecology import paths
    out = out_dir / ("receipts-%s-%s.json" % (suite, paths.stamp_ms().replace(":", "")))
    paths.write_atomic(out, json.dumps(record, ensure_ascii=False, indent=2))
    return out


def ms_median(rows: list[dict]) -> float | None:
    import statistics
    return round(statistics.median(r["ms"] for r in rows), 3) if rows else None


# ── 数据集条目渲染（套件共用）────────────────────────────────────────

def render_dialogue(turns: list[dict], *, role_key: str = "role",
                    content_key: str = "content") -> str:
    """对话轮列表 → 逐行正文（role: content）。空轮/空内容跳过。"""
    lines = []
    for t in turns or []:
        role = str(t.get(role_key) or "").strip()
        content = str(t.get(content_key) or "").strip()
        if content:
            lines.append("%s: %s" % (role or "?", content))
    return "\n".join(lines)


def entry_fm(entry_id: str, scope: str, body: str, *, created: str,
             source: str) -> dict:
    """种子 detail 条目的 frontmatter（与 tools/eval.py seed_entries 同款字段形，
    scope 按套件口径传题/用户/组标识）。fp 走 store.candidate_fp 单源。"""
    from memory_ecology import store
    return {
        "id": entry_id, "type": "semantic",
        "status": "active", "fate": "retained", "scope": scope,
        "created": created, "first_seen": created, "last_seen": created,
        "last_verified": created,
        "occurrences": "1", "session_count": "1", "sessions": "",
        "fp": store.candidate_fp(scope, body)[0],
        "source": source, "superseded_by": "",
        "superseded_reason": "", "superseded_at": "",
    }


def pinned_manifest(script: Path) -> dict:
    """加载 evals/datasets/fetch_*.py 的 PINNED 清单（pinned 单源在审计表+脚本，
    本模块只读不抄——双源必漂移）。脚本缺席/结构不符 → RuntimeError。"""
    import importlib.util
    if not script.is_file():
        raise RuntimeError("pinned 脚本缺席：%s" % script)
    spec = importlib.util.spec_from_file_location(script.stem, script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pins = getattr(mod, "PINNED", None)
    if not isinstance(pins, dict) or not pins:
        raise RuntimeError("pinned 脚本无 PINNED 清单：%s" % script)
    return pins


def verify_pinned(data_dir: Path, pins: dict) -> tuple[list[str], list[str]]:
    """逐 pinned 文件校验 size+sha256 → (ok, bad)。缺失/损坏都算 bad（fail-closed，
    绝不拿未校验语料出数）。"""
    ok, bad = [], []
    for name, pin in pins.items():
        path = data_dir / name
        if not path.is_file():
            bad.append("%s 缺失（先跑 python evals/datasets/fetch_%s.py）"
                       % (name, _fetch_hint(name)))
            continue
        if path.stat().st_size != pin["size"]:
            bad.append("%s 大小不符（损坏，删除重下）" % name)
            continue
        if dataset_sha256(path) != pin["sha256"]:
            bad.append("%s sha256 不符（损坏，删除重下）" % name)
            continue
        ok.append(name)
    return ok, bad


def _fetch_hint(name: str) -> str:
    return "halumem" if "halumem" in name.lower() else "longmemeval"


def pct(num: int, den: int) -> float | None:
    """比率（4 位小数）；分母 0 → None（不编造）。"""
    return round(num / den, 4) if den else None


def _fmt(x: float | None) -> str:
    return "n/a" if x is None else "%.4f" % x
