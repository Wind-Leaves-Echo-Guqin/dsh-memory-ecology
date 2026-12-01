"""sea —— 记忆海（R9 · M2-G1-2）：海面 = 同一 store 的投影，零并行存储。

R9 三原则（docs/记忆海与知识网-设计-R9.md §1，蓝图 §7 保留）在本模块的兑现：
  1. **不造第三套并行存储**：海条目就是 detail frontmatter 格式（零 schema 新发明；
     R9 拍板 #2 新枚举 `status: sea`），住在 `memories/sea/<scope>/<yyyy-mm>/` 树上
     （拍板 #1 新建，不改造 archive/）。入海/提回是**移动不是复制**——单一副本随之
     换位；账走 eco.db 既有 gate4 枚举（dormant→demote / archived→archive / 提回→
     bring_back），**不新增动作枚举、不动 ledger.py**（ACTIONS 是唯一事实源，R4 的
     CHECK 世代纪律不许旁路）。本模块零建表：eco.db 整个不在场时海照样可读可检
     ——「sea 内容皆账本/FS 派生」的正面判据（tests/test_sea.py 钉住）。
  2. **海里默认不进上下文**：catalog 物化永不包含海条目——`status: sea` ≠ `active`，
     retrieve.catalog_payload 的既有过滤天然挡住；本模块钉住这条（回归钉测）并保证
     海条目根本不进 catalog 的 universe（root.items() 只读 detail 树）。进上下文的
     唯一通道 = 显式检索命中 + hit 计账（唤醒）。
  3. **检索单源**：海检索走 recipe（默认配方）→ recipe.run → retrieve.search 混合
     引擎（2026-11-12 拍板：海 v1 直上混合——不另立「先词面后向量」的海专用路径，
     也不建 R9 §2.2 草案的 sea_embedding 表：向量/图能力经 retrieve.register_channel
     复用，缺席不假装）。海不重新发明打分/融合/降级逻辑。

面归属（蓝图 ⑦「面判定=frontmatter 字段+目录位置」「归属纯函数 golden」）由
`is_sea` 裁决：status: sea ∧ 文件位于 memories/sea/ 树下，**双钉缺一不可**——
只改 frontmatter 不挪位置的「假海」与只挪位置不改状态的「漏网」都不算海
（fail-closed 隐身，绝不猜）；漂移态经 search 账的 drifted 计数可见。

已知边界（如实写明；接线随后继批次——store.WritePipeline「先原语后接线」同款节奏）：
  · 门④ 第三去向与 `eco sea` CLI 面未接线：sink/bring_up/search 是原语，gates/cli
    的调用点属后继批次；
  · 海宇宙尚未进 mem_fts 词面索引（该索引的重建/增量归属 detail 侧接线）：本批
    海检索的词面通道对海宇宙「咨询了但宇宙过滤后为零」（channels 账如实），实际
    排序由 scan 通道（海 v1 规模 ≤ retrieve.SCAN_JOIN_MAX）承担；海树超大时引擎
    自己的零命中 degraded 旗标照常出账；
  · 「唤醒 N 次后提回」的 N 判定与自动触发属门②/门④ 接线，本模块只做显式提回。
  · R9 §2.4「跨圈检索命中海条目同样记 circle_hit（驯化晋升的账继续记）」
    在本模块缺席（2026-11-30 组修批评审必改 #3 留账，接线验收不得静默缺
    失）：search 的唤醒计账只写 hit 行（woken）——search() 无圈路由入参，
    circle_hit 账属 f9b5ebb 圈机制的接线面，随圈接线批次补。
  · sink 写面防线缺口留账（2026-11-30 组修批评审 security，接线批防漏）：
    sink 的 target_dir=sea_dir(root)/scope/month 是纯拼接即 mkdir+rename，
    无 load 读侧同款 junction/symlink resolve 复核（本文件 load 的越界
    收口段）——scope/month/name 均来自现有条目而非模型直接输入，但海树内
    目录被 junction 指向根外时 rename 会把条目送出海树（写侧越局面）。接
    线批接 sink 进 CLI/工具面时**同批补对称 resolve 复核**，不得静默缺席。
"""
from __future__ import annotations

from pathlib import Path

from . import ledger, paths, recipe, retrieve, similarity, store

SEA_STATUS = "sea"      # R9 拍板 #2：新枚举 status: sea（查询显式、fail-closed）
SEA_DIRNAME = "sea"     # memories/sea/（R9 拍板 #1：新建，不改造 archive/）
RECIPE_NAME = "sea"     # 海检索默认配方的名字（配方 = 引擎缺省参数面）

# 入海放行的状态集：dormant/archived 是门④ 降级的正规前态；sea = 上次入海
# 「改完 frontmatter 未及移动」的半态（重跑幂等补挪，见 sink 注）。
_SINKABLE_STATUS = ("dormant", "archived", "sea")


def sea_dir(root) -> Path:
    """海树位置：`<root>/memories/sea/`。root 收 Root（有 .memories）或任意路径。"""
    mem = getattr(root, "memories", None)
    return Path(mem) / SEA_DIRNAME if mem is not None else Path(root) / "memories" / SEA_DIRNAME


def is_sea(item: dict, root) -> bool:
    """面归属纯函数（蓝图 ⑦「面判定=frontmatter 字段+目录位置」的 sea 分支）。

    **双钉缺一不可**：frontmatter `status: sea` ∧ 文件位于 memories/sea/ 树下。
      · 只改 frontmatter 不挪位置（detail 树里的 status: sea「假海」）→ False：
        目录看不见它（≠active）、海检索也够不着它——fail-closed 隐身，绝不静默
        放宽进任何一个面；
      · 只挪位置不改状态（sea 树里 status≠sea 的「漏网」）→ False：不是海，
        不许被海检索/bring_up 当海成员捞起。
    纯路径运算、零 IO；同输入恒同输出（golden 断言钉在 tests/test_sea.py）。
    """
    fm = item.get("fm") or {}
    if str(fm.get("status") or "").strip().lower() != SEA_STATUS:
        return False
    p = item.get("path")
    if p is None:
        return False
    try:
        Path(p).relative_to(sea_dir(root))
    except ValueError:
        return False
    return True


def load(root, damaged: list | None = None) -> list:
    """海宇宙：memories/sea/ 树下全部可解析条目（FS 真相，账本零参与）。

    复用 store.load_detail 逐月目录读取——损坏判定（H2）/控制字符清洗/空正文
    跳过全走同一口径，本模块零第二份解析器；`damaged` 传列表时逐目录顺带收集
    （语义与 detail 侧一致：损坏文件不进宇宙、只进清单）。scope/month 目录只是
    布局（R9 §2.2），不参与归属判定——归属唯一判据是 is_sea 双钉。eco.db 不在
    场时照常可读：海不依赖任何海私有存储（零并行存储的正面判据）。

    越界收口（2026-11-16 评审 security #3）：只收 resolve 后**仍落在海树内**
    的普通文件——海树内的目录联接（junction）/symlink 指向根外时，越界文件
    不进宇宙（也就够不着 bring_up/search 的注入面）；is_sea 的位置钉是纯路径
    字符串运算（零 IO，golden 钉测），拦不住 junction，越界防线归本遍历单点。
    """
    d = sea_dir(root)
    if not d.is_dir():
        return []
    base = d.resolve()
    leafs: set = set()
    for p in d.rglob("*.md"):
        if not p.is_file():
            continue
        try:
            p.resolve().relative_to(base)
        except OSError:
            continue   # resolve/read 都够不着 → 不猜，与损坏清单同一口味
        except ValueError:
            continue   # 树外（junction/symlink 越界）→ 不进宇宙
        leafs.add(p.parent)
    items: list = []
    for leaf in sorted(leafs, key=str):
        items.extend(store.load_detail(leaf, damaged))
    return items


def _movable_name(name: str) -> bool:
    """移动目标名的拒绝集——与 root.write_item 的不安全名判据同口径（名字拼进
    路径；海内名字来自遍历现有条目而非模型输入，但分隔符/.. /\\x00 无条件拒绝，
    防线不省）。"""
    return bool(name) and name not in (".", "..") and \
        "/" not in name and "\\" not in name and "\x00" not in name


def sink(root, ident, reason: str = "") -> dict:
    """入海：门④ 降级第三去向的原语（R9 §2.3：archive 满龄 → sea；只降级不删除）。

    只收 dormant/archived 条目——active 条目必须先过门④（海是沉底，不是绕过
    治理的旁路）；fate=superseded/merged 拒收（已被取代/合并的内容不许经海复活，
    取回通道在幸存者条目）。`status: sea` 的 detail 条目 = 上次入海的半态，重跑
    本函数幂等补挪（sea_at 不刷新）。

    顺序即内容安全序：先查后写——碰撞目标（scope/月分区/名字）在 write 前全部
    可算，碰撞检查赶在 write_item 之前（拒收路径原文件零改动；2026-11-16 评审：
    检查后置曾把原文件改写成 sea 半态，条目双面隐身、重跑恒撞）；再在 detail
    原位写好 sea frontmatter（崩溃 → detail 树里多一个 status:sea 文件，is_sea
    位置钉未咬 → 不可见，重跑补挪），sync_writes 后移动（移动后海内文件是唯一
    副本——移动不是复制，零并行存储），最后落 gate4 账（dormant→demote /
    archived→archive，note 带 sink-to-sea）——账落后于内容，任何崩溃点都不产生
    「有账无内容」的幽灵。

    反向窗口（如实登记，2026-11-30 组修批评审必改 #2；bring_up 侧同款成段
    登记对称）：rename 成功而 review_log/commit 抛错（busy_timeout 到点/
    盘满等）→ **有内容无账**：条目已入海树、detail 侧已无副本，gate4 账行
    0 行；重跑本函数 not-found（root.item 只读 detail 树，够不着海内副本，
    探针实证 {'ok': False, 'error': 'not-found'} 且账不补）——与「无账无
    内容」不同，不可幂等自愈。手工修复路径：① 直接补账——手工落一笔 gate4
    账（ledger.review_log(conn, "<demote|archive>", name, "sink-to-sea …")
    后 commit，一跳，内容不动；action 按入海前态：dormant=demote、
    archived=archive）；② 重走全流程——手工把海内文件挪回 detail 树
    （root.item 按名可达即可；status: sea 文件在 detail 树是 is_sea 双钉
    拦下的「假海」，中转态安全）后重跑本函数，半态重跑路径自动补挪+补账
    （无历史账行时 action 回落 demote；账面完整但多两跳）。窗口宽度 =
    rename 到 commit 之间，仅一笔账的间隙；「海树带 sea_at 文件 ∧ 无对应
    sink 账行 → 补账」的收敛扫描仿 store.replay_pending，属接线批次（与
    bring_up 侧的崩溃恢复扫描同款收口）。吃 Root（root.item/write_item/
    connect）。
    """
    if getattr(root, "readonly", False):
        return root.readonly_payload()
    it = root.item(str(ident or "").strip())
    if it is None:
        return {"ok": False, "error": "not-found", "id": ident}
    name = it["name"]
    if not _movable_name(name):
        return {"ok": False, "error": "unsafe-name", "name": name[:80]}
    status = it.get("status") or "active"
    fate = str(it["fm"].get("fate") or "").strip().lower()
    if fate in ("superseded", "merged"):
        return {"ok": False, "error": "not-sinkable",
                "detail": ("fate=%s 的条目已被取代/合并——取回通道在幸存者条目，"
                           "不许经海复活" % fate)}
    if status not in _SINKABLE_STATUS:
        return {"ok": False, "error": "not-sinkable",
                "detail": ("海是门④ 降级的第三去向（dormant/archived → sea）；"
                           "status=%s 请先走门④ 复核降级" % status)}
    reason = store.one_line(reason)   # 边界收口：\r\n/控制字符剥净（键注入防线）
    fm = dict(it["fm"])
    # 月分区取值与向量档同键同源（similarity.vec_month_of：created/first_seen →
    # YYYY-MM，缺失/垃圾串 → unknown）——分区派生不两处写。
    month = similarity.vec_month_of(fm)
    scope = it.get("scope") or "global"
    target_dir = sea_dir(root) / scope / month
    target = target_dir / (name + ".md")
    if target.exists():
        return {"ok": False, "error": "sea-collision", "path": str(target)}
    if status != "sea":   # 半态重跑：frontmatter 已就位，不刷新 sea_at
        fm["status"] = SEA_STATUS
        fm["sea_at"] = paths.now()
        fm["sea_reason"] = reason or "gate4-third-destination"
        root.write_item(name, fm, it["body"])
        paths.sync_writes()   # 移动前把 detail 侧重写落盘（屏障语义，paths.sync_writes 注）
    try:   # OS 面失败与既有 {'ok':False,...} 回执契约同形（2026-11-30 评审
        # robustness：mkdir/rename 曾裸抛 OSError/FileExistsError）——rename
        # 失败原文件原位未动，半态/重跑语义不变；成功后落账失败仍是上文登记
        # 的反向窗口，此处不吞。
        target_dir.mkdir(parents=True, exist_ok=True)
        it["path"].rename(target)
    except OSError as e:
        return {"ok": False, "error": "io-error", "path": str(target),
                "detail": str(e)[:120]}
    conn = root.connect()
    try:
        action = "demote" if status == "dormant" else "archive"
        if status == "sea":   # 半态重跑：原态不可从 frontmatter 得知 → 按历史账行回溯
            row = conn.execute(
                "SELECT action FROM ledger_events WHERE gate='gate4' "
                "AND subject_id=? AND action IN ('demote','archive') "
                "ORDER BY rowid DESC LIMIT 1", (name,)).fetchone()
            action = row[0] if row else "demote"
        ledger.review_log(conn, action,
                          name, "sink-to-sea %s/%s %s" % (scope, month, reason[:60]))
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "sunk": name, "sea_path": str(target)}


def bring_up(root, ident, reason: str = "") -> dict:
    """提回（R9 §2.3 bring-sea-up，对齐 gates.bring_back：留一笔账，不伪装没沉过）。

    海 → detail：status 回 active、fate 回 retained、last_verified 刷新（bring_back
    同款三键），sea_at/sea_reason 留作历史（与 bring_back 保留 bring_back_at 同口径）。
    落账走 gate4 既有枚举 bring_back。「唤醒 N 次后提回」的 N 判定与自动触发属
    门②/门④ 接线（模块 docstring 已知边界），这里只做显式提回。

    崩溃窗口（如实登记；sink 侧有「账落后于内容、任何崩溃点都无幽灵」的成段
    论证，提回方向相反、窗口留在账侧）：写侧顺序 = 海内重写 active 半态 →
    rename → review_log+commit——rename 成功而账未落即崩溃 → **有内容无账**：
    条目已在 detail 树、面态齐备（active + sea_up_at，可见可用），只缺一笔
    bring_back 账；且重跑本函数 not-found（海侧已无副本，无法像 sink 半态那样
    幂等自补）。手工修复路径：① 直接补账——手工落一笔 gate4 bring_back
    （ledger.review_log(conn, "bring_back", name, …)，一跳，内容不动）；
    ② 重走全流程——手工把 detail 文件 frontmatter 改回 dormant 后 sea.sink →
    sea.bring_up（账面完整但多两跳，评审建议的 bring_up+再 sink 路线）。窗口
    宽度 = rename 到 commit 之间，仅一笔账的间隙；接线批次若要收窄，把落账挪进
    rename 前同一事务不可行（文件系统移动不参与 sqlite 事务），只能靠崩溃恢复
    扫描（detail 树带 sea_up_at 且无对应 bring_back 账行 → 补账），属接线批次。

    半态对称：sea 树里 status=active 且带 sea_up_at 的文件 = 上次提回「改完
    frontmatter 未及移动」的半态——重跑本函数幂等补挪（sea_up_at 不刷新）。无
    sea_up_at 的非海文件（手放的漂移态）拒收——海面成员资格由 is_sea 双钉裁决，
    本原语不猜。顺序与 sink 同课：先查后写（detail 碰撞目标在重写前可算——
    检查后置曾把海内原文件改写成 active 半态，2026-11-16 评审）。吃 Root。
    """
    if getattr(root, "readonly", False):
        return root.readonly_payload()
    ident = str(ident or "").strip()
    it = None
    for row in load(root):
        if ident and ident in (str(row["fm"].get("id") or ""), row["name"]):
            it = row
            break
    if it is None or not _upable(it, root):
        return {"ok": False, "error": "not-found", "id": ident}
    name = it["name"]
    if not _movable_name(name):
        return {"ok": False, "error": "unsafe-name", "name": name[:80]}
    reason = store.one_line(reason)   # 边界收口：\r\n/控制字符剥净（键注入防线）
    fm = dict(it["fm"])
    target = root.detail / (name + ".md")
    if target.exists():
        return {"ok": False, "error": "detail-collision", "path": str(target)}
    if str(fm.get("status") or "").strip().lower() != "active":   # 半态重跑不重写
        fm["status"] = "active"
        fm["fate"] = "retained"
        fm["last_verified"] = paths.today()
        fm["sea_up_at"] = paths.today()
        fm["sea_up_reason"] = reason or "manual"
        paths.write_atomic(it["path"], store.dump_frontmatter(fm, it["body"]))
        paths.sync_writes()   # 移动前把海内重写落盘（屏障语义）
    try:   # OS 面失败与既有 {'ok':False,...} 回执契约同形（sink 侧同款守卫；
        # 2026-11-30 评审 robustness：rename 曾裸抛 OSError/FileExistsError）
        it["path"].rename(target)
    except OSError as e:
        return {"ok": False, "error": "io-error", "path": str(target),
                "detail": str(e)[:120]}
    conn = root.connect()
    try:
        ledger.review_log(conn, "bring_back", name,
                          "from-sea %s" % ((reason or "manual")[:60],))
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "raised": name, "detail_path": str(target)}


def _upable(row: dict, root) -> bool:
    """bring_up 的放行判据：正规海成员（is_sea 双钉）或本原语自己的提回半态
    （status=active ∧ sea_up_at 在场——文件已在 sea 树内，load(root) 的产出必然
    如此；无 sea_up_at 的 active 文件是手放漂移态，拒收）。"""
    if is_sea(row, root):
        return True
    fm = row.get("fm") or {}
    return (str(fm.get("status") or "").strip().lower() == "active"
            and "sea_up_at" in fm)


def search(root, query: str, limit: int | None = None,
           scope: str | None = None) -> dict:
    """海检索：默认配方 → 混合引擎 + 唤醒计账（R9 §2.3 唤醒通道）。

    检索本体单源 recipe.run → retrieve.search（模块 docstring 原则 3）：默认
    配方 = 引擎缺省参数面（backend=hybrid——2026-11-12 拍板「直上混合」）；limit/
    scope 由调用方显式声明进配方（effective 账 source=recipe，诚实记账；limit
    非整数结构化拒收、≤0 → 空账——trace/_clip 同语义，不钳成 1），
    ambient env（MEMORY_ECOLOGY_SEARCH_BACKEND）被 recipe.applied 作用域钉定
    ——海检索不随进程环境漂移（tests 钉住）。

    唤醒计账：命中海条目 → 逐条写 `hit` 账（与 cmd_search/cmd_load 同表同行形，
    hit_agg 触发器自动汇总——使用证据照常进门②/门④ 判据与检索显著性加权）；
    命中行带 `source: "sea"`（「来自记忆海」标记，L1 命中的 source=L1 同先例，
    注入侧据此渲染）。只读根 / 零命中 / 无 connect 能力的裸路径根跳过计账
    （fail-open，与 cmd_search 的 readonly 阀同款）。R9 §2.4 的跨圈
    circle_hit 记账在此缺席（无圈路由入参，模块 docstring 已知边界留账）——
    随圈接线批次补，不静默缺失。

    → {ok, query, count, items[], woken, explain, [drifted], [damaged]}（drifted/
    damaged 仅真值时在场，正常路与空账分支同形）；explain 是 recipe.run 的
    per-recipe 解释账（生效参数 + 通道/降级旗标）。**空账分支例外**（limit≤0
    未进配方，不走 recipe.run）：该分支 explain 只带 {limit, note}——
    explain["backend"]/["channels"] 等配方键族在场性不跨分支，调用方按
    ok/count 判空，不得直读配方键（防 KeyError）。

    已知边界：海宇宙尚未进 mem_fts（模块 docstring）——索引接线前词面通道对本
    宇宙的贡献为零；裸路径根（无 connect_ro）走 retrieve 的自证探测，其 depth
    约定只识 detail 两级、sea 四级会猜错根 → scan 降级兜底（旗标如实）；Root
    调用方恒显式传只读连接，不走自证。
    """
    damaged: list = []
    items = load(root, damaged)
    members = [it for it in items if is_sea(it, root)]
    drifted = len(items) - len(members)
    data = {"name": RECIPE_NAME}
    sc = store.norm_scope(scope) if scope else None
    if sc:
        data["scope"] = sc
    if limit is not None:
        # 非整数 limit 结构化拒收（评审必改 2026-12-01 三面②：int() 曾对
        # "3"/2.7/True 静默收敛、对 inf 裸抛 OverflowError——catch 仅
        # (TypeError,ValueError) 兜不住，与本函数 {'ok':False} 契约不一致），
        # 对齐 recipe._want_int 的 int-only 口径（bool 亦拒）。
        if isinstance(limit, bool) or not isinstance(limit, int):
            return {"ok": False, "error": "bad-limit",
                    "limit": str(limit)[:80]}
        n = limit
        if n <= 0:
            # ≤0 → 空账（2026-11-30 评审：max(1,·) 把 0=调用方明说要空钳成
            # 1 条是静默变形，对齐同周裁决 a70c9e7 ③——rel.trace/
            # graphsearch._clip 的 limit≤0 → 空语义）。explain 是本函数自己的
            # 空账解释（未走 recipe.run，无通道账），如实标注；drifted/damaged
            # 仅真值时带（与正常路出参同形）。
            out = {"ok": True, "query": query, "count": 0, "items": [],
                   "woken": 0,
                   "explain": {"limit": n, "note": "limit<=0 → 空"
                               "（trace/_clip 同语义；未进配方）"}}
            if drifted:
                out["drifted"] = drifted
            if damaged:
                out["damaged"] = damaged
            return out
        data["limit"] = n
    rc = recipe.Recipe.from_dict(data, source="<sea-default>")
    conn = root.connect_ro() if hasattr(root, "connect_ro") else None
    try:
        stats = retrieve.hit_stats(conn) if conn is not None else {}
        hits, explain = rc.run(members, query, hit_stats=stats, conn=conn)
    finally:
        if conn is not None:
            conn.close()
    for h in hits:
        h["source"] = "sea"
    woken = 0
    if hits and not getattr(root, "readonly", False) and hasattr(root, "connect"):
        wconn = root.connect()
        try:
            for h in hits:
                wconn.execute(
                    "INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                    (paths.now(), h["id"], h.get("kind") or "semantic",
                     str(query)[:120]))
            woken = len(hits)
            wconn.commit()
        finally:
            wconn.close()
    out = {"ok": True, "query": query, "count": len(hits), "items": hits,
           "woken": woken, "explain": explain}
    if drifted:
        out["drifted"] = drifted
    if damaged:
        out["damaged"] = damaged
    return out
