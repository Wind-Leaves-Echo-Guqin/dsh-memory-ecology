"""vfs —— eco ls/tree/read/grep 虚拟视图（M6-G1-2，蓝图 §4㉙）。

真源：docs/超越SOTA蓝图-v3.5.0-设计.md §4㉙ 机制行「虚拟视图映射 memories/
树」+ 上限表 ㉙ 行（判据 rebuild+time-travel：逐位一致；昨日口径断言；vault
受限测试）。本项按验收口径「golden+rebuild 逐位一致——挂上限表 ㉙ 判据」
落库（用户裁决重做 2026-11-21，视图层只承判据的 golden+rebuild 半边与
vault 受限的视图半边；「昨日口径断言」半边在同批 gitops.py）。

本模块是**视图原语**：把 memories/ 树（FS 真相源，store.py docstring 布局
表）映射成只读虚拟视图——虚拟根 = `memories`，虚拟路径恒以 `memories` 开头、
`/` 分隔（渲染与平台无关，golden 逐位一致的前提）。四原语全部只读：

  - ls     目录清单（name/kind/bytes/lines；不递归）
  - tree   子树渲染（├──/└── 形态；确定性排序，空目录如实列出）
  - read   单文件正文（store.md_read 透明挂点：vault 根密文落盘明文进内存
            ——⑮「直读得密文」的视图半边，gAAAA token 永不出现在视图输出里）
  - grep   子树全文匹配（字面子串、大小写不敏感、命中按 (路径, 行号) 序）

**逐位一致的构成**（tests/test_vfs.py 钉住，上限表 ㉙「逐位一致」在视图层的
可执行化身）——视图输出 = 树内容的纯函数：
  1. 排序单源：目录项与 grep 扫描序都按名字/虚拟路径字符串排序，不依赖文件
     系统返回序（NTFS/ext4/目录序互不相同），也不依赖写入顺序；
  2. 无易变态：输出不含时间戳、pid、密文字节、绝对根路径——同内容重建
     （整树删除重写 / 第二根按内容重放）四面 canonical JSON 逐位一致；
  3. 计账与正文同源：ls/tree 的 bytes/lines 从**同一份透明读出的明文**计得，
     与 read 的 bytes/lines 恒等——不是盘上字节（vault 根盘上是密文，Fernet
     随机 IV 逐次漂移，违背 2）。

边界（如实）：
  - **非热路径**：ls/tree/grep 全量读树计账（几百文件毫秒级）；插件/GUI 热
    路径照旧走 .eco/catalog 物化面，本模块不替代它。
  - **不接线**：cli.py 无对应子命令（build_parser 未动），serve/inject 零引
    用——调用面目前只有 tests 与后继 CLI 批（同 distill_md/rel/sea 的
    「先原语后接线」节奏，gitops 门跑接线亦同批另行落账）。
  - **视图不做宇宙过滤**：damaged/`.done.md`/README/index.json 等盘上实有之
    物照实列出（FS 视图映射盘面，不是门① 候选管线）；宇宙过滤是
    load_detail / iter_candidates 的职责，两套口径各自如实。
  - **损坏可见**（H2）：read 对损坏 frontmatter 附 damage 令牌（store.
    damage_reason 单源）；读失败（OSError/vault 错钥）→ reason=unreadable
    / errors 行，绝不把空串伪装成「空文件」（明文层 errors="replace" 见
    paths.read_text，盘上非 UTF-8 字节也走「读得出」而非炸响）。
  - **链接类条目拒下探拒读**（评审二轮必改 2026-11-21）：junction/reparse
    point/symlink 不入 entries/render、不参与计账与 grep——视图映射的是
    memories 树内容，不是链接指向的别处盘面；errors 行报全虚拟路径
    why=reparse-point（H2 可见）。词法包围单独存在时「树内链接指向树外」
    整体绕过它：跨界读 + .eco 钥面读出（评审实测探针，加密旁路）——read
    面由 resolve 的 realpath 包围收口，扫描面由拒下探收口，两道独立。
  - **目录枚举失败降级 errors 行**：子目录不可读（OSError）不炸出——可用
    部分照常出数，失败目录 errors 行报全虚拟路径（H2「读不了必须可见」；
    此前裸 iterdir/rglob 直接炸出，违背本条自 declare 口径，评审二轮必改；
    三轮补 ls 面：目录项浅探测一次，不可读子目录不再只被 tree/grep 看见）。
  - **hardlink 两级守卫**（评审三轮必改，四轮收口）：mklink /H 是 realpath
    与 reparse 探测的双重盲区（realpath=自身、无 reparse 属性、S_ISLNK=0），
    「树内硬链指向 .eco」经此变体绕过包围读出钥面（探针实测）。与受保护面
    （.eco/ 全树、eco.db*——账面本体+WAL/SHM/journal 尾字节，四轮扩行）
    共享 inode（(st_dev, st_ino) 比对）的树内硬链一律拒读（read
    reason=hardlink 带 path 同 unreadable 形、扫描面 errors 行+账目/命中
    缺席）；其余 st_nlink>1 条目只可见化（errors 行，不拒读——树内互链
    合法且无全链接枚举 API）。**残余面如实登记**：硬链指向根外任意文件时
    正文仍可直读，
    本守卫是纵深非特权边界，彻底收口需 FS 层（盘面配额/挂点隔离）。
  - **不落账**：视图是只读面，ledger.ACTIONS 枚举零扩项（账行只在写面产生）。

受影响：无——纯新增原语（只读面），既有读写路径零变化。
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from . import store

SCHEMA = 1                        # 视图 payload schema（与 distill_md 同代）
VIEW_ROOT = "memories"            # 虚拟根名 = FS 真相源目录名（映射关系本身）
GREP_LIMIT = 200                  # grep 默认命中上限（超出 truncated 显式标注）

# 树渲染字形（golden 串的构成物；改名 = golden 重钉，tests/test_vfs.py 拦）
_GLYPH_MID = "├── "
_GLYPH_LAST = "└── "
_INDENT_MID = "│   "
_INDENT_END = "    "


# ── 路径解析（安全面）─────────────────────────────────────────────────

def resolve(root, vpath: str) -> tuple[Path, str] | None:
    """虚拟路径 → (盘上路径, 规范虚拟路径串)；不合法/越界 → None（fail-closed）。

    合法形态：``memories``、``memories/detail/<id>.md`` 等——首段必须是
    VIEW_ROOT（视图根就是映射关系本身，别的首段一律拒绝），尾随 `/` 容忍，
    反斜杠按分隔符归一。段级拒绝：空段 / `.` / `..` / 含 `:`（Windows 盘锚
    与 ADS 流名一并堵死）/ 含 NUL。双保险：① joinpath 后仍在 memories 树内
    （root._SAFE_ID 同款纪律——路径会拼进文件访问，校验不是装饰）；② 全链
    realpath 包围（cli._journal_target/proclock._norm_pair 同族纪律）——
    junction/symlink 只按字面路径判定时，「树内链接指向树外」整体绕过词法
    包围（评审实测探针：跨界读 + .eco 钥面读出，加密旁路），链接解析后的
    真实路径必须仍落在 memories 真实树内，越界一律 fail-closed。
    """
    vp = str(vpath or "").strip().replace("\\", "/")
    while vp.endswith("/"):
        vp = vp[:-1]
    if not vp:
        vp = VIEW_ROOT
    parts = vp.split("/")
    if parts[0] != VIEW_ROOT:
        return None
    rest = parts[1:]
    if any(s in ("", ".", "..") or ":" in s or "\x00" in s for s in rest):
        return None
    base = Path(root.memories)
    p = base.joinpath(*rest) if rest else base
    if p != base and base not in p.parents:
        return None
    real_root = os.path.realpath(base)
    real = os.path.realpath(p)
    if real != real_root and not real.startswith(real_root + os.sep):
        return None
    return p, (VIEW_ROOT + ("/" + "/".join(rest) if rest else ""))


def _fail(reason: str) -> dict:
    """统一错误形状（令牌即契约，CLI 后继批映射退出码）。"""
    return {"ok": False, "schema": SCHEMA, "reason": reason}


# ── 盘面扫描与计账 ────────────────────────────────────────────────────

def _list_dir(d: Path) -> tuple[list[tuple[str, Path]], str]:
    """目录 → ([(名字, 路径)]，按名字排序（不依赖文件系统返回序）, 枚举失败
    原因)。枚举失败（OSError，子目录 ACL/权限形态）不炸出：空表 + 原因回给
    调用方，由调用方按该目录**全虚拟路径**落 errors 行（H2「读不了必须
    可见」——此前裸 iterdir 直接炸出，违背本模块自 declare 口径，评审二轮
    必改）。"""
    if not d.is_dir():
        return [], ""
    try:
        kids = sorted(((p.name, p) for p in d.iterdir()), key=lambda t: t[0])
    except OSError:
        return [], "unreadable"
    return kids, ""


def _is_reparse(p: Path) -> bool:
    """链接类条目探测（扫描面拒下探拒读的对象）：Windows junction/reparse
    point 与 POSIX symlink。junction 不算 is_symlink（os.path.islink 语义，
    Python <3.12 连 is_junction 都没有），必须读 lstat 的 reparse 属性才
    盖得住；lstat 失败（竞态删除等）按链接类处理——fail-closed，宁多报一行
    errors 不可越界读。"""
    try:
        st = os.lstat(p)
    except OSError:
        return True
    if getattr(st, "st_file_attributes", 0) & getattr(
            stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        return True
    return stat.S_ISLNK(st.st_mode)


def _protected_inodes(rp: Path) -> set:
    """视图真相源（memories/）之外的受保护面 inode 集：(st_dev, st_ino)。
    范围 = .eco/ 协调区全树 + eco.db*（评审三轮 hardlink 探针的泄漏面；四轮
    必改：eco.db 本体扩为 glob——WAL/SHM/rollback journal 含账行尾字节，
    硬链曾走 flag 档可见化可读而非拒读）。根级元数据面进一步收窄（如
    plans/）不在数据根布局（root.py/paths.py 零引用），本轮按评审口径收在
    eco.db*。只对 st_nlink>1 的候选调用——本仓树内文件经 write_atomic
    （tmp+replace）重建 inode，nlink 恒 1，树内 nlink>1 只能是外部植入，
    合法路径零成本。"""
    prot: set = set()
    candidates = list(rp.glob("eco.db*"))
    eco = rp / ".eco"
    if eco.is_dir():
        candidates.extend(p for p in eco.rglob("*") if p.is_file())
    for f in candidates:
        try:
            st = os.lstat(f)
        except OSError:
            continue
        prot.add((st.st_dev, st.st_ino))
    return prot


def _nlink_state(root, p: Path) -> str:
    """hardlink 守卫（评审三轮必改）：hardlink 是 realpath 与 reparse 探测
    的双重盲区（mklink /H：realpath=自身、无 reparse 属性、S_ISLNK=0），
    「memories 内硬链指向 .eco」经此变体绕过包围（探针实测钥面读出）。两级：
      - "refuse"：目标与受保护面（.eco/ 全树、eco.db*）共享 inode（(st_dev,
        st_ino) 比对）→ 拒读（fail-closed，钥面/协调区内容不出视图）；
      - "flag"：其余 st_nlink>1 的普通文件 → 只可见化（errors 行），不拒读
        ——无法廉价证明链接不出树（无全链接枚举 API，.git 不可扫），树内
        互链是合法形态，契约不破；残余面（硬链指向根外任意文件时正文仍
        可读）如实登记进模块 docstring 边界。
    目录不查（POSIX 目录 nlink=2+子目录数，语义无关）；lstat 失败交读面按
    unreadable 处理。返回 "" = 无硬链接嫌疑。"""
    try:
        st = os.lstat(p)
    except OSError:
        return ""
    if st.st_nlink <= 1:
        return ""
    prot = _protected_inodes(Path(getattr(root, "path", root)))
    if (st.st_dev, st.st_ino) in prot:
        return "refuse"
    return "flag"


def _kind(name: str) -> str:
    return "md" if name.lower().endswith(".md") else "file"


def _account(root, f: Path) -> dict:
    """文件账（bytes/lines）：与 read 同一透明读源（store.md_read），账目与
    正文恒等。读失败（OSError = vault 错钥/盘 IO）→ {"error": "unreadable"}
    ——H2「读不了必须可见」，不伪装成 0/空。"""
    try:
        text = store.md_read(root.path, f, strict=True)
    except OSError:
        return {"error": "unreadable"}
    return {"bytes": len(text.encode("utf-8")), "lines": len(text.splitlines())}


# ── 四原语 ────────────────────────────────────────────────────────────

def ls(root, vpath: str = VIEW_ROOT) -> dict:
    """目录清单（不递归）。entries 按名字排序；目录项只带 kind；文件项带
    bytes/lines（与 read 同源同值）；读失败的文件仍列名（盘面如实），账目
    缺席并进 errors。链接类条目（junction/symlink/reparse）不列名不入计账
    （视图映射树内容，不是链接指向的盘面——拒读拒下探），errors 行报全虚拟
    路径；目录枚举失败（OSError）降级 errors 行不炸出。目录项带一次**浅
    探测**（评审三轮必改：枚举即弃，输出仍不递归）——子目录自身不可读时
    errors 行报全虚拟路径（tree/grep 下探即报而 ls 面曾无感，「读不了必须
    可见」缺半边）。与受保护面共享 inode 的硬链文件拒读（errors 行+账目
    缺席），其余硬链文件可见化（errors 行，正文照读）。"""
    got = resolve(root, vpath)
    if got is None:
        return _fail("bad-path")
    d, vp = got
    if not d.exists():
        return _fail("no-such-path")
    if not d.is_dir():
        return _fail("not-a-directory")
    entries: list[dict] = []
    errors: list[dict] = []
    files = dirs = 0
    kids, enum_err = _list_dir(d)
    if enum_err:
        errors.append({"path": vp, "why": enum_err})
    for name, p in kids:
        child_vp = vp + "/" + name
        if _is_reparse(p):
            errors.append({"path": child_vp, "why": "reparse-point"})
            continue
        if p.is_dir():
            entries.append({"name": name, "kind": "dir"})
            dirs += 1
            _kids2, probe_err = _list_dir(p)   # 浅探测（枚举即弃）
            if probe_err:
                errors.append({"path": child_vp, "why": probe_err})
            continue
        if not p.is_file():
            continue          # 断链等非目录非文件形态不进视图（盘面无此物可读）
        files += 1
        nl = _nlink_state(root, p)
        if nl:
            errors.append({"path": child_vp, "why": "hardlink"})
            if nl == "refuse":
                entries.append({"name": name, "kind": _kind(name)})
                continue      # 受保护面硬链拒读：账目缺席（与 unreadable 同形）
        acc = _account(root, p)
        if "error" in acc:
            errors.append({"path": child_vp, "why": acc["error"]})
            entries.append({"name": name, "kind": _kind(name)})
        else:
            entries.append({"name": name, "kind": _kind(name), **acc})
    return {"ok": True, "schema": SCHEMA, "path": vp, "entries": entries,
            "files": files, "dirs": dirs, "errors": errors}


def tree(root, vpath: str = VIEW_ROOT) -> dict:
    """子树渲染。首行 = 规范虚拟路径 + "/"；目录名带 "/" 后缀与无扩展名
    文件区分；同层按名字排序（目录与文件混排）；空目录如实列出（只渲染
    目录行，不下探）。bytes 合计只数可读文件（errors 行如实扣留）。读失败
    文件仍渲染条目，errors 行报**全虚拟路径**（H2「读不了必须可见」要报
    得见其位——嵌套条目用 walk 当前层虚拟路径拼名，不用树根路径展平）。
    链接类条目不进渲染（同 ls：只 errors 行报位，拒下探）；目录枚举失败
    （OSError）降级 errors 行不炸出，可用子树照常渲染。
    """
    got = resolve(root, vpath)
    if got is None:
        return _fail("bad-path")
    d, vp = got
    if not d.exists():
        return _fail("no-such-path")
    if not d.is_dir():
        return _fail("not-a-directory")
    lines = [vp + "/"]
    errors: list[dict] = []
    files = dirs = total_bytes = 0

    def walk(cur: Path, prefix: str, cur_vp: str) -> None:
        nonlocal files, dirs, total_bytes
        kids, enum_err = _list_dir(cur)
        if enum_err:
            errors.append({"path": cur_vp, "why": enum_err})
        clean: list[tuple[str, Path]] = []
        for name, p in kids:
            if _is_reparse(p):
                errors.append({"path": cur_vp + "/" + name,
                               "why": "reparse-point"})
            else:
                clean.append((name, p))
        kids = clean   # 链接类条目不进渲染也不进字形序（渲染仍确定性）
        for i, (name, p) in enumerate(kids):
            last = i == len(kids) - 1
            glyph = _GLYPH_LAST if last else _GLYPH_MID
            if p.is_dir():
                lines.append(prefix + glyph + name + "/")
                dirs += 1
                walk(p, prefix + (_INDENT_END if last else _INDENT_MID),
                     cur_vp + "/" + name)
                continue
            if not p.is_file():
                continue
            files += 1
            nl = _nlink_state(root, p)
            if nl:
                errors.append({"path": cur_vp + "/" + name, "why": "hardlink"})
            if nl == "refuse":
                # 受保护面硬链拒读：条目仍渲染（名字是树内容），账目缺席
                lines.append(prefix + glyph + name)
                continue
            acc = _account(root, p)
            if "error" in acc:
                errors.append({"path": cur_vp + "/" + name,
                               "why": acc["error"]})
            else:
                total_bytes += acc["bytes"]
            lines.append(prefix + glyph + name)

    walk(d, "", vp)
    return {"ok": True, "schema": SCHEMA, "path": vp,
            "render": "\n".join(lines) + "\n",
            "files": files, "dirs": dirs, "bytes": total_bytes,
            "errors": errors}


def read(root, vpath: str) -> dict:
    """单文件正文（透明读：plain 根逐字节原文；vault 根密文解密后的明文）。
    损坏 frontmatter 附 damage 令牌（store.damage_reason 单源）；读失败 →
    ok=False + reason=unreadable，绝不返回半截结构。越界链接（junction/
    symlink 指向树外）在 resolve 的 realpath 包围处即 bad-path（评审二轮
    必改，加密旁路收口）；与受保护面（.eco/、eco.db*）共享 inode 的硬链
    reason=hardlink（评审三轮必改——realpath/reparse 双盲区，钥面内容不
    出视图）。"""
    got = resolve(root, vpath)
    if got is None:
        return _fail("bad-path")
    p, vp = got
    if not p.exists():
        return _fail("no-such-path")
    if not p.is_file():
        return _fail("is-a-directory")
    if _nlink_state(root, p) == "refuse":
        # 与 unreadable 同形带 path（评审四轮必改：CLI 批映射退出码时同族
        # 失败不该两形态分别处理）。
        return {"ok": False, "schema": SCHEMA, "path": vp,
                "reason": "hardlink"}
    try:
        text = store.md_read(root.path, p, strict=True)
    except OSError:
        return {"ok": False, "schema": SCHEMA, "path": vp,
                "reason": "unreadable"}
    out = {"ok": True, "schema": SCHEMA, "path": vp, "text": text,
           "bytes": len(text.encode("utf-8")), "lines": len(text.splitlines())}
    why = store.damage_reason(text)
    if why:
        out["damage"] = why
    return out


def _scan_tree(base: Path, vp: str) -> tuple[list[tuple[str, Path]],
                                             list[dict]]:
    """grep 扫描面：全树文件清单 [(全虚拟路径, 盘上路径)]，按虚拟路径排序
    （扫描序单源，命中追加即 (路径, 行号) 有序）。受控 walk 而非裸 rglob：
    链接类条目拒下探拒读——rglob 会跟进 junction 指向的树外盘面（评审实测
    grep 全根扫描命中树外 planted_key.txt，加密旁路）；目录枚举失败降级
    errors 行不炸出。errors 行一律报全虚拟路径（H2）。"""
    files: list[tuple[str, Path]] = []
    errors: list[dict] = []

    def walk(cur: Path, cur_vp: str) -> None:
        kids, enum_err = _list_dir(cur)
        if enum_err:
            errors.append({"path": cur_vp, "why": enum_err})
        for name, p in kids:
            child_vp = cur_vp + "/" + name
            if _is_reparse(p):
                errors.append({"path": child_vp, "why": "reparse-point"})
            elif p.is_dir():
                walk(p, child_vp)
            elif p.is_file():
                files.append((child_vp, p))

    walk(base, vp)
    files.sort(key=lambda t: t[0])
    return files, errors


def grep(root, pattern: str, vpath: str = VIEW_ROOT,
         limit: int = GREP_LIMIT) -> dict:
    """子树全文匹配：字面子串、大小写不敏感（.lower() 稳定口径，不引入
    locale/casefold 漂移）；命中按 (虚拟路径, 行号) 序产出（扫描序已排序，
    追加即有序）；行号含 frontmatter（文件行号，与编辑器一致）。空 pattern
    拒绝（fail-closed：匹配一切行是脚枪）；scope 指向文件时只扫该文件
    （显式路径读不经扫描面，越界由 resolve 的 realpath 包围拦）。扫描面走
    _scan_tree（链接类拒下探拒读、枚举失败降级 errors 行，见其注）。
    超限：hits 截到 limit，total 照实累计，truncated 显式标注。limit≤0
    （含负）边界显式登记（2026-11-30 评审：hits=[]+truncated=True 形态
    曾无登记——调用方明说要空，不钳不抛，sea.search/trace ≤0→空语义
    同族；truncated=total>len(hits) 如实反映「有命中没展示」，不特判）。
    **files
    语义（显式登记，评审四轮必改二选一之 docstring 档）**：files=扫过**靶**
    数——含拒读硬链与 unreadable 靶（二者只落 errors 行、正文未读也计入，
    与 unreadable 靶同口径；「读过正文」的文件数看 matched，不互相冒充）。"""
    if not pattern:
        return _fail("empty-pattern")
    got = resolve(root, vpath)
    if got is None:
        return _fail("bad-path")
    p, vp = got
    if not p.exists():
        return _fail("no-such-path")
    errors: list[dict] = []
    if p.is_file():
        targets = [(vp, p)]
    else:
        targets, scan_errors = _scan_tree(p, vp)
        errors.extend(scan_errors)
    needle = pattern.lower()
    hits: list[dict] = []
    scanned = matched = total = 0
    for fvp, f in targets:
        scanned += 1
        nl = _nlink_state(root, f)
        if nl:
            errors.append({"path": fvp, "why": "hardlink"})
            if nl == "refuse":
                continue          # 受保护面硬链拒读：正文不读不进命中
                                  # （靶计数照计——files 语义见 docstring）
        try:
            text = store.md_read(root.path, f, strict=True)
        except OSError:
            errors.append({"path": fvp, "why": "unreadable"})
            continue
        found = 0
        for i, ln in enumerate(text.splitlines(), 1):
            if needle in ln.lower():
                found += 1
                if len(hits) < limit:
                    hits.append({"path": fvp, "lineno": i, "line": ln})
        if found:
            matched += 1
        total += found
    return {"ok": True, "schema": SCHEMA, "pattern": pattern, "path": vp,
            "hits": hits, "files": scanned, "matched": matched,
            "total": total, "truncated": total > len(hits),
            "errors": errors}
