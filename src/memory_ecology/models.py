"""models —— 模型管理器（蓝图 §4㉛ · M7-G4-1 机制层）。

蓝图机制行「模型管理器（pull/校验/锁定；缺依赖=能力流关闭旗标留痕）；三档
可插拔流」的落点。证明口径（上限表㉛ embed 拉取档判据）：

  1. **pull 幂等/校验**——同 id 同 digest 重拉零下载直达幂等回执（连源文件
     都不碰，源可以已经消失）；落盘前流式 sha256 对账（下载与校验一趟完成，
     不落中间态），错一字节整件拒装（宁可拒装不带病入库），原子 rename 进位；
  2. **license 审计记录**——manifest 无 license 声明（spdx+source 非空）即拒拉
     （fail-closed）；license 随安装件原样落 license manifest（``manifest.json``
     单源，不另设登记表双源）；
  3. **降级旗标 CI 档**——能力流状态落 ``.eco/models/capabilities.json``
     留痕：未拉取/缺依赖/校验失败/文件缺失各有显式 reason，绝不静默缺席；
     CI 消费 ``eco models status`` 回执或旗标文件本身，断言降级档「亮着灯」。

职责边界（如实留账，不冒充；2026-11-24 评审必改同步——训练面已随本批落库，
「留后继批」叙述不再冒充全批未完成）：
  · 本模块只管**拉取、校验、锁定、旗标**——自研训练面（蓝图 ㉛ 机制行
    「训练脚本+冻结数据入仓 training/」）已同批落库：training/freeze_
    retrieval_logs.py（冻结数据）+ train_ranker.py/train_decider.py（两件
    训练）+ evals/model_tiers.py（三档对照表）；**运行时消费面**（能力流
    旗标接进 retrieve/serve 的 embed 摄取率/nDCG lift/decide 精确率运行
    链）留后继批（先原语后接线，curriculum/persona 同款节奏）；
  · **显式拉取不做静默下载**：pull 只在显式调用时取件，源/digest/license
    全部来自调用方供给的 manifest——无内置隐式目录单源（真 384 维 embed
    权重的 digest 须与发布物对表后才可预登记，虚构即假凭据）；
  · **不扩 ledger ACTIONS 枚举**（skills.py 同款红线）：模型资产账在
    manifest/lock/capabilities 三件文件里留痕，账本账形零新增；
  · 纯 stdlib 顶层导入（test_core_imports_only_stdlib 同款约束）。

文件形态（``.eco/models/`` 协调区，同 skills 不进 memories 活树——模型资产
不是记忆条目，不走门①）：
  manifest.json      已装模型清单+license manifest（schema eco-models/1）
  lock.json          tier 锁定档（schema eco-models-lock/1；换件必显式 --force）
  capabilities.json  能力流旗标留痕（schema eco-models-cap/1）
  files/<id>         权重文件（id 形状闸防路径逃逸，skill id 闸同款纪律）
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import urllib.request
from pathlib import Path

MODELS_SCHEMA = "eco-models/1"        # manifest.json 格式版本（改布局必 bump）
LOCK_SCHEMA = "eco-models-lock/1"     # lock.json 格式版本
CAP_SCHEMA = "eco-models-cap/1"       # capabilities.json 格式版本
TIERS = ("embed", "rerank", "decide")  # 三档可插拔流（㉛；运行时消费接线留后继批）
MANIFEST_SPEC_MAX_BYTES = 1 << 20     # manifest 清单本体上限 1MB（清单不是权重）
MANIFEST_TIMEOUT = 60                 # https 清单/取件超时（秒）
_STREAM_CHUNK = 1 << 20               # 流式拷贝块（1MB——150MB 级权重不整读进内存）
# 取件字节上限（评审必改 2026-11-24）：size_bytes 是可选键、缺失时流式下载
# 原本无字节上限——慢滴流可耗尽磁盘，digest 对账拦在下载完才生效。有声明
# 按声明拦（上限=声明值，超即断），无声明按此兜底（1GB——150MB 级权重
# 量级 6 倍余量，纯 stdlib 面不动）。
FETCH_MAX_BYTES = 1 << 30

# manifest 键位闸（宁拒不猜）：必填 + 可选白名单，未知键整件拒——清单是
# 契约不是建议，静默忽略未知键=拼写错的 digest 键把校验静默变摆设。
_REQUIRED_KEYS = ("id", "tier", "url", "sha256", "license")
_OPTIONAL_KEYS = ("dim", "size_bytes", "deps", "revision")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_DEP_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")
# id 形状闸（skill _SKILL_ID_RE 同款防御纵深）：id 直接拼权重文件路径
# （files/<id>），伪造路径逃逸形态的 manifest 可把写面带出 .eco/models/。
_ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


# ── 根与目录 ──────────────────────────────────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（skills._root_path 同款口径）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（Root 对象读标记；路径形态补一次 open(create=False) 同源自证）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    """只读回执（Root 形态用原载荷；路径形态补建同一对象取同一载荷形状）。"""
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def models_dir(root) -> Path:
    """模型资产目录：``<root>/.eco/models/``（协调区；理由见模块 docstring）。"""
    return _root_path(root) / ".eco" / "models"


def manifest_path(root) -> Path:
    return models_dir(root) / "manifest.json"


def lock_path(root) -> Path:
    return models_dir(root) / "lock.json"


def cap_path(root) -> Path:
    return models_dir(root) / "capabilities.json"


def files_dir(root) -> Path:
    return models_dir(root) / "files"


def _write_json(path: Path, payload: dict) -> None:
    from . import paths
    path.parent.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(
        path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    paths.sync_writes()   # 屏障语义：锁定/清单落盘不等合批窗口


def _load_json(path: Path, name: str) -> tuple[dict | None, str | None]:
    """读 json 文件：缺文件 → (None, None)（首装是常态不是伤）；读坏 →
    (None, "<name>-damaged")（fail-closed，调用方拒装不静默重置——零破坏）。"""
    if not path.is_file():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not a dict")
        return data, None
    except (ValueError, OSError):
        return None, "%s-damaged" % name


# ── manifest 校验（宁拒不猜）──────────────────────────────────────────

def validate_manifest(spec) -> dict:
    """manifest 规格校验 → 归一化副本；不合格 raise ValueError（cli 兜 invalid）。

    fail-closed 位：id 形状（路径逃逸）、tier 枚举、sha256 64hex、url 仅
    https/file 两 scheme、license.spdx+source 非空（license 审计的入口闸——
    无声明的权重不进根）、deps 全是合法 import 名。未知键整件拒（见
    _REQUIRED_KEYS 注）。
    """
    if not isinstance(spec, dict):
        raise ValueError("manifest 必须是 json 对象")
    unknown = sorted(set(spec) - set(_REQUIRED_KEYS) - set(_OPTIONAL_KEYS))
    if unknown:
        raise ValueError("manifest 未知键（宁拒不猜）：%s" % ",".join(unknown))
    missing = [k for k in _REQUIRED_KEYS if k not in spec]
    if missing:
        raise ValueError("manifest 缺必填键：%s" % ",".join(missing))
    mf = dict(spec)
    mf["id"] = str(spec["id"])
    if not _ID_RE.fullmatch(mf["id"]):
        raise ValueError("manifest id 形状非法（[a-z0-9][a-z0-9._-]{0,63}）：%r"
                         % mf["id"])
    if spec["tier"] not in TIERS:
        raise ValueError("manifest tier 必须是 %s 之一，得 %r"
                         % ("/".join(TIERS), spec["tier"]))
    mf["sha256"] = str(spec["sha256"]).lower()
    if not _SHA256_RE.fullmatch(mf["sha256"]):
        raise ValueError("manifest sha256 必须 64 位 hex，得 %r" % spec["sha256"])
    url = str(spec["url"])
    if not url.startswith(("https://", "file://")):
        raise ValueError("manifest url 仅支持 https:// 或 file://（显式取件，"
                         "得 %r）" % url[:60])
    mf["url"] = url
    lic = spec["license"]
    if not isinstance(lic, dict) or not str(lic.get("spdx", "")).strip() \
            or not str(lic.get("source", "")).strip():
        raise ValueError("manifest license 声明缺失（spdx+source 非空必填）——"
                         "license 审计 fail-closed：无声明的权重不进根")
    mf["license"] = dict(lic)
    deps = list(spec.get("deps") or [])
    for d in deps:
        if not _DEP_RE.fullmatch(str(d)):
            raise ValueError("manifest deps 含非法 import 名：%r" % d)
    mf["deps"] = [str(d) for d in deps]
    if "size_bytes" in spec:
        size = spec["size_bytes"]
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ValueError("manifest size_bytes 必须是非负 int")
    if "dim" in spec:
        dim = spec["dim"]
        if not isinstance(dim, int) or isinstance(dim, bool) or dim <= 0:
            raise ValueError("manifest dim 必须是正 int")
    return mf


def read_manifest_spec(ref) -> dict:
    """显式清单装载：本地路径或 https:// URL 的 manifest json → 校验后 dict。

    拒不猜：读不出/JSON 坏/校验不过 → ValueError（cli 兜 invalid exit 2）。
    这是「显式拉取不做静默下载」的入口——没有 --manifest/清单参数，pull 不动。
    """
    ref = str(ref)
    if ref.startswith(("https://", "file://")):
        with urllib.request.urlopen(ref, timeout=MANIFEST_TIMEOUT) as resp:
            raw = resp.read(MANIFEST_SPEC_MAX_BYTES + 1)
        if len(raw) > MANIFEST_SPEC_MAX_BYTES:
            raise ValueError("manifest 清单超过 %d 字节上限" % MANIFEST_SPEC_MAX_BYTES)
        text = raw.decode("utf-8")
    else:
        p = Path(ref)
        if not p.is_file():
            raise ValueError("manifest 清单不存在：%s" % ref)
        text = p.read_text(encoding="utf-8")
    try:
        spec = json.loads(text)
    except ValueError:
        raise ValueError("manifest 清单不是合法 json：%s" % ref)
    return validate_manifest(spec)


# ── 取件与校验 ────────────────────────────────────────────────────────

def _fetch_into(src: str, dest: Path, expect_sha: str,
                expect_size: int | None = None,
                max_bytes: int | None = None) -> tuple[int, str]:
    """流式「边读边算边写」到 dest 临时件，校验不过删件抛 ValueError。

    max_bytes 是**下载中途**的硬上限（超即断流删件，不等下载完才由
    digest/size 对账拦）——慢滴流/无界源的资源闸（评审必改 2026-11-24）。
    失败路零残留的句柄序（评审必改 2026-11-24 ⑧a）：目标目录**先建**——曾
    开流后再 mkdir，mkdir 抛 OSError 时 response/文件句柄不经关闭只等 GC。
    """
    h = hashlib.sha256()
    n = 0
    if not src.startswith(("https://", "file://")):
        p = Path(src)
        if not p.is_file():
            raise ValueError("取件源不存在：%s" % src[:120])
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.startswith(("https://", "file://")):
        stream = urllib.request.urlopen(src, timeout=MANIFEST_TIMEOUT)
    else:
        stream = p.open("rb")
    try:
        with stream as resp, dest.open("wb") as out:
            while True:
                chunk = resp.read(_STREAM_CHUNK)
                if not chunk:
                    break
                n += len(chunk)
                if max_bytes is not None and n > max_bytes:
                    if expect_size is not None:
                        # 有声明：超流即声明失实（与下载完的 size 对账同
                        # 判定名，只是拦在半路）。
                        raise ValueError(
                            "size-mismatch:流在 %d 字节处超过声明 %d"
                            "（下载中途拦截）" % (n, expect_size))
                    raise ValueError(
                        "size-limit:取件超过 %d 字节兜底上限（size_bytes 未"
                        "声明；下载中途拦截，digest 不再等流结束）" % max_bytes)
                h.update(chunk)
                out.write(chunk)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    digest = h.hexdigest()
    if digest != expect_sha:
        dest.unlink(missing_ok=True)
        raise ValueError("digest-mismatch:sha256 期望 %s 实得 %s"
                         % (expect_sha[:16], digest[:16]))
    if expect_size is not None and n != expect_size:
        dest.unlink(missing_ok=True)
        raise ValueError("size-mismatch:期望 %d 实得 %d" % (expect_size, n))
    return n, digest


# ── 状态文件三件 ──────────────────────────────────────────────────────

def load_manifest(root) -> tuple[dict, str | None]:
    """已装清单 → ({schema, models:{}}, damaged-why|None)。"""
    data, why = _load_json(manifest_path(root), "manifest")
    if data is None:
        return ({"schema": MODELS_SCHEMA, "updated_at": "",
                 "models": {}}, why)
    if "models" not in data or not isinstance(data.get("models"), dict):
        return ({"schema": MODELS_SCHEMA, "updated_at": "",
                 "models": {}}, "manifest-damaged")
    data.setdefault("models", {})
    return data, why


def load_lock(root) -> tuple[dict, str | None]:
    """tier 锁定档 → ({schema, pins:{}}, damaged-why|None)。"""
    data, why = _load_json(lock_path(root), "lock")
    if data is None:
        return ({"schema": LOCK_SCHEMA, "updated_at": "", "pins": {}}, why)
    if not isinstance(data.get("pins"), dict):
        return ({"schema": LOCK_SCHEMA, "updated_at": "", "pins": {}},
                "lock-damaged")
    return data, why


def _active_per_tier(models: dict, lock: dict) -> dict:
    """tier → 活动模型 id：锁定档优先（锁定即决策），未锁定取最近拉取的。"""
    pins = lock.get("pins") or {}
    out: dict[str, str] = {}
    for tier in TIERS:
        pin = pins.get(tier) or {}
        mid = pin.get("id")
        if mid and mid in models:
            out[tier] = mid
            continue
        rows = [(m.get("pulled_at") or "", mid2)
                for mid2, m in models.items() if m.get("tier") == tier]
        if rows:
            out[tier] = max(rows)[1]
    return out


def _hash_verdicts(root, models: dict) -> dict:
    """逐模型重算权重文件 digest 对账 → {id: "ok"|"file-missing"|"digest-mismatch"
    |"id-malformed"}。

    校验是消费方（capability 流/verify 命令）共用的一趟——不双算。id 形状闸
    在载入面复检（评审必改 2026-11-24 ⑦）：pull 入口闸（_ID_RE）拦不住已被
    篡改的持久化 manifest 行——id 直接拼 files/<id> 路径，坏 id 不复检即成
    路径逃逸读面（探针实证 `..\\planted_secret` resolve 落 files/ 之外）。
    fail-closed：不合 _ID_RE 的 id 不拼路径不读盘，亮 id-malformed 判行
    （_load_json damaged 语义同族——「读不得的行如实亮出，不冒充缺席」）。
    """
    verdicts: dict[str, str] = {}
    base = files_dir(root)
    for mid, entry in models.items():
        if not _ID_RE.fullmatch(str(mid)):
            verdicts[mid] = "id-malformed"
            continue
        p = base / mid
        if not p.is_file():
            verdicts[mid] = "file-missing"
            continue
        h = hashlib.sha256()
        with p.open("rb") as f:
            while True:
                chunk = f.read(_STREAM_CHUNK)
                if not chunk:
                    break
                h.update(chunk)
        verdicts[mid] = "ok" if h.hexdigest() == entry.get("sha256") \
            else "digest-mismatch"
    return verdicts


def _dep_missing(deps) -> str:
    """首个缺失依赖名（find_spec 探测不 import——无副作用）或 ""。"""
    import importlib.util   # 惰性（stdlib 白名单外置函数体，test_core 同款口径）
    for d in deps:
        try:
            if importlib.util.find_spec(d) is None:
                return str(d)
        except (ValueError, ModuleNotFoundError, AttributeError):
            return str(d)
    return ""


def capability_streams(root, verdicts: dict | None = None) -> dict:
    """三档能力流状态（缺依赖=关闭旗标，蓝图 ㉛ 机制行的留痕面）。

    每档：{enabled, reason, model_id?}——reason 是显式 token（not-pulled /
    file-missing / digest-mismatch / id-malformed / missing-dependency:<name>），
    CI 档据此断言「降级亮灯」，绝不静默缺席。
    """
    models, _ = load_manifest(root)
    lock, _ = load_lock(root)
    if verdicts is None:
        verdicts = _hash_verdicts(root, models["models"])
    active = _active_per_tier(models["models"], lock)
    streams: dict[str, dict] = {}
    for tier in TIERS:
        mid = active.get(tier)
        if mid is None:
            streams[tier] = {"enabled": False, "reason": "not-pulled"}
            continue
        v = verdicts.get(mid, "digest-mismatch")
        if v != "ok":
            streams[tier] = {"enabled": False, "reason": v, "model_id": mid}
            continue
        miss = _dep_missing(models["models"][mid].get("deps") or [])
        if miss:
            streams[tier] = {"enabled": False,
                             "reason": "missing-dependency:%s" % miss,
                             "model_id": mid}
            continue
        streams[tier] = {"enabled": True, "reason": "ready", "model_id": mid}
    return streams


def refresh_capabilities(root, verdicts: dict | None = None) -> dict:
    """重算能力流旗标并落 capabilities.json 留痕（只读根跳过落盘如实注记）。

    verdicts 透传（评审必改 2026-11-24：verify/status 已算过的逐件 digest
    对账直接复用，150MB 级权重不再每次体检读两遍盘双算 sha256）。**只传
    全集 verdicts**——partial 字典喂 capability_streams 会把未验的活动件按
    缺省 digest-mismatch 亮灯（假红），过滤面调用方必须传 None 让本函数
    自己重算。
    """
    streams = capability_streams(root, verdicts)
    if _readonly(root):
        return {"streams": streams, "persisted": False}
    _write_json(cap_path(root), {
        "schema": CAP_SCHEMA,
        "updated_at": _now(),
        "streams": streams,
    })
    return {"streams": streams, "persisted": True}


def _now() -> str:
    from . import paths
    return paths.now()


# ── 三动作 ────────────────────────────────────────────────────────────

def pull(root, spec, *, source=None, force=False) -> dict:
    """显式拉取：manifest 校验 → 写者锁 → 锁定闸 → 幂等直通 → 取件+校验 → 安装。

    回执：{ok, id, tier, idempotent?, bytes, license, streams, persisted}；
    失败 {ok:false, error, ...}（tier-locked/digest-mismatch/locked/...）。
    """
    if _readonly(root):
        return _readonly_payload(root)
    try:
        mf = validate_manifest(spec)
    except ValueError as exc:   # API 直调不先过 read_manifest_spec 的同款兜底
        return {"ok": False, "error": "invalid", "detail": str(exc)[:200],
                "exit": 2}
    mid, tier, sha = mf["id"], mf["tier"], mf["sha256"]
    # 写者锁（评审必改 2026-11-24）：pull 的 manifest/lock 读-改-写三件落盘
    # 与 <mid>.part 取件都是写面——无锁时并发 pull 可丢清单条目、同 id 并发
    # 共享同一 .part 互相踩出假红/半件进位。并入 proclock「gate」与四门/
    # dream/curriculum.generate/skills.distill 同一位写者排队（单写入方不
    # 变量 2）；被挡 {ok:false, locked:true, holder} 零写入退出。取件在锁内
    # 是**有意代价**：.part 是同 id 共享路径，锁外取件堵不住互踩——gate 串行
    # 长下载换并发/崩溃一致性（150MB 级件本就是分钟级运维动作，不争此并行）。
    from . import proclock
    rp = _root_path(root)
    gate = proclock.acquire(rp, "gate")
    if not gate.get("ok"):
        return {"ok": False, "locked": True, "holder": gate.get("holder"),
                "reason": "another-gate-run-in-progress",
                "id": mid, "tier": tier, "exit": 4}
    try:
        return _pull_locked(root, mf, source=source, force=force)
    finally:
        proclock.release(rp, "gate")


def _pull_locked(root, mf, *, source, force) -> dict:
    """pull 写面主体：持「gate」锁内执行（锁生死由 pull 管，本函数不管）。"""
    mid, tier, sha = mf["id"], mf["tier"], mf["sha256"]
    manifest, damaged = load_manifest(root)
    lock, lock_damaged = load_lock(root)
    if damaged or lock_damaged:
        # 清单/锁定档读坏 → 拒装不静默重置（零破坏；先人工修复）。
        return {"ok": False, "error": damaged or lock_damaged, "exit": 4,
                "detail": "状态文件损坏，拒装不静默重置（零破坏；先人工修复）"}
    # tier 锁定闸：锁在件不同（id 或 digest 任一）→ 拒（exit 5），换装必
    # 显式 --force——锁定是决策不是缓存，静默换件=锁定失效。
    pin = (lock["pins"].get(tier) or {})
    if pin and not force and (pin.get("id") != mid or pin.get("sha256") != sha):
        return {"ok": False, "error": "tier-locked", "tier": tier,
                "pin": {"id": pin.get("id"), "sha256": pin.get("sha256")},
                "exit": 5,
                "detail": "tier %s 已锁定在 %s（换装需 --force 显式解锁）"
                          % (tier, pin.get("id"))}
    existing = manifest["models"].get(mid)
    # 幂等直通：同 id 同 digest 且在场文件校验过 → 零下载零触碰（源文件
    # 此刻消失也无关），回执带 idempotent 旗标。
    if existing and existing.get("sha256") == sha:
        verdicts = _hash_verdicts(root, {mid: existing})
        if verdicts.get(mid) == "ok":
            refreshed = refresh_capabilities(root)
            return {"ok": True, "id": mid, "tier": tier, "idempotent": True,
                    "license": dict(existing.get("license") or {}),
                    "streams": refreshed["streams"],
                    "persisted": refreshed["persisted"]}
    # 取件：显式 source 覆盖（本地镜像/测试档），缺省走 manifest url。
    # 字节上限（评审必改 2026-11-24；同日二轮补 ①）：FETCH_MAX_BYTES 是
    # **绝对顶**——声明值只在比它小时收紧（min），恶意/失误清单声明超大值
    # 不借此恢复无界下载；无声明按兜底值。
    src = str(source or mf["url"])
    tmp = files_dir(root) / (mid + ".part")
    declared = mf.get("size_bytes")
    max_bytes = FETCH_MAX_BYTES if declared is None \
        else min(declared, FETCH_MAX_BYTES)
    try:
        nbytes, _ = _fetch_into(src, tmp, sha, mf.get("size_bytes"),
                                max_bytes=max_bytes)
    except (ValueError, OSError, http.client.HTTPException) as exc:
        # URLError ⊂ OSError（源不存在/断网）；HTTPException（IncompleteRead
        # 等半截流，评审必改 2026-11-24 ⑧b）非 OSError 子类——弱网截流也要
        # 走回执合同而非 traceback（.part 已由 _fetch_into 失败路删净）。
        msg = str(exc)
        err = msg.split(":")[0] if msg.startswith(
            ("digest-mismatch", "size-mismatch", "size-limit")) \
            else "fetch-failed"
        return {"ok": False, "error": err,
                "id": mid, "tier": tier, "detail": msg[:200],
                "exit": 4}
    # 安装：原子进位 + 清单/锁定/旗标三件同批落盘。安装段整体兜 OSError
    # （评审必改 2026-11-24：盘满等原曾裸穿——权重已进位而成孤儿、verify
    # 永远盖不到、调用方拿 traceback）：删孤儿回执 fail-closed，不留半装态。
    # 换装回滚不劣化（评审二轮必改 ③）：同 id 换 sha 时旧好件先同目录原子
    # 让位到 <mid>.prev（回滚 os.replace 原位恢复——unlink 掉新件后旧件不可
    # 再生，pin 指向 file-missing 比安装前态更差）；安装全成后旧件让位件
    # 清理（同协调区、被新件取代的旧权重——test_core unlink 白名单
    # prev.unlink 限定放行）。首装无旧件，回滚即删刚进位件回未装态。
    installed = files_dir(root) / mid
    prev = files_dir(root) / (mid + ".prev")
    had_prev = installed.is_file()
    new_in_place = False
    try:
        if had_prev:
            os.replace(installed, prev)   # 旧好件让位（同目录原子零成本）
        os.replace(tmp, installed)
        new_in_place = True
        from . import paths
        entry = dict(mf)
        entry["pulled_at"] = paths.now()
        entry["source_used"] = src[:200]
        entry["bytes"] = nbytes
        manifest["schema"] = MODELS_SCHEMA
        manifest["updated_at"] = entry["pulled_at"]
        manifest["models"][mid] = entry
        _write_json(manifest_path(root), manifest)
        lock["schema"] = LOCK_SCHEMA
        lock["updated_at"] = entry["pulled_at"]
        lock["pins"][tier] = {"id": mid, "sha256": sha,
                              "pinned_at": entry["pulled_at"]}
        _write_json(lock_path(root), lock)
        refreshed = refresh_capabilities(root)
    except OSError as exc:
        # 回滚：新件确已进位才删它（让位/进位本身失败时新件不在场，误删
        # 会把旧好件带走）；有旧件则原位恢复——回滚到**安装前态**。
        # manifest 行已落而后续失败的残留，在 verify/status 上是 file-missing
        # 亮灯（零冒充），重 pull 幂等检查 verdict != ok 自然走重取件收敛。
        tmp.unlink(missing_ok=True)
        if new_in_place:
            installed.unlink(missing_ok=True)
        if had_prev and prev.is_file():
            os.replace(prev, installed)
        return {"ok": False, "error": "install-failed",
                "id": mid, "tier": tier, "detail": str(exc)[:200], "exit": 4}
    if had_prev:
        prev.unlink(missing_ok=True)   # 成功路：被新件取代的旧件让位清理
    return {"ok": True, "id": mid, "tier": tier, "idempotent": False,
            "bytes": nbytes, "license": dict(mf["license"]),
            "streams": refreshed["streams"],
            "persisted": refreshed["persisted"]}


def verify(root, tier=None) -> dict:
    """已装模型逐件重算 digest 对账（校验；篡改必红 + 旗标留痕）。

    tier=None 验全档；任一不过 → ok:false + error:verify-failed + 逐件行，
    且能力流旗标随 verdict 落 capabilities.json（降级亮灯）。
    """
    manifest, damaged = load_manifest(root)
    if damaged:
        return {"ok": False, "error": damaged, "exit": 4}
    rows_all = manifest["models"]
    if tier is not None:
        if tier not in TIERS:
            return {"ok": False, "error": "invalid",
                    "detail": "tier 必须是 %s 之一" % "/".join(TIERS), "exit": 2}
        rows_all = {mid: m for mid, m in rows_all.items()
                    if m.get("tier") == tier}
    verdicts = _hash_verdicts(root, rows_all)
    rows = [{"id": mid, "tier": m.get("tier"), "verdict": verdicts[mid]}
            for mid, m in sorted(rows_all.items())]
    ok = all(r["verdict"] == "ok" for r in rows) if rows else True
    # verdicts 复用（评审必改 2026-11-24）：tier 未过滤时 verdicts 即全集，
    # 直接喂旗标重算——150MB 级权重不再读两遍盘双算 sha256；tier 过滤时
    # verdicts 只覆盖过滤面，partial 喂 capability_streams 会把未验活动件
    # 假红成 digest-mismatch——传 None 让 refresh 自己重算全集。
    full = verdicts if tier is None else None
    if not ok:
        refreshed = refresh_capabilities(root, full)   # 坏件旗标留痕（亮灯）
        return {"ok": False, "error": "verify-failed", "models": rows,
                "streams": refreshed["streams"], "exit": 4}
    refreshed = refresh_capabilities(root, full)
    return {"ok": True, "checked": len(rows), "models": rows,
            "streams": refreshed["streams"],
            "persisted": refreshed["persisted"]}


def status(root) -> dict:
    """体检面（只读照常可查——「体检而非毁库」口径）：清单/锁定/旗标三件全披露。

    状态文件损坏如实进 damaged 行（不冒充空状态）；旗标在可写根上重算落盘，
    只读根只报不写。
    """
    manifest, manifest_why = load_manifest(root)
    lock, lock_why = load_lock(root)
    if manifest_why or lock_why:
        # 损坏件如实亮出，旗标按空清单算（零冒充）；校验/拉取在此根上会拒。
        refreshed = refresh_capabilities(root)
        return {"ok": True, "root": str(_root_path(root)),
                "damaged": [w for w in (manifest_why, lock_why) if w],
                "models": [], "lock": lock, "streams": refreshed["streams"],
                "persisted": refreshed["persisted"]}
    verdicts = _hash_verdicts(root, manifest["models"])
    # verdicts 复用（评审必改 2026-11-24）：体检面已重算的逐件 digest 对账
    # 直接喂旗标落盘，不再双算（150MB 级权重每次体检少读一遍盘）。
    refreshed = refresh_capabilities(root, verdicts)
    return {"ok": True, "root": str(_root_path(root)),
            "models": sorted(manifest["models"].values(),
                             key=lambda m: (m.get("tier", ""), m.get("id", ""))),
            "lock": lock, "streams": refreshed["streams"],
            "persisted": refreshed["persisted"]}
