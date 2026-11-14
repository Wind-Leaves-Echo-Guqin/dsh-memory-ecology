#!/usr/bin/env python3
"""fetch_batch2 —— 二批语料/fixture pinned 下载脚本（蓝图 ㊴/M0-G2-2 二批审计）。

二批是**次要参照与 fixture 批**（审计表：evals/datasets/audit_batch2.md），钉五组
小体积锚点文件（大体积全档不入本批——存储预算在审计表 §5 记账，取数另批）：
  - locomo10.json            —— LoCoMo v1 官方 json（① 次要参照；CC BY-NC 4.0）；
  - tau2_airline_tasks.json  —— τ²-bench airline 任务集（⑱ 公开层对照源）；
  - tau2_airline_db.json     —— τ²-bench airline 环境数据库（同上，任务依赖）；
  - personamem 32k 档一对    —— PersonaMem 最小切片（⑭ 次要参照）；
  - loop.af                  —— letta agent-file 官方样例（⑳/㊸ .af 导入 fixture）；
  - beam_10M_topics.json     —— BEAM 10M 档话题清单（㉓ fixture 锚点；10M 语料另批）。
**LoCoMo-v2（官方再校准版）判不可得 → 不设 pin**：唯一可得是非官方社区仓，非同
协议源——合成替身标注 + 北极星回写触发器见审计表 §7 与
evals/receipts/writeback_queue.jsonl。

pinned 清单的 sha256/size 为 2026-11-12 本会话实测（GitHub API contents 的 size +
现场下载逐字节哈希），改动即破坏版本锚点（上限表 ① 钉 2）——要换源必须先改
审计表再改这里。GitHub 源按 commit/tag 锚定（上游无 tag 的仓以文件 sha256 为准）。

用法（标准库实现，零第三方依赖；语义与 fetch_longmemeval.py / fetch_halumem.py
同款——三脚本刻意互为镜像，不共享模块，改动须同步）：
  python evals/datasets/fetch_batch2.py            # 下载缺失/不符的 pinned 文件
  python evals/datasets/fetch_batch2.py --check    # 离线校验：sha256 一致性 + 回写队列断言
                                                    # + 审计表钉定清单↔PINNED 逐行断言
  python evals/datasets/fetch_batch2.py --mirror https://hf-mirror.com
                                                    # HF 源不可达时换镜像（GitHub 源不受影响）

退出码：0=全部 pinned 文件在位且 sha256 一致、回写队列断言与审计表↔PINNED 断言过；
1=有文件损坏或回写队列断言/审计表↔PINNED 断言失败，或下载失败（网络/源侧不可达，
含契约加载失败）；2=--check 有文件缺失（先跑下载，--check 绝不联网）。落盘目录
默认 <repo>/data/evals/batch2/（.gitignore 的 /data/ 已盖——NC license 的原始数据
绝不入库）。
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import importlib.util
import json
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_DEST = REPO / "data" / "evals" / "batch2"
DEFAULT_MIRROR = "https://huggingface.co"
AUDIT_MD = REPO / "evals" / "datasets" / "audit_batch2.md"
WRITEBACK_QUEUE = REPO / "evals" / "receipts" / "writeback_queue.jsonl"


def _load_receipts():
    """spec 直载本仓 evals/receipts.py（north_star_row 登记表，回写断言的第三方，
    见 _assert_writeback_queue）：REPO 不往 sys.path 前插——根下未来同名模块
    （如 json.py）会借 sys.path[0] 劫持本脚本对 stdlib 的 import；receipts.py
    只依赖 stdlib 与其同目录 schema.json（按其自身 __file__ 解析），直载无包副作用。

    契约加载失败（receipts.py 缺失/语法损坏/依赖炸）不 fail-open——但门红走约定
    形态：打印「契约加载失败」❌ 行后 exit 1，不在 import 期裸 traceback（
    --help/--check 同一形态；评审必改：同一门两种门红呈现不一致）。"""
    try:
        spec = importlib.util.spec_from_file_location(
            "evals.receipts", REPO / "evals" / "receipts.py")
        if spec is None or spec.loader is None:
            raise RuntimeError("evals/receipts.py 不存在或不可加载（spec 直载失败）")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception as exc:  # noqa: BLE001 - 契约损坏必须硬失败，但呈现走约定门红
        for s in (sys.stdout, sys.stderr):
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001 - 非 TextIO（如测试的 StringIO）无 reconfigure
                pass
        print("❌ 契约加载失败：evals/receipts.py（回写断言的登记表）缺失或损坏，"
              "不 fail-open：%s" % exc, file=sys.stderr)
        raise SystemExit(1) from exc


receipts = _load_receipts()

# ── pinned 清单（sha256/size 实证于 2026-11-12；判定源=audit_batch2.md，本表是
#    执行抄本——换源先改审计表再改这里，两边逐字一致；该一致由 --check 的
#    _assert_audit_pins 机器断言钉死，单方改一侧必红，不再只是注释约定）─────

PINNED: dict[str, dict] = {
    "locomo10.json": {
        "sha256": "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4",
        "size": 2805274,
        "url": "https://raw.githubusercontent.com/snap-research/locomo/main/data/locomo10.json",
        "why": "LoCoMo v1 官方 json（① 次要参照；CC BY-NC 4.0 不入库）",
    },
    "tau2_airline_tasks.json": {
        "sha256": "ccd8ba737b4cc371415af70151187788f728d6108d0916e73bb4317b40542052",
        "size": 155528,
        "url": "https://raw.githubusercontent.com/sierra-research/tau2-bench"
               "/c06b07dd7c4d4ec61ba6ff9bcdf0b15dd7ef36d4/data/tau2/domains/airline/tasks.json",
        "why": "τ²-bench airline 任务集（⑱ 公开层对照源；commit 锚定）",
    },
    "tau2_airline_db.json": {
        "sha256": "1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b",
        "size": 7042725,
        "url": "https://raw.githubusercontent.com/sierra-research/tau2-bench"
               "/c06b07dd7c4d4ec61ba6ff9bcdf0b15dd7ef36d4/data/tau2/domains/airline/db.json",
        "why": "τ²-bench airline 环境数据库（⑱；tasks 的工具判定依赖）",
    },
    "personamem_questions_32k.csv": {
        "sha256": "cccd34cf53e0bc4d9536c04cff5ca045156d9a4e227e83327112482840bbc93c",
        "size": 1305366,
        "url": "https://huggingface.co/datasets/bowen-upenn/PersonaMem/resolve/main/questions_32k.csv",
        "hf_path": "bowen-upenn/PersonaMem/resolve/main/questions_32k.csv",
        "why": "PersonaMem 32k 档问答（⑭ 次要参照最小切片；MIT）",
    },
    "personamem_shared_contexts_32k.jsonl": {
        "sha256": "217247ebfec9e8442fc53570c795ab69f21aad08745f7de78d9beab51b122d4a",
        "size": 5613210,
        "url": "https://huggingface.co/datasets/bowen-upenn/PersonaMem/resolve/main/shared_contexts_32k.jsonl",
        "hf_path": "bowen-upenn/PersonaMem/resolve/main/shared_contexts_32k.jsonl",
        "why": "PersonaMem 32k 档上下文（同上；1M/128k 档不入本批，审计表 §5 记账）",
    },
    "loop.af": {
        "sha256": "0b9f0b76dd96c3b513a9b9c601151efbbdee8baf2af3b9af22564503262ecf01",
        "size": 89367,
        "url": "https://raw.githubusercontent.com/letta-ai/agent-file/main/agents/@letta-ai/loop/loop.af",
        "why": "letta agent-file 官方样例（⑳/㊸ .af 导入 fixture；Apache-2.0）",
    },
    "beam_10M_topics.json": {
        "sha256": "130dd37906abb841a2b9ff8cce2af52c64a512a7526b63a0b60810abe1175137",
        "size": 5541,
        "url": "https://raw.githubusercontent.com/mohammadtavakoli78/BEAM/main/chats/10M/topics.json",
        "why": "BEAM 10M 档话题清单（㉓ fixture 锚点；10M 语料另批，审计表 §5 记账）",
    },
}

# ── 回写触发器（蓝图 ㊴/㉓：审计判不可得 → 北极星表回写触发器）────────────
# 断言口径：本批判不可得的条目必须与 writeback_queue.jsonl 的本批留痕**逐条对上**，
# 也必须出现在审计表 §0 表的「判不可得」行里——四处不一致即 exit 1（回写队列
# 断言，上一轮反馈点名）。本批判不可得：仅 LoCoMo-v2（官方再校准版）。
# 留痕行的字段单源是 evals/schema.json 的 writeback 段（与 evals/receipts.py
# writeback_unavailable 同一 schema——此前触发器通道写 type/action/dataset/…、
# 这里断言 batch/item/…，两套互不相认，同事件落两份异 schema 留痕，已归一）：
# 本表 target/claim ↔ 留痕 north_star_row/reason，placeholder/evidence 是审计
# 扩展字段（schema 只钉必填不封顶），留痕行带了就必须与这里一致。

BATCH = 2
UNAVAILABLE = {
    "locomo-v2": {
        # type/action/trigger_refs 与 schema.json writeback 段同值（触发器通道
        # receipts.py 写同串，--check 与 receipts.py 查重命中分支都比对）。
        "type": "north_star_writeback",
        "action": "撤轴",
        "trigger_refs": ["㉓", "㊴"],
        "north_star_row": "北极星表·① 次要参照行（LoCoMo-v2）",
        "reason": "官方再校准版不存在（snap-research/locomo 无 releases/tags、README 无 v2，"
                  "2026-11-12 实证）；唯一可得为非官方社区仓（CC BY-NC 4.0，非同协议源）"
                  "——不得当 holder 同协议源；v2 口径评测如需进行，用 locomo10.json 冻结"
                  "切片标「LoCoMo-style 合成/非官方再校准」，永不与真分对表（§6.3）",
        "placeholder": "locomo-style-synth",
        "evidence": "https://github.com/snap-research/locomo（releases/tags 空）；"
                    "https://github.com/BrianV1981/locomo-v2（社区版，license 同上游 "
                    "CC BY-NC 4.0）",
    },
}
# ㉓ 的回写触发器（BEAM fixtures 判不可得→撤轴）本批**不触发**：官方 fixtures 可得
# （GitHub in-repo chats/10M/ 与 HF Mohammadta/BEAM-10M 均在架，§0/§3 实证）。

_CHUNK = 1 << 20  # 流式哈希/下载的缓冲块：1 MiB


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(_CHUNK):
            h.update(block)
    return h.hexdigest()


def _url_for(pin: dict, mirror: str) -> str:
    """HF 源按 --mirror 端点取数；GitHub 等非 HF 源不受 mirror 影响。"""
    if "hf_path" in pin:
        return "%s/datasets/%s" % (mirror.rstrip("/"), pin["hf_path"])
    return pin["url"]


def check(dest: Path) -> int:
    """离线校验：逐文件比对大小与 sha256 + 回写队列断言，不联网。

    退出码契约见模块 docstring。回写队列断言先于缺失报错执行（判不可得的留痕
    状态比文件在不在位更要紧——缺失只是「还没下载」，断言失败是「治理账不平」）。
    """
    bad, missing = [], []
    for name, pin in PINNED.items():
        path = dest / name
        if not path.is_file():
            missing.append(name)
            print("缺  %s（先跑下载）" % name)
            continue
        actual_size = path.stat().st_size
        if actual_size != pin["size"]:
            bad.append(name)
            print("❌ %s 大小不符：actual=%d pinned=%d" % (name, actual_size, pin["size"]))
            continue
        actual = _file_sha256(path)
        if actual != pin["sha256"]:
            bad.append(name)
            print("❌ %s sha256 不符：actual=%s pinned=%s" % (name, actual, pin["sha256"]))
        else:
            print("✅ %s sha256 一致（%s）" % (name, _mib(pin["size"])))
    rc = _assert_writeback_queue()
    if rc == 0:
        # 审计表↔PINNED 逐行断言（次序同回写断言：口径漂移先于文件缺失报出）。
        rc = _assert_audit_pins()
    if bad:
        print("❌ %d 个文件损坏（删除后重跑下载）" % len(bad), file=sys.stderr)
        return 1
    if rc != 0:
        return rc
    if missing:
        print("❌ %d 个文件缺失——--check 离线不补，先跑：python %s"
              % (len(missing), Path(__file__).name), file=sys.stderr)
        return 2
    print("✅ pinned 清单 %d/%d 全部在位且 sha256 一致" % (len(PINNED), len(PINNED)))
    return 0


def _assert_writeback_queue() -> int:
    """回写队列断言：UNAVAILABLE ↔ writeback_queue.jsonl ↔ audit_batch2.md ↔
    evals/receipts.DATASETS（north_star_row 同串）四处一致。

    writeback_queue.jsonl 是「判不可得 → 北极星表回写」的留痕通道（一批无不可得项，
    文件空置）；本批有 locomo-v2 一条。留痕行按 evals/schema.json writeback 段的
    必填字段（type/action/dataset/audit_batch/…，触发器通道 receipts.py 同 schema）
    断言，审计扩展字段（placeholder/evidence）带了就必须与 UNAVAILABLE 一致；
    receipts.DATASETS 的 north_star_row 必须与本表同串（只改登记表一处的静默
    漂移在此拦截——该「四处一致口径」此前只是 receipts.py 注释承诺，无断言）；
    缺行/多行/字段不符/同 dataset 多条留痕都算失败（exit 1）——防止「判了不可得
    却没人回写」「回写了审计表却没改」「同事件落两份异 schema 留痕」的静默漂移。
    """
    # 本脚本自身口径先自查（约定化门红，不许裸 KeyError）：UNAVAILABLE 条目缺
    # 五必带字段之一 = 脚本侧口径不全，先改齐再断言（评审必改：此前缺字段会在
    # 下方比对处裸 KeyError 崩栈，门红不以约定文案呈现）。
    for item, meta in UNAVAILABLE.items():
        missing = [f for f in ("type", "action", "north_star_row", "trigger_refs",
                               "reason") if f not in meta]
        if missing:
            print("❌ 回写队列断言失败：本脚本 UNAVAILABLE 条目 %s 缺必带字段 %s"
                  "（脚本侧口径不全，先改齐再断言）" % (item, "、".join(missing)),
                  file=sys.stderr)
            return 1
    # 登记表比对先于队列检查（与 check() 的次序同理：口径漂移比留痕缺失更要紧）。
    for item, meta in UNAVAILABLE.items():
        reg = receipts.DATASETS.get(item)
        if reg is None:
            print("❌ 回写队列断言失败：判不可得项 %s 未登记进 evals/receipts.DATASETS"
                  "（判了不可得却指不到登记表行，拒绝静默回写）" % item, file=sys.stderr)
            return 1
        reg_row = reg.get("north_star_row")
        if reg_row is None:
            # 条目在而 north_star_row 键缺失/被改名：走与「未登记」同款的干净 ❌
            # 路径（exit 1 + 约定文案），不许裸 KeyError——门红要以约定方式呈现。
            print("❌ 回写队列断言失败：登记表条目 %s 缺 north_star_row（行名缺失/"
                  "被改名，判不可得却指不到北极星行）" % item, file=sys.stderr)
            return 1
        if reg_row != meta["north_star_row"]:
            print("❌ 回写队列断言失败：%s 的 north_star_row 两处口径不一致——"
                  "receipts.DATASETS %r ≠ 本脚本 UNAVAILABLE %r（以审计表为单源改齐）"
                  % (item, reg["north_star_row"], meta["north_star_row"]),
                  file=sys.stderr)
            return 1
    queued: dict[str, dict] = {}
    if WRITEBACK_QUEUE.is_file():
        for ln, line in enumerate(WRITEBACK_QUEUE.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                print("❌ writeback_queue.jsonl 第 %d 行不是合法 JSON：%s" % (ln, exc),
                      file=sys.stderr)
                return 1
            if not isinstance(row, dict):
                # 合法 JSON 但非对象（如 [1,2]）= 异 schema 行混入，账不平——同
                # evals/receipts.py 查重分支（isinstance+ValueError）的立场：约定
                # ❌ + exit 1，不许裸 AttributeError（门红要以约定方式呈现）。
                print("❌ writeback_queue.jsonl 第 %d 行是合法 JSON 但非对象（%s）"
                      "——异 schema 行混入，账不平" % (ln, type(row).__name__),
                      file=sys.stderr)
                return 1
            dataset = row.get("dataset")
            if dataset is None:
                continue                  # 非留痕行（schema 之外的手写行不冒领）
            if row.get("audit_batch") != BATCH:
                continue                  # 别批/批次未知的留痕，不归本批断言管
            if dataset in queued:
                print("❌ 回写队列断言失败：dataset=%s 在 writeback_queue.jsonl 有多条 "
                      "batch=%d 留痕（第 %d 行与更早行冲突——同事件只许一条留痕）"
                      % (dataset, BATCH, ln), file=sys.stderr)
                return 1
            queued[dataset] = row
    for item, meta in UNAVAILABLE.items():
        row = queued.get(item)
        if row is None:
            print("❌ 回写队列断言失败：本批判不可得项 %s 在 writeback_queue.jsonl "
                  "无 audit_batch=%d 留痕（回写触发器未落账）" % (item, BATCH), file=sys.stderr)
            return 1
        for field in ("type", "action", "north_star_row", "trigger_refs", "reason"):
            if row.get(field) != meta[field]:
                print("❌ 回写队列断言失败：%s 的 %s 与本脚本口径不一致——以审计表/本脚本"
                      "为单源改齐" % (item, field), file=sys.stderr)
                return 1
        for field in ("placeholder", "evidence"):   # 审计扩展字段：带了就必须对上
            if field not in row:
                continue
            if field not in meta:
                # 留痕行带扩展字段而脚本侧 UNAVAILABLE 未带：无法对上=账不平，
                # 约定 ❌ 呈现（此前此处裸 KeyError，同上方必带字段预检的口径）。
                print("❌ 回写队列断言失败：%s 留痕行带扩展字段 %s 而本脚本 "
                      "UNAVAILABLE 未带（扩展字段口径不齐，以审计表/本脚本为单源改齐）"
                      % (item, field), file=sys.stderr)
                return 1
            if row[field] != meta[field]:
                print("❌ 回写队列断言失败：%s 的扩展字段 %s 与本脚本口径不一致——"
                      "以审计表/本脚本为单源改齐" % (item, field), file=sys.stderr)
                return 1
    for item in queued:
        if item not in UNAVAILABLE:
            print("❌ 回写队列断言失败：writeback_queue.jsonl 有 batch=%d 的多留痕 %s"
                  "（本脚本 UNAVAILABLE 无此条——两边改齐）" % (BATCH, item), file=sys.stderr)
            return 1
    if not AUDIT_MD.is_file():
        print("❌ 审计表 %s 不存在——判定源缺位，四处一致无从对起（不 fail-open）"
              % AUDIT_MD.name, file=sys.stderr)
        return 1
    text = AUDIT_MD.read_text(encoding="utf-8")
    for item in UNAVAILABLE:
        if item not in text:
            print("❌ 回写队列断言失败：%s 未出现在审计表 %s（判定源缺行）"
                  % (item, AUDIT_MD.name), file=sys.stderr)
            return 1
    print("✅ 回写队列断言过：%d 条判不可得项（%s）四处一致（queue/脚本/审计表/登记表）"
          % (len(UNAVAILABLE), ", ".join(sorted(UNAVAILABLE))))
    return 0


def _parse_audit_pin_table(md_text: str) -> dict[str, tuple[int, str]]:
    """重解析审计表的钉定清单 md 表格（表头含 文件 / size (B) / sha256 列）→
    {文件名: (size, sha256)}。判定源是审计表，脚本 PINNED 只是执行抄本——本函数
    把「两边逐字一致」交给 _assert_audit_pins 机器断言（此前只是注释约定，单方
    改一侧 --check 依旧绿，与本闸拦的回写队列静默漂移同类，评审必改）。表头无
    该三列的表格（§0 一览、档位规模表等）与非数据行跳过，不炸；同名文件多行即
    raise ValueError（last-wins 会静默吞掉旧行冲突——评审必改同款）。"""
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


def _assert_audit_pins() -> int:
    """审计表钉定清单 ↔ PINNED 逐行机器断言（执行抄本↔判定源「逐字一致」的
    可执行化身，exit 1 不 fail-open）：
      - 本脚本每个 pin 必须在审计表钉定清单有同名行，且 size/sha256 逐字一致
        （执行抄本单方漂移 → 红）；
      - 审计表每个钉定行必须已被本脚本抄进 PINNED（判定源新增行而抄本未跟上
        → 红）。本脚本是 audit_batch2.md 唯一的 pinned 执行抄本，可双向断言；
        一批两脚本共分 audit_batch1.md 一张清单，由 fetch_longmemeval/
        fetch_halumem 各断言自己那一半（同名行存在 + size/sha 一致），审计新增
        行由对应脚本随后抄齐，那边不互拦新增行。
    """
    try:
        audit_pins = _parse_audit_pin_table(AUDIT_MD.read_text(encoding="utf-8"))
    except ValueError as exc:                 # 同名文件多行 → 约定门红，不裸 traceback
        print("❌ 审计表断言失败：%s" % exc, file=sys.stderr)
        return 1
    for name, pin in PINNED.items():
        row = audit_pins.get(name)
        if row is None:
            print("❌ 审计表断言失败：%s 在 %s 钉定清单无同名行（判定源缺行/被改名，"
                  "执行抄本无从对起）" % (name, AUDIT_MD.name), file=sys.stderr)
            return 1
        if row[1] != pin["sha256"] or row[0] != pin["size"]:
            print("❌ 审计表断言失败：%s 的 size/sha256 两处不一致——审计表 "
                  "size=%s sha=%s ≠ 本脚本 PINNED size=%d sha=%s（以审计表为单源改齐）"
                  % (name, row[0], row[1], pin["size"], pin["sha256"]), file=sys.stderr)
            return 1
    extra = sorted(set(audit_pins) - set(PINNED))
    if extra:
        print("❌ 审计表断言失败：%s 有钉定清单行 %s 而本脚本 PINNED 未抄"
              "（判定源新增行，执行抄本落后——先改审计表再改脚本两边同步）"
              % (AUDIT_MD.name, "、".join(extra)), file=sys.stderr)
        return 1
    print("✅ 审计表断言过：%s 钉定清单 %d 行与 PINNED 逐行一致"
          % (AUDIT_MD.name, len(PINNED)))
    return 0


def fetch(dest: Path, mirror: str) -> int:
    """下载缺失/损坏的 pinned 文件：流式落 .part 临时文件，哈希/大小双验后原子改名。"""
    dest.mkdir(parents=True, exist_ok=True)
    for name, pin in PINNED.items():
        path = dest / name
        if path.is_file() and path.stat().st_size == pin["size"] \
                and _file_sha256(path) == pin["sha256"]:
            print("✅ %s 已在位（跳过）" % name)
            continue
        url = _url_for(pin, mirror)
        print("⬇ %s（%s）" % (name, _mib(pin["size"])))
        fd, tmp_name = tempfile.mkstemp(prefix=name + ".part-", dir=dest)
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            try:
                with urllib.request.urlopen(url, timeout=120) as resp, \
                        tmp.open("wb") as out:
                    got = 0
                    while block := resp.read(_CHUNK):
                        out.write(block)
                        got += len(block)
            except (OSError, http.client.HTTPException) as exc:
                # 网络错不许裸 traceback（退出码契约见模块 docstring，网络错归 1：
                # 下载未成）：urlopen 超时/DNS 失败/HTTP 4xx-5xx 都以 URLError/
                # HTTPError/TimeoutError 形态出现（OSError 子类），传输中途断流是
                # http.client.IncompleteRead——约定 ❌ + exit 1，.part 由外层
                # finally 清理不泄漏，重跑即重试。
                print("❌ %s 下载失败（网络/源侧不可达）：%s——重跑即重试"
                      % (name, exc), file=sys.stderr)
                return 1
            if got != pin["size"] or _file_sha256(tmp) != pin["sha256"]:
                print("❌ %s 下载后校验不过（got=%d sha=%s）——弃置"
                      % (name, got, _file_sha256(tmp)), file=sys.stderr)
                return 1
            os.replace(tmp, path)  # 原子落位：半截文件永不占用正式名
        finally:
            if tmp.exists():
                tmp.unlink()
        print("✅ %s 落位并过 sha256 校验" % name)
    return check(dest)


def _mib(n: int) -> str:
    return "%.1f MiB" % (n / (1 << 20))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="二批语料/fixture pinned 下载/校验（蓝图 ㊴）")
    ap.add_argument("--check", action="store_true",
                    help="离线校验已下载文件的 sha256 + 回写队列断言（不联网；缺失计 exit 2）")
    ap.add_argument("--dest", default=str(DEFAULT_DEST),
                    help="落盘目录（默认 %s；/data/ 已 ignore，NC license 原始数据不入库）"
                         % DEFAULT_DEST)
    ap.add_argument("--mirror", default=DEFAULT_MIRROR,
                    help="HF 端点（默认 %s；不可达时可用 https://hf-mirror.com；"
                         "GitHub 源不受影响）" % DEFAULT_MIRROR)
    a = ap.parse_args()
    if a.check:
        return check(Path(a.dest))
    return fetch(Path(a.dest), a.mirror)


if __name__ == "__main__":
    raise SystemExit(main())
