"""longmemeval_v2 —— LongMemEval-V2 套件（蓝图 ① A* 挑战轴：agent 向 451 题全集）。

语料（一批审计判可得，evals/datasets/audit_batch1.md §2；HF
``xiaowu0162/longmemeval-v2``，Apache-2.0，2026-05-12 发布，arXiv 2605.12493）。
本批取数 = 跑分最小集（**screenshots 不取**——文本轴在 accessibility_tree）：
  - ``questions.jsonl``（451 题，286,186 B）
  - ``trajectories.jsonl``（1,870 条 agent 轨迹，1,195,604,539 B）
  - ``haystacks/lme_v2_medium.json``（medium 档 500 轨迹/题）
  三个文件 sha256 常量逐字抄自上游自带 ``checksums.sha256``（2026-11-14 本会话
  现场下载+复算核对过；trajectories 的 363cec9a… 另与 HF LFS oid、
  audit_batch1.md §2 双向对上）——上游 checksums 是 pin 单源，本模块只抄执行值，
  变更须重新对上游 checksums 并留痕。

口径（挑战轴，无 published holder——进入即占先；零 LLM 合成替身档如实标注）：
  - 记忆单元 = **trajectory state**（url/action/thought/accessibility_tree 逐
    state 一条 entry，scope=domain）；haystack 归属过滤在出窗后做：检索
    宇宙 = 该题 domain 全量已入索引轨迹（官方 haystack 是它的子集——
    medium 档 433 个题组几乎每题一组，per-question scope 不可行，全量入库 +
    出窗过滤是等价可行口径，偏差方向=更难，随行注记）。
  - **题判分**（eval_function 三类，解析逐旗标执行）：
    ``norm_phrase_set_match[_ordered]``（226 题）= 金短语集在 top-5 检索正文
    （hypothesis）的词面覆盖——passed=全短语覆盖，另报短语覆盖率均值；
    ``mc_choice_match[_set_match]``（69 题）= 金选项正文覆盖（选项表从题面
    解析，解析失败如实计入 unparsed 不虚判）；``llm_abstention_checker`` 对应
    128 个 ``-abs`` 题 = abstention 单列（空结果代理，同 S 套件）；
    ``llm_gotchas_checker`` 28 题 = 需 LLM 判定，如实计 llm_judged_pending
    不虚报。
  - **版本锚点**：dataset_version=2026-05-12（schema.json anchors 唯一允许值），
    dataset_sha256=trajectories.jsonl 现场复算（语料主文件）。

数据缺位 fail-closed：三文件缺失/sha 不符 → RuntimeError 带取数指引
（``python -m evals.longmemeval_v2 --fetch``；脚本直跑亦可——REPO 已入
sys.path，两种入口均活）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))   # 脚本直跑时 sys.path[0]=evals/，解析不了 evals
                                # 包（实测 ModuleNotFoundError）——补 REPO 入
                                # path，-m 与脚本直跑两种 --check 入口都活。

from evals import harness_judge as hj  # noqa: E402

SUITE = "longmemeval-v2"
DATASET = "longmemeval-v2"
DATASET_VERSION = "2026-05-12"          # schema.json version_anchors 唯一允许值
TARGET = None                           # 无 published holder——挑战轴无目标值
HAYSTACK = "haystacks_lme_v2_medium.json"   # medium 主档（500 轨迹/题）

DATA_DIR = REPO / "data" / "evals" / "longmemeval-v2"
QUESTIONS = "questions.jsonl"
TRAJECTORIES = "trajectories.jsonl"
MIRROR = "https://hf-mirror.com/datasets/xiaowu0162/longmemeval-v2/resolve/main/"
# ── pin（sha256 单源=上游 checksums.sha256，2026-11-14 现场下载复算核对；
#    判定源=audit_batch1.md §2 钉定清单，PINS/PIN_SIZES 是执行抄本——两边逐字
#    一致由 --check 的 _assert_audit_pins 双向断言钉死，单方改一侧必红）────
PINS = {
    QUESTIONS: "0a3ae5ebea938c24d7800e1e0b0828e08ae1646f939a53853b2b8cdc08e292b7",
    TRAJECTORIES: "363cec9a8e87aa8d9101ce4e600aadbf7031d674056ebe4f969e8424abc5f3c6",
    HAYSTACK: "4756d5126347f0d18f045bb6c47b08cb3b23e9db24386cc48a9b2879e7969b59",
}
PIN_SIZES = {   # size (B)：审计表 §2 逐字对应列（断言面）；fetch/require 不消费
    QUESTIONS: 286186,
    TRAJECTORIES: 1195604539,
    HAYSTACK: 4054244,
}

_OPT = re.compile(r"^([A-Z])\.\s*(.+)$")


# ── 取数与校验 ───────────────────────────────────────────────────────

def fetch(mirror: str = MIRROR) -> int:
    """下载缺失/不符的 pinned 文件（流式 + sha256 验证 + 原子改名）。exit 0/1。"""
    import os
    import urllib.request
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    bad = False
    for name, sha in PINS.items():
        path = DATA_DIR / name
        if path.is_file() and hj.dataset_sha256(path) == sha:
            print("✅ %s 已在位（跳过）" % name)
            continue
        # haystacks_ 前缀映射到上游 haystacks/ 目录，**只换前缀一次**——
        # 全串 replace("_", "/") 会把 haystacks_lme_v2_medium.json 打成
        # haystacks/lme/v2/medium.json（hf-mirror 实测 404，评审必改）。
        remote = ("haystacks/" + name[len("haystacks_"):]
                  if name.startswith("haystacks_") else name)
        url = "%s/%s" % (mirror.rstrip("/"), remote)
        print("⬇ %s" % name, flush=True)
        tmp = path.with_name(path.name + ".part")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "python-urllib/3"})
            with urllib.request.urlopen(req, timeout=300) as resp, \
                    tmp.open("wb") as out:
                while block := resp.read(1 << 20):
                    out.write(block)
            if hj.dataset_sha256(tmp) != sha:
                print("❌ %s 下载后 sha256 不符——弃置" % name, file=sys.stderr)
                bad = True
                tmp.unlink(missing_ok=True)
                continue
            os.replace(tmp, path)
            print("✅ %s 落位并过 sha256 校验" % name)
        except OSError as exc:
            print("❌ %s 下载失败：%s" % (name, exc), file=sys.stderr)
            bad = True
        finally:
            tmp.unlink(missing_ok=True)
    return 1 if bad else 0


def require_data() -> dict:
    """pinned 校验 → {questions, trajectories, haystack} Path。fail-closed。"""
    bad = []
    for name, sha in PINS.items():
        path = DATA_DIR / name
        if not path.is_file():
            bad.append("%s 缺失" % name)
        elif hj.dataset_sha256(path) != sha:
            bad.append("%s sha256 不符（损坏，删除后跑 --fetch 重下）" % name)
    if bad:
        raise RuntimeError("LongMemEval-V2 语料不可用（不拿未校验语料出数）：\n  - "
                           + "\n  - ".join(bad)
                           + "\n  先跑：python -m evals.longmemeval_v2 --fetch")
    return {"questions": DATA_DIR / QUESTIONS, "haystack": DATA_DIR / HAYSTACK,
            "trajectories": DATA_DIR / TRAJECTORIES}


# ── 审计表 ↔ 执行抄本双向断言（判定源=audit_batch1.md §2）────────────

AUDIT_MD = REPO / "evals" / "datasets" / "audit_batch1.md"


def _parse_audit_pin_table(md_text: str) -> dict[str, tuple[int, str]]:
    """钉定清单 markdown 表 → {文件名: (size, sha256)}。表头无该三列的表格
    （§0 一览、档位规模表等）与非数据行跳过，不炸；同名文件多行即红——
    last-wins 会静默吞掉旧行冲突（fetch_longmemeval/fetch_halumem/fetch_batch2
    同款评审必改）。"""
    pins: dict[str, tuple[int, str]] = {}
    header: list[str] | None = None
    for line in md_text.splitlines():
        if not line.lstrip().startswith("|"):
            header = None                     # 表格中断（回正文）→ 退出当前表
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if ("文件" in cells and "sha256" in cells
                    and any(c.startswith("size") for c in cells)):
                header = cells                # 钉定清单表头 → 开始收数据行
            continue
        if all(c.strip("-: ") == "" for c in cells):
            continue                          # 表头分隔行 |---|---|

        def cell(col: str) -> str:
            if col in header and header.index(col) < len(cells):
                return cells[header.index(col)].strip("` ")
            return ""

        name, sha, size_raw = cell("文件"), cell("sha256"), \
            cell("size (B)").replace(",", "")   # 审计表千分位先剥离再验数字
        if not name or not sha or not size_raw.isdigit():
            continue                          # 非数据行（防御性跳过，不炸）
        if name in pins:
            raise ValueError("钉定清单同名文件出现多行：%s（last-wins 会静默吞掉"
                             "旧行——先在审计表消歧）" % name)
        pins[name] = (int(size_raw), sha)
    return pins


def _audit_section2(md_text: str) -> str:
    """audit_batch1.md §2 小节切片（`## 2.` 起到下一个 `## ` 止）。V2 的钉定行
    只认这一节——§1/§3 是 longmemeval/halumem 各自 fetch 脚本的断言面，不混表。
    §2 缺席 → 空切片 → 双向断言必红（fail-closed）。"""
    chunks: list[tuple[str, list[str]]] = []
    body: list[str] | None = None
    for line in md_text.splitlines():
        if line.startswith("## "):
            body = []
            chunks.append((line, body))
        elif body is not None:
            body.append(line)
    for head, sec_body in chunks:
        if head.startswith("## 2."):
            return "\n".join([head] + sec_body)
    return ""


def _assert_audit_pins() -> int:
    """audit_batch1.md §2 钉定清单 ↔ PINS/PIN_SIZES **双向**机器断言（评审必改：
    V2 三 pin 此前只活在代码注释，单方改一侧无机制兜底——恢复「判定源=审计表、
    单方改一侧必红」的可离线复核纪律；exit 1 不 fail-open）：
      - PINS 每行必须在 §2 有同名行且 size/sha256 逐字一致（执行抄本单方漂移 → 红）；
      - §2 每个钉定行必须已被本模块抄进 PINS/PIN_SIZES（判定源新增/改名行而抄本
        落后 → 红）。V2 pin 的唯一执行抄本就是本模块，故可双向断言。
    """
    try:
        audit_pins = _parse_audit_pin_table(_audit_section2(
            AUDIT_MD.read_text(encoding="utf-8")))
    except ValueError as exc:
        print("❌ 审计表断言失败：%s" % exc, file=sys.stderr)
        return 1
    for name, sha in PINS.items():
        row = audit_pins.get(name)
        if row is None:
            print("❌ 审计表断言失败：%s 在 %s §2 钉定清单无同名行（判定源缺行/"
                  "被改名，执行抄本无从对起）" % (name, AUDIT_MD.name), file=sys.stderr)
            return 1
        if row[1] != sha or row[0] != PIN_SIZES[name]:
            print("❌ 审计表断言失败：%s 的 size/sha256 两处不一致——审计表 "
                  "size=%d sha=%s ≠ 本模块 PINS size=%d sha=%s（以审计表为单源改齐）"
                  % (name, row[0], row[1], PIN_SIZES[name], sha), file=sys.stderr)
            return 1
    extra = sorted(set(audit_pins) - set(PINS))
    if extra:
        print("❌ 审计表断言失败：%s §2 有钉定行 %s 而本模块 PINS 未抄（判定源"
              "新增行，执行抄本落后——先改审计表再改脚本两边同步）"
              % (AUDIT_MD.name, "、".join(extra)), file=sys.stderr)
        return 1
    print("✅ 审计表断言过：%s §2 钉定清单 %d 行与本模块 PINS/PIN_SIZES 逐行一致"
          % (AUDIT_MD.name, len(PINS)))
    return 0


def load_questions() -> list[dict]:
    with require_data()["questions"].open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_haystack() -> dict:
    with require_data()["haystack"].open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_state_bodies(traj_ids: set[str]) -> tuple[dict, dict]:
    """流式读 trajectories.jsonl（单遍），只取 haystack 用到的轨迹 →
    ({traj_id: [(state_idx, body), ...]}, {traj_id: domain})。
    body = 头行(id/outcome/goal/url/action/thought) + accessibility_tree 全文
    ——观察文本是 V2 的记忆内容本体，goal 是轨迹级任务描述（记忆单元的上下文）。"""
    traj_bodies: dict[str, list[tuple[int, str]]] = {tid: [] for tid in traj_ids}
    dom_of: dict[str, str] = {}
    with require_data()["trajectories"].open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            t = json.loads(line)
            if t["id"] not in traj_bodies:
                continue
            dom_of[t["id"]] = t["domain"]
            for st in t["states"]:
                # goal 是轨迹级任务描述（记忆单元的上下文，procedure 类题的
                # 词面锚点），随每条 state 正文入库。
                head = "[%s | %s | goal: %s]\nurl: %s" % (
                    t["id"], t.get("outcome", ""), t.get("goal") or "",
                    st.get("url") or "")
                if st.get("action"):
                    head += "\naction: %s" % st["action"]
                if st.get("thought"):
                    head += "\nthought: %s" % st["thought"]
                tree = st.get("accessibility_tree") or ""
                if not tree and not st.get("action") and not st.get("thought"):
                    continue                     # 空观察不入库（无词面可检索）
                traj_bodies[t["id"]].append(
                    (int(st.get("state_index") or 0), "%s\n%s" % (head, tree)))
    return traj_bodies, dom_of


# ── 题判分（eval_function 解析）─────────────────────────────────────

def _flags(eval_function: str) -> dict:
    out = {}
    for part in eval_function.split("|")[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def gold_phrases(q: dict) -> tuple[list[str], str]:
    """norm_phrase_set_match[_ordered] 题 → (金短语集, 分隔符)。"""
    fn = q["eval_function"].split("|")[0]
    flags = _flags(q["eval_function"])
    seps = flags.get("separators", ",;")
    raw = str(q["answer"])
    return [p.strip() for p in re.split("[%s]" % re.escape(seps), raw) if p.strip()], fn


def gold_option_texts(q: dict) -> list[str] | None:
    """mc_choice[_set_match] 题 → 金选项正文列表（题面解析）。解析失败 → None
    （如实计 unparsed，不虚判）。"""
    letters = [s.strip().upper() for s in str(q["answer"]).split(",") if s.strip()]
    options: dict[str, str] = {}
    for line in str(q["question"]).splitlines():
        m = _OPT.match(line.strip())
        if m:
            options[m.group(1)] = m.group(2).strip()
    if not options or any(l not in options for l in letters):
        return None
    return [options[l] for l in letters]


def judge_question(q: dict, hypothesis: str, abstain: bool) -> dict:
    """单题判定 → {bucket, passed, coverage}。bucket ∈ script/abstention/
    llm_pending/unparsed（口径见模块 docstring）。"""
    fn = q["eval_function"].split("|")[0]
    if q["question_type"].endswith("-abs") or fn == "llm_abstention_checker":
        return {"bucket": "abstention", "passed": abstain, "coverage": None}
    if fn.startswith("norm_phrase_set_match"):
        phrases, _ = gold_phrases(q)
        cov = [1.0 if hj.covered(p, hypothesis) else 0.0 for p in phrases]
        return {"bucket": "script", "passed": all(cov),
                "coverage": (sum(cov) / len(cov)) if cov else None}
    if fn.startswith("mc_choice"):
        texts = gold_option_texts(q)
        if texts is None:
            return {"bucket": "unparsed", "passed": None, "coverage": None}
        cov = [1.0 if hj.covered(t, hypothesis) else 0.0 for t in texts]
        return {"bucket": "script", "passed": all(cov),
                "coverage": (sum(cov) / len(cov)) if cov else None}
    return {"bucket": "llm_pending", "passed": None, "coverage": None}   # gotchas 等


# ── 种沙盒 ───────────────────────────────────────────────────────────

def seed(root: Path, questions: list[dict],
         haystack: dict) -> tuple[int, dict[str, str]]:
    """haystack 并集轨迹 → 每 state 一条 detail entry（scope=domain）。

    domain 自证：每题 haystack 轨迹的 domain 必须与题一致（官方 haystack 按
    domain 编制——medium 档实测 224,634 个轨迹引用零 domain 混编），不一致
    fail-closed——宇宙口径靠它成立。environment 在 domain 内可跨（webarena/
    workarena 混编），不作为 scope。

    返回 (条目数, entry id → trajectory id 归属映射)。归属 **seed 时直记**，
    不从 id 反解析——上游 id 格式一变（如 tid 含连字符），split 取段即静默假空
    → 全部 script 题如实计 miss 而 receipts 照发（评审必改；当前语料实测安全：
    含「-」的 id = 0）。
    """
    traj_ids = {tid for ids in haystack.values() for tid in ids}
    traj_bodies, dom_of = load_state_bodies(traj_ids)
    missing = [tid for tid, states in traj_bodies.items() if not states]
    if missing:
        raise RuntimeError("haystack 引用的轨迹在 trajectories.jsonl 无可检索"
                           "状态：%d 条（如 %s）" % (len(missing), missing[:3]))
    for q in questions:
        bad = [tid for tid in haystack[q["id"]] if dom_of.get(tid) != q["domain"]]
        if bad:
            raise RuntimeError("题 %s 的 haystack 含异 domain 轨迹（%d 条，如 %s）"
                               "——scope=domain 宇宙口径不成立，fail-closed"
                               % (q["id"], len(bad), bad[0]))
    from memory_ecology import paths, store
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    detail_dir = Path(root) / "memories" / "detail"
    n = 0
    traj_of_entry: dict[str, str] = {}
    for tid, states in traj_bodies.items():
        scope = dom_of[tid]
        for state_idx, body in states:
            fm = hj.entry_fm("v2-%s-%04d" % (tid, state_idx), scope, body,
                             created=created, source="eval-seed:longmemeval-v2")
            paths.write_atomic(detail_dir / (fm["id"] + ".md"),
                               store.dump_frontmatter(fm, body))
            traj_of_entry[fm["id"]] = tid
            n += 1
    return n, traj_of_entry



def _idx_items(items: list[dict]) -> list[dict]:
    """load_detail 行形 → fts_index 条目形（同 longmemeval._idx_items 的坑）。"""
    return [{"id": (it["fm"].get("id") or it["name"]),
             "kind": it.get("type") or "semantic",
             "scope": it.get("scope") or "global",
             "body": it["body"]} for it in items]


# ── 跑分 ─────────────────────────────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """套件主入口（tools/eval.py 外部套件分发契约，M1-G4-2 授权改动）。

    limit=开发自验题数（None=全集 451）。注意：条目库按 haystack 并集轨迹全量
    种入，limit 只缩题数、不缩库（宇宙口径与全集一致）。
    """
    root = Path(root)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——拒绝把合成条目混进"
                           "既有记忆（同 tools/eval.py 护栏）" % root)
    commit = hj.commit_probe()
    questions_all = load_questions()
    haystack = load_haystack()
    questions = questions_all[:limit] if limit else questions_all
    t0 = time.perf_counter()
    _init_root(root)
    n_entries, traj_of_entry = seed(root, questions_all, haystack)
    from memory_ecology import store
    items = store.load_detail(Path(root) / "memories" / "detail")
    ingest_s = round(time.perf_counter() - t0, 1)

    from memory_ecology import fts_index, paths
    db = Path(root) / "eco.db"
    # 连接 try/finally 收口（同 ablation.py:471-487）：自证中途抛不泄漏连接——
    # Windows 下被锁 eco.db 会让 atexit rmtree 静默失败、临时沙盒残留。
    conn_w = paths.connect(db)
    try:
        n_index = fts_index.rebuild(conn_w, _idx_items(items))
    finally:
        conn_w.close()

    from memory_ecology import retrieve
    body_of = {}                         # entry id → 正文（覆盖判定要全文）
    for it in items:
        ident = it["fm"].get("id") or it["name"]
        if ident not in traj_of_entry:   # 归属靠 seed 直记映射，缺行即红（fail-closed）
            raise RuntimeError("条目 %s 无 seed 归属映射（detail 混入非本套件"
                               "种子或 id 形已变）——fail-closed 不出数" % ident)
        body_of[ident] = it["body"]

    def _pass() -> list[dict]:
        rows = []
        for q in questions:
            meta: dict = {}
            t1 = time.perf_counter()
            hits = retrieve.search(items, q["question"], limit=hj.HIT_K * 20,
                                   scope=q["domain"], conn=conn, meta=meta)
            ms = (time.perf_counter() - t1) * 1000.0
            hay = set(haystack[q["id"]])
            in_hay = [h for h in hits if traj_of_entry.get(h["id"]) in hay][:hj.HIT_K]
            # hypothesis = 题 haystack 内前 5 条目的**全文**（state 正文）——
            # 覆盖判定吃全文；haystack 内零命中 → hypothesis 为空串（覆盖 0，
            # 如实计 miss，不拿窗外内容垫）。
            hypothesis = "\n".join(body_of[h["id"]] for h in in_hay)
            verdict = judge_question(q, hypothesis,
                                     hj.abstained(hits[0]["score"] if hits else None))
            rows.append({"task": q["id"], "type": q["question_type"],
                         "bucket": verdict["bucket"], "passed": verdict["passed"],
                         "coverage": verdict["coverage"], "ms": round(ms, 3),
                         # 降级账逐题收口（评审必改，同 longmemeval._pass）：协议级
                         # 断裂点（降级/通道失败）须可归因，不静默计入分母。
                         "backend": meta.get("backend"),
                         "degraded": meta.get("degraded")})
        return rows

    # conn 开在 fail-closed 断言与 _pass 定义之后（评审必改：曾开在 body_of
    # 循环前，:423 归属断言 raise 时连接不关——conn_w 修后 30 行复发同款；
    # _pass 是闭包取名，调用时 conn 已在场即可）。连接 try/finally 收口
    # （同 ablation.py:471-487）：计时轮中途抛不泄漏连接——Windows 下被锁
    # eco.db 会让 atexit rmtree 静默失败、临时沙盒残留。
    conn = paths.connect_ro(db)
    try:
        cold = _pass()
        _pass()                          # 预热（不计）
        warm = _pass()
    finally:
        conn.close()

    script = [r for r in warm if r["bucket"] == "script"]
    abs_rows = [r for r in warm if r["bucket"] == "abstention"]
    unparsed = [r for r in warm if r["bucket"] == "unparsed"]
    pending = [r for r in warm if r["bucket"] == "llm_pending"]
    n_passed = sum(1 for r in script if r["passed"])
    covs = [r["coverage"] for r in script if r["coverage"] is not None]
    import statistics
    scores = {
        "script_qa_passed_rate": hj.pct(n_passed, len(script)),
        "phrase_coverage_mean": round(statistics.mean(covs), 4) if covs else None,
        "abstention_accuracy": hj.pct(sum(1 for r in abs_rows if r["passed"]),
                                      len(abs_rows)),
    }
    receipts = _receipts(commit, questions_all, questions, scores,
                         {"n_script": len(script), "n_passed": n_passed,
                          "n_abs": len(abs_rows), "n_abs_ok": sum(
                              1 for r in abs_rows if r["passed"]),
                          "n_unparsed": len(unparsed), "n_pending": len(pending)},
                         n_entries, n_index, ingest_s, cold, warm, limit)
    out = hj.write_receipt(receipts, Path(out_dir), SUITE)
    _report(scores, len(script), len(abs_rows), n_entries, out)
    return {"suite": SUITE, "n_items": len(script), "n_passed": n_passed,
            "n_failed": len(script) - n_passed, "scores": scores,
            "receipts_path": str(out), "record": receipts}


def _init_root(root: Path) -> None:
    """自证建根（与 tools/eval.py init_root 同款 cli_main 进程内模式）。"""
    import contextlib
    import io
    from memory_ecology import cli
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(["--root", str(root), "init"])
    if code != 0:
        raise RuntimeError("eco init 失败 (exit=%s): %s" % (code, root))


# ── receipts ─────────────────────────────────────────────────────────

def _receipts(commit: dict, questions_all: list[dict], questions: list[dict],
              scores: dict, n: dict, n_entries: int, n_index: int,
              ingest_s: float, cold: list[dict], warm: list[dict],
              limit: int | None) -> dict:
    data = require_data()
    degraded = hj.degraded_count(warm)
    notes = (
        "零 LLM 合成替身口径（dataset 真实、answering=脚本判定替身；A* 挑战轴"
        "无 published holder——进入即占先，无目标值）：medium 档 haystack（500 "
        "轨迹/题，screenshots 不取、文本轴=accessibility_tree）；记忆单元="
        "trajectory state，scope=domain（web/enterprise），出窗后按题 haystack "
        "归属过滤取前 "
        "%d（宇宙=domain 全量已索引轨迹 ⊇ 官方 haystack，偏差方向=更难）；"
        "hypothesis=题 haystack 内前 5 条目全文（state 正文，窗外零命中→空串"
        "如实计 miss）；题判分按 eval_function 逐旗标解析：script=%d（passed=%s，"
        "短语/选项"
        "词面覆盖，覆盖率均值 %s）、abstention=%d（-abs 题，空结果代理 judge=%s）、"
        "unparsed=%d（选项解析失败如实不计）、llm_pending=%d（gotchas 等需 LLM "
        "判定，不虚报）；条目库=%d（state 级），ingest=%ss，FTS 索引 %d 行；"
        "limit=%s（题数，库不缩）；降级查询 %d 次；license Apache-2.0，数据不入库"
        % (hj.HIT_K, n["n_script"], hj._fmt(scores["script_qa_passed_rate"]),
           hj._fmt(scores["phrase_coverage_mean"]), n["n_abs"], hj.JUDGE_VERSION,
           n["n_unparsed"], n["n_pending"], n_entries, ingest_s, n_index, limit,
           degraded)
    )
    # mode 实跑自证（评审必改，与 tools/eval.py build_receipts 对称）：逐题收
    # meta["backend"] 推导，不硬钉 "fts"——FTS 通道异常静默降级 scan 时回执
    # 照实报 scan/mixed，绝不谎报档位。
    rec = hj.base_record(suite=SUITE, dataset=DATASET,
                         dataset_version=DATASET_VERSION,
                         dataset_sha=hj.dataset_sha256(data["trajectories"]),
                         mode=hj.mode_from_rows(cold, warm),
                         caliber_notes=notes, commit=commit)
    rec["metrics"] = {
        "script_qa_passed_rate": scores["script_qa_passed_rate"],
        "phrase_coverage_mean": scores["phrase_coverage_mean"],
        "abstention_accuracy": scores["abstention_accuracy"],
        "cold_ms_median": hj.ms_median(cold),
        "warm_ms_median": hj.ms_median(warm),
        "questions": len(questions),
        "questions_full_set": len(questions_all),
        "script_judged_questions": n["n_script"],
        "script_passed": n["n_passed"],
        "abstention_questions": n["n_abs"],
        "abstention_correct": n["n_abs_ok"],
        "unparsed_questions": n["n_unparsed"],
        "llm_judged_pending": n["n_pending"],
        "memory_units": n_entries,
        "fts_index_rows": n_index,
        "ingest_seconds": ingest_s,
    }
    rec["dataset_sha256_questions"] = hj.dataset_sha256(data["questions"])
    rec["dataset_sha256_haystack"] = hj.dataset_sha256(data["haystack"])
    rec["dataset_tier"] = "medium（500 轨迹/题）"
    rec["dataset_unit_note"] = "trajectory state（accessibility_tree 文本轴）"
    rec["holder"] = None
    rec["asterisk"] = "挑战轴无 published holder——无对表值，不触发星号对表"
    return rec


def _report(scores: dict, n_script: int, n_abs: int, n_entries: int,
            out: Path) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
        pass
    print("套件 %s：%d script 判定题 + %d abstention 题（条目库 %d）"
          % (SUITE, n_script, n_abs, n_entries))
    print("  script_qa_passed_rate=%s phrase_coverage_mean=%s abstention_accuracy=%s"
          % (hj._fmt(scores["script_qa_passed_rate"]),
             hj._fmt(scores["phrase_coverage_mean"]),
             hj._fmt(scores["abstention_accuracy"])))
    print("  receipts → %s" % out)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="LongMemEval-V2 pinned 取数/校验（跑分经 tools/eval.py --suite）")
    ap.add_argument("--fetch", action="store_true",
                    help="下载缺失/损坏的 pinned 文件（默认镜像 hf-mirror）")
    ap.add_argument("--check", action="store_true",
                    help="离线校验三个 pinned 文件的 sha256 + 审计表 §2↔PINS "
                         "双向断言（不联网）")
    a = ap.parse_args()
    if a.fetch:
        return fetch()
    if a.check:
        try:
            require_data()
        except RuntimeError as exc:
            print("❌ %s" % exc, file=sys.stderr)
            return 1
        rc = _assert_audit_pins()
        if rc:
            return rc
        print("✅ V2 pinned 3/3 全部在位且 sha256 一致")
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
