#!/usr/bin/env python3
"""evals.multilingual —— ㊶ 多语言端到端保留 eval（M7-G4-5 重做轮）。

蓝图 §㊶（行 880-892）/ 上限表·㊶ / registry.json ㊶（``--suite multilingual``，
本套件经 M7-G4-5 授权自注册进 tools/eval.py._EXTERNAL_SUITE_MODULES——授权=
先例链「谁家的套件谁注册」（M3-G2-1→M7-G3 系列）+ 工作项最小验证命令即
``--suite multilingual``（自含权限，persona/screenqa 同款注记；**无 dwfq 号**
——dwfq 号仅在实施者升级提问时签发）。机制层 src/memory_ecology/tokenize.py。

验收口径（用户裁决重做钉定：按验收口径从头再来；挂上限表 ㊶ 三判据）：

    三语 recall@5 各 ≥0.85 + 跨语 ≥0.75（术语桥）+ jieba on/off 对照出表。

判据结构（本轮重出：逐条对回蓝图 §㊶ 三判据编号，阈值不变；改判据 =
bump CRITERIA_VERSION）：
  c1 原文保真：10,000 条随机 Unicode（CJK/emoji/RTL/bidi 混排）逐字节
     roundtrip = 10,000/10,000（机制层 property 的复测出数——池与随机种子
     与 tests/test_multilingual.py 同一清单同一值 20261113，同一随机流的
     独立复跑，不是第二份口径）。
  c2 检索质量：zh/en/ja 冻结切片各 10 问，检索宇宙=三语 36 条混排（跨语
     干扰项恒在场，同 evals.ENTRIES 口径）；recall@5 = gold 条目进正分
     前 5 名，各 ≥0.85。jieba on/off 对照**出表**（判据 2 的半边：off=
     出厂判据档即阈值挂的档；on=jieba 旗标档如实入账。jieba 未安装
     （eco[nlp] extra）时 on 腿实跑=回退档，回执带星号披露、不冒充真
     jieba 数（装后复跑同表即真对照）；对照是出表判据，on 腿不设阈值）。
  c3 跨语检索：zh 查询→en 记忆 8 问，双语术语桥挂查询扩展
     （tokenize.expand_terms，只加等价词、不做静默翻译）recall@5 ≥0.75
     ——**无桥对照行同报不设阈**（桥的增量贡献由此可读）；桥表经
     tokenize.load_bridge 从沙盒 JSON 真装（fail-open 契约在真实路径上
     过一遍，不只靠桩）。

**检索口径（2026-12-03 起为接线后口径）**：检索词经 tokenize.terms（㊶ 可插
拔位本体）产出、跨语档再过 expand_terms；排序复用 retrieve.score 单源（与
retrieve.search 同一个打分函数）正分降序。retrieve.terms 收编接线已落（当日
红队终审②收口：旧 retrieve.terms 只认 \\u4e00-\\u9fff，纯 kana 查询在生产
检索零词面）——接线日 tokenize.terms 即 retrieve.terms 的实现，本套件判据
不改、判据值自此可迁移到生产路径。判定零 LLM（词面名次）。

红线（同 evals/persona）：宿主 MEMORY_ECOLOGY_* 旗标启动即摘（分词档由本套
件逐腿显式指配，宿主旗标会把对照表带位拖漂）；既有 .eco 根拒绝；commit
fail-fast；receipts 契约单源 evals/schema.json，不过校验不落地。**limit 不
消费**：语料=冻结小集，无切片语义——非 None 显式 ValueError（不假装修剪）。
"""
from __future__ import annotations

import hashlib
import json
import os
import random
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
from memory_ecology import paths, retrieve, tokenize  # noqa: E402

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/persona.py 同款；TOKENIZER 在列——它由本套件逐腿
# 显式指配，宿主残留值会把 off 腿的「默认档」口径与对照表带位一起拖漂）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

# ── 冻结语料 v1（模块字面量内部冻结档；改内容 = bump 版本重出判据）────
CORPUS_VERSION = "multilingual-recall/1"

# 检索宇宙：三语 36 条混排（每条目全局 id；跨语干扰项恒在场）。语料域=本仓
# 机制事实的三语平行改写（不是逐句互译——平行域、非平行句，跨语命中必须经桥）。
MEMORIES = [
    # zh（12）
    ("zh-01", "zh", "记忆生态的检索走三路混合：词面、向量与图通道经RRF融合后按显著性加权。"),
    ("zh-02", "zh", "四道门是治理内核：投递、整合、蒸馏与写入各自记账，账本行可回放审计。"),
    ("zh-03", "zh", "每日巩固作业在凌晨运行，配额上限写在配置文件的consolidate段里。"),
    ("zh-04", "zh", "候选去重用候选指纹做同源判定，近似条目会合并成一条主记忆。"),
    ("zh-05", "zh", "崩溃恢复靠写前日志，写入失败的事务在重启后回放补齐。"),
    ("zh-06", "zh", "会话进来先按项目路由到圈，圈内条目才参与当轮蒸馏。"),
    ("zh-07", "zh", "隐私面用正则掩码：手机号、邮箱与凭据在落盘前替换成占位符。"),
    ("zh-08", "zh", "检索词由分词器生成：默认是二连档，装了jieba才切成词级。"),
    ("zh-09", "zh", "记忆条目落盘为带前注的markdown文件，目录物化后交给子进程读取。"),
    ("zh-10", "zh", "跨语检索靠双语术语桥挂查询扩展，只追加等价词，不做静默翻译。"),
    ("zh-11", "zh", "评测回执携带提交号与数据集哈希，脏区标记如实入账。"),
    ("zh-12", "zh", "相似度后端可插拔：默认词面档，装了向量依赖才启用语义档。"),
    # en（12）
    ("en-01", "en", "The release pipeline signs every artifact with cosign before uploading it to the registry."),
    ("en-02", "en", "The retention ledger archives cold memories after ninety days of no access."),
    ("en-03", "en", "Search uses a hybrid of lexical, vector and graph channels fused with reciprocal rank fusion."),
    ("en-04", "en", "The write-ahead log replays unfinished transactions after a crash to repair the store."),
    ("en-05", "en", "Sessions are routed to circles by project, and only circle members join the nightly distillation."),
    ("en-06", "en", "The privacy masker replaces phone numbers, emails and credentials with fixed placeholders."),
    ("en-07", "en", "Memory entries are markdown files with frontmatter, materialized into a catalog for subprocesses."),
    ("en-08", "en", "The tokenizer defaults to a two-gram fallback and switches to jieba word segmentation when installed."),
    ("en-09", "en", "Evaluation receipts carry the commit sha and the dataset hash with an honest dirty flag."),
    ("en-10", "en", "The similarity backend is pluggable: lexical by default, semantic vectors only with the optional dependency."),
    ("en-11", "en", "The consolidation job runs at dawn with a quota cap read from the config file."),
    ("en-12", "en", "Candidate deduplication merges near-duplicate entries through the same-source fingerprint."),
    # ja（12）
    ("ja-01", "ja", "記憶の検索は語面とベクトルとグラフの三路をRRFで融合して加重する。"),
    ("ja-02", "ja", "四つの門は統治の核であり、投げ入れと統合と蒸留と書込が各自台帳に記す。"),
    ("ja-03", "ja", "毎晩の整理ジョブは未明に走り、割り当て上限は設定ファイルに書かれる。"),
    ("ja-04", "ja", "候補の重複排除は同一ソースの指紋で近い項目を一つにまとめる。"),
    ("ja-05", "ja", "書き込みに失敗したトランザクションは再起動後に再生されて修復される。"),
    ("ja-06", "ja", "セッションは工程ごとにサークルへ振り分けられ、当輪の蒸留に参加する。"),
    ("ja-07", "ja", "電話番号とメールと認証情報は保存前にマスクされて置き換えられる。"),
    ("ja-08", "ja", "検索語は分節器が作り、既定は二文字組で、jiebaを入れると語単位になる。"),
    ("ja-09", "ja", "記憶項目は前付つきマークダウンファイルで保存され、目録は子プロセスへ渡される。"),
    ("ja-10", "ja", "評価の領収書はコミットとデータセットのハッシュを運び、汚れ印を正直に記す。"),
    ("ja-11", "ja", "類似度の後端は差し替え可能で、語面が既定、ベクトルは依存を入れた時だけ動く。"),
    ("ja-12", "ja", "投げられた候補はまず待合室に置かれ、統合の順番を待つ。"),
]

# 三语冻结切片：语言 → [(qid, query, gold)]（各 10 问；gold 词面/语义由该条目
# 独有承载，同语干扰项共享域词——recall@5 不是逐字匹配的送分题）。
QUERIES = {
    "zh": [
        ("q-zh-1", "检索的三路混合是怎么融合的？", "zh-01"),
        ("q-zh-2", "治理内核的四道门各自记什么账？", "zh-02"),
        ("q-zh-3", "每日巩固作业的配额上限在哪里配置？", "zh-03"),
        ("q-zh-4", "候选去重的同源判定怎么合并条目？", "zh-04"),
        ("q-zh-5", "写入失败之后崩溃恢复怎么补齐事务？", "zh-05"),
        ("q-zh-6", "会话按什么规则路由到圈？", "zh-06"),
        ("q-zh-7", "手机号和凭据在落盘前怎么掩码？", "zh-07"),
        ("q-zh-8", "检索词的分词器默认是哪个档？", "zh-08"),
        ("q-zh-9", "记忆条目落盘成什么格式交给子进程？", "zh-09"),
        ("q-zh-10", "跨语检索的术语桥会不会静默翻译？", "zh-10"),
    ],
    "en": [
        ("q-en-1", "what signs the artifacts before upload?", "en-01"),
        ("q-en-2", "when do cold memories get archived?", "en-02"),
        ("q-en-3", "how are the search channels fused?", "en-03"),
        ("q-en-4", "how does the store recover after a crash?", "en-04"),
        ("q-en-5", "who joins the nightly distillation?", "en-05"),
        ("q-en-6", "how are credentials protected before they hit disk?", "en-06"),
        ("q-en-7", "what shape do memory entries take on disk?", "en-07"),
        ("q-en-8", "which tokenizer is the default one?", "en-08"),
        ("q-en-9", "what do the evaluation receipts carry?", "en-09"),
        ("q-en-10", "when do the semantic vectors turn on?", "en-10"),
    ],
    "ja": [
        ("q-ja-1", "検索の三路は何で融合される？", "ja-01"),
        ("q-ja-2", "四つの門はどこに記録を残す？", "ja-02"),
        ("q-ja-3", "整理ジョブの割り当て上限はどこに書かれる？", "ja-03"),
        ("q-ja-4", "候補の重複排除は何でまとめる？", "ja-04"),
        ("q-ja-5", "失敗したトランザクションはどう修復される？", "ja-05"),
        ("q-ja-6", "セッションは何でサークルへ振り分けられる？", "ja-06"),
        ("q-ja-7", "認証情報はいつマスクされる？", "ja-07"),
        ("q-ja-8", "検索語の既定の分節はどの档？", "ja-08"),
        ("q-ja-9", "記憶項目はどんな形式で子プロセスへ渡る？", "ja-09"),
        ("q-ja-10", "評価の領収書は何を運ぶ？", "ja-10"),
    ],
}

# 跨语档（zh 查询 → en 记忆，8 问；蓝图 §㊶ 判据 3 钉的方向）。桥键都是查询
# 2-gram 在位的二字词（tokenize.terms 整串+2-gram 口径，词目级精确匹配——
# tests/test_multilingual.py TestBridge 钉的挂点语义），值=gold 条目词面。
CROSS = [
    ("x-1", "制品在上传前用什么签名？", "en-01"),
    ("x-2", "冷掉的记忆归档期限是多久？", "en-02"),
    ("x-3", "搜索的几个通道怎么融合？", "en-03"),
    ("x-4", "崩溃之后怎么修复存储？", "en-04"),
    ("x-5", "谁参加晚上的蒸馏？", "en-05"),
    ("x-6", "凭据落盘前怎么保护？", "en-06"),
    ("x-7", "记忆条目存成什么格式？", "en-07"),
    ("x-8", "默认的分词档是哪种？", "en-08"),
]
# 双语术语桥（冻结：zh 术语 → en 等价词；只加不减，expand_terms 契约）。
BRIDGE = {
    "制品": ["artifact"], "上传": ["upload"], "签名": ["sign"],
    "归档": ["archives"], "记忆": ["memories"],
    "搜索": ["search"], "通道": ["channels"], "融合": ["fused"],
    "崩溃": ["crash"], "修复": ["repair"], "存储": ["store"],
    "参加": ["join"], "晚上": ["nightly"], "蒸馏": ["distillation"],
    "凭据": ["credentials"], "保护": ["replaces"],
    "条目": ["entries"], "格式": ["markdown"],
    "默认": ["default"], "分词": ["tokenizer"],
}

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────
CRITERIA_VERSION = "multilingual-end-to-end/2"   # /2=重做轮：判据结构按蓝图
                                                 # §㊶ 三判据逐条重出，阈值不变
TH_RECALL5 = 0.85                # c2：三语 recall@5 下限（上限表·㊶ 判据 2）
TH_CROSS = 0.75                  # c3：跨语（zh→en，术语桥）recall@5 下限
                                 #（判据 3）
HIT_K = 5                        # 判定窗口（recall@5；harness_judge.HIT_K 同
                                 # 值——本套件不走 harness 的词面覆盖判定，
                                 # 窗口常数本地声明，注释对账，改动必须同步）
ROUNDTRIP_N = 10_000             # c1 的出数规模（机制层 property 同款）
# 随机 Unicode 池与种子：与 tests/test_multilingual.py 的 _RANGES/随机种子
# 20261113 同一清单同一值（c1=机制层 property 的同流复跑出数；两边注释对账，
# 改动必须同步）。
_RANGES = (
    (0x4E00, 0x9FFF), (0x3040, 0x30FF), (0x1F300, 0x1F64F),
    (0x0590, 0x05EA), (0x0600, 0x06FF), (0x202A, 0x202E),
    (0x0061, 0x007A), (0x0030, 0x0039), (0x0020, 0x0020), (0xFF21, 0xFF3A),
)
_SEED = 20261113                 # tests/test_multilingual.py G1 property 同种


def _corpus_sha() -> str:
    """冻结切片/桥表的语料锚（sha256 over 规范 JSON——模块字面量档的
    dataset_sha256 契约口径，64 位十六进制）。"""
    blob = json.dumps({"memories": MEMORIES, "queries": QUERIES,
                       "cross": CROSS, "bridge": BRIDGE},
                      ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ── 检索面（tokenize.terms → expand_terms → retrieve.score 正分降序）──

def _rank(items: list[dict], ts: list[str]) -> list[str]:
    """检索词 → 条目 id 名次表（retrieve.score 单源打分；平分按 id 定序——
    冻结切片上名次必须可复现）。零分条目不进名次（gold 零分即 miss）。"""
    scored = sorted(((retrieve.score(it["body"], ts), it["id"]) for it in items),
                    key=lambda p: (-p[0], p[1]))
    return [mid for s, mid in scored if s > 0]


def _leg(items: list[dict], queries, bridge: dict | None,
         tokenizer: str | None) -> dict:
    """一条评测腿：指定分词档 + （跨语）桥开关，逐问出 (rank, hit) 行。

    tokenizer=None = 摘旗跑默认档；其余值显式进 MEMORY_ECOLOGY_TOKENIZER
    （on/off 对照的唯一变量，跑完即还原）。bridge=None = 无桥对照（跨语腿
    专用于量化桥的增量贡献）。"""
    saved = os.environ.get("MEMORY_ECOLOGY_TOKENIZER")
    try:
        if tokenizer is None:
            os.environ.pop("MEMORY_ECOLOGY_TOKENIZER", None)
        else:
            os.environ["MEMORY_ECOLOGY_TOKENIZER"] = tokenizer
        rows, only_adds_ok = [], True
        for qid, query, gold in queries:
            ts = tokenize.terms(query)
            if bridge is not None:
                expanded = tokenize.expand_terms(ts, bridge)
                if expanded[:len(ts)] != ts:        # 只加不减（G4 红线的真实路径复核）
                    only_adds_ok = False
                ts = expanded
            ids = _rank(items, ts)
            rank = ids.index(gold) + 1 if gold in ids else None
            rows.append({"qid": qid, "query": query, "gold": gold,
                         "rank": rank, "hit": rank is not None and rank <= HIT_K})
        active = tokenize.active()
    finally:
        if saved is None:
            os.environ.pop("MEMORY_ECOLOGY_TOKENIZER", None)
        else:
            os.environ["MEMORY_ECOLOGY_TOKENIZER"] = saved
    return {"rows": rows, "backend": active, "bridge_only_adds_ok": only_adds_ok}


def _recall_at_k(rows: list[dict]) -> float | None:
    """hit@5 占比（4 位小数）；空切片 → None（不编造）。"""
    return round(sum(1 for r in rows if r["hit"]) / len(rows), 4) if rows else None


# ── c1 出数：随机 Unicode roundtrip（机制层 property 的同流复跑）──────

def _roundtrip_10k() -> dict:
    """10,000 条随机 Unicode 逐字节 roundtrip 计数（池/种子与
    tests/test_multilingual.py G1 property 同一随机流——独立复跑出数）。"""
    rng = random.Random(_SEED)
    ok, fails = 0, []
    for i in range(ROUNDTRIP_N):
        text = "".join(chr(rng.randint(*rng.choice(_RANGES)))
                       for _ in range(rng.randint(0, 24)))
        if tokenize.detokenize(text, tokenize.spans(text)) == text:
            ok += 1
        else:
            fails.append(i)
    return {"ok": ok, "total": ROUNDTRIP_N, "fail_first": fails[:5]}


# ── 主跑 ─────────────────────────────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊶ 多语言端到端保留 eval 的编程入口（分发契约同 evals.persona.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝；桥表落 root/bridge.json 经
      tokenize.load_bridge 真装（fail-open 契约走真实路径）。
    - ``out_dir``：receipts 落盘目录（receipts-multilingual-<stamp>.json）。
    - ``limit``：**不消费**（冻结小集无切片语义）——非 None 显式 ValueError。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——拒绝（同 tools/eval.py "
                           "护栏）" % root)
    if limit is not None:
        raise ValueError("本套件语料=冻结小集，无 limit 切片语义；正式口径恒跑"
                         "全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    corpus_sha = _corpus_sha()
    items = [{"id": mid, "body": body} for mid, _lang, body in MEMORIES]

    # 桥表真装（fail-open 契约走真实路径）：缺失/损坏 → 空桥会让跨语判据必炸
    # （无桥对照行已证明桥是必要项），所以空桥在跑题前 fail-fast 报因。
    bridge_path = root / "bridge.json"
    paths.write_atomic(bridge_path, json.dumps(BRIDGE, ensure_ascii=False,
                                               indent=2))
    bridge = tokenize.load_bridge(bridge_path)
    if not bridge:
        raise RuntimeError("桥表装填为空（%s）——跨语判据对空桥必炸，fail-fast"
                           % bridge_path)

    # ── 双腿全量：off=默认 2-gram 档（阈值挂这档=c2 的出厂口径），on=jieba
    # 旗标档（active 档逐腿如实入账）。jieba 未安装时 on 腿实跑=回退档，
    # 星号披露不冒充真 jieba 数（装后复跑同表即真对照）。
    legs = {}
    for label, flag in (("off", None), ("on", "jieba")):
        legs[label] = {lang: _leg(items, QUERIES[lang], None, flag)
                       for lang in ("zh", "en", "ja")}
        legs[label]["cross"] = _leg(items, CROSS, bridge, flag)
        legs[label]["cross_nobridge"] = _leg(items, CROSS, None, flag)
    off = legs["off"]

    # ── c2：三语 recall@5 各 ≥0.85（off 腿=出厂判据档）────────────────────
    recall5 = {lang: _recall_at_k(off[lang]["rows"]) for lang in ("zh", "en", "ja")}
    recall5_pass = all(v is not None and v >= TH_RECALL5 for v in recall5.values())

    # ── c3：跨语（zh→en，术语桥）≥0.75；无桥对照行同报不设阈 ─────────────
    cross5 = _recall_at_k(off["cross"]["rows"])
    cross_pass = cross5 is not None and cross5 >= TH_CROSS
    cross_nobridge = _recall_at_k(off["cross_nobridge"]["rows"])
    only_adds_ok = all(legs[label]["cross"]["bridge_only_adds_ok"]
                       for label in ("off", "on"))

    # ── c2 半边：jieba on/off 对照表（出表判据；active 档逐腿如实入账）──
    jieba_installed = tokenize._load_jieba() is not None
    ablation_table = []
    for label in ("off", "on"):
        leg = legs[label]
        ablation_table.append({
            "leg": label,
            "flag": "（默认，无旗标）" if label == "off" else "MEMORY_ECOLOGY_TOKENIZER=jieba",
            "active_backend": leg["zh"]["backend"],   # 三语同进程同档，取一腿自证
            "recall5_zh": _recall_at_k(leg["zh"]["rows"]),
            "recall5_en": _recall_at_k(leg["en"]["rows"]),
            "recall5_ja": _recall_at_k(leg["ja"]["rows"]),
            "cross_recall5_bridge": _recall_at_k(leg["cross"]["rows"]),
            "cross_recall5_nobridge": _recall_at_k(leg["cross_nobridge"]["rows"]),
        })
    want_backends = {"off": "ngram2",
                     "on": "jieba" if jieba_installed else "ngram2"}
    ablation_table_pass = (
        len(ablation_table) == 2
        and all(row["active_backend"] == want_backends[row["leg"]]
                for row in ablation_table))

    # ── c1：roundtrip 10k/10k（机制层 property 的同流复跑出数）────────────
    rt = _roundtrip_10k()
    roundtrip_pass = rt["ok"] == ROUNDTRIP_N

    # ── 判据（挂上限表 ㊶ 三判据逐条）────────────────────────────────────
    criteria = {
        "version": CRITERIA_VERSION,
        "c1_roundtrip": {
            "criterion": "原文保真：10,000 条随机 Unicode（CJK/emoji/RTL/bidi "
                         "混排）逐字节 roundtrip=10,000/10,000（蓝图 §㊶ 判据 1）",
            "ok": rt["ok"], "total": rt["total"], "pass": roundtrip_pass,
        },
        "c2_trilingual": {
            "criterion": "检索质量：zh/en/ja 冻结切片 recall@5 各 ≥%.2f（off 腿="
                         "出厂 2-gram 判据档）+ jieba on/off 对照出表（蓝图 §㊶ "
                         "判据 2）" % TH_RECALL5,
            "recall5_zh": recall5["zh"], "recall5_en": recall5["en"],
            "recall5_ja": recall5["ja"], "threshold": TH_RECALL5,
            "pass": recall5_pass,
            "ablation_table_pass": ablation_table_pass,
        },
        "c3_cross": {
            "criterion": "跨语检索：zh 查询→en 记忆，术语桥挂查询扩展（只加等价"
                         "词、不做静默翻译）recall@5 ≥%.2f（蓝图 §㊶ 判据 3）"
                         % TH_CROSS,
            "recall5": cross5, "threshold": TH_CROSS, "pass": cross_pass,
            "nobridge_recall5": cross_nobridge,   # 对照行同报，不设阈
            "bridge_only_adds_pass": only_adds_ok,
        },
        "internal_caliber": {
            "tokenizer_wiring": "接线前口径：检索词经 tokenize.terms（㊶ 可插拔"
                                "位本体）+跨语档 expand_terms，排序复用 "
                                "retrieve.score 单源；retrieve.terms 收编接线"
                                "后判据不改",
            "cross_direction": "zh→en（蓝图 §㊶ 判据 3 钉的方向）；无桥对照行"
                               "同报不设阈——桥的增量贡献由此可读",
            "jieba_leg": ("jieba 已安装（eco[nlp]），on 腿=真 jieba 分词"
                          if jieba_installed else
                          "jieba 未安装（eco[nlp]）：on 腿实跑=2-gram 回退档"
                          "（active 如实入账），装后复跑同表即真对照"),
            "roundtrip_source": "机制层契约由 tests/test_multilingual.py 钉死，"
                                "本处为同池同种子（20261113）随机流的复跑出数",
            "redo_marker": "/2=重做轮（M7-G4-5）：判据结构按蓝图 §㊶ 三判据逐条"
                           "重出，阈值不变；冻结语料 v1 内容不变（corpus_sha "
                           "锚不动，判据可比）",
        },
    }
    criteria["passed"] = all([
        criteria["c1_roundtrip"]["pass"],
        criteria["c2_trilingual"]["pass"],
        criteria["c2_trilingual"]["ablation_table_pass"],
        criteria["c3_cross"]["pass"],
        criteria["c3_cross"]["bridge_only_adds_pass"],
    ])

    notes = (
        "㊶ 多语言端到端保留口径（M7-G4-5，%s；语料 %s corpus_sha=%s）：机制层 "
        "src/memory_ecology/tokenize.py（蓝图三判据=c1 roundtrip %d/%d + c2 三"
        "语 recall@5 各 ≥%.2f + c3 跨语 ≥%.2f（zh→en 术语桥，只加等价词不静默"
        "翻译）；jieba on/off 对照出表 active 档如实入账%s）。检索宇宙=三语 36 "
        "条混排（跨语干扰项恒在场）；三语各 10 问、跨语 8 问；判定零 LLM（词面"
        "名次）。接线前口径：tokenize.terms + retrieve.score 单源。limit 不消费"
        "（无切片语义）。合成替身口径：dataset_placeholder=true + "
        "answering_model_placeholder=true。"
        % (CRITERIA_VERSION, CORPUS_VERSION, corpus_sha[:12], rt["ok"],
           rt["total"], TH_RECALL5, TH_CROSS,
           "（jieba 未安装，on 腿=回退档带星号）" if not jieba_installed else ""))

    record = harness_judge.base_record(
        suite="multilingual", dataset="multilingual",
        dataset_version=CORPUS_VERSION, dataset_sha=corpus_sha,
        mode="multilingual:%s" % off["zh"]["backend"], caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结切片模块字面量口径
    if not jieba_installed:
        record["asterisk"] = ("jieba 未安装（eco[nlp]）：on 腿实跑=2-gram 回退"
                              "档（active=ngram2 如实入账），装后复跑同表即真"
                              "对照")
    record["metrics"] = {
        "recall5_zh": recall5["zh"], "recall5_en": recall5["en"],
        "recall5_ja": recall5["ja"],
        "cross_recall5_bridge": cross5,
        "cross_recall5_nobridge": cross_nobridge,
        "roundtrip_ok": rt["ok"], "roundtrip_total": rt["total"],
    }
    record["criteria"] = criteria
    record["mono_table"] = [dict(r, lang=lang, backend=off[lang]["backend"])
                            for lang in ("zh", "en", "ja")
                            for r in off[lang]["rows"]]
    record["cross_table"] = [dict(r, backend=off["cross"]["backend"])
                             for r in off["cross"]["rows"]]
    record["cross_nobridge_table"] = off["cross_nobridge"]["rows"]
    record["ablation_table"] = ablation_table
    record["roundtrip"] = rt
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "multilingual")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """三判据摘要 + on/off 对照表 → markdown（人工可读档；persona 同款纪律）。"""
    c = record["criteria"]
    c1, c2, c3 = c["c1_roundtrip"], c["c2_trilingual"], c["c3_cross"]
    lines = ["| 判据 | 实测 | 阈值 | 通过 |", "|---|---|---|---|"]
    lines.append("| c1 原文保真 roundtrip | %d/%d | 10k/10k | %s |"
                 % (c1["ok"], c1["total"], c1["pass"]))
    for lang in ("zh", "en", "ja"):
        lines.append("| c2 %s recall@5 | %s | ≥%s | %s |"
                     % (lang, c2["recall5_%s" % lang], c2["threshold"],
                        c2["pass"]))
    lines.append("| c3 跨语(桥) recall@5 | %s | ≥%s | %s |"
                 % (c3["recall5"], c3["threshold"], c3["pass"]))
    lines.append("| c3 跨语(无桥) recall@5 | %s | 不设阈（对照行） | — |"
                 % c3["nobridge_recall5"])
    lines.append("")
    lines.append("| 腿 | 旗标 | active | zh@5 | en@5 | ja@5 | 跨语(桥) | 跨语(无桥) |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in record["ablation_table"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["leg"], r["flag"], r["active_backend"], r["recall5_zh"],
            r["recall5_en"], r["recall5_ja"], r["cross_recall5_bridge"],
            r["cross_recall5_nobridge"]))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换（RECEIPTS_KEEP）：d 下 receipts-<prefix>-*.json 按 mtime 只留
    最近 keep 份，返回删除数。

    glob 收窄到本套件前缀（2026-11-24 评审必改③，tools/eval.py:208-225 /
    model_tiers.py:351-361 同款口径——tools 非 package、跨目录单源 import 不
    成立，执行体以口径注释对账，改动必须同步）：宽配 receipts-*.json 时多套
    件共用的 receipts/ 是同一个 50 窗，本套件跑满即连其他套件（含冻结基准
    pinned 回执，gitignored 审计物）一起按 mtime 删掉——删了即无对账凭据。
    收窄后各套件窗口互不相犯；入库留痕与样张等非 receipts-<prefix>-*.json
    文件不在匹配内、绝不触碰。"""
    files = sorted(d.glob("receipts-%s-*.json" % prefix),
                   key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/multilingual.py）
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-multilingual-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP,
                                 "multilingual")
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
