"""root —— 一个数据根（自证 + 只读降级 + 路径）与 detail 条目模型。

自证机制（A2A §7-5 把"禁止设全局根"这条纪律换成机制）：
  - 根内 `.eco/root.json` 保存 `{root_id, schema_version, created_at}`；
  - 任何写操作前 `probe_writable()`（探针名带 pid），失败 → `readonly=True` + 原因；
  - schema 不匹配 → 只读降级，**不迁移、不删除**（迁移必须显式 `migrate` 子命令）；
  - 只读时所有写命令返回 `{ok:false, readonly:true, reason}`，退出码 3，绝不抛异常。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import kinds  # noqa: F401 —— 读侧 kind 注册点（M4-G1-2 评审必改）：
#   root.item/items 是公开读侧走 store.norm_type 的必经模块，import 本模块即
#   把 M4 原生 kind 注册进词汇表——只 import root/store 的旁路读进程（等价
#   eco load/catalog/l1/serve 的 import 面）回读 tool-result 不再塌 semantic。
#   覆盖边界见 kinds 模块 docstring「注册是 import 副作用」。
from . import paths, store

SCHEMA_VERSION = 1

# 记忆 id 的合法字符集。**不是装饰**：id 会拼进文件路径，允许 `..` 或分隔符
# 就等于允许任意文件读取（`memory_load` 的 id 直接来自模型）。
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


class Root:
    """一个数据根。构造不写盘；`open()` 才做自证。"""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.meta: dict = {}
        self.readonly = False
        self.reason = ""

    # ---- 自证 ----
    @property
    def meta_path(self) -> Path:
        return self.path / ".eco" / "root.json"

    def open(self, create: bool = False) -> "Root":
        if self.meta_path.is_file():
            try:
                self.meta = json.loads(paths.read_text(self.meta_path) or "{}")
            except (ValueError, TypeError):
                self.meta = {}
                self.readonly = True
                self.reason = "root.json-corrupt"
                return self
        if not self.meta:
            if not create:
                self.readonly = True
                self.reason = "root-not-initialized"
                return self
            self._init_meta()
        schema = self.meta.get("schema_version")
        if schema != SCHEMA_VERSION:
            self.readonly = True
            self.reason = "schema-mismatch:%s" % schema
            return self
        if not paths.probe_writable(self.path):
            self.readonly = True
            self.reason = "root-not-writable"
        return self

    def _init_meta(self) -> None:
        self.meta = {
            "root_id": paths.fingerprint(str(self.path), paths.now())[:16],
            "schema_version": SCHEMA_VERSION,
            "created_at": paths.now(),
        }
        paths.write_atomic(self.meta_path,
                           json.dumps(self.meta, ensure_ascii=False, indent=2))
        # root.json 是自证的根基（init 幂等 = root_id 不漂）：立即落盘，
        # 不进合批窗口（屏障语义见 paths.sync_writes）。
        paths.sync_writes()

    def readonly_payload(self) -> dict:
        return {"ok": False, "readonly": True, "reason": self.reason,
                "root": str(self.path)}

    # ---- 路径 ----
    @property
    def memories(self) -> Path:
        return self.path / "memories"

    @property
    def detail(self) -> Path:
        return self.memories / "detail"

    @property
    def pending(self) -> Path:
        return self.memories / "pending"

    @property
    def quarantine(self) -> Path:
        return self.memories / "quarantine"

    @property
    def user_candidates(self) -> Path:
        return self.memories / "user_candidates"

    @property
    def db(self) -> Path:
        return self.path / "eco.db"

    @property
    def catalog_dir(self) -> Path:
        return self.path / ".eco" / "catalog"

    @property
    def packs_dir(self) -> Path:
        return self.path / "packs"

    @property
    def memory_md(self) -> Path:
        return self.memories / "MEMORY.md"

    @property
    def user_md(self) -> Path:
        return self.memories / "USER.md"

    # ---- 便捷 ----
    # ledger 惰性 import（v3.4.2 热点 cli_startup_import_chain）：账本模块拖着
    # sqlite3（import ~6ms），version/l1/charter/route 等不碰库的快路径不付这笔。
    def connect(self):
        from . import ledger
        return ledger.open_rw(self.db)

    def connect_ro(self):
        from . import ledger
        return ledger.open_ro(self.db)

    def items(self) -> list[dict]:
        """全部 detail 条目（含已降级/已取代的——调用方按 status/fate 过滤）。"""
        return store.load_detail(self.detail)

    def item(self, ident: str) -> dict | None:
        """按 id 取一条记忆。

        **必须做 id 校验**：`memory_load` 的 id 来自模型，直接拼路径等于把
        "读根内/根外任意 .md"暴露给模型（实测 `load ../PRIVATE` 能读出根内其它
        文件，`load ../../secret` 能读根外文件，绝对路径也吃）。
        """
        ident = str(ident or "").strip()
        if not _SAFE_ID.fullmatch(ident):
            return None
        p = self.detail / (ident + ".md")
        if p.is_file():
            text = paths.read_text(p)
            why = store.damage_reason(text)
            if why:
                # 损坏条目**不假装可读**：返回 None → 上层给"没有这条记忆"。
                # 否则门④ 会拿坏文件的"全文当正文"回写，造出两个 frontmatter 块。
                return None
            fm, body = store.parse_frontmatter(text)
            return {"path": p, "name": p.stem, "fm": fm, "body": body,
                    "type": store.norm_type(fm.get("type", "")),
                    "status": (fm.get("status") or "active").strip().lower(),
                    "scope": store.norm_scope(fm.get("scope")) if fm.get("scope") else "global"}
        for it in self.items():
            if it["fm"].get("id") == ident:
                return it
        return None

    def write_item(self, name: str, fm: dict, body: str) -> Path:
        """写一条 detail。**同样校验 name**（它会变成文件名）。

        两档放行（2026-10-31 修「跑一次四门」全灭）：
        - 新建：名字必须整体匹配 _SAFE_ID（ASCII），模型/数据永远造不出
          带分隔符或中文的新文件名；
        - 存量重写：旧版 slug 允许中文（本机 detail 274 条里 233 个中文名，
          实测门②挤出到一条 2026-10-17 的中文条目就整场 ValueError）。对
          **已存在**的同名文件允许原位重写——名字来自遍历现有条目而非模型
          输入，且无路径分隔符、不新建路径，威胁面（load 拼 path 读任意文件）
          与新建校验完全不同。分隔符 / `..` / 空名仍然无条件拒绝。
        """
        name = str(name or "").strip()
        if not _SAFE_ID.fullmatch(name):
            unsafe = (not name or name in (".", "..")
                      or "/" in name or "\\" in name or "\x00" in name)
            p = self.detail / (name + ".md")
            if unsafe or not p.is_file():
                raise ValueError("不安全的条目名：%r" % name)
        p = self.detail / (name + ".md")
        paths.write_atomic(p, store.dump_frontmatter(fm, body))
        return p

    # ---- 子目录懒建 ----
    def ensure_dirs(self) -> None:
        for d in (self.detail, self.pending, self.quarantine, self.user_candidates,
                  self.catalog_dir, self.path / ".eco"):
            d.mkdir(parents=True, exist_ok=True)


def init_root(path: Path | str) -> Root:
    """建根（幂等）。已存在则只做自证，不重写 meta（否则 root_id 会漂）。"""
    root = Root(path)
    fresh = not root.meta_path.is_file()
    root.path.mkdir(parents=True, exist_ok=True)
    root.ensure_dirs()
    root.open(create=True)
    conn = root.connect()
    try:
        if fresh:
            from . import ledger
            ledger.event(conn, "init", str(root.path), "root_id=%s" % root.meta.get("root_id"))
            conn.commit()
    finally:
        conn.close()
    return root
