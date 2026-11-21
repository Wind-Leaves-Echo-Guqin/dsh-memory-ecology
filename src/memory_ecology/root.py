"""root —— 一个数据根（自证 + 只读降级 + 路径）与 detail 条目模型。

自证机制（A2A §7-5 把"禁止设全局根"这条纪律换成机制）：
  - 根内 `.eco/root.json` 保存 `{root_id, schema_version, created_at}`；
  - 任何写操作前 `probe_writable()`（探针名带 pid），失败 → `readonly=True` + 原因；
  - schema 不匹配 → 只读降级，**不迁移、不删除**（迁移必须显式 `migrate` 子命令）；
  - 只读时所有写命令返回 `{ok:false, readonly:true, reason}`，退出码 3，绝不抛异常。

root registry / per-root ACL（⑮ 引擎级隔离@零服务器，M5-G4-1，模块尾段）：
  - 根内 `.eco/registry.json`（root_id+owner 租户归因）与 `.eco/acl.json`
    （per-root 访问规则），由 `open()` 里的启动校验器按**四类损毁 fail-closed
    必拒启**：解析损坏 / 形态畸形 / schema 漂移 / 交叉自证不符——损坏的
    授权配置绝不许被当成"没配 ACL"放行；文件缺席 = 存量根，零影响。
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
        # 启动校验器的损伤记录（四类损毁判定结果，非空 = 拒启）：
        # [{"file": "registry.json", "cls": 1..4, "why": "<token>"}, ...]。
        # health/GUI 从这里读损伤明细（reason 只带第一条，明细必须可查）。
        self.damage: list[dict] = []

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
        # 严格 int 判型（M5-G4 评审必改，与 _registry_damage 同款）：bool==1、
        # float==1.0 的等值洞——JSON true/1.0 手植形态曾判等放行，schema 守卫
        # 对非整数形态失守。
        if not isinstance(schema, int) or isinstance(schema, bool) \
                or schema != SCHEMA_VERSION:
            self.readonly = True
            self.reason = "schema-mismatch:%s" % schema
            return self
        # ⑮ 启动校验器（M5-G4-1）：registry/acl 四类损毁必拒启（fail-closed）。
        # 排在可写探测之前——损毁是比"不可写"更根本的拒绝原因；root 照常返回
        # 而不是抛异常（模块头纪律），这样 `eco health` 才能如实亮出损伤明细
        # （root.damage），写命令则由既有只读阀统一拒绝（readonly_payload）。
        self.damage = validate_startup(self)
        if self.damage:
            self.readonly = True
            self.reason = self.damage[0]["why"]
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
        # damage 只在拒启根上出现（⑮ damage 标记）：健康根载荷逐字节不动
        # （test_write_pipeline 的管线阀↔cli 阀同载荷断言与 sa 契约都钉着它）。
        return {"ok": False, "readonly": True, "reason": self.reason,
                "root": str(self.path),
                **({"damage": self.damage} if self.damage else {})}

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
            # 单文件读走 store 透明挂点（2026-11-20 评审必改 2）：vault 根上
            # detail 单文件经 recover fallback 收编成密文后，直连 read_text
            # 会把 fm+gAAAA token 当正文读出（cmd_load/门④ merge/contradiction
            # /dedup/distill_md 全部经本方法取单条）。strict + OSError → None：
            # 与下方 damage_reason 同一口径——损坏条目不假装可读。
            try:
                text = store.md_read(self.path, p, strict=True)
            except OSError:
                return None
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
        # 形态自证（2026-11-20 评审必改 4④）：本面按明文落盘（写面未挂，见
        # vault.py「未挂」清单）——盘上目标已是密文形态时明文覆盖 = 毁真相
        # 源（vault 根密文旧版无第二份），炸响拒绝，不依赖 root.json 可读。
        from . import vault
        vault.assert_plain_target(self.path, p)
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


# ── root registry / per-root ACL（⑮ 引擎级隔离@零服务器，M5-G4-1）───────
#
# 蓝图 §4⑮ 机制行：「root registry+owner；视图按 owner 过滤；vault per-tenant
# 密钥独立路径；启动校验器四项（fail-closed）」。本段交付 registry+ACL 数据面
# 与启动校验器；ACL 操作面强制已接线（评审必改②接线批：cli.main 消费
# `_ACL_FACES` 命令→动作白名单，拒在 dispatch 之前、内容零副作用；四轮
# 评审必改①收口第二入口——serve.handle_request/_acl_denial 消费同一张
# 表同一评估语义，serve 面不再在 ACL 轴外）——`acl_allows` 判定语义仍
# 单源在本文件，接线层不复制判定。视图层按 owner 过滤仍未落（显式留账，
# 见 CHANGELOG 接线批）。
#
# 文件形态（都在根内 `.eco/`，与 root.json 同一信任边界）：
#   .eco/registry.json  {"schema_version", "root_id", "owner", "created_at"}
#     ——租户归因锚点：root_id 必须与 root.json 自证一致（交叉自证，注册表
#     搬错根/手植身份在 open() 即拒）；owner 必须非空（匿名注册没有归因面）。
#   .eco/acl.json       {"schema_version", "rules": [{subject, actions, effect}]}
#     ——per-root 访问规则：subject 精确匹配（无通配；--role 自声明的威胁
#     模型与 _role_allows 同口径，见 store.py），action 白名单三面，effect
#     只认 allow|deny。评估 = deny 优先 + 默认拒绝；ACL 缺席 = 存量根全放行。
#
# **启动校验器四类损毁必拒启**（挂上限表 ⑮「损毁配置四类必拒启」）：
#   类 1 解析损坏     —— 文件在场但不是合法 JSON；
#   类 2 形态畸形     —— 顶层非对象 / 必需键缺失或类型错（acl 规则畸形归此类）；
#   类 3 schema 漂移  —— schema_version ≠ 当前（根级"只读降级不迁移"纪律延伸）；
#   类 4 交叉自证不符 —— registry.root_id ≠ root.json.root_id（身份对不上）；
#     锚（root.json）拿不出可对表的身份（root_id 缺失/空串）时同样拒：
#     不可证实的身份不许生效（实测手植无 root_id 的锚 + 任意 registry 可
#     静默跳过类 4 放行——校验器内部的 fail-open，与 ⑥ load_circles 洞同族）。
#   拒启语义与既有只读阀同款：`readonly=True` + reason 取第一条损伤 why，
#   damage 明细在 `root.damage`（health 亮灯的读数）——绝不抛异常。
#   文件**缺席不校验**：存量根零影响（向后兼容硬要求，四类只对在场文件判定）。
#   修复通道 = 手改回合法形态（与 root.json-corrupt 同一通道，open 不放行就
#   是不放行，没有"带病运行"档）。

REGISTRY_SCHEMA = 1
ACL_SCHEMA = 1
# 操作面白名单（⑥ 泄漏矩阵的角色×操作轴的核面）：读 / 写 / 管理三面。
# 不设 "exec" 之类——白名单外的 action 在评估时一律拒（未知操作不许借道放行）。
ACL_ACTIONS = ("read", "write", "admin")
ACL_EFFECTS = ("allow", "deny")


def _registry_root(root) -> Path:
    """registry/acl 路径的根归一：Root 或裸 Path 都收（health 只拿得到 path）。"""
    return root.path if isinstance(root, Root) else Path(root)


def registry_path(root) -> Path:
    return _registry_root(root) / ".eco" / "registry.json"


def acl_path(root) -> Path:
    return _registry_root(root) / ".eco" / "acl.json"


def _registry_damage(data, root_id) -> tuple[int, str] | None:
    """registry.json → (类, why) 或 None（健康）。类号见模块尾段四类定义。"""
    if not isinstance(data, dict):
        return (2, "registry-invalid")
    schema = data.get("schema_version")
    # 严格 int 判型（M5-G4 评审必改）：键缺失**和**非整数形态（JSON true——
    # bool==1、1.0——float==1 的等值洞，手植形态曾判等通过）都归类 2 形态
    # 畸形、不算漂移；漂移判定只对真整数生效（同函数 owner/root_id 的严格
    # isinstance 同纪律）。
    if not isinstance(schema, int) or isinstance(schema, bool):
        return (2, "registry-invalid")
    if schema != REGISTRY_SCHEMA:
        return (3, "registry-schema:%s" % schema)
    rid = data.get("root_id")
    if not isinstance(rid, str) or not rid.strip():
        return (2, "registry-invalid")
    if root_id and rid != root_id:
        # 类 4（交叉自证）：registry 声明的身份必须与 root.json 一致——这是
        # registry 区别于普通配置的地方：它声明的就是"这是谁的根"，对不上
        # 说明注册表被搬错根/手植，不能让它以"某租户的身份"继续生效。
        return (4, "registry-root-id-mismatch")
    owner = data.get("owner")
    if not isinstance(owner, str) or not owner.strip():
        return (2, "registry-invalid")
    return None


def _acl_rules_errors(rules) -> list[str]:
    """acl 规则逐条校验（写侧整份拒绝与读侧类 2 判定共用这一份口径）。"""
    errs: list[str] = []
    if not isinstance(rules, list):
        return ["rules 必须是数组"]
    for i, r in enumerate(rules):
        if not isinstance(r, dict):
            errs.append("rules[%d] 不是对象" % i)
            continue
        subject = r.get("subject")
        if not isinstance(subject, str) or not subject.strip():
            errs.append("rules[%d].subject 必须是非空字符串" % i)
        if r.get("effect") not in ACL_EFFECTS:
            errs.append("rules[%d].effect 必须是 allow|deny（得到 %r）"
                        % (i, r.get("effect")))
        acts = r.get("actions")
        if (not isinstance(acts, list) or not acts
                or any(not isinstance(a, str) or a not in ACL_ACTIONS for a in acts)):
            errs.append("rules[%d].actions 必须是白名单内非空动作数组 %s"
                        % (i, str(ACL_ACTIONS)))
    return errs


def _acl_damage(data) -> tuple[int, str] | None:
    """acl.json → (类, why) 或 None（健康）。类 4 不适用（无身份可交叉自证）。"""
    if not isinstance(data, dict):
        return (2, "acl-invalid")
    schema = data.get("schema_version")
    # 严格 int 判型（同 _registry_damage：键缺失/非整数形态归类 2，等值洞
    # true/1.0 不再判等通过）。
    if not isinstance(schema, int) or isinstance(schema, bool):
        return (2, "acl-invalid")
    if schema != ACL_SCHEMA:
        return (3, "acl-schema:%s" % schema)
    errs = _acl_rules_errors(data.get("rules"))
    if errs:
        return (2, "acl-invalid")
    return None


def validate_startup(root) -> list[dict]:
    """启动校验器（⑮ fail-closed）：registry/acl 两文件按四类损毁判定。

    返回损伤记录列表（空 = 健康）；`Root.open` 据非空结果拒启，damage 明细
    留在 `root.damage` 给 health 亮灯。文件缺席 = 存量根，零记录（向后兼容
    硬要求）。判空文件 `or "{}"` 与 root.json 同口径：读失败（权限等）按
    "{}" 判 → 形态畸形拒启，不假装健康。
    """
    base = _registry_root(root)
    rid = (root.meta or {}).get("root_id") if isinstance(root, Root) else None
    dmg: list[dict] = []
    rp = base / ".eco" / "registry.json"
    if rp.is_file():
        try:
            reg = json.loads(paths.read_text(rp) or "{}")
        except (ValueError, TypeError):
            dmg.append({"file": "registry.json", "cls": 1, "why": "registry-corrupt"})
        else:
            hit = _registry_damage(reg, rid)
            if hit:
                dmg.append({"file": "registry.json", "cls": hit[0], "why": hit[1]})
            elif isinstance(root, Root) and not rid:
                # 类 4 fail-closed 补口（重做轮实测洞）：锚身份拿不出来时
                # registry 声明的"这是谁的根"无法证实——不许静默跳过类 4 当
                # 它健康（手植无 root_id 的 root.json 曾借这道跳过放行任意
                # registry）。裸 Path 调用方无锚可读，维持跳过口径（文档化）。
                dmg.append({"file": "registry.json", "cls": 4,
                            "why": "registry-root-id-unverifiable"})
    ap = base / ".eco" / "acl.json"
    if ap.is_file():
        try:
            acl = json.loads(paths.read_text(ap) or "{}")
        except (ValueError, TypeError):
            dmg.append({"file": "acl.json", "cls": 1, "why": "acl-corrupt"})
        else:
            hit = _acl_damage(acl)
            if hit:
                dmg.append({"file": "acl.json", "cls": hit[0], "why": hit[1]})
    return dmg


def write_registry(root: "Root", owner: str) -> Path:
    """写 `.eco/registry.json`（唯一写入口）。**先自证后注册**：root_id 取自
    root.json meta（未 open/init 的根拒收——注册表不许虚构身份）；owner 空 =
    匿名注册拒收（⑮ 归因锚点）。重写即重置 created_at（owner 变更 = 新登记，
    birth 时间不承诺延续；root_id 不变，交叉自证不受影响）。"""
    owner = str(owner or "").strip()
    if not owner:
        raise ValueError("registry owner 不能为空（⑮ 租户归因锚点，匿名注册拒收）")
    if not root.meta.get("root_id"):
        raise ValueError("root 未自证（先 open/init）：registry.root_id 必须取自 root.json")
    p = registry_path(root)
    if p.is_file():
        paths.backup_before_write(p, tag="改 registry 前")
    paths.write_atomic(p, json.dumps(
        {"schema_version": REGISTRY_SCHEMA, "root_id": root.meta["root_id"],
         "owner": owner, "created_at": paths.now()},
        ensure_ascii=False, indent=2) + "\n")
    # registry 与 root.json 同为自证根基：立即落盘，不进合批窗口（屏障语义
    # 见 _init_meta 同款注释）。
    paths.sync_writes()
    return p


def write_acl(root: "Root", rules: list[dict]) -> Path:
    """写 `.eco/acl.json`（唯一写入口）。**先整份校验**（save_circles 同款
    纪律）：任何非法规则整体拒绝、不落盘——不写"半对"的 ACL（否则下次
    open 直接拒启，坏规则连修的窗口都没有）。"""
    errs = _acl_rules_errors(rules)
    if errs:
        raise ValueError("; ".join(errs))
    p = acl_path(root)
    if p.is_file():
        paths.backup_before_write(p, tag="改 acl 前")
    paths.write_atomic(p, json.dumps(
        {"schema_version": ACL_SCHEMA, "rules": rules},
        ensure_ascii=False, indent=2) + "\n")
    paths.sync_writes()
    return p


def acl_allows(root, subject: str | None, action: str) -> bool:
    """per-root ACL 判定原语（纯读，不写不改；操作面强制已接进 cli.main
    与 serve 两入口——同一张 _ACL_FACES 白名单，serve 面由 handle_request
    的 _acl_denial 消费（四轮评审必改①收口第二入口）；评估语义在这里
    单源钉死）。

    fail-closed 三条：
      - acl.json 缺席 → True（存量根 = 单用户本地形态，向后兼容硬要求）；
      - 文件损坏 / 形态畸形（四类损毁任一）→ False——说不清的授权语义宁可
        全拒，绝不许被当成"空 ACL = 全放行"（load_circles 洞的同型教训）；
      - 评估 deny 优先、默认拒绝：subject 精确匹配（大小写敏感、无通配），
        命中 deny 且该 deny **声明了本 action** → 终局拒（deny 只压它声明
        的面，读面 deny 不连带写面）；无任何 allow 命中 → 拒。subject=None
        （不带身份的旧调用方）不需要特判——规则校验禁止空 subject，None
        永远匹配不到规则，自然落进默认拒绝（ACL 在场即显式声明模式，匿名
        不吃 legacy 全放行）。
    action 不在白名单 → 拒。
    """
    p = acl_path(root)
    if not p.is_file():
        return True
    try:
        data = json.loads(paths.read_text(p) or "{}")
    except (ValueError, TypeError):
        return False
    if _acl_damage(data):
        return False
    if action not in ACL_ACTIONS:
        return False
    allow = False
    for r in data.get("rules", []):
        if r.get("subject") != subject:
            continue
        if r.get("effect") == "deny" and action in r.get("actions", []):
            return False
        if action in r.get("actions", []):
            allow = True
    return allow
