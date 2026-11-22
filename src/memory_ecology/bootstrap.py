"""bootstrap —— 团队冷启动（save-file）· ⑳ 导入器特例（蓝图 ㊵，M6-G2-4）。

蓝图挂点：docs/超越SOTA蓝图-v3.5.0-设计.md §4㊵（行 852-858：「eco bootstrap：
摄取 CLAUDE.md/AGENTS.md/MEMORY.md/git log（provenance=import）→种子记忆；团队
pack 导出安装+charter 预设模板」）；上限表·㊵（等级 B，判据「自举 bench+pack
roundtrip / sanity 断言」，实现挂 evals/bootstrap.py 套件）。

机制边界（蓝图㊵ 机制行两句话钉死，不另行发明）：
  · **bootstrap=⑳ 导入器特例**：摄取纪律与 importers/packs/bundle 同一条——
    种子投成候选行写入 ``pending/bootstrap-<仓库名>/``，由门① (gates.integrate)
    消费成 detail；**不直写 detail/L1**（直写=绕门，破坏四道门治理内核）。
    provenance=import 的落点：候选正文带 ``[bootstrap:<anchor>]`` 随行标记
    （packs.PACK_MARK / bundle.BUNDLE_MARK / importers.AF_MARK 同一机制），
    消费后 detail 读者与门① 判重都看得见来源；
  · **pack 通道零改动**：本模块只按 packs 只读包目录契约**产包**，安装侧就是
    既有 packs.install（mount/integrate），packs.py 一行不动。

摄取面（蓝图㊵ 原文四源）：DOC_SOURCES 三份 doc（各自可选——仓库缺哪份 skip
照录，不编内容顶数）+ git log（subprocess 只读；git 不可得/空历史 skip 照录
why）。类型映射用 store.TYPES 既有词汇：doc=semantic（事实面）/commit=episodic
（事件面），不造新词。

git log 摄取的**锚完整性设计**（三种 foreign/伪造形态三道闸，探针逐面实证）：
① 定位面——裸 subprocess 的 GIT_DIR 注入能让 collect(仓库A) 读到仓库B历史，
子进程统一走 gitops._git（env 剥离+hooksPath= 收口，单源不旁路）；② 目录面
——git 对**非仓库目录**会向上遍历读最近外层仓历史（实测：普通文件夹冷启动
读到宿主家目录仓 13 条 commit），``rev-parse --show-toplevel`` 根闸要求请求
目录恰是仓库根，否则 skip 照录；③ 消息面——anchor 由请求侧 sha 钉死，不解析
消息内容定位：分块快路径（``\\x1e``/``\\x1f`` 分条）经不起消息内容伪造
（commit 消息是不受信输入，argv 直传可达这两个字节，块可被切碎/伪造「完整
记录」形态抢注 anchor），故只有一条路径：``git log --format=%H`` 取**册**
（每 commit 一行、零消息内容，%H 展开只可能是对象 id——行结构不可伪造）→
逐 commit ``git show -s`` 单记录展开。消息携带 \\x1f 只能平移自身 subject/
body 的字段边界（join 保内容不丢、不越别的 commit 的 anchor）；重取不了的
册上 sha 计 miss 照录，绝不静默少读。

安全边界（⑳ 导入器纪律）：注入模式零容忍——chunk 命中 packs.SUSPICIOUS 整体
跳过照录，不给免责前缀（candidates 会变成「本库记忆」，与用户自己的记忆无法
区分：同一条不受信内容不许走两条安全等级，packs._integrate_pack 同一立场）；
高危凭据不另设闸——写入面拒收（pii.write_reject）骑在门① integrate 上，导入
侧不复制第二份判定。

使用流（四个入口各自可独立用）::

    collected = bootstrap.collect(repo)           # 只读采集
    bootstrap.ingest(root, collected=collected)   # 种子 → 门① 候选区
    preset = bootstrap.charter_preset(collected)  # charter 预设模板（纯派生）
    bootstrap.export_team_pack(root, out_dir,     # 已摄取种子 → 团队 pack
                               charter=preset)    #   +charter-preset.toml 随包

charter 预设模板是**建议**不是配置写入：生效由团队自己把 [charter] 段拷进
``<root>/configs/eco.toml``（改配置=有意行为，本模块不代写任何根的配置）。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from . import __version__, config, gitops, packs, paths, store

# 摄取面（蓝图㊵ 原文四源的前三源；git log 是第四源，见 collect）。doc 按此序
# 优先：charter 预设派生也按这个序取条目行（CLAUDE.md 是团队宪法，先到先得）。
DOC_SOURCES = ("CLAUDE.md", "AGENTS.md", "MEMORY.md")
BOOTSTRAP_MARK = "[bootstrap:%s]"          # provenance 随行标记（packs/bundle 同机制）
IMPORT_DIR_PREFIX = "bootstrap-"           # pending 分栏前缀（pack-/af-/bundle- 同款）
COMMIT_WINDOW = 100                        # git log 摄取条数上限（commit 只增不改；
                                           #   本仓 68 条（2026-11-22 实测）仍有余量）
CHUNK_MAX = 600                            # 种子 chunk 上限：候选正文在门① candidate_fp
                                           #   按 BODY_MAX(800) 截，mark 头 ~30 字 +
                                           #   余量——600 保证 chunk 不被静默吃尾
CHARTER_RULE_MAX = 120                     # 预设单条法则上限（charter 是前缀字节稳定
                                           #   层，法则行必须短）
CHARTER_MAX_RULES = 8                      # 预设法则条数上限

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")    # 册行闸：--format=%H 展开必是 40 hex 全 sha
_MARK_RE = re.compile(r"^\[bootstrap:[^\]]+\]\s*")
_BULLET_RE = re.compile(r"^[\s>*-]*[-*·]\s+(.*)$")


def _root_path(root) -> Path:
    """root 接受数据根路径或 Root 对象（备份/管线/bundle 同款双收口径）。"""
    return Path(getattr(root, "path", root))


def _corpus_sha(sources: list[dict], skipped: list[dict]) -> str:
    """采集内容的规范序列化 sha256（sort_keys + 紧凑分隔符，evals.dataset_sha256
    同款口径）。git log 是活语料（新 commit 只增），本值随运行时点入回执对账，
    不做跨时点恒等主张。"""
    payload = {"sources": [{"kind": s["kind"], "anchor": s["anchor"],
                            "text": s["text"]} for s in sources],
               "skipped": skipped}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ── 采集（只读；不写任何东西）────────────────────────────────────────

def collect(repo, *, commits: int = COMMIT_WINDOW) -> dict:
    """采集一个仓库的可冷启动面：DOC_SOURCES 三份 doc（各自可选）+ git log。

    只读不写：doc 缺席/读不了、git 不可得/空历史都 skip 照录 why——冷启动的
    摄取面如实对账，绝不编内容顶数。返回 {ok, repo, sources[], skipped[],
    docs_found, git_available, commits_read, corpus_sha256}；repo 目录不存在 →
    RuntimeError（传错路径要炸响，不是静默空跑）。
    """
    rp = Path(repo)
    if not rp.is_dir():
        raise RuntimeError("bootstrap collect：仓库目录不存在：%s" % rp)
    sources: list[dict] = []
    skipped: list[dict] = []

    for rel in DOC_SOURCES:
        f = rp / rel
        if not f.is_file():
            skipped.append({"surface": rel, "why": "doc 表面缺席（可选源）"})
            continue
        try:
            text = paths.read_text(f)
        except OSError as exc:
            skipped.append({"surface": rel, "why": "读不了：%s" % str(exc)[:80]})
            continue
        sources.append({"kind": "doc", "anchor": "doc/%s" % rel, "title": rel,
                        "text": text, "chars": len(text)})

    records, why = _git_log(rp, commits)
    if why:
        skipped.append({"surface": "git log", "why": why})
    for sha, subj, body in records:
        # 一条 commit 一个来源；sha+subject 打头——检索判据锚在 subject 词面，
        # 截断/分 chunk 都不会吃掉它。
        text = "%s %s" % (sha[:12], subj)
        if body:
            text = text + "\n" + body
        sources.append({"kind": "commit", "anchor": "git/%s" % sha[:12],
                        "title": "%s %s" % (sha[:12], subj), "text": text,
                        "chars": len(text)})

    return {"ok": True, "repo": str(rp), "sources": sources, "skipped": skipped,
            "docs_found": sum(1 for s in sources if s["kind"] == "doc"),
            "git_available": gitops.available(), "commits_read": len(records),
            "corpus_sha256": _corpus_sha(sources, skipped)}


def _git_log(rp: Path, limit: int) -> tuple[list[tuple], str]:
    """git log 只读采集 → [(sha, subject, body), ...]（新→旧）。返回值第二位是
    skip why（空串=正常），走 gitops._git（env 剥离定位族+GIT_CONFIG_* 注入族、
    hooksPath= 结构性收口、60s 超时、utf-8 errors=replace 解码整体继承——裸
    subprocess 的 GIT_DIR 注入能让 collect(仓库A) 读到仓库B历史，gitops 收口
    单源不旁路）。

    三步（docstring「锚完整性设计」的实现；0) 是根闸，探针实证的第三种
    foreign 历史形态——git 对**非仓库目录**会向上遍历到最近的外层仓
    （实测：临时目录直接读到宿主家目录仓的 13 条历史），不闸的话普通文件夹
    冷启动会把别人仓库的 commit 摄成本仓种子）：
      0) 根闸：``rev-parse --show-toplevel`` 必须**恰等于**请求目录——请求
         目录就是仓库根才摄历史；非 git 仓库/子目录/嵌套外层一律 skip 照录
         why（锚宁可不摄，不可摄错；worktree 根=请求目录照样放行）。
      1) 册：``git log --max-count=N --format=%H``——每 commit 一行 40 hex，
         行结构不可被消息伪造；行形不符 → 整个 git 面按不可得 skip 照录
         （同上立场）。
      2) 逐 commit：``git show -s --format=sha␟subject␟body``——输出头不信任，
         anchor 用**请求侧** sha 钉死（fields[0]==sha ∧ subject 非空才收）；
         subject/body 携 \x1f 时字段边界平移（join 保内容，不越 anchor）。
         重取不了/形状不符的册上 sha 计 miss，why 留账（如实少计不编数）。
         空仓库（尚无 commit）是冷启动常态，不是错误：skip 照录即可。"""
    rc, top, err = gitops._git(rp, "rev-parse", "--show-toplevel")
    if rc != 0:
        lines = (err or "").strip().splitlines()
        msg = lines[-1] if lines else ("exit=%d" % rc)
        return [], "git log 不可得：%s 非 git 仓库（%s）" % (rp.name or rp, msg[:60])
    if (os.path.normcase(os.path.normpath(top.strip()))
            != os.path.normcase(os.path.normpath(str(rp.resolve())))):
        return [], ("git log 不可得：%s 非仓库根（git 顶层=%s）——不摄外层仓历史"
                    % (rp.name or rp, top.strip()[:60]))
    rc, out, err = gitops._git(rp, "log", "--max-count=%d" % max(1, int(limit)),
                               "--format=%H")
    if rc != 0:
        lines = (err or "").strip().splitlines()
        msg = lines[-1] if lines else ("exit=%d" % rc)
        return [], "git log 不可得：%s" % msg[:80]
    shas = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not shas or any(not _SHA_RE.match(s) for s in shas):
        return [], "git log 册解析失败（--format=%H 行形不符）：%d 行" % len(shas)
    rows: list[tuple] = []
    n_miss = 0
    for sha in shas:
        rc, out, _err = gitops._git(rp, "show", "-s",
                                    "--format=%H%x1f%s%x1f%b", sha)
        # 只剥尾换行不 strip 全串：空体提交的输出是 "sha␟subj␟\n"，尾 \x1f 是
        # 空体字段本身（全串 strip 会把它吃掉 → 2 段被误判成形状不符）。
        fields = out.rstrip("\n").split("\x1f") if rc == 0 else []
        if len(fields) < 3 or fields[0] != sha or not fields[1].strip():
            n_miss += 1
            continue
        rows.append((sha, fields[1].strip(), "\x1f".join(fields[2:]).strip()))
    why = "" if not n_miss else "commit 重取 miss：%d/%d" % (n_miss, len(shas))
    return rows, why


# ── 种子化（chunk 切分 + 门① 候选行）────────────────────────────────

def _chunks(text: str, cap: int = CHUNK_MAX) -> list[str]:
    """文本 → **单行** chunk 列表（段落贪心打包；单段超限硬切）。

    候选行是**单行**契约（store.iter_candidates 逐行匹配 _CAND_RE）：每段先过
    strip_ctrl（控制字节折叠，inject.charter_text 同一漏洞类）+ paths.norm_text
    折成单行，段落间以**空格**续接（norm_text 同一折叠语义）——续行不折的话进
    候选区后只有首行成候选、续行被静默跳过。cap≤CHUNK_MAX 保证 chunk 加 mark
    头后不被门① 的 BODY_MAX 截断吃尾。"""
    out: list[str] = []
    cur = ""
    for para in re.split(r"\n[ \t]*\n+", text or ""):
        para = paths.norm_text(paths.strip_ctrl(para))
        if not para:
            continue
        while para:
            sep = 1 if cur else 0
            room = cap - len(cur) - sep
            if room <= 0:
                out.append(cur)
                cur = ""
                continue
            if len(para) <= room:
                cur = (cur + " " + para) if cur else para
                para = ""
            else:
                cur = (cur + " " + para[:room]) if cur else para[:room]
                para = para[room:].lstrip()
                out.append(cur)
                cur = ""
    if cur:
        out.append(cur)
    return out


def _scope_of(repo: str) -> str:
    """摄取分栏圈名：bootstrap-<仓库名>（norm_scope 归一；pack-<id>/af-<agent>
    同款）。同名仓库重复摄取落在同一栏，指纹（含 scope+mark+正文）在门① 去重
    ——重复摄取幂等。"""
    return store.norm_scope(IMPORT_DIR_PREFIX + (Path(repo).name or "repo"))


def ingest(root, repo=None, *, collected: dict | None = None,
           commits: int = COMMIT_WINDOW) -> dict:
    """采集面 → 门① 候选区（**不直写 detail/L1**，⑳ 导入器纪律）。

    每个来源 chunk 一条候选行：``- [semantic|episodic] [bootstrap:<anchor>#n]
    正文``（doc=semantic 事实面 / commit=episodic 事件面）。命中 packs.SUSPICIOUS
    的 chunk 整体跳过并照录。同一根重复摄取幂等：同 scope+mark+正文 → 同指纹，
    门① 按 dup 计不重复入库。返回摄取回执（分源计数/跳过计数/账面口径）——
    evals.bootstrap 套件的判据账从这里取数。
    """
    rp = _root_path(root)
    if collected is None:
        if repo is None:
            raise ValueError("ingest 需要 repo 或 collected 其一")
        collected = collect(repo, commits=commits)
    lines: list[str] = []
    n_doc = n_commit = skip_suspicious = 0
    for src in collected["sources"]:
        for i, chunk in enumerate(_chunks(src["text"]), 1):
            if packs.SUSPICIOUS.search(chunk):
                # 注入模式零容忍（packs._integrate_pack 同一立场）：跳过照录，
                # 不给免责前缀——同一条不受信内容不许走两条安全等级。
                skip_suspicious += 1
                continue
            ctype = "semantic" if src["kind"] == "doc" else "episodic"
            anchor = "%s#%d" % (src["anchor"], i)
            lines.append("- [%s] %s %s\n" % (ctype, BOOTSTRAP_MARK % anchor, chunk))
            if src["kind"] == "doc":
                n_doc += 1
            else:
                n_commit += 1
    scope = _scope_of(collected["repo"])
    target = rp / "memories" / "pending" / scope / ("%s.md" % scope)
    if lines:
        # 追加挂点（store._md_append）：vault 根密文落盘 + 锁窗串行——与候选区
        # 其它写者同一把锁/同一形态（importers.import_af 同款写面）。
        store._md_append(rp, target, "".join(lines))
    return {"ok": True, "scope": scope, "file": str(target),
            "candidates": len(lines), "doc_chunks": n_doc,
            "commit_chunks": n_commit, "skipped_suspicious": skip_suspicious,
            "docs_found": collected["docs_found"],
            "commits_read": collected["commits_read"],
            "repo": collected["repo"],
            "corpus_sha256": collected["corpus_sha256"],
            "skipped_sources": list(collected["skipped"])}


# ── charter 预设模板（纯派生；不写任何根的配置）──────────────────────

def _clean_rule(raw: str) -> str:
    """法则行清洗：单行契约 + 控制字符折叠（inject.charter_text 同一批字符类
    ——两处清洗是「同漏洞类、不同档位」，改口径必须两边同步）。"""
    return re.sub(r"[\x00-\x1f\x7f\x80-\x9f]+", " ", str(raw or "")).strip()


def charter_preset(collected: dict) -> dict:
    """摄取 doc → charter 预设模板（[charter] charter_rules 的 eco.toml 片段）。

    派生口径：按 DOC_SOURCES 序收集 doc 正文里的条目行（-/*/· 起头），清洗/
    去重/截到 CHARTER_MAX_RULES 条；一份 doc 都派不出（无 doc/无条目行）时
    回退 config.CHARTER_RULES 缺省法则并如实标 source=default。模板是建议：
    生效由团队自己拷进 <root>/configs/eco.toml（cli.cmd_charter 的键名约定：
    charter_ 前缀自带——写 [charter] rules 会静默无效，正是「死配置」教训形态）。
    """
    rules: list[str] = []
    doc_anchors: list[str] = []
    for src in collected.get("sources", []):
        if src["kind"] != "doc":
            continue
        doc_anchors.append(src["anchor"])
        for line in src["text"].splitlines():
            m = _BULLET_RE.match(line)
            if not m:
                continue
            rule = _clean_rule(m.group(1))[:CHARTER_RULE_MAX]
            if rule and rule not in rules:
                rules.append(rule)
            if len(rules) >= CHARTER_MAX_RULES:
                break
        if len(rules) >= CHARTER_MAX_RULES:
            break
    if rules:
        source = "derived:%s" % ",".join(doc_anchors)
    else:
        rules = [r for r in config.CHARTER_RULES if str(r).strip()]
        source = "default"
    # json.dumps 的串引号转义对清洗后的单行文本恰是合法 TOML basic string
    # （控制字符已在 _clean_rule 折叠）。
    text = ("# charter 预设模板（eco bootstrap 导出 · 蓝图㊵）——"
            "拷进 <root>/configs/eco.toml 即生效\n[charter]\ncharter_rules = [\n"
            + "".join("  %s,\n" % json.dumps(r, ensure_ascii=False) for r in rules)
            + "]\n")
    return {"rules": rules, "source": source, "text": text}


# ── 团队 pack 导出（packs 目录契约；pack 通道零改动）────────────────

def export_team_pack(root, out_dir, *, pack_id: str = "team-bootstrap",
                     version: str | None = None,
                     charter: dict | None = None) -> dict:
    """把本根已摄取的 bootstrap 种子产成团队 pack（readonly-pack 目录契约）。

    种子源=**detail 里带 BOOTSTRAP_MARK 的条目**（门① 消费后的持久形态——
    pending 候选会被门① 改名归档，不可作导出真相源；bundle 导出携全库是另一
    语义）。条目=剥掉 provenance 标的种子 chunk（单行 ≤CHUNK_MAX，安装侧
    integrate 的 800 截断吃不到内容）；title=anchor（stable 源标识，ASCII 面，
    骑 mount 渲染也过 SUSPICIOUS）；manifest 按 packs.validate_pack 契约
    （kind/whitelisted/provenance/逐条 sha256）——安装就是既有 packs.install，
    本函数不碰 packs 任何一行。charter 传 charter_preset() 的返回值时随包附
    charter-preset.toml（**不是 pack entry**：条目只许纯文本 md，模板以
    manifest.charter_preset 记录 path+sha256 随包走，安装侧不加载它）。

    拒产面（宁可拒产不可半包，validate_pack 同一立场）：目标已非空 → 拒
    （导出是携出，绝不踩既有数据）；空种子 → 拒不出空包（空包全绿是假绿，
    bundle.export_bundle 同款）；超 packs 配额（PACK_MAX_ENTRIES/PACK_MAX_CHARS）
    → 在**落盘之前**按算好的账拒，不留半包目录。产包自证：自己产的包自己先过
    validate_pack——不过即 fail-closed 报错（产包器与校验器契约漂移当场炸响，
    不带病出门）。中途 IO 失败 → {ok:False, error:"export-io-failed"} + 半包
    清理（bundle.discard_partial_export 只碰本次自产物，重跑幂等——评审必改：
    曾滞留撕裂目录让重跑撞 out-not-empty 需人手清）。
    """
    rp = _root_path(root)
    out = Path(out_dir)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        return {"ok": False, "error": "out-not-empty", "out": str(out)}

    seeds: list[tuple[str, str]] = []      # (anchor title, 条目正文)
    n_marks = 0
    for it in store.load_detail(rp / "memories" / "detail"):
        body = str(it.get("body") or "")
        m = _MARK_RE.match(body)
        if not m:
            continue   # 只携 bootstrap 摄取面（bundle 导出携全库，语义不同）
        n_marks += 1
        text = _MARK_RE.sub("", body, count=1).strip()
        if text:
            seeds.append((m.group(0).strip("[]")[:80], text))
    if not seeds:
        return {"ok": False, "error": "empty-root", "out": str(out),
                "why": "本根无 bootstrap 种子（先 ingest 再跑门① integrate）："
                       "空包的全绿是假绿"}
    total = sum(len(t) for _, t in seeds)
    if len(seeds) > int(config.PACK_MAX_ENTRIES):
        return {"ok": False, "error": "pack-too-many-entries", "out": str(out),
                "entries": len(seeds), "cap": int(config.PACK_MAX_ENTRIES)}
    if total > int(config.PACK_MAX_CHARS):
        return {"ok": False, "error": "pack-too-many-chars", "out": str(out),
                "chars": total, "cap": int(config.PACK_MAX_CHARS)}

    out_pre_existing = out.exists()   # 失败清理边界：既有空目录保目录不删
    created: list[Path] = []
    try:
        entries: list[dict] = []
        for i, (title, text) in enumerate(seeds, 1):
            rel_path = "entries/%04d.md" % i
            dest = out / rel_path
            paths.write_atomic(dest, text + "\n")
            created.append(dest)
            entries.append({"path": rel_path, "sha256": packs.sha256_file(dest),
                            "title": title})

        manifest = {
            "schema_version": packs.MANIFEST_SCHEMA,
            "id": str(pack_id),
            "version": version or __version__,
            "kind": packs.PACK_KIND,
            "whitelisted": True,
            "provenance": "eco bootstrap export (memory_ecology %s)" % __version__,
            "exported_at": paths.now(),
            "entries": entries,
            "counts": {"entries": len(entries), "chars": total, "marked": n_marks},
        }
        if charter:
            cp = out / "charter-preset.toml"
            paths.write_atomic(cp, str(charter.get("text") or ""))
            created.append(cp)
            manifest["charter_preset"] = {"path": cp.name,
                                          "sha256": packs.sha256_file(cp),
                                          "rules": len(charter.get("rules") or [])}
        mf = out / "manifest.json"
        paths.write_atomic(mf, json.dumps(manifest, ensure_ascii=False,
                                          indent=2) + "\n")
        created.append(mf)
    except OSError as exc:
        # 中途 IO 失败 → 清理本次自产物（评审必改：半包目录曾让重跑撞
        # out-not-empty 需人手清——失败即净态，重跑幂等）。清理面单源在
        # bundle.discard_partial_export（同一导出纪律；只碰自产清单与空
        # 目录，绝不触碰 memories 活树——红线 1）。
        from . import bundle   # 惰性（仓库惯例）：成功路径不付 import 面
        bundle.discard_partial_export(out, created, out_pre_existing)
        return {"ok": False, "error": "export-io-failed", "out": str(out),
                "why": "产包中途 IO 失败（%s）——半包已清理，重跑即净态"
                       % str(exc)[:80]}
    res = packs.validate_pack(out)
    if not res["ok"]:
        return {"ok": False, "error": "self-validate-failed",
                "errors": res["errors"], "out": str(out)}
    return {"ok": True, "out": str(out), "id": str(pack_id),
            "entries": len(entries), "chars": total, "marked": n_marks,
            "manifest": manifest, "warnings": res["warnings"]}
