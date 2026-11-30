"""fts_index —— FTS5 词面索引层（蓝图 §5 M1·㉑/㉒：「FTS5 承接词面」）。

三条设计取舍（先读这个，别再重新发明）：
  1. **派生索引，不是第二事实源**。条目正文的事实源是 detail 文件（root.items()），
     本层只把「预分词词面」投影进 eco.db 的 FTS5 虚表。删表后从同一批条目重放
     重建，虚表与全部影子表逐字节一致（fingerprint() + tests/test_fts_index.py
     钉住）——重建是纯函数，这既是正确性要求也是 bench ②「重建逐位一致」的判据。
  2. **分词单源 = retrieve.terms**（拉丁整词 + 中文整串+2-gram）。FTS5 自带的
     unicode61 会把连续中文整串当成**一个** token（实测「记忆海」单 token，
     2-gram 查询落空），所以索引前必须先按本仓既有口径切好词再入库——
     检索语义与 retrieve.search 线性扫描版同源，升级不换口径。查询串同样过
     terms() 后逐词加引号拼 MATCH（terms 的字符集不含引号，正则钉死，
     无注入面；零 token 的引号串在 FTS5 里匹配空集，实测）。
  3. **零新依赖 + fail-open 分界**。FTS5 是 sqlite 编译期自带模块（本机
     3.53.2 实测可用；不用 trigram——3.34+ 才有，且把索引形状绑到版本）。
     读侧（search/count/fingerprint）打不开/查不动一律返回空值，绝不抛
     （检索永远有 retrieve.search 纯词面线性扫描兜底，与 hit_agg「建不成
     不挡写」同一口味）；**rebuild 是显式重建动作，sqlite3.Error 向上抛**
     ——静默 no-op 会让 bench fts_ingest 空转出假绿。
"""
from __future__ import annotations

import sqlite3

# 虚表列：body 是**预分词词面**（" ".join(terms(正文))，不是原文！）；其余列
# UNINDEXED 只存储不索引——line/chars 是目录行口径（retrieve.CATALOG_LINE_MAX），
# 查询命中后直接回目录行，不必再读 detail 文件（FTS p50 <10ms 的前提）。
FTS_TABLE = "mem_fts"
_DDL = ("CREATE VIRTUAL TABLE IF NOT EXISTS %s USING fts5("
        "body, id UNINDEXED, kind UNINDEXED, scope UNINDEXED, "
        "line UNINDEXED, chars UNINDEXED, tokenize='unicode61')" % FTS_TABLE)

# fingerprint() 逐张哈希的影子表清单（FTS5 的全部存储；content 表承载行数据，
# data/idx 是倒排，config 是建表参数——五张一致 = 索引逐位一致）。
_SHADOW_SUFFIXES = ("_data", "_idx", "_content", "_docsize", "_config")


def _index_text(body: str) -> str:
    """正文 → 词面（分词单源 retrieve.terms；惰性 import 启动链口径见 paths）。"""
    from . import retrieve
    return " ".join(retrieve.terms(body))


def _row(item: dict) -> tuple:
    """条目 dict → 虚表行。缺键回落与 retrieve.search 同一口径。"""
    from . import paths, retrieve
    body = str(item.get("body") or "")
    return (_index_text(body),
            str(item.get("id") or ""),
            str(item.get("kind") or "semantic"),
            str(item.get("scope") or "global"),
            paths.norm_text(body)[:retrieve.CATALOG_LINE_MAX],
            len(body))


# ── 建表 ─────────────────────────────────────────────────────────────

def ensure(conn) -> bool:
    """建虚表（幂等）。FTS5 不可用 / 只读连接建不了 → False（不抛、不挡写）。"""
    if conn is None:
        return False
    try:
        conn.execute(_DDL)
        return True
    except sqlite3.Error:
        return False


def count(conn) -> int:
    """索引行数（health/体检口径）。读不动 → 0。"""
    if conn is None:
        return 0
    try:
        return int(conn.execute("SELECT count(*) FROM %s" % FTS_TABLE).fetchone()[0] or 0)
    except sqlite3.Error:
        return 0


# ── 填充 ─────────────────────────────────────────────────────────────

def rebuild(conn, items: list) -> int:
    """删表重放重建：DROP → CREATE → 按排序后条目序整体填充（单事务）。返回条数。

    **确定性三钉**（重建逐位一致的根据，缺一不可）：
      1. DROP+CREATE（不是 DELETE FROM——删除会在倒排里留 tombstone，重放不一致）；
      2. 条目按 id 去重（同 id 后写覆盖）+ 排序后插入 → rowid 1..N 确定；
      3. 同一事务内一次填充 → 影子表的段合并序列确定。
    sqlite3.Error 向上抛（见模块 docstring 3：静默 no-op = bench 假绿）。
    """
    dedup = {}
    for it in items:
        ident = str(it.get("id") or "")
        dedup[ident] = it
    ordered = [dedup[k] for k in sorted(dedup)]
    own = not conn.in_transaction
    try:
        if own:
            conn.execute("BEGIN IMMEDIATE")
        conn.execute("DROP TABLE IF EXISTS %s" % FTS_TABLE)
        conn.execute(_DDL)
        conn.executemany(
            "INSERT INTO %s(body, id, kind, scope, line, chars) VALUES (?,?,?,?,?,?)"
            % FTS_TABLE, (_row(it) for it in ordered))
        if own:
            conn.commit()
    except BaseException:
        if own and conn.in_transaction:
            conn.rollback()
        raise
    return len(ordered)


def upsert(conn, item: dict) -> None:
    """增量单条（同 id 先删后插）。索引不可用 → 静默返回（派生索引永不为
    写路径加锁；缺的一致性由删表重放兜底，见 rebuild docstring）。

    **事务边界归调用方**（M1-G4-3 接线契约，钉测在 tests/test_fts_index.py）：
    本函数不 commit——DELETE/INSERT 留在调用方事务里，接线方必须随批自管
    提交点（与账本行同批提交才能拿到「索引账与事实同生共死」）；把「调过
    upsert」当「已持久」会在崩溃时静默丢增量（派生索引可 rebuild 重放，不算
    事实丢失，但别拿它当提交点）。"""
    if conn is None or not ensure(conn):
        return
    try:
        ident = str(item.get("id") or "")
        conn.execute("DELETE FROM %s WHERE id=?" % FTS_TABLE, (ident,))
        conn.execute("INSERT INTO %s(body, id, kind, scope, line, chars) "
                     "VALUES (?,?,?,?,?,?)" % FTS_TABLE, _row(item))
    except sqlite3.Error:
        pass


def remove(conn, ident: str) -> None:
    """增量单删（幂等）。fail-open 口径同 upsert。

    WHERE id=? 走 UNINDEXED 列的全表扫（C 层；10 万行库实测 ~30ms/次）——
    增量维护是缓冲写路径的兜底原语，热路径的批量 flush 由调用方摊销；
    不做行号映射副表（第二事实源即漂移）。事务边界归调用方（不 commit，
    契约同 upsert docstring）。
    """
    if conn is None or not ensure(conn):
        return
    try:
        conn.execute("DELETE FROM %s WHERE id=?" % FTS_TABLE, (str(ident or ""),))
    except sqlite3.Error:
        pass


# ── 查询 ─────────────────────────────────────────────────────────────

def _match_expr(query: str) -> str:
    """查询串 → MATCH 表达式（词面逐词加引号 OR 起来）。

    terms() 的正则（拉丁 [a-z0-9_+.#-]{2,} / 中文 [\u4e00-\u9fff]{2,}）产出里
    不含双引号，加引号即安全；空串产出（纯标点查询）由调用方短路返回 []。
    引号翻倍是**不依赖字符集前提的加固**（评审必改）：分词单源未来若切到
    tokenize.terms（jieba 档只经 _keep 过滤，不保证无引号），含引号 token 不
    加固会变成 MATCH 语法错 → search 捕 sqlite3.Error 静默返 [] 的假空。
    """
    from . import retrieve
    return " OR ".join('"%s"' % t.replace('"', '""') for t in retrieve.terms(query))


def search(conn, query: str, limit: int = 20, scope: str | None = None,
           exclude_glob: str = "") -> list:
    """FTS5 词面检索。返回行形与 retrieve.search 逐键一致
    （id/kind/scope/score/line/chars）——调用方可以在两套检索之间无感切换。

    排序：bm25 升序（FTS5 约定越小越优，实测负值），并列以 id 升序破——
    确定性输出。scope 口径与 retrieve.search 逐字对齐：给定 scope 时
    本圈 + global 可见。``exclude_glob``：id 形状排除（SQL 层 NOT GLOB；
    评审④ 2026-11-23 引入为宽前缀 NOT LIKE，2026-11-30 二轮组修评审收窄为
    精确形状）——供混合通道池面用：attach-<sha256> 附件词面行不属于 detail
    检索宇宙（id 空间不相交），入池后必被宇宙过滤整批丢弃白占池深（2101
    条目库探针实证 32/32 全为附件行、真条目零命中）。形状由调用方传全
    （attachment.FTS_ROW_GLOB=attach-+64hex 精确形）——宽前缀 'attach-%'
    会把写面 _SAFE_ID 合法的 attach- 短名 detail 条目整批误伤（>2000 条目
    大库池恒排除=自面不可检索）。排除在**取池之前**才有效，取池后过滤拦
    不住。附件 caption 的直查面（multimodal 等）不传本参照旧可见。
    **只读、绝不抛**：连接/索引/查询任何一步失败 → []
    （兜底是 retrieve.search 线性扫描，见模块 docstring 3）。
    """
    if conn is None:
        return []
    expr = _match_expr(query)
    if not expr:
        return []
    sql = ("SELECT id, kind, scope, line, chars, bm25(%s) FROM %s "
           "WHERE %s MATCH ?" % (FTS_TABLE, FTS_TABLE, FTS_TABLE))
    params: list = [expr]
    if exclude_glob:
        sql += " AND id NOT GLOB ?"
        params.append(exclude_glob)
    if scope:
        sql += " AND scope IN (?, 'global')"
        params.append(scope)
    sql += " ORDER BY 6, id LIMIT ?"
    params.append(max(1, limit))
    try:
        rows = conn.execute(sql, params).fetchall()
    except sqlite3.Error:
        return []
    # score 不做小数位截断（retrieve.search 的 round(·,4) 在这里不适用）：
    # FTS5 对 idf≤0 的词钳位到 1e-6（fts5_aux.c 口径），常见词在小型库上的
    # bm25 全体落在 1e-6 量级——截 4 位会把全部得分塌成 0.0、排序信息丢失
    # （行序仍由 SQL 的 ORDER BY 保证，但分数不可再比）。量级跨库不可比，
    # 只在同一库内比较——两套检索的 score 本就不同源，混合排序无意义。
    return [{"id": r[0] or "", "kind": r[1] or "semantic",
             "scope": r[2] or "global", "score": -float(r[5] or 0.0),
             "line": r[3] or "", "chars": int(r[4] or 0)} for r in rows]


# ── 重建一致性判据 ───────────────────────────────────────────────────

def fingerprint(conn) -> str:
    """索引逐位指纹：五张影子表按固定序逐行逐列哈希（sha256）。

    「删表重放重建逐位一致」（bench ②）的判据函数——影子表承载 FTS5 的全部
    存储（content=行数据、data/idx=倒排、docsize/config=辅助与参数），五张
    一致即索引逐位一致。索引不存在或读不动 → ""（与空索引可区分）。
    """
    if conn is None:
        return ""
    import hashlib
    h = hashlib.sha256()
    for suffix in _SHADOW_SUFFIXES:
        table = FTS_TABLE + suffix
        try:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name=?",
                            (table,)).fetchone() is None:
                return ""
            # _idx/_config 是 WITHOUT ROWID 表（实测 schema），ORDER BY rowid
            # 会报 no such column——rowid 序失败即落回自然序（rowid 表的全表扫
            # 是 rowid 序、WITHOUT ROWID 是主键序，同一重建序列下两者都确定）。
            try:
                cur = conn.execute("SELECT * FROM %s ORDER BY rowid" % table)
            except sqlite3.Error:
                cur = conn.execute("SELECT * FROM %s" % table)
            for row in cur:
                for v in row:
                    if isinstance(v, bytes):
                        h.update(v)
                    else:
                        h.update(str(v).encode("utf-8", "replace"))
                    h.update(b"\x00")
        except sqlite3.Error:
            return ""
    return h.hexdigest()
