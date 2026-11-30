"""attachment —— 跨模态附件管线（蓝图 §4⑫ · M7-G3-1，上限表·⑫）。

六模态一等公民（text/PDF/图/音频/视频/tool-trace——SimpleMem 为 4 模态）经
**统一管线**摄取：sha256 内容寻址（单遍流式读入：边读边哈希边落暂存、按
内容定名，同内容全局去重）+ caption/OCR 入 FTS5 词面索引（core 档）+
caption 候选走门① provenance=attach。⑫ 的四轴在本层正面承接：

  1) **模态数轴**：6 模态过同一条 ingest——模态由显式参数或文件后缀判定
     （判定不出的落 text 并在回执注记，不猜不拒）；tool-trace 归一为门①
     既有 kind ``tool-result``（kinds.KIND_ALIASES 单源——⑫「tool-trace=门①
     kind（M4）」的接线点）。
  2) **检索轴**：caption/OCR 文本两路入索引——①FTS5 行（id 前缀 ``attach-``，
     与 detail 条目 id 空间不相交；core 档即用）；②门① 派生条目（正文内嵌
     ``attach:<sha256>`` 标记，进 detail 检索宇宙）——检索该事件即由
     ``chain()`` 回放附件链（marker → attachment 行 → 二进制 sha256 复算）。
  3) **联动轴**：tool-trace 失败事件（``failed=True``）→ cost 账本一行
     （injected_chars = trace 实测字符数——「失败输出进过会话上下文」的如实
     记账，不发明第二套显著性判定）→ poignancy 的 tool-failure 规则按其既定
     阈值消费（poignancy docstring「真实失败事件桥随 ⑫ 联动轴接管」的接管点
     在此）——工具失败现场附件自动挂显著性。
  4) **规模轴**：20k 量级 ingest/清理速率归 bench
     ``attachment_ingest@20k``/``attachment_retention@20k``（tools/bench.py）。

**V3 例外条款**（r3 终审批判）：附件二进制按保留策略清理（RETENTION_DAYS=7，
``retention()`` 显式 sweep，**不挂自动调度**——opt-in 收集）；删除时账面写
tombstone（attachment 行**永留** hash/kind/时间 + ledger_events sys 账
``prune`` 动作一行——动作在既有枚举内，本批不扩 ledger.ACTIONS）；mem_fts
的 ``attach-<sha>`` 词面行同批清（「附件删」不留索引残影）。「附件删/
账行在」的 V3 断言凭这两面成立；caption 派生的记忆条目照常受 V3 永不物理
删除保护，不随二进制清理。

**eco[vision] 档旗标**（蓝图 §0「extra 缺席=能力流显式关闭，不假装等价」）：
自动 OCR/caption 生成是外挂能力——宿主装 eco[vision] extra 后经
``register_captioner()`` 注入 callable（与 distill/scope_judge 的 llm 注入
同一模式），core 档 ``vision_probe().available=False`` 旗标显式关；caption
由宿主供给时摄取+索引+检索全链 core 档可用（FTS5 是 core）。向量档消费
（caption 入向量）随 eco[vec] 接线批——本层不写向量侧，如实留账。

表归属（kinds.ensure_claims 同款纪律）：``attachment`` 专表 DDL 留在声明它
的本模块，随首次写路径惰性补建（CREATE IF NOT EXISTS 老库无世代问题）；FTS
行是派生索引（fts_index 契约），``fts_index.rebuild`` 全量重建 detail 后附件
行会被清掉——``reindex()`` 是重建后的再投影原语（调用方在 rebuild 后自调）。

纯 stdlib、零模型调用。事务边界：``pipe`` 传入 = 批量口（attachment 行与
候选行同一管线连接，随调用方 flush/commit 落定），缺省 = 单发口（ingest 自
带提交点，durable）。
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from pathlib import Path

from . import paths, store

# ── 模态词表（⑫ 模态数轴）────────────────────────────────────────────

MODALITIES = ("text", "pdf", "image", "audio", "video", "tool-trace")

# 后缀 → 模态（判定表；判定不出 = text + 回执注记）。tool-trace 的文件形态
# 通常是 .trace/.jsonl 落盘——显式 --modality 永远可覆盖。
SUFFIX_MODALITY = {
    ".txt": "text", ".md": "text", ".log": "text",
    ".pdf": "pdf",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image",
    ".bmp": "image", ".webp": "image",
    ".wav": "audio", ".mp3": "audio", ".flac": "audio", ".ogg": "audio",
    ".m4a": "audio",
    ".mp4": "video", ".mkv": "video", ".mov": "video", ".avi": "video",
    ".webm": "video",
    ".trace": "tool-trace", ".jsonl": "tool-trace",
}

RETENTION_DAYS = 7         # V3 例外条款：附件二进制保留期（默认 7 天，opt-in 收集）
FTS_ID_PREFIX = "attach-"  # 附件 FTS 行 id 前缀（与 detail 条目 id 空间不相交）
# 池面排除的精确形状（2026-11-30 二轮组修评审必改①）：附件词面行 id 恒为
# attach-<sha256>（64 位小写 hex）——混合通道池的排除面收窄到这个形状，
# 写面 _SAFE_ID 合法的 attach- 短名 detail 条目不再被整批误伤（宽前缀排除
# =该类合法条目在 >2000 条目大库池恒排除、自面不可检索）。GLOB 字符类精确
# 钉 64hex（sha256 hexdigest 恒小写，GLOB 大小写敏感正好同向）；残余碰撞
# 只剩「attach-+恰 64 hex 的条目名」这一种 68 字符同形，如实登记。
FTS_ROW_GLOB = FTS_ID_PREFIX + "[0-9a-f]" * 64
_CAPTION_CAP = 600         # caption 截断（BODY_MAX=800 内留 marker 余量不截尾）

# 门① 派生条目正文的附件标记（chain() 的解析源；sha256 恒 64hex，定界无歧义）
_ATTACH_MARK_RE = re.compile(r"attach:([0-9a-f]{64})")
# verify 入参形状闸（binary_path 拼路径面——root._SAFE_ID / read_frame._FID_RE
# 同款防御纵深）
_SHA_RE = re.compile(r"[0-9a-f]{64}")

ATTACH_DIR = "attachments"   # 内容寻址存储根（<root>/attachments/aa/<sha>.bin）


def modality_of(name: str, explicit: str | None = None) -> tuple[str, bool]:
    """(文件名/显式参数) → (模态, 是否注记回退)。显式参数必须是词汇表成员
    （未知值 ValueError——垃圾词不塌进 text 装作没事，R4 枚举纪律同款）；
    后缀判定不出落 text 并注记（模态一等公民不因后缀缺失拒绝摄取）。"""
    if explicit:
        if explicit not in MODALITIES:
            raise ValueError("未知模态 %r；已注册：%s" % (explicit, ", ".join(MODALITIES)))
        return explicit, False
    m = SUFFIX_MODALITY.get(Path(name).suffix.lower())
    return (m, False) if m else ("text", True)


def binary_path(root, sha: str) -> Path:
    """sha256 → 内容寻址存储路径（<root>/attachments/<前 2 位>/<sha>.bin）。"""
    return Path(getattr(root, "path", root)) / ATTACH_DIR / sha[:2] / (sha + ".bin")


# ── attachment 专表（DDL 单源在本模块；kinds.ensure_claims 同款纪律）────

_ATTACHMENT_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS attachment(
        sha256 TEXT PRIMARY KEY, modality TEXT NOT NULL,
        name TEXT NOT NULL DEFAULT '', bytes INTEGER NOT NULL DEFAULT 0,
        created TEXT NOT NULL, session TEXT NOT NULL DEFAULT '',
        scope TEXT NOT NULL DEFAULT 'global',
        caption TEXT NOT NULL DEFAULT '', ocr INTEGER NOT NULL DEFAULT 0,
        failed INTEGER NOT NULL DEFAULT 0, tombstone TEXT NOT NULL DEFAULT '')""",
    # 保留期 sweep 按 created 扫水位（非 tombstone 且 created 旧于水位）——
    # ts 是本地 ISO 秒级串，字典序即时间序（prune_hit 同款口径）。
    "CREATE INDEX IF NOT EXISTS ix_attachment_created ON attachment(created)",
)


def ensure_attachments(conn) -> bool:
    """attachment 表建表（幂等）。失败返回 False：调用方如实报 unavailable，
    绝不带病写（kinds.ensure_claims 同款契约——只在调用方不在事务内才 commit，
    不提前固化调用方事务）。"""
    if conn is None:
        return False
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='attachment'").fetchone():
            return True
        own = not conn.in_transaction
        for stmt in _ATTACHMENT_SCHEMA:
            conn.execute(stmt)
        if own:
            conn.commit()
        return True
    except sqlite3.Error:
        return False


_ROW_COLS = ("sha256", "modality", "name", "bytes", "created", "session",
             "scope", "caption", "ocr", "failed", "tombstone")


def _row_of(r) -> dict:
    return dict(zip(_ROW_COLS, tuple(r)))


# ── 单遍流式内容寻址落盘（蓝图「sha256 内容寻址+流式摄取」）────────────
# 拆两相（评审②，2026-11-23）：_stage_addressed 只流式哈希+写暂存（不碰
# 分片目录），_place_addressed 才定名落盘——账面（attachment 行）收口在前、
# 盘面落定在后，INSERT 失败的失败路盘面零残留（retention 只扫行，无行孤儿
# .bin 永在保留期机制之外）。单发口 durability 窗（close 的 commit 失败）
# 由 ingest 包装层按库面实况对账收口。

def _stage_addressed(src: Path, root_path: Path) -> tuple[str, int, Path]:
    """源文件 → (sha256, 字节数, 暂存路径)。单遍读入：边读边哈希边写暂存
    （暂存在 attachments/ 根——sha 未定前不知道分片目录）——大视频不吃内存。
    定名（_place_addressed）之前暂存路径由调用方在失败路 finally 清除。"""
    d = root_path / ATTACH_DIR
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / ("ingest-%d-%s.tmp" % (os.getpid(), paths.stamp_ms()))
    h = hashlib.sha256()
    n = 0
    try:
        with open(src, "rb") as f, open(tmp, "wb") as out:
            while block := f.read(1 << 20):
                h.update(block)
                out.write(block)
                n += len(block)
    except BaseException:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise
    return h.hexdigest(), n, tmp


def _place_addressed(tmp: Path, root_path: Path, sha: str) -> bool:
    """暂存 → 内容寻址定名落盘（binary_path 的分片布局）。返回是否由本调用
    放置（同内容已在外则暂存丢弃、返回 False——失败路不误删在场的二进制）。
    replace 真失败（盘满/锁死）照抛 OSError——吞掉会假装摄取成功而二进制
    缺席（verify 亮 hash 面红旗比静默缺口诚实）；只有「另一进程已定名」的
    并发撞名收口为 False（内容寻址幂等，同一份二进制已在场）。"""
    dst = binary_path(root_path, sha)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        try:
            tmp.unlink()
        except OSError:
            pass
        return False
    try:
        os.replace(tmp, dst)
    except OSError:
        if dst.exists():   # 并发同内容：另一进程已定名——暂存丢弃即可
            try:
                tmp.unlink()
            except OSError:
                pass
            return False
        raise
    return True


# ── eco[vision] 档旗标（extra 缺席=能力流关闭，不假装等价）─────────────

_CAPTIONER: dict = {}   # {"fn": callable, "ocr": bool}（进程内注册，宿主持有）


def register_captioner(fn, *, ocr: bool = False) -> None:
    """注册自动 caption/OCR 生成器（eco[vision] extra 的宿主接入点）。

    ``fn(payload: bytes, name: str) -> str | (str, bool)``——返回文本或
    (文本, 是否 OCR)。异常由 ingest 吸收（外挂坏了不挡摄取，warn 留痕）；
    ``fn=None`` 注销。"""
    if fn is None:
        _CAPTIONER.clear()
    else:
        _CAPTIONER["fn"] = fn
        _CAPTIONER["ocr"] = bool(ocr)


def vision_probe(refresh: bool = False) -> dict:
    """eco[vision] 能力流旗标（similarity.vec_probe 同款形状与立场）。

    core 档 available=False 且 reason 指名缺的是 eco[vision] extra——自动
    caption/OCR 生成关闭，但 caption 由宿主供给的管线（摄取+FTS5 索引+检索）
    core 档全可用；旗标只关「自动生成」，不关「管线本体」。``refresh`` 与
    vec_probe 同形（本探测每次都从注册表现算，参数只收不拒）。"""
    if _CAPTIONER.get("fn") is not None:
        return {"available": True, "reason": "captioner 已注册（宿主注入）",
                "ocr": bool(_CAPTIONER.get("ocr"))}
    return {"available": False,
            "reason": ("eco[vision] extra 缺席（无已注册 captioner）——自动 "
                       "caption/OCR 生成关闭；caption 由宿主供给的摄取/索引/"
                       "检索管线 core 档全可用（不假装等价）"),
            "ocr": False}


# ── 只读阀（WritePipeline._certified_root 同款口径：只拦**已标记**只读——
# root.json 在场而自证失败；无 root.json 的裸根是原语的合法沙盒形态，
# bench/单元口径故意不 init，不在此拒；完整四态阀在接线层 cmd_attach）──

def _readonly(root) -> tuple[bool, dict | None]:
    """只读判定。返回 (是否只读, 只读回执或 None)——Root 对象直读标记；路径
    形态补一次 open(create=False) 同源自证（root.json 缺席不算只读）。"""
    rp = Path(getattr(root, "path", root))
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(rp).open(create=False)
        ro = opened.readonly and opened.meta_path.is_file()
        root = opened
    if ro and hasattr(root, "readonly_payload"):
        return True, root.readonly_payload()
    if ro:
        from . import root as rootmod
        return True, rootmod.Root(rp).open(create=False).readonly_payload()
    return False, None


# ── 摄取（统一管线入口）───────────────────────────────────────────────

def ingest(root, path, *, modality: str | None = None, caption: str = "",
           ocr: bool = False, session: str = "attach", scope: str = "global",
           failed: bool = False, captioner=None, pipe=None) -> dict:
    """统一附件摄取：sha256 内容寻址落盘 + attachment 行 + caption 两路入索引。

    - ``root``：Root 对象或数据根路径（只读根先答原载荷，写面零副作用）。
    - ``path``：源文件（本函数**读**它，二进制内容寻址存进根——源文件不动）。
    - ``modality``：显式模态（未知值 ValueError——词汇表纪律）；缺省按后缀
      判定、判定不出落 text 并在回执注记。
    - ``caption``/``ocr``：宿主供给的 caption/OCR 文本；为空且 ``captioner``
      （或已注册 captioner）在场时自动生成（eco[vision] 档）。
    - ``failed``：tool-trace 失败事件 → cost 账本桥（联动轴，见模块 docstring）。
    - ``pipe``：批量口传入共享 WritePipeline（行随调用方 flush 落定）；缺省
      单发口自带提交点（durable，含管线 close 收尾）——close 失败时回执改写
      ``durability-failed``（持久点没落定不算摄取成功，原回执附 receipt 键）。
    - 幂等：同 sha 再摄取 → ``already=True``（内容寻址去重；caption 一次性
      语义——幂等路径不后补新 caption，须可检索请另走门① 投递或新摄取）；
      行在而二进制缺（已被保留期清理）时，显式再摄取 = opt-in 重新收集：
      二进制随内容寻址自然恢复、tombstone 清除、回执注记 resurrected——隐式
      复活不存在（该状态只有显式动作能翻，隐私清理不被后台读路径静默撤销）。
    """
    rp = Path(getattr(root, "path", root))
    ro, ro_payload = _readonly(root)
    if ro:
        return ro_payload

    src = Path(path)
    if not src.is_file():
        return {"ok": False, "error": "not-found", "path": str(src)}
    # 模态校验前置（评审必改④①）：词汇表违约（未知 --modality）在**写盘前**
    # 拒——先落盘后校验会让 exit 5 的调用留下无账行孤儿 .bin（retention 只扫
    # 行，孤儿永不可清）。
    m, fallback = modality_of(src.name, modality)

    if pipe is not None:   # 批量口：事务体直进，连接与收尾归调用方
        return _ingest_locked(root, pipe, src, m, fallback, caption, ocr,
                              session, scope, failed, captioner)

    # 单发口（评审必改⑦）：持久点在 close()（flush→commit）。close 失败（盘
    # 满/锁死）时库行与门① 候选行同批回滚——ok=True 回执不得照发
    # （store.WritePipeline.close 二轮评审同款立场：收尾失败必须现身），改写
    # durability-failed，原回执附于 receipt 键供对账；并按库面实况对账（评审
    # ②第三失败窗）：首段 commit 失败=整批回滚，已落盘的二进制成无行孤儿——
    # 只读回查 attachment 行，确认缺席才撤 .bin（行在场则二进制必须保留）。
    # 异常路径整班作废（不 commit）后关连接、原异常照抛（store.close 语义）。
    pl = store.WritePipeline(rp)
    receipt: dict | None = None
    try:
        receipt = _ingest_locked(root, pl, src, m, fallback, caption, ocr,
                                 session, scope, failed, captioner, own=True)
    except BaseException:
        try:   # 异常裸穿窗口（评审②）：整班未提交痕迹回滚+清缓冲，不 flush
            c = pl._connection()
            c.rollback()
            pl.discard()
        except Exception:  # noqa: BLE001 - 不掩盖原异常
            pass
        raise
    finally:
        if receipt is None:
            try:
                c = pl._connection()
                c.close()
                pl._conn = None
            except Exception:  # noqa: BLE001 - 不掩盖原异常
                pass
    if receipt is not None:
        try:
            pl.close()
        except Exception as exc:  # noqa: BLE001 - 持久点失败必须现身
            if receipt.get("ok"):
                if not _row_persisted(rp, str(receipt.get("sha256") or "")):
                    try:
                        binary_path(rp, str(receipt.get("sha256") or "")).unlink(
                            missing_ok=True)
                    except OSError:
                        pass
                return {"ok": False, "error": "durability-failed",
                        "detail": str(exc)[:200], "receipt": receipt}
            # ok=False 回执：失败已在账，收尾失败不掩盖（连接已由 close 的
            # finally 释放——store.close 契约）。
    return receipt


def _row_persisted(rp: Path, sha: str) -> bool:
    """持久点失败后的库面实况回查（durability 窗对账）：attachment 行确认在
    场才返回 True——读不动（连接打不开/表缺席）按「不确定」保守留在场
    （删了已落定的二进制是比孤儿更重的错），只对**确认缺席**才撤盘。"""
    if not _SHA_RE.fullmatch(sha):
        return True   # sha 未定（异常早于定名）：无盘面对象可对账
    try:
        from . import ledger
        conn = ledger.open_ro(rp / "eco.db")
        if conn is None:
            return True
        try:
            return conn.execute("SELECT 1 FROM attachment WHERE sha256=?",
                                (sha,)).fetchone() is not None
        finally:
            conn.close()
    except (sqlite3.Error, OSError):
        return True


def _ingest_locked(root, pl, src: Path, m: str, fallback: bool, caption: str,
                   ocr: bool, session: str, scope: str, failed: bool,
                   captioner, own: bool = False) -> dict:
    """ingest 的事务体（批量口/单发口共用；连接由 pl 持有、收尾归调用方）。

    单独成函数是单发口 durability 判定的前提：单发口的持久点（close→
    flush→commit）在 ingest 包装层，本体内的 early-return 不再越过收尾。

    **写序（评审②，2026-11-23）**：暂存哈希 → 建表/行查（账面确认）→
    INSERT（行在账、未提交）→ 定名落盘（盘面跟随账面）——失败路
    ``_ingest_abort`` 整班撤除，单发口不再出现「失败回执 + 实际落定 +
    永久孤儿 .bin」三重不一致；``own=True``（单发口，管线独占本班）失败整批
    rollback，批量口只做逐项摘除（rollback 会伤同批其他班的未提交行）。"""
    rp = Path(getattr(root, "path", root))
    sha, fp, placed_here, inserted_here = "", "", False, False
    tmp: Path | None = None
    try:
        try:
            sha, nbytes, tmp = _stage_addressed(src, rp)
        except OSError as exc:
            return {"ok": False, "error": "io-error", "detail": str(exc)[:200]}
        c = pl._connection()   # 批量口复用管线连接；单发口在此惰性开库
        try:
            if not ensure_attachments(c):
                return {"ok": False, "error": "ledger-unavailable",
                        "detail": "attachment 表建表失败（库不可写/只读连接）"}
            row = c.execute("SELECT %s FROM attachment WHERE sha256=?"
                            % ",".join(_ROW_COLS), (sha,)).fetchone()
            if row is not None:
                it = _row_of(row)
                # 二进制随行恢复（幂等修补：行在而二进制缺）；已在场则不重放
                # ——失败路 _ingest_abort 只撤本调用放置的盘面。落盘 OSError
                # → io-error 回执，行账零改动、盘面零残留（暂存由 finally 清）。
                try:
                    placed_here = _place_addressed(tmp, rp, sha)
                    tmp = None
                except OSError as exc:
                    return {"ok": False, "error": "io-error",
                            "detail": str(exc)[:120]}
                out = {"ok": True, "already": True, "sha256": sha,
                       "modality": it["modality"], "bytes": it["bytes"],
                       "tombstone": it["tombstone"]}
                if it["tombstone"]:
                    # opt-in 重新收集：二进制已随盘面恢复，翻 tombstone。复活
                    # 与删动同账（评审必改④②）：retention 删动写 sys prune
                    # 账行，复活翻 tombstone 也必须留账——gate4 revive（枚举
                    # 内不造新词，bring_back 同族语义）经 review_log 落门④、
                    # 随 ledger.log 哈希链钩子入链。
                    c.execute("UPDATE attachment SET tombstone='' WHERE sha256=?",
                              (sha,))
                    from . import ledger
                    ledger.review_log(c, "revive", slug=sha[:16],
                                      reason="attachment 重新收集（显式再摄取；"
                                             "tombstone 翻回活跃，删动/复活双面记账）")
                    # FTS 词面随复活再投影：retention 删动已清 attach-<sha> 词
                    # 面行——「摄取+索引+检索全链恢复」的语义面里索引要跟回来
                    # （caption 列即再投影数据源；派生索引 fail-open）。
                    if it["caption"]:
                        try:
                            from . import fts_index
                            fts_index.upsert(c, {"id": FTS_ID_PREFIX + sha,
                                                 "body": it["caption"],
                                                 "kind": it["modality"],
                                                 "scope": it["scope"]})
                        except sqlite3.Error:
                            pass
                    out["resurrected"] = True
                    out["tombstone"] = ""
                return out

            # caption：参数 > captioner 生成 > 空（附件本体照常入库——caption 缺席
            # 不是摄取失败）。先算后写（评审必改②）：eff 进 attachment.caption 列
            # ——reindex 的再投影数据源就是本列，恒空则 reindex 出生即死、
            # fts_index.rebuild 清光附件 FTS 行后恢复不了（docstring 自称的原语
            # 即虚设）；ocr 列同步收 captioner 的 (文本, 是否OCR) 返回形态。
            eff, eff_ocr, warn = str(caption or "").strip(), bool(ocr), ""
            if not eff:
                fn = captioner or _CAPTIONER.get("fn")
                if fn is not None:
                    try:
                        got = fn(src.read_bytes(), src.name)
                        if isinstance(got, tuple):
                            got, eff_ocr = got
                        eff = str(got or "").strip()
                    except Exception as exc:  # noqa: BLE001 - 外挂坏了不挡摄取
                        warn = "captioner-error:%s" % str(exc)[:120]
            eff = store.one_line(eff, _CAPTION_CAP)

            # 门① 阀先于**列写入**（第2轮必改①，一并收口三路再投影面）：候选拒收
            # （pii-credential-reject / scope-collapsed-to-global / 圈只读）时
            # caption 列也存 ''——列是 reindex（rebuild 例行周期）与复活 upsert 的
            # 再投影数据源，只堵 FTS 直插路时拒收明文经 rebuild+reindex 例行周期
            # 回到检索面（探针实证 SECRET_IN_FTS_AFTER_REINDEX/_AFTER_RESURRECT，
            # scope 拒收行还以塌缩后的 'global' 最宽可见面重投影）。deposit 即
            # pii.write_reject 单源挂点（拒收原文进 quarantine 留账），不在此另立
            # 第二把探针。
            cand: dict = {}
            cap_col = ""
            if eff:
                # 两路入索引之一：门① 派生条目（provenance=attach——候选经固定
                # session 投递，正文内嵌 attach:<sha256> 标记；kind：tool-trace 归一
                # 既有 tool-result，其余 semantic）
                kind = "tool-result" if m == "tool-trace" else "semantic"
                cand = pl.deposit(scope, kind,
                                  "附件 attach:%s（%s）：%s" % (sha, m, eff), session)
                if cand.get("ok", True):
                    cap_col = eff
                    fp = str(cand.get("fp") or "")

            c.execute("INSERT INTO attachment(sha256, modality, name, bytes,"
                      " created, session, scope, caption, ocr, failed, tombstone)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (sha, m, store.one_line(src.name, 120), nbytes, paths.now(),
                       store.one_line(session, 40) or "attach",
                       store.norm_scope(scope) or "global", cap_col,
                       1 if eff_ocr else 0, 1 if failed else 0, ""))
            inserted_here = True
            # 行在账（未提交）后才定名落盘（评审②）：INSERT 抛 → 盘面零残留
            # ；落盘抛 OSError → 失败路整班撤（行回滚），同样零残留。
            try:
                placed_here = _place_addressed(tmp, rp, sha)
                tmp = None
            except OSError as exc:
                _ingest_abort(c, pl, rp, sha, fp, False, inserted_here, own)
                return {"ok": False, "error": "io-error", "detail": str(exc)[:120]}

            if cap_col:
                # 两路入索引之二：FTS5 行（core 档；派生索引 fail-open——建不上不挡
                # 摄取，一致性由 reindex / fts_index.rebuild 兜底）。走**直接 INSERT**
                # 而非 fts_index.upsert：attachment 行从未删除（append-only），本 sha
                # 全新 ⇒ attach-<sha> 的 FTS 行不可能在场——免去 upsert 的
                # `WHERE id=?` UNINDEXED 全表扫（fts_index.py:136 实测 ~30ms/次@10万
                # 行；20k 量级摄取从这进就是 O(N²)）。行形仍经 fts_index._row 单源
                # 投影（bench _scale_sandbox 同款先例）。首插与列写入同一判
                # （cap_col = 门① 阀已过的 eff）——直插/再投影/复活三路同源同阀。
                from . import fts_index
                if fts_index.ensure(c):
                    try:
                        c.execute("INSERT INTO %s(body, id, kind, scope, line,"
                                  " chars) VALUES (?,?,?,?,?,?)"
                                  % fts_index.FTS_TABLE,
                                  fts_index._row({"id": FTS_ID_PREFIX + sha,
                                                  "body": cap_col, "kind": m,
                                                  "scope": store.norm_scope(scope)
                                                  or "global"}))
                    except sqlite3.Error:
                        pass

            # 联动轴桥：tool-trace 失败事件 → cost 账本（poignancy tool-failure
            # 规则的既定消费通道；chars = trace 实测字符数，如实记账不虚构数值；
            # 不足阈值的失败不挂显著性——宁缺勿滥，阈值语义归 poignancy 单源）
            bridge: dict = {}
            if failed and m == "tool-trace":
                try:
                    trace = src.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    trace = ""
                n_chars = len(trace)
                from . import ledger, poignancy
                ledger.log(c, "cost", {"ts": paths.now(), "session": session,
                                       "tools_schema": 0, "system_prompt": 0,
                                       "catalog": 0, "injected_msgs": 1,
                                       "injected_chars": n_chars})
                bridge = {"cost_bridge": True, "chars": n_chars,
                          "threshold": poignancy.TOOLFAIL_COST_CHARS,
                          "expected": n_chars >= poignancy.TOOLFAIL_COST_CHARS}

            out = {"ok": True, "already": False, "sha256": sha, "modality": m,
                   "bytes": nbytes, "name": store.one_line(src.name, 120),
                   "caption_chars": len(cap_col), "ocr": eff_ocr,
                   "session": session, "candidate": cand, "bridge": bridge}
            if fallback:
                out["modality_fallback"] = "text"
            if warn:
                out["warn"] = warn
            return out
        except sqlite3.Error as exc:
            _ingest_abort(c, pl, rp, sha, fp, placed_here, inserted_here, own)
            return {"ok": False, "error": "ledger-unavailable",
                    "detail": str(exc)[:200]}
        finally:
            if tmp is not None and tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
    except BaseException:
        # 非 sqlite 异常裸穿窗口（评审②）：与 sqlite 失败路同一作废口径——
        # 单发口整班回滚+撤盘；批量口按已知（sha/fp）逐项撤除后原样上抛。
        if sha:
            try:
                _ingest_abort(pl._connection() if pl._conn is not None else None,
                              pl, rp, sha, fp, placed_here, inserted_here, own)
            except Exception:  # noqa: BLE001 - 不掩盖原异常
                pass
        raise


def _ingest_abort(c, pl, rp: Path, sha: str, fp: str, placed_here: bool,
                  inserted_here: bool, own: bool) -> None:
    """失败路显式作废（评审②）：回执 ok=False 与库面/盘面三方一致——本班的
    账面痕迹全部撤除，不再经调用方 close() 的 flush 把失败班的候选行落定成
    指向无行附件的孤儿（门① 候选还内嵌 attach:<sha>，chain() 必报 missing）。

    - 单发口（own=True，管线独占本班）：整批 rollback + 缓冲清空——未提交
      的 attachment 行/候选暂存行/账行一并消失，最彻底。
    - 批量口：rollback 会伤同批其他班的未提交行，只做逐项摘除——本班插入的
      attachment 行 DELETE、候选暂存行与缓冲 md 行按 fp 摘（pl.discard）、
      本班放置的二进制 unlink。复活翻转撞错的行是**已提交**行，不在摘除面
      （未提交翻转随调用方事务定生死，与批量口既有事务纪律同界）。
    - 二进制只撤本班放置的（placed_here）——同内容已在场的盘面不误删。"""
    if own and c is not None:
        try:
            c.rollback()
        except sqlite3.Error:
            pass
        pl.discard()
        placed_here = True   # 整班回滚：行必不在场，本班盘面一律撤
    else:
        if inserted_here and sha:
            try:
                c.execute("DELETE FROM attachment WHERE sha256=?", (sha,))
            except sqlite3.Error:
                pass
        if fp:
            pl.discard(fp)
    if sha and placed_here:
        try:
            binary_path(rp, sha).unlink(missing_ok=True)
        except OSError:
            pass


# ── 读侧：哈希校验 / 附件链回放 / 再投影 ─────────────────────────────

def verify(root, sha: str) -> dict:
    """单附件校验：行在场 + 二进制在场 + **二进制 sha256 复算 == 行键**。

    roundtrip/取证口径（蓝图「哈希校验」）。tombstone 行（二进制已按 V3 例外
    清理）binary_present=False 是**预期态**，不冒充校验通过也不误报——调用方
    按 tombstone 分流。只读、绝不抛（校验面坏了如实报 reason）。sha 入参过
    [0-9a-f]{64} 形状闸（第2轮必改④：binary_path 直接拼文件路径，id 拼路径
    允许 .. 等于任意文件读写——root._SAFE_ID 同款纪律；chain() 的 marker 由
    _ATTACH_MARK_RE 先行过滤，本闸兜 verify 直调面）。"""
    rp = Path(getattr(root, "path", root))
    sha = str(sha or "").lower()
    out = {"ok": False, "sha256": sha, "row_present": False,
           "binary_present": False, "hash_ok": False, "tombstone": ""}
    if not _SHA_RE.fullmatch(sha):
        out["reason"] = "sha-malformed（[0-9a-f]{64} 形状闸）"
        return out
    from . import ledger
    conn = ledger.open_ro(rp / "eco.db")
    if conn is None:
        out["reason"] = "账本不可读"
        return out
    try:
        row = conn.execute("SELECT %s FROM attachment WHERE sha256=?"
                           % ",".join(_ROW_COLS), (sha,)).fetchone()
        if row is None:
            out["reason"] = "no-row"
            return out
        it = _row_of(row)
        out.update({"ok": True, "row_present": True, "modality": it["modality"],
                    "name": it["name"], "bytes": it["bytes"],
                    "created": it["created"], "tombstone": it["tombstone"]})
        bp = binary_path(rp, sha)
        if not bp.is_file():
            return out
        out["binary_present"] = True
        got, _n = sha256_path(bp)
        out["hash_ok"] = got == sha
        if not out["hash_ok"]:
            out["reason"] = "hash-mismatch"
        return out
    except (sqlite3.Error, OSError) as exc:
        out.update({"ok": False, "reason": str(exc)[:120]})
        return out
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass


def sha256_path(p: Path) -> tuple[str, int]:
    """流式 sha256（1MB 块——大文件不吃内存；verify 的复算原语）。"""
    h = hashlib.sha256()
    n = 0
    with open(p, "rb") as fh:
        while block := fh.read(1 << 20):
            h.update(block)
            n += len(block)
    return h.hexdigest(), n


def chain(root, ref: str) -> dict:
    """附件链回放：条目正文（或任意文本/条目名）里的 ``attach:<sha256>`` 标记
    → 逐 marker attachment 行 + 二进制哈希复算（⑫ 联动轴「检索该事件即回放
    附件链」；verify 的批量投影）。ref 先按文本解析标记；无标记再按条目名取
    正文（root.item）。ok = 每个 marker 都「哈希核过」或「tombstone 在账」。"""
    rp = Path(getattr(root, "path", root))
    text = str(ref or "")
    marks = _ATTACH_MARK_RE.findall(text)
    if not marks:
        try:
            from . import root as rootmod
            it = rootmod.Root(rp).open(create=False).item(text.strip())
        except Exception:  # noqa: BLE001 - 回放面绝不抛
            it = None
        if it is not None:
            marks = _ATTACH_MARK_RE.findall(it.get("body") or "")
    marks = list(dict.fromkeys(marks))   # 去重保序（同附件多引用只回放一次）
    links = [verify(rp, m) for m in marks]
    return {"ok": bool(marks) and all(
                l.get("hash_ok") or l.get("tombstone") for l in links),
            "markers": marks, "links": links,
            "missing": [m for m, l in zip(marks, links)
                        if not l.get("row_present")]}


def reindex(root, conn=None) -> int:
    """附件 FTS 行再投影（fts_index.rebuild 全量重建 detail 后调用——重建清掉
    附件行，派生索引的再投影原语）。返回（重）写入行数；fail-open。"""
    rp = Path(getattr(root, "path", root))
    own = conn is None
    if own:
        from . import ledger
        conn = ledger.open_rw(rp / "eco.db")
    try:
        from . import fts_index
        if not fts_index.ensure(conn):
            return 0
        n = 0
        for sha, m, cap, sc in conn.execute(
                "SELECT sha256, modality, caption, scope FROM attachment "
                "WHERE tombstone='' AND caption<>''"):
            try:
                fts_index.upsert(conn, {"id": FTS_ID_PREFIX + sha, "body": cap,
                                        "kind": m, "scope": sc})
                n += 1
            except sqlite3.Error:
                continue
        if own:
            conn.commit()
        return n
    except sqlite3.Error:
        return 0
    finally:
        if own:
            try:
                conn.close()
            except sqlite3.Error:
                pass


# ── V3 例外条款：保留期 sweep（显式批作业，不自动调度）────────────────

def retention(root, keep_days: int | None = None, dry_run: bool = False) -> dict:
    """附件二进制保留期清理（V3 例外条款；bench ``attachment_retention@20k``
    的机制原语，蓝图 ⑫/㊳「清理速率」）。

    created **严格旧于** keep_days（缺省 RETENTION_DAYS=7；配置键
    ``ATTACHMENT_RETENTION_DAYS`` 可覆盖，坏值回缺省）的非 tombstone 行 →
    删二进制 + 行写 tombstone（**行永留**——hash/kind/时间在账）+
    mem_fts 的 ``attach-<sha>`` 词面行同批清（派生索引，删后不可再 MATCH——
    「附件删」不留索引残影）+ ledger_events sys 账 ``prune`` 动作一行（动作在
    既有枚举内，audit 链随 ledger.log 入链）。到期边界与
    screenforensics.cleanup **同一边**（第4轮评审必改①对表：
    `substr(created,1,19) < 水位` ⟺ age > keep_days——恰好 keep_days 天整
    的本轮存活下轮收口）。二进制已缺（外部清理/半程崩溃）
    照常补 tombstone——幂等重跑收敛。dry_run 只探不写。二进制删不动（OSError）
    不写 tombstone（删了才算清），计入 aged_remaining 由出口自证亮红。
    caption **列**不清（与 screenforensics.cleanup 清派生文本的语义差是有意
    的，注记于此）：本列只可能是门① 阀放行的文本（摄取时列写入先过 deposit
    阀，拒收存 ''——第2轮必改①），不是原样敏感面；保留它支撑显式复活
    （opt-in 重新收集）的 FTS 词面再投影——隐式复活不存在，复活是显式动作。"""
    rp = Path(getattr(root, "path", root))
    ro, ro_payload = _readonly(root)
    if ro:
        return ro_payload
    if keep_days is None:
        from . import config
        try:
            keep_days = int(config.load(rp).get(
                "ATTACHMENT_RETENTION_DAYS", RETENTION_DAYS))
        except (TypeError, ValueError):
            keep_days = RETENTION_DAYS
    if keep_days <= 0:
        return {"ok": False, "error": "invalid", "detail": "keep_days 需 ≥1"}
    from datetime import datetime, timedelta
    from . import fts_index, ledger
    watermark = (datetime.now() - timedelta(days=keep_days)).isoformat(
        timespec="seconds")
    c = ledger.open_rw(rp / "eco.db")
    if not ensure_attachments(c):
        c.close()
        return {"ok": False, "error": "ledger-unavailable"}
    try:
        rows = c.execute(
            "SELECT sha256, modality, bytes, name FROM attachment "
            "WHERE tombstone='' AND substr(created,1,19) < ?",
            (watermark,)).fetchall()
        removed = 0
        if not dry_run:
            for sha, m, nbytes, name in rows:
                # sha 形状闸（评审必改，2026-11-24）：rows 从 DB 读出后直接
                # binary_path(rp, sha).unlink——sha 在写侧（ingest 内容寻址）
                # 生成、verify:357 有 _SHA_RE 校验、binary_path:103 无校验，
                # 删除位是第三消费面。手植行（账面注入面）的 `../t` 档 sha
                # 在这里不闸会以 retention 之名删出根外文件（探针实证：
                # sha256='../t' 且 tombstone 空、created 旧于水位 → 根外
                # 文件被删）。不合形状跳过并计异常行（写不了 tombstone 的
                # 行留在 aged_remaining 由出口自证亮红，宁停不猜）。_SHA_RE
                # 只认 64hex——sha[:2] 分片/`.bin` 拼接全部落回 <root> 内。
                if not _SHA_RE.fullmatch(str(sha or "")):
                    continue   # 不计 removed、不写 tombstone——未删任何盘面
                try:
                    binary_path(rp, sha).unlink(missing_ok=True)
                except OSError:
                    continue   # 删不动：不写 tombstone（删了才算清），下轮重试
                c.execute("UPDATE attachment SET tombstone=? WHERE sha256=?",
                          (paths.now(), sha))
                ledger.event(c, "prune", sha[:16],
                             "attachment-tombstone modality=%s bytes=%s name=%s "
                             "keep_days=%d" % (m, nbytes, name, keep_days))
                removed += 1
            # FTS 词面同批清（评审必改④③）：attach-<sha> 行留在 mem_fts 则
            # caption 词面删后仍可 MATCH 检索——「附件删」成假清理
            # （screenforensics.cleanup 派生文本同批清空同款理由）。集合差一次
            # 清（逐行 DELETE 走 UNINDEXED 全表扫是 O(N²)，20k 行单发不可收）；
            # 删不动的行没写 tombstone → 其词面行保留，自洽。派生索引
            # fail-open，删失败不挡 tombstone/账行。删除面用 FTS_ROW_GLOB
            # 精确形（2026-11-30 二轮评审必改①同款收窄）——宽前缀 LIKE 会把
            # 写面合法的 attach- 短名 detail 条目词面行一并误删。
            try:
                c.execute("DELETE FROM %s WHERE id GLOB ? AND id NOT IN "
                          "(SELECT ?||sha256 FROM attachment WHERE tombstone='')"
                          % fts_index.FTS_TABLE,
                          (FTS_ROW_GLOB, FTS_ID_PREFIX))
            except sqlite3.Error:
                pass
            c.commit()
        # 出口自证：「应清未清」必须为零（幂等收敛的判据，宁停不凑）。
        left = int(c.execute(
            "SELECT count(*) FROM attachment "
            "WHERE tombstone='' AND substr(created,1,19) < ?",
            (watermark,)).fetchone()[0] or 0)
        return {"ok": left == 0, "keep_days": keep_days, "dry_run": dry_run,
                "scanned": len(rows), "removed": removed,
                "tombstones": removed, "aged_remaining": left}
    finally:
        c.close()


def stats(conn) -> dict:
    """附件账面统计（模态分布/tombstone/字节量——bench 自证与观测面共用）。"""
    out = {"total": 0, "by_modality": {}, "tombstoned": 0, "bytes_total": 0,
           "captions": 0}
    if conn is None:
        return out
    try:
        for m, n in conn.execute(
                "SELECT modality, count(*) FROM attachment GROUP BY modality"):
            out["by_modality"][str(m)] = int(n or 0)
            out["total"] += int(n or 0)
        row = conn.execute("SELECT count(*), coalesce(sum(bytes),0) FROM "
                           "attachment WHERE tombstone=''").fetchone()
        out["bytes_total"] = int(row[1] or 0)
        out["tombstoned"] = int(conn.execute(
            "SELECT count(*) FROM attachment WHERE tombstone<>''").fetchone()[0]
            or 0)
        out["captions"] = int(conn.execute(
            "SELECT count(*) FROM attachment WHERE caption<>''").fetchone()[0]
            or 0)
    except sqlite3.Error:
        pass
    return out
