"""keyring —— per-item 密钥环 + crypto-shredding（蓝图 V7 r3 / §4⑯ 目标 2 / §11⑯，M5-G2-2）。

「永不物理删除」（V3 红线）×「可被遗忘」（GDPR Art.17）两全的机制半边——蓝图
⑯ 目标 2 原文：「per-item 密钥（keyring）+ crypto-shredding——删除请求=销毁
该条密钥：密文、tombstone、hash 永留（V3 红线不动），密文在数学上不可解（真
擦除）」；验收行（§11⑯）：shredding（销钥密文不可解 ∧ tombstone 在）+ 无
extra fail-closed。清单内无 holder 占据的组合——本模块是其可执行实现。

三条不变式（tests/test_crypto_shred.py property 钉住）：
  · **V3 红线不破**：shred 只销密钥（键不是记忆内容，红线管的是内容）；
    memories/ 树内任何文件——含密文载体 memories/vault/<id>.md——绝不
    unlink，shred 前后字节逐一相同。「永不物理删除」在加密态的语义 =
    密文与凭据永留，只是不再可解。
  · **真擦除**：唯一钥材料随 shred 从根内消失（全根字节扫描零命中）；
    Fernet（AES-128-CBC + HMAC-SHA256，cryptography extra）无钥即数学上
    不可解。**加密必须走 extra，禁自制密码学**（蓝图 §1 实测纪律）；extra
    缺席 → seal/open fail-closed（error=crypto-extra-missing，V5「extra
    缺席=能力流关闭旗标显式」），shred 不依赖 extra（销钥=unlink、
    tombstone=落账）——降级档下被遗忘权仍可履行，如实注记。
  · **账面 tombstone/hash 永留**：销毁落 ledger gate4 `archive` 行（ACTIONS
    枚举内动作；sys 账无 vault kind 且 CHECK 世代冻结、ledger.py 不在本项
    文件白名单——如实取枚举内最近邻，note 首缀 `crypto-shred` 供审计区分），
    内容 fp 在密文 fm（密封时刻）与 tombstone note（销毁时刻）双处永留。

崩溃窗口自愈序（两处都是「账/凭据先于不可逆动作」）：
  · seal：键先落盘、密文后落盘——中坠留孤儿键，重封放行（vault 不在场 →
    already-sealed 不触发）覆盖孤儿键收敛；反序会卡死成「密文在而键缺」的
    不可再封态。kp 落盘后 vp 落盘前有 sync_writes 屏障（2026-11-19 评审必改
    4），断电的坏方向（密文在而键缺）不可达；already-sealed 闸由 per-id
    建议锁把整个「查-键-密文」窗口串行化（评审必改 3——无锁 check-then-write
    是 8 进程实测复现的 TOCTOU：全部 ok:True、终态 decrypt-failed 且无账）。
  · shred：tombstone 先落账、键后销——**账落不下（sqlite3.Error）时拒绝销钥**
    （ok:False error=shred-ledger-unavailable，评审必改 5/6 换机制档：把本条
    主张从次序纪律升格为机制，「销了没账」的坏方向挡在 unlink 之前；重跑
    shred 补账后收敛）；账既成（tombstone 在）而中坠 → 留「账称已销而键尚
    在」的可收敛态（重跑 shred 幂等补销）。

职责边界（不进本模块）：per-tenant 根密钥/vault 根模式/vault 根 recover
是 vault.py 工作项（dossier C1 预登记名）；明文根的删除请求 = tombstone+
隔离区移动（store/gates 原路径，蓝图 ⑯ 目标 2 尾句）；写入面拒收/注入面
掩码（pii.py）管明文进出——本模块管「已入库内容如何被真正遗忘」。密封不
落账：sys 账枚举无对应 kind（CHECK 世代冻结，pii.mask-off 行同款边界），
密封凭据在 vault fm 的 fp/sealed_at；销毁是治理动作才落账。

**接线状态（如实登记，2026-11-19 评审必改 6）**：本模块只落**原语**
（seal/open_item/shred/shredded），CLI/root/serve/inject 均无调用方
（grep keyring 于 cli.py/root.py/serve.py/inject.py 零命中）——CLI 面
（如 `eco vault seal|shred`）随后续批；gates 治理动作消费 shred 的接线
同批收口。
"""
from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

from . import paths

# 记忆 id 的合法字符集——与 root._SAFE_ID（root.py:26）同口径。root 的私有
# 名不外借（config.toml_path 注同款纪律），此处防御性重述；语义源仍是 root。
# id 会拼进文件路径，放行 `..`/分隔符等于放行任意路径写读。
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")

_KEYRING_SUBDIR = (".eco", "keyring")   # 键环：<root>/.eco/keyring/<id>.key
_VAULT_SUBDIR = ("memories", "vault")   # 密文：<root>/memories/vault/<id>.md
_NOTE_PREFIX = "crypto-shred"           # tombstone note 首缀（审计区分用）
_CIPHER = "fernet"


class ExtraMissing(Exception):
    """cryptography extra 缺席（V5：能力流关闭旗标显式，不假装等价）。"""


def _crypto():
    """cryptography.fernet 惰性加载（唯一密码学入口，禁自制——蓝图 §1）。

    缺席抛 ExtraMissing 而非 ImportError：调用方按回执 fail-closed 消化，
    异常类型即旗标（seal/open 各自转 error=crypto-extra-missing）。"""
    try:
        from cryptography.fernet import Fernet, InvalidToken
    except ImportError as exc:
        raise ExtraMissing(
            "cryptography extra 缺席（V5：加密能力流关闭，seal/open "
            "fail-closed；shred 不依赖 extra）") from exc
    return Fernet, InvalidToken


def extra_available() -> bool:
    """extra 在场探针（测试分级跳过用；不缓存——import 失败后成功罕见且无害）。"""
    try:
        import cryptography  # noqa: F401
        return True
    except ImportError:
        return False


def _root_path(root) -> Path:
    """Path（管线 root）/ Root（.path）/ 其它带 path 属性的对象 → 根 Path。

    与 pii._root_path 同形（私有名不外借，config.toml_path 注同款纪律）：
    不能写 `getattr(root, "path", Path(root))`——getattr 的默认值先求值，
    Root 对象会在取默认时炸 TypeError（pii 实测踩到）；按类型分流才是安全形。"""
    if isinstance(root, (str, Path)):
        return Path(root)
    return Path(root.path)


def key_path(root, item_id: str) -> Path:
    """per-item 密钥文件路径（<root>/.eco/keyring/<id>.key）。"""
    return _root_path(root).joinpath(*_KEYRING_SUBDIR) / (str(item_id) + ".key")


def vault_path(root, item_id: str) -> Path:
    """密文载体路径（<root>/memories/vault/<id>.md，V3 红线树内）。"""
    return _root_path(root).joinpath(*_VAULT_SUBDIR) / (str(item_id) + ".md")


def _check_id(item_id: str) -> str:
    """id 校验（拼路径前必过）：合法返回归一 id，非法返回空串。"""
    item_id = str(item_id or "").strip()
    return item_id if _ID_RE.fullmatch(item_id) else ""


# ── seal 全窗口的 per-id 互斥（2026-11-19 评审必改 3）────────────────────
#
# already-sealed 闸原是「vp.exists() → 写键写密文」的 check-then-write——无锁
# TOCTOU：8 进程并发 seal 同 id 全部 ok:True，键与密文互相覆盖，终态
# open_item decrypt-failed 且无 tombstone（实测复现）。per-id 建议锁把整个
# 窗口串起来后：恰一者 seal 成功，败者拿到 already-sealed 回执；孤儿键收敛
# （键在密文缺的重封覆盖）同样在锁内做——无锁覆盖正是并发丢数据的另一个
# 入口。锁文件是纯协调物（空文件、可安全删除、不在 memories 树内——V3 红线
# 的 memories/ 字节扫描与全根钥材料扫描不受影响）；建议锁、崩溃即释放（fd
# 关闭），锁 fd 与键/密文写 fd 分开（paths._append_lock 同款纪律）。

_SEAL_LOCK_TIMEOUT = 30.0   # 与 vault._MdWriteLock / sqlite busy_timeout 同量级


class _SealLock:
    """per-id 建议锁（跨平台，vault._MdWriteLock 的 per-id 同款纪律）：锁 fd
    与写 fd 分开、拿锁失败抛 OSError 前也要关 fd、unlock 失败不掩盖原异常。"""

    def __init__(self, root, item_id: str):
        self.path = _root_path(root).joinpath(
            *_KEYRING_SUBDIR) / (item_id + ".lock")
        self.fd = None
        self.got = False

    def acquire(self) -> None:
        import time as _time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = self.fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT |
                               getattr(os, "O_BINARY", 0), 0o644)
        try:
            deadline = _time.monotonic() + _SEAL_LOCK_TIMEOUT
            while True:
                try:
                    if os.name == "nt":
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self.got = True
                    break
                except OSError:
                    if _time.monotonic() > deadline:
                        # 拿不到锁不能静默继续（那就会重现 TOCTOU 丢数据）：
                        # 抛 OSError 让 seal 转 seal-busy 回执（fail-closed）。
                        raise OSError(
                            "keyring: %ds 内拿不到 per-id seal 锁 %s" %
                            (int(_SEAL_LOCK_TIMEOUT), self.path))
                    _time.sleep(0.002)
        except BaseException:
            os.close(fd)
            self.fd = None
            raise

    def release(self) -> None:
        if self.fd is None:
            return
        if self.got:
            try:
                if os.name == "nt":
                    import msvcrt
                    os.lseek(self.fd, 0, os.SEEK_SET)
                    msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.fd, fcntl.LOCK_UN)
            except OSError:
                pass
        os.close(self.fd)
        self.fd = None

    def __enter__(self):
        self.acquire()
        return None

    def __exit__(self, *exc):
        self.release()
        return False


def seal(root, item_id: str, text: str) -> dict:
    """per-item 密钥密封：生成该条专属 Fernet 键 → 加密正文 → 键+密文落盘。

    → {ok: True, id, fp, vault, key, chars}；fail-closed 回执：
      · bad-id / empty-text —— 输入闸（id 拼路径，见 _ID_RE 注）；
      · crypto-extra-missing —— extra 缺席（V5，不假装等价）；
      · already-sealed —— 同 id 重封拒绝。重封 = 旧键被覆盖 = 旧密文不可逆
        消失且无账：擦除只许走 shred（有账、有 tombstone），键覆盖与 unlink
        一律 fail-closed。孤儿键（键在而密文缺，seal 崩溃窗口态）不触发本闸
        ——锁内重封覆盖孤儿键收敛（见模块 docstring 自愈序）。
      · seal-busy —— per-id seal 锁超时拿不到（2026-11-19 评审必改 3）：
        fail-closed 回执，不静默续跑（那会重现 TOCTOU 丢数据）。

    并发纪律：already-sealed 闸与「查-键-密文」三步同在 per-id 建议锁内
    （_SealLock，评审必改 3）——无锁 check-then-write 是 8 进程实测复现的
    TOCTOU（全部 ok:True、终态 decrypt-failed 且无账）。锁拿不到 →
    seal-busy 回执（「错误一律回执」契约在并发下不破）。

    无账行：sys 账枚举无密封 kind（CHECK 世代冻结，模块 docstring 边界注），
    密封凭据 = vault fm 的 fp/sealed_at；hash 口径 = paths.fingerprint("vault",
    text)（与 pii 隔离指纹同款「域前缀 + 内容」形）。
    """
    raw_id = str(item_id or "")[:40]
    item_id = _check_id(item_id)
    if not item_id:
        # 回执回显原始输入截断（审计可见坏 id 是什么，而非恒空串）。
        return {"ok": False, "error": "bad-id", "id": raw_id}
    if not isinstance(text, str) or not text:
        return {"ok": False, "error": "empty-text", "id": item_id}
    try:
        Fernet, _ = _crypto()
    except ExtraMissing:
        return {"ok": False, "error": "crypto-extra-missing", "id": item_id}
    vp = vault_path(root, item_id)
    kp = key_path(root, item_id)
    lock = _SealLock(root, item_id)
    try:
        lock.acquire()
    except OSError as exc:
        return {"ok": False, "error": "seal-busy", "id": item_id,
                "detail": str(exc)[:120]}
    try:
        if vp.exists():
            return {"ok": False, "error": "already-sealed", "id": item_id,
                    "vault": str(vp)}
        key = Fernet.generate_key()
        token = Fernet(key).encrypt(text.encode("utf-8"))
        fp = paths.fingerprint("vault", text)
        from . import store    # 惰性（仓库惯例）：dump_frontmatter 只在密封路径用
        # 键落盘直写 0600（2026-11-20 评审必改 4③，vault.init_key 同款正确形
        # ——先 0600 后写内容，消 POSIX 宽权限窗；write_atomic+事后 chmod 是
        # 先以 tmp 的宽权限落一份再改名）。非原子直写可接受：本写只在本锁内
        # 且 vp 不在场时发生（正常首建或孤儿键收敛），open_item 先查 vp——
        # 不在 → no-such-item，读不到半截键；写中坠 = 孤儿键（自愈序收敛）。
        key_data = key.decode("ascii").encode("ascii")
        fd = os.open(str(kp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC |
                     getattr(os, "O_BINARY", 0), 0o600)
        try:
            written = 0
            while written < len(key_data):    # 短写续写（init_key 同款纪律）
                n = os.write(fd, key_data[written:])
                if n <= 0:
                    raise OSError("keyring.seal: write returned %r" % (n,))
                written += n
            os.fsync(fd)   # 键先持久（上轮评审必改 4 屏障的直写形态）
        finally:
            os.close(fd)
        # 键持久化屏障照走（2026-11-19 评审必改 4）：键已直写 fsync 持久，
        # 本屏障只管攒账 flush（与键无关），保持「密文不先于键」的语义序
        # ——密文的 fsync 债（下行 write_atomic 入队）由返回前屏障兑现。
        paths.sync_writes()
        paths.write_atomic(vp, store.dump_frontmatter(
            {"id": item_id, "type": "vault", "cipher": _CIPHER, "fp": fp,
             "sealed_at": paths.now()}, token.decode("ascii")))
    finally:
        lock.release()
    paths.sync_writes()
    return {"ok": True, "id": item_id, "fp": fp, "vault": str(vp),
            "key": str(kp), "chars": len(text)}


def open_item(root, item_id: str) -> dict:
    """解密读回：→ {ok: True, id, body, chars, fp?, fp_match?}。

    fail-closed 回执（绝不该「读不到 ≡ 空」，错误二分如实）：
      · no-such-item —— 密文不在场；
      · shredded —— 键不在场且 tombstone 在（销毁既成，蓝图「销钥后不可解」
        的读侧体现）；
      · key-missing —— 键不在场且 tombstone 不在（数据缺口如实暴露，不与
        已销毁混淆——审计上「被遗忘」与「丢钥匙」是两回事）；
      · crypto-extra-missing / vault-unreadable / vault-empty /
        key-unreadable / decrypt-failed —— decrypt-failed 即蓝图 §11⑯
        「错误密钥拒读」（InvalidToken = HMAC 拒：错钥与被篡改密文同一出口）。
    """
    raw_id = str(item_id or "")[:40]
    item_id = _check_id(item_id)
    if not item_id:
        # 同 seal：回执回显原始输入截断，不恒空（审计口径三出口一致）。
        return {"ok": False, "error": "bad-id", "id": raw_id}
    vp = vault_path(root, item_id)
    kp = key_path(root, item_id)
    if not vp.is_file():
        return {"ok": False, "error": "no-such-item", "id": item_id}
    if not kp.is_file():
        if _tombstoned(_root_path(root), item_id):
            return {"ok": False, "error": "shredded", "id": item_id}
        return {"ok": False, "error": "key-missing", "id": item_id}
    try:
        Fernet, InvalidToken = _crypto()
    except ExtraMissing:
        return {"ok": False, "error": "crypto-extra-missing", "id": item_id}
    try:
        raw_md = paths.read_text(vp, strict=True)
    except OSError as exc:
        return {"ok": False, "error": "vault-unreadable", "id": item_id,
                "detail": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    from . import store
    fm, token = store.parse_frontmatter(raw_md)
    token = token.strip()
    if not token:
        return {"ok": False, "error": "vault-empty", "id": item_id}
    try:
        plain = Fernet(kp.read_bytes().strip()).decrypt(token.encode("ascii"))
    except InvalidToken:
        return {"ok": False, "error": "decrypt-failed", "id": item_id}
    except (ValueError, OSError):
        return {"ok": False, "error": "key-unreadable", "id": item_id}
    try:
        body = plain.decode("utf-8")
    except UnicodeDecodeError:
        # 回执合同（2026-11-19 评审必改 5）：密钥合法但明文体不是 UTF-8
        # （外部改写 vault 载体的退化态）→ {ok:False, error:...}，不裸抛
        # UnicodeDecodeError——「读不到 ≡ 空」与「读出错」的二分合同同款。
        return {"ok": False, "error": "body-not-utf8", "id": item_id}
    out = {"ok": True, "id": item_id, "body": body, "chars": len(body)}
    fm_fp = str(fm.get("fp", ""))
    if fm_fp:
        # fm 交叉核对：Fernet 的 HMAC 已保内容完整性，fm fp 不匹配说明的是
        # 密文头被外部改写——回执带 fp_match 让调用方可见，不替调用方吞掉。
        out["fp"] = fm_fp
        out["fp_match"] = fm_fp == paths.fingerprint("vault", body)
    return out


def shred(root, item_id: str, conn=None, reason: str = "") -> dict:
    """删除请求 = 销毁该条密钥（蓝图 ⑯ 目标 2）。密文/tombstone/hash 永留。

    幂等且崩溃收敛（模块 docstring 自愈序）：tombstone 先落账、键后销；
    键已不在场 → 只补账（缺则补，在则 `duplicate: True` 短路不再落第二行）。
    tombstone = ledger gate4 `archive` 行（review_log，ACTIONS 枚举内动作，
    note 首缀 `crypto-shred` + 内容 fp——hash 双处永留的账面那处）。
    **账落不下 → 拒绝销钥**（2026-11-19 评审必改 5/6 换机制档）：新 tombstone
    写入 sqlite3.Error（库锁/盘满/库损坏）且无既有 tombstone 时 ok:False +
    error=shred-ledger-unavailable，键与密文原样保留——「账/凭据先于不可逆
    动作」由次序主张升格为机制，销了没账的坏方向挡在 unlink 之前（pii.
    write_reject 的「账面失败不回滚动作」不适用于本处：拒收可逆、销钥不可逆，
    演练的重跑自愈路径不受影响——账愈后重跑即收敛）。销毁本身失败（键
    unlink OSError）→ ok:False + error=shred-incomplete（tombstone 已在而键
    尚在，可收敛态）。

    `conn` 给出时骑调用方事务（不 commit 不 close，gates.integrate 同款）；
    None 时自开短连接即写即 commit。**commit-after-shred 纪律**（2026-11-19
    评审必改 4）：tombstone 落在调用方**未提交事务**上而 kp.unlink 即时执行
    ——调用方回滚 = 「销了没账」。本模块无法代管调用方事务：外部 conn 的
    消费方（gates 接线批）必须在 shred 返回 ok 后立即 commit，此纪律登记
    在此并由接线批测试钉住；拿不准事务归属就用 conn=None（自管短连接）。
    """
    raw_id = str(item_id or "")[:40]
    item_id = _check_id(item_id)
    if not item_id:
        # 同 seal：回执回显原始输入截断，不恒空（审计口径三出口一致）。
        return {"ok": False, "error": "bad-id", "id": raw_id}
    root_path = _root_path(root)
    vp = vault_path(root_path, item_id)
    kp = key_path(root_path, item_id)
    already = _tombstoned(root_path, item_id, conn=conn)
    # 账面凭据（评审必改 5/6）：既有 tombstone = 账已在场（幂等收敛路径不
    # 依赖新账行）；否则以本次 tombstone 写入成功为准，失败则销钥被拒。
    ledger_ok = already
    # no-such-item 只对「三无」（无密文无键无账）成立：孤儿键等收敛中态与
    # 已销条目（tombstone 在，键/密文均可缺）重跑回 duplicate 确认——删除
    # 请求的收敛重试要的是幂等 ack，不是把已完成的重试报成错误（2026-11-19
    # 评审必改 5① 同批收口）。
    if not vp.is_file() and not kp.is_file() and not already:
        return {"ok": False, "error": "no-such-item", "id": item_id}
    out = {"ok": True, "id": item_id, "vault": str(vp), "key": str(kp)}
    if already:
        out["duplicate"] = True
    if not already:
        # hash 取自密文 fm（销毁时刻的账面凭据）；fm 读不了 → fp 缺位如实落
        # "fp=-"（孤儿键等退化态的 tombstone 无 hash 可凭，审计可见）。
        # store 导入在 note 构造**之前**（2026-11-19 评审必改 5①）：孤儿键
        # （键在密文缺）带 reason 时 note 无条件引用 store.one_line——导入
        # 原先藏在 if vp.is_file() 块内，该路径必抛 UnboundLocalError，恰是
        # 删除请求收敛重试最需幂等的路径。
        from . import store
        fp = ""
        if vp.is_file():
            try:
                fm, _ = store.parse_frontmatter(paths.read_text(vp, strict=True))
                fp = str(fm.get("fp", ""))
            except OSError:
                fp = ""
        note = "%s fp=%s via=keyring%s" % (
            _NOTE_PREFIX, fp or "-",
            (" reason=" + store.one_line(reason, 60)) if reason else "")
        own = conn is None
        try:
            if own:
                from . import ledger
                conn = ledger.open_rw(root_path / "eco.db")
            ledger.review_log(conn, "archive", item_id, note)
            if own:
                conn.commit()
            ledger_ok = True
        except sqlite3.Error:
            out["ledger"] = "unavailable"
        finally:
            if own and conn is not None:
                conn.close()
        if fp:
            out["fp"] = fp
    # 销钥：本仓唯一合法的 unlink 点（键不是记忆内容——V3 红线管内容；见
    # 模块 docstring）。unlink 语义 = 键材料不再以任何路径名可达；块级残余
    # 取证不在本模块威胁模型内（与账本链「不防持钥恶意者」同款如实注记）。
    if kp.is_file():
        if not ledger_ok:
            # 账本未愈 → 拒绝销钥（评审必改 5/6 机制档）：tombstone 没写成
            # （也无既有 tombstone）就 unlink = 「销了没账」的不可逆动作无
            # 凭据，且 open_item 对已销条目只能报 key-missing 而非 shredded
            # （审计二分失真）。键/密文原样保留，账愈后重跑自愈收敛。
            out["ok"] = False
            out.setdefault("ledger", "unavailable")
            out["error"] = "shred-ledger-unavailable"
            return out
        try:
            kp.unlink()
        except OSError as exc:
            out["ok"] = False
            out["error"] = "shred-incomplete"
            out["key_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:120])
    return out


def shredded(root, item_id: str, conn=None) -> bool:
    """账面口径的已销标志：tombstone 在场（V2 账本单源）。

    销毁**完成度**以键缺席为准（open_item 的 shredded/key-missing 二分即
    完成度探针）：tombstone 落账与键 unlink 之间存在崩溃窗口（账先于销，
    shred docstring），窗口内本函数 True 而键尚在——重跑 shred 收敛，幂等。
    """
    item_id = _check_id(item_id)
    if not item_id:
        return False
    return _tombstoned(_root_path(root), item_id, conn=conn)


def _tombstoned(root_path: Path, item_id: str, conn=None) -> bool:
    """tombstone 在场查询（gate4 archive + note 首缀 crypto-shred 双条件）。

    只读、绝不抛：账本打不开/表不存在/库损坏 → False（保守当未销毁——
    open_item 据此把「键缺」二分成 shredded/key-missing，宁可报数据缺口
    也不虚报「已遗忘」）。conn 给出时骑调用方连接（只读查询）。"""
    own = conn is None
    try:
        if own:
            from . import ledger
            conn = ledger.open_ro(root_path / "eco.db")
            if conn is None:
                return False
        row = conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate4' AND "
            "action='archive' AND subject_id=? AND note LIKE ?",
            (item_id, _NOTE_PREFIX + " %")).fetchone()
        return bool(row and row[0])
    except Exception:  # noqa: BLE001 - sqlite3.Error 及任何库级异常（last_event 同款口径）
        return False
    finally:
        if own and conn is not None:
            conn.close()
