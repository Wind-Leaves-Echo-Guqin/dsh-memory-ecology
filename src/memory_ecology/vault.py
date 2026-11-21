"""vault —— vault 根模式（cryptography extra 唯一档，蓝图 V7/⑯/⑮，M5-G2-1）。

蓝图挂点：docs/超越SOTA蓝图-v3.5.0-设计.md V7（vault 根 opt-in）、§4⑯ 目标 2
（加密-at-rest）、§4⑮（引擎级隔离=直读得密文）、风险表 7（vault 密钥丢失 →
独立 0600+recover 演练+丢失警告+vault 默认关）。

根模式（root.json `mode` 键，单源）：`plain`（默认，明文+git 全功能）｜
`vault`（opt-in：Fernet 密文落盘、git 功能受限显式声明）。加密必须走
cryptography extra（蓝图 §1.3：禁自制密码学），本模块**顶层零 crypto import**
——V5「extra 缺席=能力流关闭（旗标显式），不假装等价」由 `_fernet()` 惰性
探测兑现：缺 extra 时 vault 能力一律抛 `VaultUnavailable`（fail-closed），
根模式保持 plain 照常工作。

写读路径挂点（蓝图 ⑯ 机制行「vault/keyring 挂 store 写读路径之下透明」，
M5-G2-1 批只授权动 store.py——挂点与边界如实登记）：
  · **已挂（store.py，M5-G2-1）**：候选 md 写（WritePipeline.flush_md /
    replay_pending 经 store._md_append——读-改-写窗口由 md_write_lock 根级
    锁串行化，2026-11-19 评审必改 1）、候选 md 读（iter_candidates /
    candidate_lines / _collect_fps / unconsumed_in_file / replay presence
    扫描）、detail 批量读（load_detail / scan_damaged）——这些路径密文落盘、
    明文进内存，对调用方透明（行形/解析/损坏判定全部在解密后的明文上进行）。
  · **已挂（pii.py，2026-11-19 评审必改 3）**：写入面拒收的隔离副本
    （pii.write_reject 经 store.md_write）——vault 根上凭据原文同样密文
    落盘，不直写明文。
  · **已挂（store.md_read，2026-11-20 评审必改 2）**：`root.item` 单文件读
    （cmd_load/门④ merge/contradiction/dedup/distill_md 全部经它取单条）——
    detail/ 明文被 recover fallback 收编成密文后这些消费点照常读出明文，
    fm+gAAAA token 不再泄漏为正文。
  · **未挂（登记为已知边界，随 root.py/paths.py 挂点批收口）**：
    `root.write_item`（detail 单文件写走 paths.write_atomic 直连——写出的
    明文对挂点读面是合法过渡态，fallback 可后续收编）、gates 的 L1/USER.md
    重写与 gates.quarantine_copy（门① 冲突副本）、cli 的 eco deposit 直写
    pending（append_line）。这些面在 vault 根上仍是明文——⑮「直读得密文」
    的完整主张以挂点批全部落库为准。收编面随挂点批走：recover
    plaintext_fallback 对本清单的具体文件形态拒绝收编并报 errors 行
    （_UNHOOKED_FACES，2026-11-19 评审必改 2②）——收编它们 = 密文写进直读
    明文的面，当场破坏。
  · **未挂（.eco 协调区，2026-11-21 评审必改登记）**：WAL 意图账
    `.eco/wal/log.jsonl`——`eco deposit --key` 的意图行 payload 含完整候选
    行正文（cli.py cmd_deposit 的 wal.deliver 接线），vault 根上明文落盘；
    backup 全根快照（EXCLUDE_REL_DIRS 只排 backups/locks）会把它带进备份。
    2026-11-21 评审三选一取**③如实登记接受缺口**：①加密需把机制层 wal.py
    耦合进 vault 密钥面（且同笔正文的目的地 pending 是本清单在案的明文面，
    加密账不加密目的地=不对称防护）；②「psha+可重建引用」破坏窗口 A 零丢
    失语义（崩溃后效果未发生时账是唯一重建来源，引用无可指）；③明文账的
    信任域与 pending 候选面一致（同笔字节），随 pending 挂点批一并收口。
    另：**形态自证 assert_plain_target 在无钥根不生效**（密钥存在门控，
    vault.py:145 ——纯 plain 根零成本跳过盘面头读，Defender 首读税教训；
    test_vault TestAssertPlainTarget 两面钉住）——它是「根声明 plain 而
    盘面已密文」的二义炸响，不是无条件写防护，勿误读。

**接线状态（如实登记，2026-11-20 评审必改 3① 复核）**：本模块只落**原语**
（enable/status/restrictions/recover + 加解密挂点）。挂点引用面：store.py
（写读透明层）+ root.py（root.item 单文件读经 store.md_read、write_item 形
态自证 assert_plain_target——2026-11-20 评审必改 2/4④）+ cli.py（cmd_deposit
直写面的 assert_plain_target 形态自证，2026-11-20 评审必改 2——**非能力接
线**）+ tests。**对用户不可达的实质挡板**：serve.py/inject.py 零 vault 引
用、cli.py 无 `eco vault` 子命令（build_parser 无此分支，grep 实测）——
「引擎级隔离载体」的能力面对终端用户不可达，**CLI 接线（`eco vault
enable/status/recover`）随后续批**，下文密钥丢失警告文本只指向库内原语、
不引用尚不存在的 CLI 命令。

密钥文件（独立路径 0600）：`<root>/.eco/vault.key`，首行注释（丢失警告）
+ 一行 Fernet key（base64 urlsafe）。`init_key` 用 O_CREAT|O_EXCL 原子首建、
POSIX 下 0o600；已存在的密钥**绝不覆写**（覆写 = 旧密文当场全部不可解）。
密钥丢失 = vault 根 md 永久不可解（V3 永不物理删除下没有密钥托管的第二份
真相）——`status()`/`recover()` 显式报丢失警告，不静默。

recover 演练（库内原语；`eco vault recover` CLI 接线随后续批，蓝图风险表 7）：
逐 md 验证当前
密钥可解（丢失/换钥的检测面）+ 可选把「开 vault 前就在场的明文 md」收进
密文契约（`plaintext_fallback`）。`dry_run` 只盘点不写盘。

git 受限声明（蓝图 V7/㉘/㉙）：vault 下 git 功能受限显式声明
（`restrictions()`/`status()["git"]`）。技术依据不是策略偏好：Fernet token
带随机 IV，同一正文两次加密得到**不同密文**——vault 下每次 md 重写都是
整文件密文变更，行级 diff/blame/grep 在密文上逐字节不可解，git 能力降级为
「解密快照级 diff」。
"""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from . import paths

MODE_PLAIN = "plain"
MODE_VAULT = "vault"
MODES = (MODE_PLAIN, MODE_VAULT)

KEY_NAME = "vault.key"
# 密钥文件首行注释：丢失警告显式（蓝图风险表 7「丢失警告显式」的字面兑现）。
KEY_HEADER = ("# dsh-memory-eco vault key (Fernet)——此文件丢失 = vault 根全部"
              "密文 md 永久不可解。请离线备份一份；不要提交进任何仓库。\n")

# git 受限声明（vault 根唯一档；plain 根不受此约束）。allowed/degraded 是
# 语义声明不是 git 包装器——本模块不碰 git，声明供 ㉘/㉙ 的 git 接线批消费。
GIT_RESTRICTED = {
    "restricted": True,
    "reason": "vault 根真相源文件密文落盘且 Fernet 带随机 IV——每次重写都是"
              "整文件密文变更，行级 diff/blame/grep 在密文上逐字节不可解"
              "（蓝图 V7：vault 下 git 功能受限显式声明，降级为解密快照级 diff）",
    "allowed": ("add", "commit", "status", "log"),
    "degraded": ("diff", "blame", "grep -p", "checkout <历史>"),
    "snapshot_diff": "解密快照级 diff（先经 vault 解密再比对，recover/status 面）",
}


class VaultUnavailable(RuntimeError):
    """cryptography extra 缺席——vault 能力流显式关闭（V5 旗标语义，不假装等价）。

    与 VecUnavailable（similarity.py eco[vec] 档）同口味：错误消息指名缺的
    是哪个 extra。继承 RuntimeError 不是 OSError——调用方的 OSError 容错
    （load_detail 损坏清单/flush_md 缓冲重试）**不得**把它当 IO 抖动吞掉：
    无 crypto 还往 vault 根写 = 静默明文落盘，必须炸响（fail-closed）。"""


class VaultKeyError(OSError):
    """密钥面失败（密钥文件缺失/不可读/含密钥行）或解密失败（错误密钥/损坏
    密文）。继承 OSError：挂进 store 读路径时与「读不了」同一容错合同——
    load_detail 记损坏清单（H2 损坏必须可见）、iter_candidates 留哨兵、
    flush_md 缓冲重试，行为与盘满/权限同形（宁可留账重试，不静默丢/不静默
    明文）。"""


class VaultDataError(RuntimeError):
    """盘上载荷不是合法密文形态（gAAAA 前缀在场但 base64 解不开）——比
    VaultKeyError 更早暴露的载荷面损坏，与密钥对错无关。"""


class VaultModeDrift(RuntimeError):
    """盘面形态与 mode 单源漂移的自证炸响（2026-11-20 评审必改 4④）：写路径
    按明文落盘而盘上目标文件已是 gAAAA 密文形态。触源两类——mode_of 的
    fail-open（root.json 缺失/损坏/非法值 → plain，V5「mode 判定绝不抛」的
    代价）撞上已收编/已加密盘面；或未挂明文写面（如 root.write_item）在
    vault 根上重写既有密文文件。明文行拼上密文或明文覆盖密文都毁真相源。
    继承 RuntimeError 不是 OSError——写路径的 OSError 容错（flush_md 缓冲
    重试）**不得**把它当 IO 抖动吞掉：这是根声明与盘面的二义，必须炸响由
    人裁决（fail-closed），与 VaultUnavailable 同款纪律。"""


def assert_plain_target(root, f: Path) -> None:
    """明文写路径的形态自证（写前查盘面字节，**不依赖 root.json 可读**）：
    目标文件头 5 字节是 Fernet token 形态（gAAAA）→ VaultModeDrift 炸响。
    mode_of 的 fail-open 兜底由盘面字节本身提供（评审必改 4④：Windows 未
    实测、代码读证——盘面字节判定跨平台同形）。

    **密钥存在门控**：仅当根内存在 `.eco/vault.key`（密文只可能出自有过
    密钥的根）才做盘面头读；纯 plain 根（无密钥史）零成本跳过。理由是实
    测必须的：Windows Defender 对「新建后从未被读过」的文件开**读**句柄
    触发首读扫描（paths.sync_writes 注同款教训，~6ms/文件）——无门控的头
    读让 durable 写管线 5000 行实测 28497ms（基线 3248 的 8.8×），门控后
    plain 根写路径不付这笔税（bench 沙盒均为无钥 plain 根，守卫零成本）。
    根参数接受 Root 或任意路径（_root_path 同款口径——不能写 getattr 默认
    值形式，pii._root_path 注：getattr 的默认值先求值会炸 TypeError）。"""
    keyp = Path(getattr(root, "path", root)) / ".eco" / KEY_NAME
    if not keyp.exists():
        return
    p = Path(f)
    if not p.is_file():
        return
    with open(p, "rb") as fh:
        head = fh.read(5)
    if head == b"gAAAA":
        raise VaultModeDrift(
            "盘上 %s 已是 vault 密文形态（gAAAA）而本写路径按明文落盘"
            "（mode 判定 plain/fail-open 或未挂明文写面）——拒绝明文写，"
            "根声明与盘面二义须人工裁决（vault.assert_plain_target，"
            "fail-closed）" % p)


# ── cryptography extra 探测（V5：缺席=能力流关闭，顶层绝不 import crypto）──

def _fernet():
    """cryptography.fernet.Fernet 惰性取用。缺席 → VaultUnavailable（指名
    缺的是 cryptography extra，VecUnavailable 同款错误消息纪律）。"""
    try:
        from cryptography.fernet import Fernet   # cryptography extra（唯一档）
    except Exception as exc:     # noqa: BLE001 - ImportError 之外的加载失败同样=能力关闭
        raise VaultUnavailable(
            "cryptography extra 缺席（%s）——vault 档关闭（V5：能力流关闭，"
            "不假装等价；plain 根不受影响）" % type(exc).__name__) from exc
    return Fernet


# 缓存上界（2026-11-21 评审必改：双模块级缓存只进不出是慢泄漏——常驻进程
# （eco serve）多租户联邦下随租户数/换钥次数线性增长，规模上界以常量钉住）。
# FIFO 淘汰（dict 保持插入序，pop 最旧插入键）：Fernet 实例重建是纯构造
# （µs 级）、mode 条目重读是纯 stat——淘汰只付一次重建税，无正确性代价。
# 上界 64 远超多租户联邦的活跃密钥/根数（N_TENANTS=8 的 bench 档 ×3 富余），
# 真超界 = 键反复进出（轮换风暴），重建成本可忽略。
_CACHE_MAX_ENTRIES = 64


def _cache_put(cache: dict, key, value):
    """带上界的缓存写入（FIFO 淘汰最旧插入键），返回 value 便于原地接管。
    dict.get/set 各自单步原子（GIL），淘汰步同样单步——并发下最坏形态 =
    两线程同时淘汰各弹一个（少缓存一个条目，无正确性影响）。"""
    if len(cache) >= _CACHE_MAX_ENTRIES and key not in cache:
        cache.pop(next(iter(cache)), None)
    cache[key] = value
    return value


# Fernet 实例按密钥字节缓存（encrypt/decrypt 逐文件调用，Fernet(key) 每次
# 重解 base64+验签是纯重复；密钥轮换/换钥演练换 key 字节 → 缓存自动重建）。
# 进程内、无锁——**key→实例 的 dict**（M5-G4 评审必改：原「[key, inst] 双槽
# +clear/extend 两步」在多根并发下跨根竞态，实测 IndexError（他线程 clear 后
# 本线程读 [1]）+1974 次跨根用钥/10s）。dict 的 get/set 各自单步原子（GIL），
# 无 clear 步骤 → 读侧永远拿**本 key** 的实例：竞态最坏形态 = 两线程同时
# miss 各建一次同 key 实例（等价对象，谁赋值都一样），不存在跨 key 错配；
# 换钥由 _cache_put FIFO 上界淘汰（_CACHE_MAX_ENTRIES，慢泄漏口收口）。
_FERNET_CACHE: dict = {}


def _cipher(root) -> "object":
    """当前密钥对应的 Fernet 实例（缓存命中零构造）。extra 缺先于密钥缺失
    暴露——fail-closed 的顺序：先报能力关闭，再谈密钥。"""
    Fernet = _fernet()
    key = _load_key(root)
    inst = _FERNET_CACHE.get(key)
    if inst is None:
        inst = _cache_put(_FERNET_CACHE, key, Fernet(key))
    return inst


# ── 根模式（root.json mode 键单源；戳缓存同 pii._flag 口径）──────────────

# 键 = root.json 路径 → ((mtime_ns, size), 模式)。mode 在 iter_candidates/
# load_detail 的逐文件挂点上被反复询问，root.json 每文件重读+解析是纯重复
# （pii._flag 的同一热点形态、同一解法）：戳不变直接回缓存；文件缺失/新建/
# 改写戳必变，失效自动重读（eco.toml 启用 vault 时根模式随之翻转必须立刻
# 生效）。stamp=None（文件缺失）同样参与缓存（缺失=plain）。上界 FIFO 淘汰
# 同 _FERNET_CACHE（_cache_put，_CACHE_MAX_ENTRIES——多租户联邦慢泄漏口）。
_MODE_CACHE: dict[str, tuple[tuple[int, int] | None, str]] = {}


def mode_of(root) -> str:
    """数据根的根模式（root.json `mode` 键，单源）。缺失/损坏/非法值 →
    plain（fail-open 到明文口径：mode 判定绝不抛，vault 能力面另有各自的
    fail-closed）。"""
    mp = Path(getattr(root, "path", root)) / ".eco" / "root.json"
    try:
        st = mp.stat()
        stamp: tuple[int, int] | None = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp = None
    key = str(mp)
    cached = _MODE_CACHE.get(key)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    try:
        meta = json.loads(paths.read_text(mp) or "{}")
    except (ValueError, TypeError):
        meta = {}
    m = str(meta.get("mode") or MODE_PLAIN)
    if m not in MODES:
        m = MODE_PLAIN
    _cache_put(_MODE_CACHE, key, (stamp, m))
    return m


def engaged(root) -> bool:
    """该根当前是否 vault 模式（store 写读挂点的唯一判定口径）。"""
    return mode_of(root) == MODE_VAULT


def _meta(root) -> dict:
    """root.json 原样载荷（enable 读写用；损坏 → {}——损坏根的启停处置归
    root.open 自证与启动校验器，这里不越界裁决）。"""
    mp = Path(getattr(root, "path", root)) / ".eco" / "root.json"
    try:
        return json.loads(paths.read_text(mp) or "{}")
    except (ValueError, TypeError):
        return {}


# ── 密钥文件（独立路径 0600；已存在绝不覆写）─────────────────────────────

def key_path(root) -> Path:
    """密钥文件路径：`<root>/.eco/vault.key`（与 root.json 同在 .eco 下，
    但**独立于 root.json**——备份/克隆根时漏带它 = 密钥丢失，这正是独立
    路径的意义，备份工具必须显式处理）。root 接受 Root 或任意路径。"""
    return Path(getattr(root, "path", root)) / ".eco" / KEY_NAME


def key_mode(root) -> int | None:
    """密钥文件当前权限位（stat.S_IMODE）；不存在/读不了 → None。"""
    try:
        return stat.S_IMODE(key_path(root).stat().st_mode)
    except OSError:
        return None


def set_key_mode(root) -> int | None:
    """把既有密钥文件权限收紧到 0o600（幂等）。返回收紧后的权限位；文件
    缺失/chmod 失败 → None（Windows 上 chmod 只有只读位语义，权限断言在
    POSIX 口径——tests/test_vault.py R4 分平台钉住）。"""
    kp = key_path(root)
    if not kp.exists():
        return None
    try:
        os.chmod(kp, 0o600)
        return stat.S_IMODE(kp.stat().st_mode)
    except OSError:
        return None


def init_key(root) -> Path:
    """首建密钥文件（幂等）：已存在**原样返回不覆写**（覆写 = 旧密文当场
    全部不可解，绝不）。新建走 O_CREAT|O_EXCL（并发首建恰一者胜出）+ 0o600
    权限位一步到位（先 0600 后写内容，不留宽权限窗口）。cryptography 缺席
    → VaultUnavailable，密钥文件不落半截。"""
    kp = key_path(root)
    kp.parent.mkdir(parents=True, exist_ok=True)
    if kp.exists():
        return kp
    key = _fernet().generate_key()
    payload = KEY_HEADER.encode("utf-8") + key + b"\n"
    try:
        fd = os.open(str(kp), os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        # 并发首建败者（2026-11-20 评审必改 4②）：exists() 探测与 O_EXCL 之间
        # 的窗口被胜者抢建——幂等原样返回，绝不覆写（覆写 = 旧密文当场全部
        # 不可解；本函数自设纪律）。
        return kp
    try:
        written = 0
        while written < len(payload):     # 短写续写（append_line 同款纪律）
            n = os.write(fd, payload[written:])
            if n <= 0:
                raise OSError("vault.init_key: write returned %r" % (n,))
            written += n
        # 逐字节 fsync（2026-11-19 评审必改 4）：裸 os.write 只进页缓存——
        # enable 的次序纪律「密钥先落地再翻 mode」若无此屏障，断电可落成
        # root.json(mode=vault) 已持久而密钥文件半截/缺席的「无钥 vault 态」
        # （docstring 明言不存在的窗口当时只是主张）。密钥文件一次性生成，
        # fsync 一次的成本可忽略，不走 _PENDING_FSYNC 合批。
        os.fsync(fd)
    finally:
        os.close(fd)
    return kp


def _load_key(root, required: bool = True) -> bytes:
    """密钥文件 → key 字节（剥注释行）。缺失且 required → VaultKeyError
    （丢失警告显式，消息带路径与 recover 指引）。"""
    kp = key_path(root)
    try:
        raw = kp.read_bytes()
    except FileNotFoundError:
        if required:
            raise VaultKeyError(
                "密钥文件不存在：%s（vault 根密钥丢失——密文 md 将不可解；"
                "恢复靠离线备份，或用 vault.recover 原语演练确认损失面）" % kp
            ) from None
        return b""
    except OSError as exc:
        raise VaultKeyError("密钥文件读不了：%s" % str(exc)[:120]) from exc
    for line in raw.splitlines():
        s = line.strip()
        if s and not s.startswith(b"#"):
            return s
    raise VaultKeyError("密钥文件不含密钥行（只有注释/空行）：%s" % kp)


# ── 加解密原语（挂点的底层；调用方是 store 写读路径）────────────────────

def encrypt(root, text: str) -> str:
    """明文 → Fernet token（ascii）。extra 缺席 → VaultUnavailable；
    密钥缺失 → VaultKeyError（写路径 fail-closed：无钥不造密文）。"""
    return _cipher(root).encrypt(text.encode("utf-8")).decode("ascii")


def decrypt(root, token_text: str) -> str:
    """Fernet token → 明文。错误密钥/密文损坏 → VaultKeyError（挂进 store
    读路径 = 「读不了」同一合同）；token 形态坏（base64 解不开）→
    VaultDataError。"""
    token = (token_text or "").strip()
    if not token.startswith("gAAAA"):
        raise VaultDataError("盘上载荷不是 Fernet token 形态（%r…）"
                             % token[:12])
    try:
        return _cipher(root).decrypt(token.encode("ascii")).decode("utf-8")
    except VaultDataError:
        raise
    except VaultUnavailable:
        raise   # 能力面失败不裹密钥面（no-extra 的 fail-closed 语义不漂移）
    except VaultKeyError:
        raise   # 密钥面失败原样透传（含 _load_key 的丢失警告文本——风险表 7
                # 「丢失警告显式」在门① 复检 damaged 行上同样可见，不裹掉）
    except Exception as exc:     # noqa: BLE001 - InvalidToken/BadData 归一成密钥面失败
        raise VaultKeyError(
            "解密失败（密钥不对或密文损坏）：%s" % type(exc).__name__) from exc


# ── store 写读路径挂点用的读写原语（透明层）─────────────────────────────

def write_text(root, path: Path, text: str) -> None:
    """vault 根 md 写：Fernet token 落盘（write_atomic 原子写语义不变——
    读者只见完整旧密文或完整新密文，fsync 合批照走）。extra 缺席 →
    VaultUnavailable 炸响（fail-closed：绝不静默明文落盘）；密钥缺失 →
    VaultKeyError（OSError 家族，挂点调用方按 IO 失败缓冲重试）。"""
    paths.write_atomic(Path(path), encrypt(root, text) + "\n")


def read_md(root, path: Path, strict: bool = False) -> str:
    """vault 根 md 读：盘上密文 → 明文（对调用方透明）。挂点契约（store
    各挂点先经 engaged 判定才进来，本函数不再判 mode——判定成本归调用方
    一次付）：
      · 非密文形态（gAAAA 前缀不在场）→ 原文返回——「开 vault 前就在场的
        明文」与 recover fallback 前的过渡态不是损坏，原样放行（收编走
        recover plaintext_fallback）；
      · 解密失败（错误密钥/损坏密文）→ strict 抛 VaultKeyError（OSError
        家族——load_detail 记损坏清单、iter_candidates 留哨兵、flush_md
        缓冲重试）；非 strict 返回 ""（与 paths.read_text 同口径）；
      · 载荷形态坏（gAAAA 但解不开 base64）→ 同上按 OSError 归口。
    """
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError:
        if strict:
            raise
        return ""
    if not raw.lstrip().startswith(b"gAAAA"):
        return raw.decode("utf-8", "replace")
    try:
        return decrypt(root, raw.decode("utf-8", "replace"))
    except (VaultKeyError, VaultDataError) as exc:
        if strict:
            raise VaultKeyError("vault: %s" % exc) from exc
        return ""


# ── vault 根 md「读-改-写」窗口的跨进程互斥（2026-11-19 评审必改 1）────────
#
# Fernet 是整块密码：vault 根的候选 md 追加无法像 plain 根那样靠 O_APPEND
# （+ Windows 追加锁，paths.append_line/_append_lock）的「单写者字节追加」
# 保并发不丢行，只能整文件读-改-写重写（store._md_append vault 分支）。读与
# 写之间没有任何原子性——两进程并发 flush 各自读到同一底文、各自重写，后写
# 整个覆盖先写 → **永久丢行**（评审三视角实测：4 进程×20 条剩 40/80、
# 6 进程×10 条得 10/60，plain 对照全量在）。plain 根被
# test_concurrent_deposit_no_loss 钉住的并发不丢行契约，vault 根由根级旁路
# 锁文件 `<root>/.eco/md.lock` 把整个读-改-写窗口串起来兑现（paths.
# _append_lock 同款字节锁纪律：锁 fd 与写 fd 分开、建议锁、拿不到锁不静默
# 而是超时抛 OSError 让调用方 fail-loud）：
#   · **POSIX 也要锁**——plain 的 O_APPEND 在 POSIX 上原子所以不用锁；这里
#     的读-改-写在任何平台都不原子；
#   · 锁文件是纯协调物（空文件、可安全删除、不在 memories 树内）——V3 红线
#     的字节扫描（memories/ 文件集）与 keyring 的全根钥材料扫描不受影响；
#   · 调用面：store._md_append（flush_md / replay_pending 的唯一 md 追加写
#     点）与 recover 的 plaintext fallback 重写。单独的 write_text 整文件
#     原子写不需要本锁——锁只保护「读后写」的复合窗口。

_MD_LOCK_NAME = "md.lock"
_LOCK_TIMEOUT = 30.0   # 与 paths._append_lock / sqlite busy_timeout 同量级


class _MdWriteLock:
    """根级建议锁（跨平台；paths._append_lock 的全平台版）。手写上下文类
    （同款纪律）：拿锁失败抛 OSError 前也要关 fd；unlock 失败不掩盖原异常。"""

    def __init__(self, lock_path: Path):
        self.path = lock_path
        self.fd = None
        self.got = False

    def __enter__(self):
        import time as _time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = self.fd = os.open(str(self.path), os.O_RDWR | os.O_CREAT |
                               getattr(os, "O_BINARY", 0), 0o644)
        try:
            deadline = _time.monotonic() + _LOCK_TIMEOUT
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
                        # 拿不到锁不能静默继续（那就会丢数据）：抛 OSError 让
                        # flush_md 按写失败整批留缓冲重试（不静默丢）。
                        raise OSError(
                            "vault: %ds 内拿不到根级 md 写锁 %s" %
                            (int(_LOCK_TIMEOUT), self.path))
                    _time.sleep(0.002)
        except BaseException:
            os.close(fd)
            self.fd = None
            raise
        return None

    def __exit__(self, *exc):
        if self.fd is None:
            return False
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
        return False


def md_write_lock(root):
    """vault 根 md 读-改-写窗口的跨进程互斥（机制与调用面见上方注释块）。
    返回上下文管理器；root 接受 Root 或任意路径。plain 根不走本锁
    （O_APPEND 单写者语义不变）。"""
    return _MdWriteLock(
        Path(getattr(root, "path", root)) / ".eco" / _MD_LOCK_NAME)


# ── 未挂 vault 挂点的明文写读面（recover fallback 的排除面甄别）────────
#
# 模块头「未挂」清单的具体文件形态（2026-11-19 评审必改 2②）：这些面的读写
# 仍直连 paths 层明文（不经 store 解密挂点）——plaintext_fallback 把它们收编
# 成密文 = 当场破坏该面（实测复现：手写 MEMORY.md → enable → recover 收编
# rewritten=1 → l1_resident 把 Fernet token 注入 L1 常驻段、门③ 候选索引
# parse_frontmatter 读到密文、pending 追加写把明文行拼上 token）。fallback
# 对这些面**报 errors 行拒绝收编**（评审给的两种处置取报错档：如实可见、
# 不静默漏收；挂点批收口后它们才进密文契约）。detail/ 不在排除面——它的
# **读面**已全挂（store.load_detail 批量读 + root.item 单文件读经
# store.md_read，2026-11-20 评审必改 2：单文件读直连曾是同族正确性洞——
# cmd_load/门④ merge 会把收编后的 fm+gAAAA token 当正文），收编对读面消费
# 点无害且正是「开 vault 前在场明文」的收编主体。**写面限定（2026-11-20
# 评审必改 3②）**：收编后经 root.write_item（未挂明文写面）重写已收编条目
# 会 VaultModeDrift fail-loud 拒绝——门④ merge/supersede/decay 的改写路径
# 在写挂点批收口前被锁死，这是形态自证的正确行为（明文覆盖密文 = 毁真相源）
# 而非回归，test_write_item_refuses_ciphertext_target 已钉；后果同步进
# recover docstring。

_UNHOOKED_FACES = (
    # (子树/文件, 面名——errors 行 why 用)
    ("MEMORY.md", "L1 常驻面（gates 直写重写 + l1_resident 直读，均不经解密挂点）"),
    ("USER.md", "L1 常驻面（gates 直写重写 + l1_resident 直读，均不经解密挂点）"),
    ("user_candidates", "user_candidates（门③ 候选索引直读直写）"),
    ("pending", "pending 投递面（eco deposit append_line 直写）"),
    ("quarantine", "quarantine 门① 冲突副本面（gates.quarantine_copy 直写）"),
)
# 登记清单只覆盖 mem 树内形态（_unhooked_face 按 mem/<sub> 匹配；recover 的
# 收编扫描也是 mem.rglob("*.md")）——**.eco 协调区的明文面不在其列也不在其
# 语义内**：WAL 意图账（.eco/wal/log.jsonl，payload 含候选行正文）是已登记
# 的明文协调账（模块 docstring「未挂（.eco 协调区）」段，2026-11-21 评审
# 必改三选一之③），随 pending 挂点批一并收口，不进收编扫描。


def _unhooked_face(f: Path, mem: Path) -> str | None:
    """明文文件 → 所属未挂面名（None = 挂点面/收编对象）。f 在 mem 树内。"""
    for sub, name in _UNHOOKED_FACES:
        p = mem / sub
        if f == p or p in f.parents:
            return name
    return None


# ── 启停 / 状态 / recover 演练 ─────────────────────────────────────────

def enable(root) -> dict:
    """把根切到 vault 模式（opt-in；plain 根零影响）。次序纪律：**密钥先
    落地（幂等首建 0600）再翻 mode**——不存在「mode=vault 而无密钥」的
    窗口。cryptography 缺席 → VaultUnavailable，mode 不翻半截（fail-closed：
    先确认能力，再动真相源声明）。根未初始化（root.json 缺席）拒绝启用。
    **拒启根拒绝翻转**（M5-G4 评审必改）：启动校验器四类损毁的根与 Root.open
    拒启同源同判（validate_startup 单源）——损毁的授权配置下给真相源翻密文
    声明 = 给拒启根续命，密钥文件也不许先落（放在 init_key 之前）。
    返回 {ok, key, mode, git, already?}。"""
    _fernet()   # 先探能力（缺席 → 炸在 mode 翻转之前）
    p = Path(getattr(root, "path", root))
    mp = p / ".eco" / "root.json"
    if not mp.is_file():
        raise VaultUnavailable("根未初始化（root.json 缺席）——先 eco init "
                               "再启用 vault")
    from . import root as rootmod   # 惰性（仓库惯例）：SCHEMA_VERSION+启动校验器
    meta = _meta(p)
    if meta.get("schema_version") != rootmod.SCHEMA_VERSION:
        raise VaultUnavailable("root.json schema 不匹配（%r）——拒绝启用 vault"
                               % (meta.get("schema_version"),))
    # 拒启门：手植 probe.meta（Root 构造不写盘）让类 4 交叉自证也受检——
    # 拒启明细整列进消息（修复通道 = 手改回合法形态，与 Root.open 同口径）。
    probe = rootmod.Root(p)
    probe.meta = meta
    damage = rootmod.validate_startup(probe)
    if damage:
        raise VaultUnavailable(
            "根启动校验拒启（%s）——拒绝启用 vault（fail-closed）"
            % "; ".join("%s:%s" % (d["file"], d["why"]) for d in damage))
    kp = init_key(root)   # 密钥先落地（幂等），mode 后翻——无钥窗口不存在
    if meta.get("mode") == MODE_VAULT:   # 幂等：已启用不重写 root.json/密钥
        return {"ok": True, "key": str(kp), "mode": MODE_VAULT,
                "git": dict(GIT_RESTRICTED), "already": True}
    meta["mode"] = MODE_VAULT
    paths.write_atomic(mp, json.dumps(meta, ensure_ascii=False, indent=2))
    _MODE_CACHE.pop(str(mp), None)   # 戳缓存失效（本进程立即感知翻转）
    return {"ok": True, "key": str(kp), "mode": MODE_VAULT,
            "git": dict(GIT_RESTRICTED)}


def restrictions() -> dict:
    """git 受限声明（vault 根唯一档；蓝图 V7「vault 下 git 功能受限显式
    声明」的机器可读面，㉘/㉙ 的 git 接线批消费）。返回副本——调用方改它
    不污染声明单源。"""
    return dict(GIT_RESTRICTED)


def status(root) -> dict:
    """vault 状态快照（health/GUI 面的取数原语）：模式、extra 可用性、密钥
    文件形态（存在/大小/权限位）、丢失警告、git 受限声明（vault 模式才附）。
    不抛——任何失败形态落进字段（丢失警告显式，蓝图风险表 7）。"""
    p = Path(getattr(root, "path", root))
    m = mode_of(p)
    try:
        _fernet()
        extra, reason = True, ""
    except VaultUnavailable as exc:
        extra, reason = False, str(exc)
    kp = key_path(p)
    try:
        st = kp.stat()
        key = {"exists": True, "path": str(kp), "bytes": st.st_size,
               "mode": oct(stat.S_IMODE(st.st_mode))}
    except OSError:
        key = {"exists": False, "path": str(kp)}
    out = {"mode": m, "engaged": m == MODE_VAULT,
           "cryptography_extra": extra, "reason": reason,
           "key": key, "git": restrictions() if m == MODE_VAULT else None}
    if m == MODE_VAULT and (not extra or not key["exists"]):
        out["warning"] = ("cryptography extra 缺席——vault 能力关闭，写读挂点"
                          "将 fail-closed" if not extra else
                          "密钥文件缺失——vault 根密文 md 不可解（丢失警告："
                          "恢复靠离线备份；vault.recover 原语可演练盘点损失"
                          "面，CLI 接线随后续批）")
    return out


def recover(root, plaintext_fallback: bool = False,
            dry_run: bool = False) -> dict:
    """recover 演练（蓝图风险表 7「recover 演练」+ ⑯ 验收「recover 演练」）：
    遍历 `<root>/memories` 树全部 md——

      · 密文形态：验证当前密钥可解（丢失/换钥的**检测面**：每条报
        decrypted_ok 或 errors 行——损失面如实枚举，不静默）；
      · 明文形态（开 vault 前就在场的旧 md / 未挂点面写入的明文）：仅当
        `plaintext_fallback=True` 时收编进密文契约（write_text 重写）；
        dry_run 只盘点不写盘。**未挂 vault 挂点的明文面不收编**（MEMORY.md/
        USER.md/user_candidates/pending/quarantine——2026-11-19 评审必改 2②，
        面清单与破坏机理见 _UNHOOKED_FACES 注）：fallback 请求下逐文件报
        errors 行拒绝收编（报错档而非静默排除——缺口如实可见），挂点批收口
        后入密文契约；默认演练（不带 fallback）照常只计 plaintext 盘点。
        **收编后的写回后果（2026-11-20 评审必改 3②，如实可见）**：detail/ 收
        编只覆盖读面（store.load_detail / root.item 已挂）；写面（root.
        write_item，未挂）此后重写已收编条目会 VaultModeDrift fail-loud
        拒绝——门④ merge/supersede/decay 的改写路径在写挂点批收口前锁死。
        这是形态自证的正确行为（明文覆盖密文 = 毁真相源，机理与面清单见
        _UNHOOKED_FACES 注），不是回归；解锁路径 = 写挂点批把 root.
        write_item 挂进 store.md_write。

    extra 缺席 → VaultUnavailable（演练无从做起，fail-closed 不假装）；
    密钥缺失 → errors 行（演练的职责正是报这个）。返回 {mode, scanned,
    decrypted_ok, plaintext, rewritten, errors, ok}；ok = errors 为空。
    幂等：第二遍 decrypted_ok 全量、rewritten=0（fallback 收编后文件已是
    密文形态，走 decrypted_ok 分支）。

    排除面（2026-11-19 评审必改 2）：`memories/vault/` 子树是 keyring 的
    per-item 密文载体（fm 包裹 + gAAAA body，keyring.seal 产物）——**不是**
    「开 vault 前在场的明文」，不扫描不计数更不收编：fallback 收编会把整个
    载体文件（fm 连 token）当明文再加密成裸 token，fm 结构当场丢失，
    keyring.open_item 从此永久 decrypt-failed（评审实测复现）。防御纵深：
    子树外的同形态文件（fm 包裹 + gAAAA body）也跳过收编并如实报 errors 行。
    收编前严格 UTF-8 校验：decode("replace") 会把非 UTF-8 字节永久替换成
    U+FFFD 再加密——毁字节不可逆，非 UTF-8 明文拒绝收编、报 errors 行。
    fallback 重写持有根级写锁（与 _md_append 的读-改-写窗口互斥，见
    md_write_lock 注释块）。
    """
    p = Path(getattr(root, "path", root))
    out = {"mode": mode_of(p), "scanned": 0, "decrypted_ok": 0,
           "plaintext": 0, "rewritten": 0, "errors": [], "ok": False}
    if out["mode"] != MODE_VAULT:
        out["errors"].append("not-vault-root")
        return out
    _fernet()   # extra 缺席 → VaultUnavailable 炸响（演练不假装等价）
    try:
        _load_key(root)   # 密钥缺失 → errors 行（演练职责：报丢失警告）
    except VaultKeyError as exc:
        out["errors"].append(str(exc)[:200])
        return out
    mem = p / "memories"
    vault_sub = mem / "vault"   # keyring per-item 载体子树（排除面，见 docstring）
    from . import store    # 惰性（仓库惯例）：形态甄别用 parse_frontmatter
    for f in sorted(mem.rglob("*.md")) if mem.is_dir() else []:
        if vault_sub in f.parents:
            continue   # 不扫描不计数不收编（校验归 keyring 面，不归本演练）
        out["scanned"] += 1
        try:
            raw = f.read_bytes()
        except OSError as exc:
            out["errors"].append({"file": f.name,
                                  "why": "读不了：%s" % str(exc)[:80]})
            continue
        if not raw.lstrip().startswith(b"gAAAA"):
            # 形态甄别（评审必改 2 防御纵深）：fm 包裹 + gAAAA body = keyring
            # 载体被挪出了 memories/vault/（不该出现的形态）——报 errors 行，
            # 绝不收编（收编 = fm 结构丢失，见 docstring）。
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = None
            if text is not None and text.lstrip().startswith("---"):
                fm, body = store.parse_frontmatter(text)
                if str(body or "").lstrip().startswith("gAAAA"):
                    out["errors"].append({
                        "file": f.name,
                        "why": "keyring per-item 载体形态（fm+gAAAA body）"
                               "混入 recover 扫描——不收编，校验走 keyring 面"})
                    continue
            out["plaintext"] += 1
            if plaintext_fallback and not dry_run:
                # 未挂 vault 挂点的明文面拒绝收编（评审必改 2②，排除面甄别见
                # _UNHOOKED_FACES 注）：明文计数保留（盘面盘点口径），收编拒绝
                # 报 errors 行如实可见。
                face = _unhooked_face(f, mem)
                if face is not None:
                    out["errors"].append({
                        "file": f.name,
                        "why": "未挂 vault 挂点的明文面（%s）——拒绝收编"
                               "（收编=密文写进直读明文的面，当场破坏该面）" % face})
                    continue
                # 写前复扫（2026-11-20 评审必改 4①）：逐文件 read_bytes 原在
                # 锁外——读后写窗口内并发 _md_append 刚追加的行会被本次收编
                # 的整文件重写覆盖丢失（与 md_write_lock 注释块的锁承诺不符）。
                # 复扫与重写同持一把根级锁，窗口闭合；复扫发现已变密文形态
                # （并发改写）→ errors 行本轮不收编，宁停不覆盖。
                try:
                    with md_write_lock(root):   # 与 _md_append 窗口互斥
                        fresh = f.read_bytes()
                        if fresh.lstrip().startswith(b"gAAAA"):
                            out["errors"].append({
                                "file": f.name,
                                "why": "写前复扫发现已变密文形态（并发改写）"
                                       "——本轮不收编，重跑收敛"})
                            continue
                        # 严格 UTF-8 校验（评审必改 2）：非 UTF-8 明文拒绝收编
                        # ——decode("replace") 再加密 = 毁字节不可逆（以复扫
                        # 字节为准，不用锁外的陈旧读）。
                        plain = fresh.decode("utf-8")
                        write_text(root, f, plain)
                except UnicodeDecodeError as exc:
                    out["errors"].append({
                        "file": f.name,
                        "why": "非 UTF-8 明文，拒绝收编（replace 会永久毁"
                               "字节）:%s" % str(exc)[:80]})
                    continue
                except OSError as exc:
                    out["errors"].append({"file": f.name,
                                          "why": str(exc)[:120]})
                    continue
                out["rewritten"] += 1
            continue
        try:
            decrypt(root, raw.decode("utf-8", "replace"))
        except (VaultKeyError, VaultDataError) as exc:
            out["errors"].append({"file": f.name, "why": str(exc)[:160]})
            continue
        out["decrypted_ok"] += 1   # 密钥可解 = 损失面之外（drill 的正样本）
    out["ok"] = not out["errors"]
    return out
