#!/usr/bin/env python3
"""sa 兼容契约测试（先于任何 sa 实现改动落地——钉住的是"今天的输出"）。

两组用例：

  no-role 套件（现在就必须全绿）：
    重建临时 root（init → circles-write → deposit×2 → reconcile 固定种子），
    逐条重放 GOLDEN 里的基线命令——route --cwd / catalog / l1 / health /
    circle-attach / gate all / load（镜像仓同重放），及 golden[7] search
    （仅 D 仓参与重放，两仓差异见下方 SA-CONTRACT-DIVERGENCE 标记），输出与
    2026-11-12 抓取的基线 **逐字节**一致（UTF-8 字节级比对）。

  role 套件（enforcement：ROLE_PENDING=False，任何红都算失败）：
    route/catalog/l1 的 --role 契约 + 关键回归断言：**不带 --role** 调用
    route / catalog / l1 / circle-attach 四条命令的输出与 no-role 基线
    逐字节一致（现消费者不传 role，这条任何阶段都必须绿）。

  role 套件唯一消费者的消费契约（plugin/index.js:722-830，本轮已核对源码）：
    首轮全量 inject_text（核心已按预算截断标注），之后只在 L1 文件联合指纹
    （MEMORY.md+USER.md sha1）变化时按 `{file}:{hash}` 增量注入，超预算整段
    丢弃并标注。因此 role 化的 l1 改动**不许**动 memory/user 两键的归属语义
    或 sections[] 的 text/hash 载体（file 被拼进指纹键）。

确定性（"固定种子"怎么落实）：
  · 时钟冻结：子进程经 PYTHONPATH 注入 sitecustomize.py，把 datetime.datetime
    换成恒返回 2026-11-12T15:30:34 的子类——基线里的 id 日期段、updated、
    last_ts、age_days 因此可逐字节复现，且**任何一天跑都恒定**。
  · 归一化（双侧同归一，见 normalize()）：临时根路径（明文/JSON 转义/正反斜杠
    四种形态）→ `<tempRoot>`；root_id（= sha1(根路径, now)[:16]，路径即变，
    root.py `_init_meta`）→ `<rootId>`；解释器版本 → `<python>`；生态版本 →
    `<version>`（init/health 的 version 键随版本 bump 走，不是 wire 契约面
    ——钉死它只会让版本一升就假红，诱导"顺手改基线"稀释真契约）。
    时间戳**不**归一化——冻结时钟已把它们钉死，基线原文原样比对。
  · 退出即清理：scratch 目录（冻结 shim + 临时根）在 finally 里删除。

运行：python tests/test_sa_contract.py
退出码：0 = no-role 全绿 且 role 套件全绿；1 = 任何红。
       （历史注：sa 实施落地前 ROLE_PENDING=True，role 套件按"预期红签名"
       放行；实施落地后已翻 False，现在是纯 enforcement——该开关只在
       下一轮契约基线重抓时才允许再动。）

双仓同步（防漂移）：本文件与镜像仓（C:/Users/qy160/dsh-memory-ecology 的
core/tests/test_sa_contract.py）是同一契约的两份副本，**golden 单源在本仓**。
剥掉 SA-CONTRACT-DIVERGENCE 标记段后两份必须逐字节一致；对拍/同步跑
本仓 `python tools/sync_sa_contract.py --check`（不一致即退出码 1）。
2026-11-26 评审批收口：标记段收窄到 search 一条——镜像仓 core 已实有
auto_prune（gate all 重放实跑全绿，原段注释「镜像仓 3.4.1 钉不了」系漂移，
已按实测改写），search 输出仍缺五键账（重放实跑第 209 字节起分歧）继续缺席。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
PY = sys.executable

# ── 冻结时钟（基线抓取时刻；改这里 = 换基线）──────────────────────────
FROZEN_NOW = "2026-11-12T15:30:34"

# sa 兼容 role 维已实施落地（当前 False = 强制绿）；该开关只在下一轮
# 契约基线重抓时才允许再动。
ROLE_PENDING = False

# 种子文本（与基线目录条目逐字一致；chars=20 / chars=13）
TEXT_PROJ = "契约基线测试条目：路由最长前缀匹配验证用"
TEXT_GLOBAL = "全局圈候选：契约基线第二条"

# 基线临时目录与根（出现在 golden 里的那些；归一化在双侧各自替换成 <tempRoot>）。
# 基线布局：<tmp>/root（生态根）与 <tmp>/proj（路由用项目目录，root 的兄弟目录）。
BASELINE_TMP = r"C:\Users\qy160\AppData\Local\Temp\eco-contract-5jFYBMem"
BASELINE_ROOT = BASELINE_TMP + r"\root"

# ── golden 基线（2026-11-12 抓取，含逐字节 captures；wire 原文）────────
# 每条 = (argv, 期望退出码, 期望输出, 是否含根路径)。
# golden[0]（init）必须抓在全新根上的第一次 init（fresh:true）。
GOLDEN = [
    (["init"], 0,
     '{"ok":true,"root":"C:\\\\Users\\\\qy160\\\\AppData\\\\Local\\\\Temp\\\\'
     'eco-contract-5jFYBMem\\\\root","root_id":"a32bc762b72b56e9","schema_version":1,'
     '"fresh":true,"readonly":false,"version":"3.4.1","python":"3.13.13"}',
     True),
    (["route", "--cwd", "<tempRoot>/proj/sub/dir"],
     0,
     '{"ok":true,"cwd":"C:/Users/qy160/AppData/Local/Temp/eco-contract-5jFYBMem/'
     'proj/sub/dir","scope":"projdemo"}',
     True),
    (["catalog"], 0,
     '{"ok":true,"count":2,"total":2,"used_chars":109,"budget_chars":600,"items":['
     '{"id":"mem-20261112-7da9e181","kind":"semantic","scope":"projdemo",'
     '"line":"契约基线测试条目：路由最长前缀匹配验证用","chars":20,'
     '"updated":"2026-11-12T15:30:34","hits":0},'
     '{"id":"mem-20261112-8191c5b6","kind":"semantic","scope":"global",'
     '"line":"全局圈候选：契约基线第二条","chars":13,'
     '"updated":"2026-11-12T15:30:34","hits":0}]}',
     False),
    (["l1"], 0,
     '{"ok":true,"budget_chars":1500,"inject_text":"","truncated":false,'
     '"omitted_sections":0,'
     '"memory":{"exists":false,"file":"C:\\\\Users\\\\qy160\\\\AppData\\\\Local\\\\'
     'Temp\\\\eco-contract-5jFYBMem\\\\root\\\\memories\\\\MEMORY.md","entries":0,'
     '"chars":0,"lines":[],"sections":[]},'
     '"user":{"exists":false,"file":"C:\\\\Users\\\\qy160\\\\AppData\\\\Local\\\\'
     'Temp\\\\eco-contract-5jFYBMem\\\\root\\\\memories\\\\USER.md","entries":0,'
     '"chars":0,"summary":"","sections":[]},"total_chars":0}',
     True),
    (["health"], 0,
     '{"ok":true,"root":"C:\\\\Users\\\\qy160\\\\AppData\\\\Local\\\\Temp\\\\'
     'eco-contract-5jFYBMem\\\\root","version":"3.4.1","readonly":false,'
     '"status":"warn","notes":['
     '"门② 配额巩固 空转：账本里一行都没有——这一门从未运行过",'
     '"门③ 画像蒸馏 空转：账本里一行都没有——这一门从未运行过",'
     '"门④ 复核降级 空转：账本里一行都没有——这一门从未运行过"],'
     '"gates":{"gates":['
     '{"gate":"gate1","name":"门① 写入整合","total":2,"effective":2,'
     '"expected_count":2,"last_action":"ADD","last_ts":"2026-11-12T15:30:34",'
     '"age_days":0.0,"dead":false,"kind":"ok","reason":"","expect":"ADD"},'
     '{"gate":"gate2","name":"门② 配额巩固","total":0,"effective":0,'
     '"expected_count":0,"last_action":"","last_ts":"","age_days":null,'
     '"dead":true,"kind":"dead","reason":"账本里一行都没有——这一门从未运行过",'
     '"expect":"promote"},'
     '{"gate":"gate3","name":"门③ 画像蒸馏","total":0,"effective":0,'
     '"expected_count":0,"last_action":"","last_ts":"","age_days":null,'
     '"dead":true,"kind":"dead","reason":"账本里一行都没有——这一门从未运行过",'
     '"expect":"promote"},'
     '{"gate":"gate4","name":"门④ 复核降级","total":0,"effective":0,'
     '"expected_count":0,"last_action":"","last_ts":"","age_days":null,'
     '"dead":true,"kind":"dead","reason":"账本里一行都没有——这一门从未运行过",'
     '"expect":"demote"}],'
     '"stale_days":3.0,"dead_count":3},'
     '"inject":{"sources":[],"total_events":0,"dead_rate":null,"reload_rate":null,'
     '"window_days":14.0,"recent":[]},'
     '"cost":{"rows":[],"eco_legacy_rows":0},'
     '"detail":2,"damaged":[],"materialized":true,'
     '"l1_reconcile":{"ok":true,"checked":0,"missing":[],"window_days":90.0},'
     '"gate_lock":{"held":false,"last_blocked":null},"schema":1}',
     True),
    (["circle-attach", "--circle", "projdemo", "--routed", "projdemo",
      "--session", "s1"],
     0,
     '{"ok":true,"circle":"projdemo","declared":true,"attachable":true,'
     '"routed":"projdemo","readonly":false,"count":2,"total":2,"items":['
     '{"id":"mem-20261112-7da9e181","kind":"semantic","scope":"projdemo",'
     '"line":"契约基线测试条目：路由最长前缀匹配验证用","chars":20,'
     '"updated":"2026-11-12T15:30:34","hits":0},'
     '{"id":"mem-20261112-8191c5b6","kind":"semantic","scope":"global",'
     '"line":"全局圈候选：契约基线第二条","chars":13,'
     '"updated":"2026-11-12T15:30:34","hits":0}],'
     '"text":"记忆目录（共 2 条；正文用 memory_load(id) 取）\\n'
     '- mem-20261112-7da9e181 │ semantic │ 契约基线测试条目：路由最长前缀匹配验证用\\n'
     '- mem-20261112-8191c5b6 │ semantic │ 全局圈候选：契约基线第二条"}',
     False),
    # golden[6]（gate all）：钉住 v3.4.2 新增的 auto_prune 字段（成功形态
    # skipped=""；失败形态 skipped="error:…" 由 tests/test_core.py 的回归
    # 断言钉）。抓取与重放都必须在 no-role 根、前五条重放之后（同状态）。
    # （2026-11-26 评审批收口：本条原在 SA-CONTRACT-DIVERGENCE 段内「仅 D 仓
    # 重放」——镜像仓 core 实有 auto_prune、重放实跑全绿（原段注释停留在
    # 「镜像仓 3.4.1 钉不了」已漂移），标记段收窄到 search 一条，本条转为
    # 两仓共享的普通内容。）
    (["gate", "all"], 0,
     '{"ok":true,"gate1":{"ok":true,"scanned":0,"new":0,"dups":0,"merged":0,"s'
     'uperseded_total":0,"consumed_files":0,"ids":[],"rescoped":[],"blocked":['
     '],"dry_run":false},"gate2":{"ok":true,"trigger":2550,"quota":3000,"chars'
     '_before":0,"chars_after":0,"promoted":[],"extruded":[],"skipped":[],"blo'
     'cked_sample":[{"id":"mem-20261112-7da9e181","why":"no-criterion","occ":1'
     ',"sess":1,"hits":0,"age_days":0.6},{"id":"mem-20261112-8191c5b6","why":"'
     'no-criterion","occ":1,"sess":1,"hits":0,"age_days":0.6}],"blocked_count"'
     ':2,"dry_run":false},"gate3":{"ok":true,"candidates":0,"promoted":0,"prom'
     'ote":[],"rejected":[],"blocked":[{"id":"mem-20261112-7da9e181","why":"no'
     't-stable","occ":1,"sess":1,"age_days":0.6},{"id":"mem-20261112-8191c5b6"'
     ',"why":"not-stable","occ":1,"sess":1,"age_days":0.6}],"blocked_count":2,'
     '"user_chars":0,"user_quota":1500,"dry_run":false},"gate4":{"ok":true,"de'
     'moted":[],"archived":[],"refreshed":[],"refreshed_count":0,"kept_count":'
     '2,"kept":[{"id":"mem-20261112-7da9e181","why":"not-overdue","age_days":0'
     '.6,"threshold":90},{"id":"mem-20261112-8191c5b6","why":"not-overdue","ag'
     'e_days":0.6,"threshold":90}],"dry_run":false},"dry_run":false,"auto_prun'
     'e":{"skipped":"","hit_rows_deleted":0,"circle_hit_rows_deleted":0,"backu'
     'ps_archived":0}}',
     False),
    # >>> SA-CONTRACT-DIVERGENCE（两仓唯一差异段：剥掉本段（含标记行）后，
    #     两仓副本必须逐字节一致；对拍/同步见 tools/sync_sa_contract.py。
    #     镜像仓本段=缺席说明、不含本条；排位是状态序约束——search 不得
    #     插进前五条之前，缺席也不改变共享段的排位。）
    # golden[7]（search）：M0-G3-3 评审必改补钉——本批清洗的正是 load wire
    # 面，GOLDEN 却不含 load/search，「契约过」的声明覆盖不到自己的改动面
    # （上一轮失实的根因）；ms 值归一化见上方第 5 条（耗时不是契约值，键
    # 在场性才是）。2026-12-02 重抓（FTS 写侧增量挂钩落库轮，授权链见
    # config.FTS_INCREMENTAL_MAINTAIN 注记；重抓两见归一化逐字节一致）：
    # 种子 reconcile 即建索引，hybrid 融合档（fts+scan 双通道、score
    # 0.0328、degraded:false）就是今天的真 wire 形；冻结时钟不变，字节
    # 任何一天可复现。旧基线（2026-11-15 抓取的 scan 降级档，score 0.2236、
    # degraded:true）随写侧接线退役。
    # （镜像仓 search 维持缺席：镜像仓 core 无写侧挂钩、FTS 通道缺席，且其
    # search 输出仍无 backend/channels/degraded/reason/ms 五键与 items[].tier
    # 键（2026-11-26 收口实跑重放第 209 字节起分歧），逐字节钉不了；镜像仓
    # 补齐后按 --sync --full 整文件收口。）
    (["search", "路由"], 0,
     '{"ok":true,"query":"路由","count":1,"items":[{"id":"mem-20261112-7da9e181",'
     '"kind":"semantic","scope":"projdemo","score":0.0328,"line":"契约基线测试条目：'
     '路由最长前缀匹配验证用","chars":20,"tier":"L2"}],"terms":["路由"],'
     '"backend":"hybrid","channels":["fts","scan"],"degraded":false,"reason":"","ms":5.25}',
     False),
    # <<< SA-CONTRACT-DIVERGENCE
    # golden[8]（load）：同上评审必改补钉。load 输出键集同形
    # （ok/id/kind/scope/status/body/chars/truncated，含 LOAD_MAX 截断面），
    # 清洗口径差异只在正文真含控制字符时可见——种子正文干净。排位是状态序
    # 约束：load 落 hit/inject_event
    # 行会改后跑命令的 occ/hits 账面，排进前五条会迫使重抓 gate all 基线。
    # 2026-11-15 抓取。
    (["load", "mem-20261112-7da9e181"], 0,
     '{"ok":true,"id":"mem-20261112-7da9e181","kind":"semantic",'
     '"scope":"projdemo","status":"active","body":"契约基线测试条目：路由最长'
     '前缀匹配验证用","chars":20,"truncated":false}',
     False),
]

# 嵌入自检：golden 必须是合法 JSON（防粘贴/转义手误让比对变成空转）
for _g in GOLDEN:
    json.loads(_g[2])

# ── 归一化口径（双侧同归一）──────────────────────────────────────────
# 1. 临时目录/临时根路径 → <tempRoot>：各两种形态（反斜杠明文 = Windows
#    str(Path)；正斜杠明文 = route --cwd 用的写法）及其 JSON 转义形态（wire 上
#    `\\` 成对出现）都替换。先替换更长的根路径、再替换临时目录（后者是前者
#    的路径前缀）。golden 侧用基线的 tmp/root 同样处理——包括 golden argv 里
#    的 route --cwd（占位符 <tempRoot> 在重放前替换成本次临时目录）。
# 2. root_id → <rootId>：root.py `_init_meta` 里 root_id = sha1(根路径, now)[:16]，
#    根路径每次都不同 → 该值必然随临时根漂移，属路径派生挥发值，双侧占位符化。
# 3. python → <python>：解释器版本是环境元数据，不是 sa 契约面（基线 3.13.13）。
# 4. version → <version>：生态版本号（init/health）随 bump 走，同样不是契约面
#    （基线抓取时 3.4.1；`schema_version`:1 不受影响——该正则只匹配键恰为
#    "version" 且值带引号的形态）。
# 5. ms → <ms>：search 输出的耗时键（perf_counter 实测毫秒，抓两次都不一样）
#    ——键在（账面键在场性是契约面，缺席不假装）、值不在（耗时不是契约值），
#    占位符化；该正则只匹配键恰为 "ms" 的数值形态，别的键不吃。
# 时间戳不在归一化之列：冻结时钟已让它们逐字节可复现。
_ROOT_ID_RE = re.compile(r'"root_id":"[0-9a-f]{16}"')
_PY_VER_RE = re.compile(r'"python":"[^"]*"')
_VERSION_RE = re.compile(r'"version":"[^"]*"')
_MS_RE = re.compile(r'"ms":[0-9]+(?:\.[0-9]+)?')


def normalize(text: str, tmp_str: str, root_str: str) -> str:
    for p in (root_str, tmp_str):            # 根在前（临时目录是它的前缀）
        for form in (p.replace("\\", "\\\\"),  # JSON 转义形态（先替换）
                     p.replace("\\", "/"),     # 正斜杠明文
                     p):                       # 反斜杠明文
            text = text.replace(form, "<tempRoot>")
    text = _ROOT_ID_RE.sub('"root_id":"<rootId>"', text)
    text = _PY_VER_RE.sub('"python":"<python>"', text)
    text = _VERSION_RE.sub('"version":"<version>"', text)
    text = _MS_RE.sub('"ms":"<ms>"', text)
    return text


def wire_bytes(s: str) -> bytes:
    """逐字节比对的口径：UTF-8 编码后的字节。"""
    return s.encode("utf-8")


# ── 测试载体 ─────────────────────────────────────────────────────────

_FREEZE_SHIM = """import os
if os.environ.get('ECO_SA_FREEZE') == '1':
    import datetime as _dt
    _FROZEN = _dt.datetime(2026, 11, 12, 15, 30, 34)
    class _FrozenDateTime(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return _FROZEN if tz is None else _FROZEN.replace(tzinfo=tz)
        @classmethod
        def today(cls):
            return _FROZEN
        @classmethod
        def utcnow(cls):
            return _FROZEN
    _dt.datetime = _FrozenDateTime
"""


def make_scratch() -> tuple[Path, Path]:
    """新建 scratch：<scratch>/{root, role-root, freeze/sitecustomize.py}。

    freeze/sitecustomize.py 只在本测试的子进程 PYTHONPATH 里生效：把
    datetime.datetime 换成恒返回 FROZEN_NOW 的子类（子类化后仍是真 datetime，
    timestamp()/strptime() 等行为不变）。env 开关 ECO_SA_FREEZE=1 兜底，
    保证它只在被显式启用时改时钟。
    """
    scratch = Path(tempfile.mkdtemp(prefix="eco-sa-contract-"))
    freeze = scratch / "freeze"
    freeze.mkdir()
    (freeze / "sitecustomize.py").write_text(_FREEZE_SHIM, encoding="utf-8")
    return scratch, freeze


def child_env(freeze_dir: Path) -> dict:
    env = os.environ.copy()
    env.pop("MEMORY_ECOLOGY_ROOT", None)     # 与 run_tests.child_env 同口径
    env.pop("MEMORY_ECOLOGY_CONFIG", None)
    # v3.5.0 检索面旗标同红线（评审必改：bench/eval/ablation 三个 runner 已钉，
    # 本闸门运行器漏钉）——golden[6] gate all 逐字节重放不许吃宿主 export 的
    # SIM/SEARCH_BACKEND，否则重放按宿主档位出字，契约假红/漂移。TOKENIZER/
    # MODELS 读取面已存在而消费方未接线，接线当天会复刻同款失败类，预摘净。
    env.pop("MEMORY_ECOLOGY_SIM_BACKEND", None)
    env.pop("MEMORY_ECOLOGY_SEARCH_BACKEND", None)
    env.pop("MEMORY_ECOLOGY_TOKENIZER", None)
    env.pop("MEMORY_ECOLOGY_MODELS", None)
    env["ECO_SA_FREEZE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join([str(freeze_dir), str(SRC)])
    return env


def run_cli(root: Path, freeze_dir: Path, argv: list[str],
            timeout: float = 60.0) -> tuple[int, str, str]:
    """忠实重放基线命令形态：python -m memory_ecology --root <root> <argv…>。"""
    r = subprocess.run(
        [PY, "-m", "memory_ecology", "--root", str(root), *argv],
        cwd=str(REPO), env=child_env(freeze_dir), timeout=timeout,
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or ""), (r.stderr or "")


def out_json(stdout: str) -> dict | None:
    """单行 JSON 输出 → dict（取最后一行；坏输出返回 None）。"""
    for line in reversed(stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                return None
    return None


def _rmtree_retry(p: Path) -> None:
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not p.exists():
            return
        time.sleep(0.2)
    shutil.rmtree(p, ignore_errors=True)


# ── no-role 套件 ─────────────────────────────────────────────────────

def seed(root: Path, freeze_dir: Path, results: list, tag: str) -> None:
    """init 之外的全部种子步骤（circles-write → deposit×2 → reconcile）。

    目录布局镜像基线：<tmp>/root（生态根）+ <tmp>/proj（路由用项目目录，
    root 的兄弟目录）——基线 route 的 cwd 就是 <tmp>/proj/sub/dir。
    """
    tmp = root.parent
    circles = {
        "schema_version": 1, "global_budget_chars": 600,
        "circles": [{"id": "projdemo", "display_name": "projdemo",
                     "match": {"cwd_prefix": [(tmp / "proj").as_posix()]},
                     "budget_chars": 600, "catalog_limit": 20}],
    }
    for name, argv in (
            ("circles-write", ["circles-write", "--json", json.dumps(circles)]),
            ("deposit#1", ["deposit", "--session", "s1", "--text", TEXT_PROJ,
                           "--scope", "projdemo"]),
            ("deposit#2", ["deposit", "--session", "s2", "--text", TEXT_GLOBAL]),
            ("reconcile", ["reconcile"])):
        code, out, err = run_cli(root, freeze_dir, argv)
        data = out_json(out)
        ok = code == 0 and bool(data and data.get("ok"))
        results.append((tag, "seed %s 成功" % name, ok,
                        "exit=%d out=%s stderr=%s" % (code, out.strip()[:200],
                                                      err.strip()[:200])))


def replay_argv(argv: list[str], tmp: Path) -> list[str]:
    """golden argv 里的 <tempRoot> 占位符 → 本次临时目录（posix 形态，
    与基线 route --cwd 的写法同风格）。"""
    return [a.replace("<tempRoot>", tmp.as_posix()) for a in argv]


def compare_golden(tag: str, idx: int, actual_code: int, actual_out: str,
                   actual_tmp: Path, actual_root: Path, results: list,
                   expect_code: int | None = None,
                   golden_out: str | None = None) -> None:
    """逐字节比对：actual 与 golden 各自归一化后按 UTF-8 字节比对。"""
    argv, g_code, g_out, has_path = GOLDEN[idx]
    label = "no-role #%d %s" % (idx, " ".join(argv[:2]))
    if golden_out is not None:      # role 套件的 no-role 回归复用同一 golden
        g_out = golden_out
        label = "%s：%s（不带 --role）" % (tag, " ".join(argv[:2]))
    g_code = g_code if expect_code is None else expect_code
    if actual_code != g_code:
        results.append((tag, label, False,
                        "exit=%d（期望 %d）stdout=%s"
                        % (actual_code, g_code, actual_out.strip()[:300])))
        return
    norm_actual = normalize(actual_out.strip(), str(actual_tmp), str(actual_root))
    norm_golden = normalize(g_out, BASELINE_TMP, BASELINE_ROOT)
    if has_path:
        # 归一化自检：含根路径的 golden 归一化后必须出现占位符——
        # 否则说明路径形态没匹配上，比对是空转
        if "<tempRoot>" not in norm_golden or "<tempRoot>" not in norm_actual:
            results.append((tag, label, False,
                            "归一化自检失败（<tempRoot> 未出现）：golden=%s actual=%s"
                            % (norm_golden[:200], norm_actual[:200])))
            return
    if wire_bytes(norm_actual) == wire_bytes(norm_golden):
        results.append((tag, label, True, "逐字节一致"))
    else:
        # 找出第一个分歧字节位置，方便人眼对账
        ga, aa = norm_golden.encode("utf-8"), norm_actual.encode("utf-8")
        i = next((k for k in range(min(len(ga), len(aa))) if ga[k] != aa[k]),
                 min(len(ga), len(aa)))
        results.append((tag, label, False,
                        "第 %d 字节起分歧：golden=…%s actual=…%s"
                        % (i, ga[max(0, i - 40):i + 60].decode("utf-8", "replace"),
                           aa[max(0, i - 40):i + 60].decode("utf-8", "replace"))))


def suite_no_role(freeze_dir: Path, results: list) -> None:
    """重建临时 root 并逐条重放 GOLDEN（+init），与基线逐字节比对。"""
    root = freeze_dir.parent / "root"
    tmp = root.parent
    # 基线①：init 必须抓在全新根上的第一次（fresh:true）
    code, out, err = run_cli(root, freeze_dir, GOLDEN[0][0])
    fresh = bool((out_json(out) or {}).get("fresh"))
    results.append(("no-role", "init 在全新根上（fresh:true）", fresh,
                    "exit=%d out=%s" % (code, out.strip()[:200])))
    compare_golden("no-role", 0, code, out, tmp, root, results)
    seed(root, freeze_dir, results, "no-role")
    for idx in range(1, len(GOLDEN)):
        argv, _g_code, _g, _p = GOLDEN[idx]
        code, out, err = run_cli(root, freeze_dir, replay_argv(argv, tmp))
        compare_golden("no-role", idx, code, out, tmp, root, results)


# ── role 套件（enforcement：ROLE_PENDING=False，任何红都算失败）──────
#
# 红签名（历史遗留的判定器，仅在 ROLE_PENDING=True 时参与放行）：
# exit=2 + argparse "unrecognized arguments"——即"--role 还不存在"。若失败以
# 任何其它形态出现（崩溃/静默错值）也算真红。实施已落地（ROLE_PENDING=False），
# 任何红都算失败。

def red_signature(code: int, err: str) -> bool:
    return code == 2 and "unrecognized arguments" in (err or "")


def seed_role_root(root: Path, freeze_dir: Path, results: list) -> None:
    """role 种子根：projdemo（与 no-role 同）+ 带 roles 的 plan 圈 + 无 roles 的
    open 圈。MEMORY.md/USER.md **不在这一步写**——先跑完"不带 --role"的回归
    重放（L1 为空才能与基线逐字节可比），再写 L1 文件、跑 --role 断言。

    circles.json **直接写文件**：模拟手改文件通道（绕过写侧校验；roles 现已是
    合法配置键、写侧会归位 match.roles，但 load_circles 读侧对手改形态仍透传，
    见 store.py load_circles 注释）。
    """
    tmp = root.parent
    code, out, err = run_cli(root, freeze_dir, ["init"])
    results.append(("role", "seed init 成功", code == 0, "exit=%d" % code))
    cfg = {
        "schema_version": 1, "global_budget_chars": 600,
        "circles": [
            {"id": "projdemo", "display_name": "projdemo",
             "match": {"cwd_prefix": [(tmp / "proj").as_posix()]},
             "budget_chars": 600, "catalog_limit": 20},
            {"id": "plan", "display_name": "plan",
             "match": {"cwd_prefix": [(tmp / "plan").as_posix()]},
             "budget_chars": 600, "catalog_limit": 20,
             "roles": ["Router", "Planner"]},
            {"id": "open", "display_name": "open",
             "match": {"cwd_prefix": [(tmp / "open").as_posix()]},
             "budget_chars": 600, "catalog_limit": 20},
        ],
    }
    p = root / "circles.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                 encoding="utf-8")
    for name, argv in (
            ("deposit#1", ["deposit", "--session", "s1", "--text", TEXT_PROJ,
                           "--scope", "projdemo"]),
            ("deposit#2", ["deposit", "--session", "s2", "--text", TEXT_GLOBAL]),
            ("reconcile", ["reconcile"])):
        code, out, err = run_cli(root, freeze_dir, argv)
        results.append(("role", "seed %s 成功" % name,
                        code == 0 and bool((out_json(out) or {}).get("ok")),
                        "exit=%d out=%s" % (code, out.strip()[:150])))


def write_l1_files(root: Path) -> None:
    """l1 --role 分野的原料（在 no-role 回归重放**之后**写，见 seed_role_root）。"""
    (root / "memories" / "MEMORY.md").write_text(
        "基础记忆段一：Worker 轮可见（sa 契约 role 测试）\n§\n"
        "基础记忆段二：第二条基础记忆\n", encoding="utf-8")
    (root / "memories" / "USER.md").write_text(
        "用户气候段：Router 轮可见的画像摘要\n", encoding="utf-8")


def suite_role(freeze_dir: Path, results: list) -> None:
    root = freeze_dir.parent / "role-root"
    tmp = root.parent
    seed_role_root(root, freeze_dir, results)

    # ── 关键回归断言（现在就必须绿）：不带 --role 的四条命令 = no-role 基线 ──
    # （在写 L1 文件之前跑——l1 的输出含 L1 内容，先比后写才能逐字节可比）
    for idx in (1, 2, 3, 5):    # route / catalog / l1 / circle-attach
        argv, _g_code, g_out, _p = GOLDEN[idx]
        code, out, err = run_cli(root, freeze_dir, replay_argv(argv, tmp))
        compare_golden("role-regress", idx, code, out, tmp, root, results,
                       golden_out=g_out)

    write_l1_files(root)

    def role_check(label: str, argv: list[str], verify) -> None:
        code, out, err = run_cli(root, freeze_dir, argv)
        data = out_json(out)
        if code == 0 and data is not None:
            try:
                verify(data)
                results.append(("role", label, True, "绿（已实现且契约成立）"))
            except AssertionError as exc:
                results.append(("role", label, False, "契约不符：%s" % exc))
            return
        if ROLE_PENDING and red_signature(code, err):
            results.append(("role", label, True,
                            "预期红（--role 未实现，exit=%d）" % code))
            return
        results.append(("role", label, False,
                        "非预期失败：exit=%d stderr=%s stdout=%s"
                        % (code, err.strip()[:200], out.strip()[:200])))

    # R1 route --role 命中带 roles 的圈 → 输出含 scope + role 回显
    def _verify_r1(d):
        _fail_if(d.get("scope") != "plan", "scope=%r ≠ plan" % d.get("scope"))
        _fail_if(d.get("role") != "Router", "role=%r ≠ Router（缺 role 回显）"
                 % d.get("role"))
    role_check(
        "R1 route --role Router 命中 plan（scope+role 回显）",
        ["route", "--cwd", (tmp / "plan" / "sub").as_posix(), "--role", "Router"],
        _verify_r1)

    # R2 不匹配圈的 role → 回退 global 且带 role 回显
    def _verify_r2(d):
        _fail_if(d.get("scope") != "global", "scope=%r ≠ global" % d.get("scope"))
        _fail_if(d.get("role") != "Worker", "role=%r ≠ Worker（缺 role 回显）"
                 % d.get("role"))
    role_check(
        "R2 route --role Worker 在 plan 回退 global（带 role 回显）",
        ["route", "--cwd", (tmp / "plan" / "sub").as_posix(), "--role", "Worker"],
        _verify_r2)

    # R3 roles 空/缺 = 全角色开放
    def _verify_r3(d):
        _fail_if(d.get("scope") != "open", "scope=%r ≠ open" % d.get("scope"))
    role_check(
        "R3 route --role Worker 在 open（roles 缺）→ open",
        ["route", "--cwd", (tmp / "open" / "x").as_posix(), "--role", "Worker"],
        _verify_r3)
    # R4 catalog --role：顶层回显 scope；items[] 恰好七个键（插件/指纹账依赖的形状）
    _ITEM_KEYS = {"id", "kind", "scope", "line", "chars", "updated", "hits"}

    def _verify_catalog(d):
        _fail_if("scope" not in d, "顶层缺 scope 回显")
        _fail_if(not d.get("items"), "items 为空")
        for it in d["items"]:
            _fail_if(set(it.keys()) != _ITEM_KEYS,
                     "items[] 键集漂移：%r" % sorted(it.keys()))
    role_check("R4 catalog --role Router 顶层回显 scope + items 七键",
               ["catalog", "--role", "Router"], _verify_catalog)

    # R5 l1 --role 按 role 分野；约束：memory/user 两键归属语义与
    # sections[] 的 text/hash 载体不动（plugin/index.js:722-830 的
    # `{file}:{hash}` 指纹账靠它们）。
    def _verify_l1(d):
        _fail_if("budget_chars" not in d, "缺 budget_chars")
        for part, fname in (("memory", "MEMORY.md"), ("user", "USER.md")):
            _fail_if(part not in d, "缺 %s 键（归属语义漂移）" % part)
            _fail_if(not str(d[part].get("file", "")).endswith(fname),
                     "%s.file 不指向 %s" % (part, fname))
            for sec in d[part].get("sections") or []:
                _fail_if("text" not in sec or "hash" not in sec,
                         "sections[] 缺 text/hash（指纹载体被破坏）")
    role_check("R5 l1 --role Router 结构约束（memory/user 归属 + text/hash 载体）",
               ["l1", "--role", "Router"], _verify_l1)
    role_check("R5b l1 --role Worker 结构约束（同上）",
               ["l1", "--role", "Worker"], _verify_l1)


def _fail(msg: str):
    raise AssertionError(msg)


def _fail_if(cond, msg: str):
    if cond:
        raise AssertionError(msg)


# ── main ─────────────────────────────────────────────────────────────

def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    results: list[tuple[str, str, bool, str]] = []
    scratch, freeze = None, None
    try:
        scratch, freeze = make_scratch()
        suite_no_role(freeze, results)
        suite_role(freeze, results)
    finally:
        if scratch is not None:
            _rmtree_retry(scratch)

    norole = [r for r in results if r[0] == "no-role"]
    regress = [r for r in results if r[0] == "role-regress"]
    role = [r for r in results if r[0] == "role"]
    seedrows = [r for r in results if r[1].startswith("seed ")]

    print("=" * 72)
    print("sa 兼容契约 · no-role 基线逐字节重放")
    print("=" * 72)
    for tag, label, ok, detail in norole + regress:
        if tag == "role-regress" and label.startswith("seed"):
            continue
        print("%s %s" % ("PASS:" if ok else "FAIL:", label))
        if not ok:
            print("       %s" % detail)

    print("-" * 72)
    print("role 套件（ROLE_PENDING=%s）" % ROLE_PENDING)
    for _tag, label, ok, detail in [r for r in role if not r[1].startswith("seed ")]:
        if ok and detail.startswith("预期红"):
            print("RED(expected): %s — %s" % (label, detail))
        elif ok:
            print("PASS: %s — %s" % (label, detail))
        else:
            print("FAIL: %s — %s" % (label, detail))

    norole_bad = [r for r in norole + regress if not r[2]]
    seed_bad = [r for r in seedrows if not r[2]]
    role_checked = [r for r in role if not r[1].startswith("seed ")]
    role_bad = [r for r in role_checked if not r[2]]
    role_red = [r for r in role_checked
                if r[2] and r[3].startswith("预期红")]
    # 种子失败一律真红（种子不成立时所有下游断言都是噪音）
    print("=" * 72)
    if seed_bad:
        print("种子失败（真红，下游断言不可信）：")
        for _t, label, _ok, detail in seed_bad:
            print("  %s — %s" % (label, detail))
        return 1
    if norole_bad:
        print("no-role 套件有失败（改码前必须全绿）：%d 条" % len(norole_bad))
        return 1
    print("no-role 套件全绿（含 role 根上的不带 --role 回归）")
    if role_bad:
        if ROLE_PENDING:
            print("role 套件红 %d 条（等 sa 实施；实施后翻 ROLE_PENDING=False 转 enforcement）"
                  % len(role_bad))
        else:
            print("role 套件失败 %d 条（sa 已实施，任何红都是契约破坏）" % len(role_bad))
        return 1
    if ROLE_PENDING and role_red:
        print("role 套件 %d 条预期红（等 sa 实施；实施后翻 ROLE_PENDING=False 转 enforcement）"
              % len(role_red))
    else:
        print("role 套件全绿")
        if ROLE_PENDING:
            print("注意：role 套件在 ROLE_PENDING 期全绿 = sa 已实现？"
                  "把本文件 ROLE_PENDING 翻为 False 以启用 enforcement")
    return 0


if __name__ == "__main__":
    sys.exit(main())
