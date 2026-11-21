"""paths —— 数据根解析与 IO 基础设施（stdlib only）。

**这是 v3.2.0 修掉的头号结构缺陷**：旧 `config.py:14` 在 **import 期**把根钉死
（`_HERMES = _P3.parent`），20+ 处 `HERMES = hermes_root()` 固化，运行期再设环境变量无效
（`eco_health_check.py:957` 自陈）。本模块改为**函数式** `resolve_root()`：每次调用
现算，因此运行期可切（B1）。

解析优先级（顺序即契约）：
  1. 显式参数（`--root` / 调用方传入）
  2. 环境变量 `MEMORY_ECOLOGY_ROOT`（**进程级**，不是用户级/全局——红线不碰全局）
  3. 显式配置文件 `~/.dsh/memory-eco-root`（一行路径；给"想固定但不想设 env"的人）
  4. 布局派生：dsh 默认位置
       Windows: %LOCALAPPDATA%/dsh/memory-eco
       POSIX:   ~/.local/share/dsh/memory-eco

**红线**：本包任何地方都不得写入用户级/全局环境变量（`setx` / `[Environment]::SetEnvironmentVariable`）。
根的选择只能来自上面四条，且写前要过 `Root` 自证。
"""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

ENV_ROOT = "MEMORY_ECOLOGY_ROOT"
# 可选覆盖点（与本包自身无关的宿主概念一律不引用）
ENV_CONFIG = "MEMORY_ECOLOGY_CONFIG"


# ── 时间 ──────────────────────────────────────────────────────────────

# now() 的整秒 memo（v3.4.2 热点 ledger_log_pragma_per_row 二轮）：账本落账
# 逐行取时间戳——门① 每候选 1-2 行 gate_log、门④ 每条目一行，500 候选一轮
# ≈500+ 次 datetime.now()+isoformat（实测 ~0.9µs/次）。秒精度口径下同一秒的
# 串本就相同，按 time.time() 整秒命中即复用缓存串；整秒键跨界必然重算，
# time.time 与 datetime.now 同源系统时钟。**如实记一处口径余量**：整秒键跨界
# 时先取 time.time()（得整秒 t）、后调 datetime.now()，交界处可能已跨进 t+1
# ——缓存串可比真实时刻**领先约 1 秒**；单调性不变（同源时钟下串不回跳），
# 账本排序/水位/天数等只依赖单调与同源的口径不受影响。单条 memo 无界增长
# 问题不存在；GIL 下列表赋值原子，最坏重复算。
_NOW_MEMO = ["", -1]   # [本地秒串, 对应 time.time() 整秒]


def now() -> str:
    """本地时间 ISO 串（秒精度）。全包统一口径，便于账本排序。"""
    # datetime 惰性 import（v3.4.2 热点）：l1/circles/route 等不落账的快路径
    # 不付这 ~1.5ms；要时间戳的命令在首次调用时加载（sys.modules 缓存）。
    t = int(time.time())
    if _NOW_MEMO[1] == t:
        return _NOW_MEMO[0]
    from datetime import datetime
    s = datetime.now().isoformat(timespec="seconds")
    _NOW_MEMO[0] = s
    _NOW_MEMO[1] = t
    return s


def today() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d")


def stamp() -> str:
    """备份文件名用时间戳（与既有 `.bak-配额前-YYYYMMDD-HHMMSS` 同口径）。"""
    from datetime import datetime
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def stamp_ms() -> str:
    """毫秒级时间戳 + 进程号。

    **为什么需要**：秒级时间戳在"同一秒内连写两次"时会生成**同名备份**，后者覆盖前者
    —— 备份看起来做了，实际只剩一份（这正是"备份绝不删除"这条纪律的反面：不是有人删，
    是从来只有一份）。旧项目门③的备份名带毫秒，这里沿用并再加 pid 兜底。
    """
    from datetime import datetime
    now = datetime.now()
    return now.strftime("%Y%m%d-%H%M%S-") + "%03d-%d" % (now.microsecond // 1000, os.getpid())



# parse_ts 结果缓存（v3.4.2 热点 catalog_payload_parse_ts_per_row）。解析是
# 纯函数（结果只取决于输入串），datetime 不可变、共享同一对象安全；而
# catalog_payload 每圈重建一遍（circles/materialize），行数×圈数重复解析
# 同一批时间串（8 圈×300 行 ≈ 2400 次/命令，不同串 ≤300 个）。None（垃圾
# 串）也缓存：最坏形态要 4 次 strptime 全抛 ValueError 才判失败，比命中
# 首格式更贵。上限 4096：时间串基数 ≈ detail 条数（数百），设防长驻进程
# 无界增长；超限整体清空（旧串不会因此回潮成热点，清空代价可摊销）。
# 线程安全同 _PENDING_FSYNC 的口径：GIL 下 dict 读写原子，最坏是重复算一次。
_TS_MEMO: dict = {}
_TS_MEMO_LIMIT = 4096
_TS_MISS = object()   # 区分"未缓存"与"缓存了 None"


def parse_ts(value: str) -> datetime | None:
    """宽松时间解析：只认 `YYYY-MM-DD`（含可选 T/空格 + 时分秒）。失败返回 None，绝不抛。

    按**原始入参**字符串 memoize（见上方 _TS_MEMO）：命中路径连 strip/replace
    归一都跳过，只剩一次 dict 查。非 str 入参（契约容忍任意对象）走全量
    解析、不入缓存——dict 查不可哈希键会 TypeError，躲开而不是吞掉。
    """
    from datetime import datetime
    if not value:
        return None
    if type(value) is str:
        hit = _TS_MEMO.get(value, _TS_MISS)
        if hit is not _TS_MISS:
            return hit
    s = str(value).strip().replace("T", " ").replace("/", "-")
    result = None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                "%Y-%m-%d %H:%M:%S.%f"):
        try:
            result = datetime.strptime(s[:26] if fmt.endswith("%f") else s[:19], fmt)
            break
        except ValueError:
            continue
    if type(value) is str:
        if len(_TS_MEMO) >= _TS_MEMO_LIMIT:
            _TS_MEMO.clear()
        _TS_MEMO[value] = result
    return result


def days_between(older: str, newer: str | None = None) -> float | None:
    """(newer - older) 的天数；任一解析失败返回 None（调用方据此跳过，而不是当成 0）。"""
    from datetime import datetime
    a = parse_ts(older)
    b = parse_ts(newer) if newer else datetime.now()
    if a is None or b is None:
        return None
    return (b - a).total_seconds() / 86400.0


# ── 指纹与归一 ────────────────────────────────────────────────────────

def fingerprint(*parts: str) -> str:
    """内容指纹（sha1 over NUL-separated parts）。同一内容不同排版视为同一条。"""
    # 惰性 import（v3.4.2 热点 cli_startup_import_chain）：_hashlib 是 C 扩展，
    # import ~5ms，而 fingerprint 只在门①/账本落账/候选指纹/L1 分节哈希这条
    # 写路径与 l1 读路径上被调——version/deposit/route/charter 等快路径不付这笔。
    import hashlib
    h = hashlib.sha1()
    for p in parts:
        h.update(str(p).encode("utf-8", "replace"))
        h.update(b"\x00")
    return h.hexdigest()


# 归一正则**模块级预编译**（v3.4.2 热点）：norm_key/norm_text 在 detail 前缀、
# 同源判定、门②去重、物化视图里逐条目调用，字符串模式每次 re.sub 都要过
# re 模块的模式缓存查表，预编译后直接走已编译对象的 C 层 sub。
# `import re` 提到顶层不给启动链加重量：cli/store/retrieve/root/gates/packs
# 本来就都顶层 import re（cli 还经 argparse 间接加载），importtime 实测 re
# 在 paths 之前已在 sys.modules——只有"单独 import paths"这一种路径才付一次。
_WS_RE = re.compile(r"\s+")
_KEY_RE = re.compile(r"[\s\W_]+")
# 控制字符（含 ESC ANSI 转义、\x02 等不可见字符、C1 段 U+0080–U+009F）：
# **保留 \t 与 \n**（\r 在 \x0b-\x1f 段内、不保留同折，见 strip_ctrl 注）——正文是
# 合法多行文本，把换行折掉会把多段记忆拍成一行。这是与 inject.charter_text
# （法则单行契约，连 \n 一起折，漏洞扫描低#8 先修）同漏洞类、不同档位的清洗；
# \s 折不掉它们（\x00-\x08/\x1b/\x7f 不是空白；\x85 虽是 \s 空白但与 C1 同批
# 收录、口径统一），norm_text 挡不住，必须单列。C1 段是 8-bit 形态的同类威胁：
# \x9b/\x9d 是单字符 CSI/OSC（不需要 ESC 引导即可混淆 wire 面）、\x85 是 NEL，
# deposit 来源（模型输出/外部投喂）经 8-bit 形态同样能夹带转义序列（评审
# security 视角必改）。U+202E(bidi)/U+200B(零宽) 等**格式字符不在列**——
# 不属控制字符段，本批口径只收 C1，要清另立口径（如实写明边界）。
_CTRL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x80-\x9f]+")


def strip_ctrl(text: str) -> str:
    r"""控制字符/ANSI 转义清洗：\x00-\x08/\x0b-\x1f/\x7f/C1 段 \x80-\x9f
    （U+0080–U+009F，含单字符 CSI/OSC 与 NEL）逐段折叠为单个空格，
    保留 \t 与 \n（见 _CTRL_RE 注）；\r（\x0d，落在 \x0b-\x1f 段）**同折**——
    Windows 编辑过的 CRLF detail 正文经 read_text（newline="" 原样带 \r）清洗后
    行尾多出一个空格、chars 每行 +1（语义无害、fp 口径不受影响；仓库自写
    LF-only，现行链路不触发）。正文链路（load_detail / cmd_load /
    inject.derive_tier）的统一清洗口径——deposit 侧 norm_text 不杀这些字符，
    不在读取/组装面折掉，它们就一路漏进注入 wire 文本（M1-G3 评审必改）。"""
    return _CTRL_RE.sub(" ", (text or ""))


def norm_text(text: str) -> str:
    """空白归一（折叠连续空白）。指纹与检索共用同一口径。"""
    return _WS_RE.sub(" ", (text or "").strip())


def norm_key(text: str) -> str:
    """规范化键：去空白/标点/下划线（同源判定的口径，与旧 lib.fs.norm 对齐）。"""
    return _KEY_RE.sub("", str(text or ""))


async def _nothing():  # pragma: no cover - 占位，保持模块无副作用
    return None


# ── 根解析 ────────────────────────────────────────────────────────────

def _config_file_path() -> Path:
    env = os.environ.get(ENV_CONFIG)
    if env:
        return Path(env).expanduser()
    base = os.environ.get("DSH_HOME") or (Path.home() / ".dsh")
    return Path(base) / "memory-eco-root"


def pyproject_root_file() -> Path | None:
    """`~/.dsh/memory-eco-root`（可选的一行路径文件）。读不到返回 None。"""
    p = _config_file_path()
    try:
        if p.is_file():
            line = p.read_text(encoding="utf-8-sig").strip().splitlines()
            if line and line[0].strip() and not line[0].lstrip().startswith("#"):
                return Path(line[0].strip()).expanduser()
    except OSError:
        return None
    return None


def default_root() -> Path:
    """布局派生的默认根。**不读环境变量**——纯函数，供测试与文档说明。"""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "dsh" / "memory-eco"
    return Path.home() / ".local" / "share" / "dsh" / "memory-eco"


def resolve_root(explicit: str | os.PathLike | None = None) -> Path:
    """按优先级解析数据根。**每次调用现算**——这就是 B1 的"运行期可切"。"""
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get(ENV_ROOT)
    if env and env.strip():
        return Path(env.strip()).expanduser()
    cfg = pyproject_root_file()
    if cfg is not None:
        return cfg
    return default_root()


# ── 原子 IO ───────────────────────────────────────────────────────────

def _replace_with_retry(src: Path, dst: Path, attempts: int = 8) -> None:
    """`os.replace` 的 Windows 加固版。

    **这是实测必须的**：Windows 上两个进程同时 `os.replace` 同一个目标，
    后到者会拿到 `PermissionError: [WinError 5] 拒绝访问`（目标正被另一个
    replace 打开）。旧项目的 `lib/fs.py` 就是为此加了三级退避。

    **绝不"先 unlink 再 replace"**：那会在中间窗口里两个文件都消失，
    读者可能读到空文件（比失败更糟）。这里只重试，失败照常抛。
    """
    last: Exception | None = None
    delay = 0.006
    for i in range(max(1, attempts)):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:      # WinError 5 / 32：目标被占用
            last = exc
        except OSError as exc:              # 其它 OSError 也退避一次（杀毒/索引器偶发占用）
            last = exc
        time.sleep(delay)
        delay = min(0.25, delay * 1.8)
    if last is not None:
        raise last


# ── 合批持久化（v3.4.2 热点 write_atomic_fsync_per_item）──────────────
#
# 单条原子写的实测成本拆解（本机 NTFS，~830 字节）：fsync ≈ 0.45ms、
# os.replace ≈ 0.27ms、open ≈ 0.13ms。门① 每条 dup/merge/新建都触发一次
# 完整原子写（三处 root.write_item），500 候选一轮光写路径就 ~0.6s。
# **原子替换语义不动**（tmp + os.replace：读者永远只见完整旧文或完整新文，
# mtime 每次 replace 都刷新——cli.py H2 的变更检测靠它），合批的只有
# **持久化**：replace 照做（可见性立即生效），fsync 攒到屏障统一落，
# 同一文件一批内重写多次只落最终态一次（_PENDING_FSYNC 按路径去重）。
#
# 崩溃一致性语义（收窄了什么、靠什么封顶）：
#   · 进程崩溃（非断电）：脏数据在系统页缓存里不丢——与旧行为等价；
#   · 断电：屏障前最后一次 replace 可能回退成旧内容（绝不产生半截文件）。
#     窗口由三道屏障封顶：
#     ① `sync_writes()` 显式屏障——各门在「候选改名（改名后 detail/候选就是
#        唯一副本）」「重写 L1/USER.md」「ledger conn.commit()」这些点位前调用；
#     ② 待落盘路径数超 `_PENDING_FSYNC_LIMIT` → 自动屏障（长驻进程窗口有界）；
#     ③ 进程正常退出（atexit）→ 屏障。CLI 全走 sys.exit，atexit 必跑。
#   · 单写者不变式下并发面与旧实现相同；线程安全靠 GIL 的 set 原子性，
#     最坏情形是某次写的 fsync 顺延到下一道屏障（不丢账，只延后）。

_PENDING_FSYNC: set[str] = set()
_PENDING_FSYNC_LIMIT = 256
_MDirs: set[str] = set()   # mkdir 过的父目录缓存（省掉每次写前一趟空跑的 CreateDirectory）


def sync_writes() -> int:
    """合批 fsync 屏障：把攒下的写全部 fsync 落盘，返回实际落盘的文件数。

    单个文件 open/fsync 失败（权限/占用等 OSError）**不抛**：把它回填进
    `_PENDING_FSYNC` 等下一道屏障重试（fsync 债不静默丢弃；文件已消失除外）。
    空集时零成本（幂等，连调两次第二次是 no-op）。

    **新写路径接入必须对检屏障点位**（漏一处 = 该路径的断电窗口从「一批」
    扩大成「整个命令生命周期」）。判定准则见上方「合批持久化」①：改名 /
    重写 L1·USER.md / ledger commit 之前必须先 sync_writes()。本仓现有点位：
      · gates.py:230  门① 写缓冲统一落盘后 → mark_consumed 改名前（顺序不能倒）
      · gates.py:294/324/346/366  门②/门④/取代/隔离的 detail 重写 → ledger 落库前
      · gates.py:485/495  extrude/门② L1 重写 → ledger 落库前
      · gates.py:813/874  门③ 候选改名/USER.md 重写 → ledger 落库前
      · gates.py:1162    review 轮 detail 重写 → ledger 落库前
      · root.py:73       根自证 root.json 写入后立即屏障（不进合批窗口）
    新增任何「写文件 + 落账」路径，两动作之间没有 sync_writes() 就是不合格。
    """
    if not _PENDING_FSYNC:
        return 0
    todo = set(_PENDING_FSYNC)
    _PENDING_FSYNC.clear()
    n = 0
    ob = getattr(os, "O_BINARY", 0)
    for s in todo:
        try:
            # **必须只写句柄（O_WRONLY），不能 "r+b"**：实测本机（Defender 实时
            # 扫描）对"新建后从未被读过"的文件开**读**权限会触发首读扫描，
            # 在 800 文件的 detail 目录里每次 ~6ms（500 文件一轮 = +3s）；
            # 只写句柄 0.45ms/文件（同批实测）。POSIX 上 fsync 对 O_WRONLY fd 合法。
            fd = os.open(s, os.O_WRONLY | ob)
        except FileNotFoundError:
            continue               # 文件已被移走/删掉：没有可落盘的东西
        except OSError:
            _PENDING_FSYNC.add(s)  # 权限/占用等：这次落不了盘，回填待办下次屏障重试
            continue
        try:
            os.fsync(fd)
            n += 1
        except OSError:
            _PENDING_FSYNC.add(s)  # fsync 失败同理：fsync 债不静默丢弃
        finally:
            os.close(fd)
    return n


def write_atomic(path: Path, data: str) -> None:
    """原子写（str 薄壳：与 write_atomic_bytes 同一条实现，字节逐一同价）。

    临时名**必须**带 pid：固定名在多进程并发时互相踩，实测会写出半个文件
    （设计文档 §9.6 bug 2）。
    """
    write_atomic_bytes(path, data.encode("utf-8"))


def write_atomic_bytes(path: Path, data: bytes) -> None:
    """原子写（字节版）。fsync 合批语义见上方「合批持久化」注释块。"""
    path = Path(path)
    key = str(path.parent)
    if key not in _MDirs:
        path.parent.mkdir(parents=True, exist_ok=True)
        _MDirs.add(key)
    # 临时名 = 目标名 + pid + 线程 id（2026-11-19 评审必改 3：pid-only 在同
    # 进程多线程并发写同一目标时相撞——两个线程拿到同一个 tmp 名互相覆盖/
    # 抢 replace，「错误一律回执」契约在并发下破）。get_ident 跨线程唯一、
    # 回收复用无害（同名窗口早已关闭——同 ident 的下一次写在本线程串行）。
    import threading
    tmp = path.with_name("%s.%d.%d.tmp" % (path.name, os.getpid(),
                                           threading.get_ident()))
    done = False
    try:
        try:
            f = open(tmp, "wb")
        except FileNotFoundError:
            # 目录缓存失真（父目录被外部删掉）：重建一次再写。只兜底，不在热路径。
            _MDirs.discard(key)
            path.parent.mkdir(parents=True, exist_ok=True)
            _MDirs.add(key)
            f = open(tmp, "wb")
        with f:
            f.write(data)
            f.flush()
            # fsync 不再逐条做：这次 flush 只保证进了系统页缓存；持久化由
            # _PENDING_FSYNC 攒账 + sync_writes() 屏障统一完成（语义见上）。
        _replace_with_retry(tmp, path)
        done = True
    finally:
        if done:
            # 攒账在 replace 成功之后（失败路径不留账）；超限立即自屏障，
            # 长驻进程的未落盘窗口因此有界。
            _PENDING_FSYNC.add(str(path))
            if len(_PENDING_FSYNC) > _PENDING_FSYNC_LIMIT:
                sync_writes()
        elif tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _register_exit_barrier() -> None:
    # atexit 是解释器启动即加载的内建模块（sys.modules 命中，惰性 import 零成本）；
    # 放函数体是本仓库既有惯例（datetime/hashlib 同款），同时满足
    # test_core_imports_only_stdlib 的"顶层不进新模块名"静态审查。
    import atexit
    atexit.register(sync_writes)


_register_exit_barrier()   # 屏障 ③：正常退出前把攒的写落盘


def append_line(path: Path, line: str) -> None:
    """单次追加写。**并发安全**（Windows 需要额外串行化，见下）。

    为什么不能只靠 `O_APPEND`：
    POSIX 上 `O_APPEND` 的 seek+write 是原子的，写得再大也不会互相覆盖。
    **Windows 不是**——MSVCRT 的 `_O_APPEND` 是"每次写之前先 seek 到末尾"，
    seek 与 write 之间没有锁。6 个进程同时写 9 KB 时，两个进程会算出**同一个
    偏移** N，各自写 [N, N+9017)，后写的整个覆盖先写的 → **恰好丢一整行**，
    而且两次 `os.write` 都返回满长度（所以查返回值也发现不了）。

    实测（40 轮 × 6 进程 × 5 行 × 9017 字节）：`{29: 3, 30: 37}` → **8% 丢行**。
    这不是理论风险：投递并发时真的会静默丢用户写下的记忆。

    修法：Windows 上用一个字节的文件锁把"seek+write"串起来（POSIX 不需要，
    它的 O_APPEND 本来就原子，加锁纯属浪费）。锁是**建议锁**，只对走本函数的
    写者有效——项目的不变式是"单一写者"，这里防的是同一写者内的并发线程/进程。
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = line.encode("utf-8")

    def _do_write() -> None:
        # 锁 fd 与写 fd **必须分开**：`msvcrt.locking` 锁的是字节区间，
        # 同一个 fd 上再 O_APPEND 写会撞上自己持有的锁（实测 PermissionError 13）。
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND |
                     getattr(os, "O_BINARY", 0), 0o644)
        try:
            # 契约是"可能写得比要求少"，短写必须继续写，否则尾部静默丢失。
            written = 0
            while written < len(data):
                n = os.write(fd, data[written:])
                if n <= 0:
                    raise OSError("append_line: write returned %r for %s"
                                  % (n, path))
                written += n
        finally:
            os.close(fd)

    with _append_lock(path):
        _do_write()


class _append_lock:
    """用**旁路锁文件**把并发的"seek+write"串起来（只 Windows 需要）。

    为什么不用目标文件本身加锁：`msvcrt.locking` 锁的是字节区间，同一文件的
    另一个 fd 再做 `O_APPEND` 写会撞上自己持有的锁 → `PermissionError 13`
    （实测：40/40 轮全部写失败）。改成锁 `<file>.appendlock` 才互不干扰。

    锁文件不是"记忆文件"：它以 `.appendlock` 结尾，`iter_candidates` 只认
    `.md`，备份/目录渲染都会跳过它；且它是可安全删除的纯协调物。
    POSIX 不需要这把锁：`O_APPEND` 的 seek+write 本来就原子。

    （v3.4.2 热点：由 @contextlib.contextmanager 改为手写上下文类——
    contextlib 的 import ~1.7ms，而本锁只在追加写路径上用得着。
    语义逐条对齐原生成器版：拿锁失败抛 OSError 时也要关 fd；POSIX 无 fd 可清。）
    """

    def __init__(self, path: Path):
        self.path = path
        self.fd = None
        self.got = False
        self._msvcrt = None

    def __enter__(self):
        if os.name != "nt":
            return None
        import msvcrt
        import time as _time

        self._msvcrt = msvcrt
        lockpath = self.path.with_name(self.path.name + ".appendlock")
        fd = self.fd = os.open(str(lockpath), os.O_RDWR | os.O_CREAT |
                               getattr(os, "O_BINARY", 0), 0o644)
        try:
            deadline = _time.monotonic() + 30.0   # 与 sqlite busy_timeout 同量级
            while True:
                os.lseek(fd, 0, os.SEEK_SET)
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    self.got = True
                    break
                except OSError:
                    if _time.monotonic() > deadline:
                        # 拿不到锁不能静默继续（那就会丢数据）；直接抛，让调用方 fail-open
                        raise OSError("append_line: 30s 内拿不到 %s 的追加锁" % lockpath)
                    _time.sleep(0.002)
        except BaseException:
            os.close(fd)          # 与原 finally 同款：抛错前也必须关 fd
            self.fd = None
            raise
        return None

    def __exit__(self, *exc):
        if self.fd is None:
            return False
        if self.got:
            try:
                os.lseek(self.fd, 0, os.SEEK_SET)
                self._msvcrt.locking(self.fd, self._msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        os.close(self.fd)
        self.fd = None
        # **锁文件不能删**。删了会引入比丢行更糟的竞态：
        #   A 解锁→删文件；B 已在**旧 inode** 上等锁；C 创建**新文件**并拿到锁
        #   → B 与 C 同时进入临界区 → 又开始丢行（实测：删了以后丢行率
        #   从 0% 反弹到 10%，且出现 25/26 这种一次丢多行）。
        # 它只是个 1 字节空文件，被 iter_candidates 按 `.md` 后缀跳过，
        # 备份轮转也会忽略；留着是正确取舍。
        return False


def read_text(path: Path, *, strict: bool = False) -> str:
    """读文本：`utf-8-sig` 兜 BOM（BOM 会让首条静默丢失），失败返回空串。

    `strict=True` 时 OSError 照常向上抛：调用方要区分「文件是空的」和
    「文件读不了」（store.load_detail / scan_damaged 把后者如实记进损坏
    清单——H2「损坏必须可见」）就用这个口。

    **必须 `newline=""`**：`Path.read_text()` 默认做通用换行翻译（CRLF→LF），
    那样读进来的文本**永远不含 `\\r\\n`**，于是 `store.parse_l1` 的换行风格检测
    恒定返回 `\\n`，写回时把整个 MEMORY.md 从 CRLF 翻成 LF —— 一次写就是一整文件 diff，
    而且用户/别的工具看到的是"文件被全改了"。实测踩到。
    """
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            return f.read()
    except OSError:
        if strict:
            raise
        return ""


def backup_before_write(path: Path, tag: str = "配额前", keep: int = 8) -> Path | None:
    """写前备份 `<名>.bak-<tag>-<ts>`（与既有命名同口径）。

    **备份绝不删除**是项目红线；但备份本身需要保留策略，否则无界增长（生产根实测
    29 个 `MEMORY.md.bak-配额前-*`）。策略：保留最近 `keep` 份，更早的**移入**
    `<父目录>/_bak-archive/`（**不是删除**——红线 1 在代码层禁用物理删除）。
    `keep<=0` 表示不设上限。

    时间戳必须带毫秒（`stamp_ms`）：秒级在连写时同名覆盖，等于"备份只剩一份"。
    """
    path = Path(path)
    if not path.is_file():
        return None
    bak = path.with_name("%s.bak-%s-%s" % (path.name, tag, stamp_ms()))
    seq = 0
    while bak.exists():
        # 同毫秒连写会拿到同一个 stamp（写路径提速后单次备份 <1ms，实测撞过），
        # 同名即覆盖 = 备份只剩一份。pid 已在 stamp 里（跨进程不撞），这里补
        # 进程内序号兜底。
        seq += 1
        bak = path.with_name("%s.bak-%s-%s-%d" % (path.name, tag, stamp_ms(), seq))
    try:
        write_atomic_bytes(bak, path.read_bytes())
    except OSError:
        return None
    if keep > 0:
        prune_backups(path, keep)
    return bak


def list_backups(path: Path) -> list[Path]:
    path = Path(path)
    return sorted(path.parent.glob(path.name + ".bak-*"))


def prune_backups(path: Path, keep: int) -> list[Path]:
    """把超期备份**移入** `_bak-archive/`（可逆，绝不 unlink）。返回被移动的列表。"""
    baks = list_backups(path)
    if len(baks) <= keep:
        return []
    moved = []
    arch = Path(path).parent / "_bak-archive"
    for b in baks[: len(baks) - keep]:
        try:
            arch.mkdir(parents=True, exist_ok=True)
            os.replace(b, arch / b.name)
            moved.append(b)
        except OSError:
            continue
    return moved


# ── SQLite 连接（并发三修之三）────────────────────────────────────────

def connect(db_path: Path, timeout: float = 15.0):
    """打开账本库：**WAL + busy_timeout**（缺一个，多进程整合就 `database is locked`）。
    `db_path` 不存在时按创建语义打开（调用方决定是否真的写）。
    """
    import sqlite3
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=timeout)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=%d" % int(timeout * 1000))
        conn.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.OperationalError:
        pass
    return conn


def connect_ro(db_path: Path) -> "object | None":
    """**只读**打开（GUI/体检用）：`mode=ro`，绝不创建、绝不加锁升级。"""
    import sqlite3
    p = Path(db_path)
    if not p.is_file():
        return None
    try:
        return sqlite3.connect("file:%s?mode=ro" % p.as_posix(), uri=True, timeout=5)
    except sqlite3.Error:
        return None


def probe_writable(path: Path) -> bool:
    """写前自证：**探针名必须每进程唯一**。

    固定名探针在 8 并发下互相删，后到的进程被判成"根不可写"→ 静默只读降级 → 丢写
    （设计文档 §9.6 bug 1，实测丢 6/40）。
    """
    probe = Path(path) / ".eco" / (".write-probe.%d" % os.getpid())
    try:
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_text("1", encoding="utf-8")
        return True
    except OSError:
        return False
    finally:
        try:
            probe.unlink()
        except OSError:
            pass


def env_python() -> str:
    """当前解释器（子进程调用用绝对路径，避免 PATH 里换了个 python）。"""
    return sys.executable or "python"

