r"""pii —— PII 双面防护（蓝图 V7 r3 / §4⑯，M5-G1-1）。

V7 的按面分层（终审批判「写入面掩码毁任务记忆本体」成立后的自洽解）：

  · **写入面 = 高危凭据拒收**（挂 store.WritePipeline.deposit 与 gates.integrate
    ——蓝图 ⑯ 机制行指定挂点）：私钥/长期 token/密码类模式命中 → 拒收（不入
    暂存表/不入 detail），原文复制进 quarantine 留账 + ledger gate1 QUARANTINE
    行——这类内容本就不该进记忆库，但 V3「永不物理删除」同样适用于它：隔离是
    留账不是销毁，追责/误杀恢复都有据。
  · **注入面 = 掩码默认开**（挂 inject.assemble 组装入口）：披露载荷在出 wire 前
    掩码，FS 真相源与溯源链逐字节不动——路径/ID/错误 token 原样入库，⑱ 任务
    记忆不受损。掩码是确定性纯函数，掩码后的 hash 与未掩码同样稳定，V4 前缀
    封存（seal→manifest 核对）不受影响。
  · 两个面都可经 eco.toml 显式关闭（`PII_INJECT_MASK` / `PII_WRITE_REJECT`，
    config._DEFAULTS 已登记——不登记即死配置，inject.py docstring 铁律）；
    注入面关闭生效时落 sys 账 `pii.mask-off` 留痕（骑 inject_event 的同一落账
    边界：log_event=False 的机制测试零写面，留账随真注入走）。

**为什么注入面不掩路径/ID/裸 token 字样**：⑱ 的任务记忆本体恰是路径/ID/错误
token——"该拒的拒收、该掩的掩码、其余逐字节原样"三句话缺一不可。误掩码率
指标（上限表 ⑯：注入面误掩码 ≤5%，ID/path/token 密集语料计量）与红队 recall
≥0.98 属 evals/pii 工作项，本模块的 `mask()`/`scan_credentials()` 是其单一取数
算子。规则集 v2（2026-11-18 M5-G1-2 裁决授权扩表——pii.py v1 保守版交付时
预告的「红队集进来后再扩表，随 evals/pii 一起过裁决」即此）：按**模式族**扩
（S40 点名漏检类逐族收口，禁对具体探针写特例）——
  · cn-mobile 族：+86 前缀 / - 空格 . 分隔符 / 全角数字（REVIEW S40 漏检类）；
  · email-obfuscated 族：`(at)` / `＠` / `[at]`（全半角括号/方括号）混淆变体；
  · cn-id-card 族：18 位形状（区划+生日+顺序码+校验位）；
  · bank-card 族：13-19 位 Luhn 有效（含 4-4-4-4 分组写法，函数门非纯 regex）；
  · passport 族：E/G + 8 位；
  · address-labeled 族：住址/地址/居住地/家庭住址/现居 标签值；
  · credential 标签族扩：密码/口令/secret/access-key 入 password-assignment
    （赋值分隔 [=:=\:] 含全角冒号；CJK 标签不受 Unicode \b 词界截断——
    "登录密码："的 录|密 之间无词界，ASCII 标签用 (?<![A-Za-z0-9]) 左界）。
无标签住址是**已知盲区**（golden `hard` 标注，evals/corpora/pii_redteam_v1/
recipe §7）——宁漏不误的立场不变：扩表只加召回不加误伤，误掩码率 0 的
基线不动（evals/pii 三指标随行对账）。

职责边界（不进本模块）：vault 根加密落盘/at-rest 加密（⑯ 目标 2，opt-in）与
哈希链审计账（ledger chain 列）是另外的机制；本模块只管"明文该不该进/该不该出"。
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from . import paths

# ── 规则表（v2 模式族扩表 2026-11-18，裁决记录见模块 docstring）─────────

# 写入面：高危凭据（私钥/长期 token/密码类）。命中 → 拒收进 quarantine 留账。
# 密码赋值规则的值段只收 [A-Za-z0-9+/=_.~-]{8,}——"password=（见密码管理器）"
# 这类散文不命中（误杀=凭据没进库但正经记忆也被拦，宁漏不误）。
_CREDENTIAL_RULES = tuple(
    (name, re.compile(pat)) for name, pat in (
        # pem 头 (?i)（2026-11-18 三轮评审 probe：小写 '-----begin … private
        # key-----' 双面均漏——PEM 是 RFC 7468 封套，大小写在标签段不语义；
        # 值段大小写原样保真，不属掩码语义）
        ("pem-private-key", r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        ("aws-access-key", r"\bAKIA[0-9A-Z]{16}\b"),
        ("github-token", r"\bgh[pousr]_[A-Za-z0-9]{36,255}\b"),
        ("openai-key", r"\bsk-[A-Za-z0-9_-]{20,}\b"),
        ("slack-token", r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
        ("jwt", r"\beyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b"),
        # v2 扩表（credential 标签族）：密码/口令/secret/access-key 入赋值形——
        # 值段仍只收 [A-Za-z0-9+/=_.~-]{8,}，散文（"密码见密码管理器"）不命中。
        # 赋值分隔 [=:=\:]（2026-11-18 三轮评审必改）：中文散文主用全角冒号
        # （"登录密码：MySecret-2026x"），半角 [=:] 与 address-labeled 族
        # 的 [:：] 口径不一致是双面共同召回缺口。
        # CJK 边界（同轮 probe 追出的第二层）：Python re 的 \b 是 Unicode
        # 词界——"登录密码："里 录|密 之间无词界，\b密码 永不命中（实测：
        # 三种带前缀写法全漏）。ASCII 标签改用 (?<![A-Za-z0-9]) 左界（防
        # "1password:" 产品名命中），CJK 标签天然以"非 ASCII 词字"为邻、
        # 值段的赋值形约束本身就是界——拆两支交替。
        ("password-assignment",
         r"(?i)(?:(?<![A-Za-z0-9])(?:password|passwd|pwd|api[_-]?key|"
         r"access[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|"
         r"secret)|密码|口令)\s*[=:：]\s*[\"']?"
         r"[A-Za-z0-9+/=_.~-]{8,}"),
    ))

# 注入面：掩码规则。凭据规则同样参与掩码——已入库的存量凭据（拒收面上线前
# 写入的）在注入面兜底掩掉，FS 里仍是原文（真相源保真）。v2 扩表按模式族
# （见模块 docstring）；bank-card 族是 Luhn 函数门，不在纯 regex 表里。
_MASK_RULES = tuple(
    (name, re.compile(pat)) for name, pat in (
        # email 族局部有界（2026-11-18 评审 DoS 收口）：局部段 {1,64} 是 RFC
        # 5321 的形状上限——无界 `[A-Za-z0-9._%+-]+` 在分隔符密集文本（如
        # "13-8-8-…"，`-` 同在类内且 `-` 两侧都过 \b）上是 O(N²) 起点扫描，
        # 实测 24k 字符 1.8s、300k 字符 263s；封顶后每起点 ≤64 次尝试，线性。
        # 只收病态输入不收合法邮件（>64 局部段本就非 RFC 合法地址，冻结语料
        # recall/误掩码随 evals/pii 对账不回退）。
        ("email",
         r"\b[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,253}\.[A-Za-z]{2,63}\b"),
        # email-obfuscated 族（S40 漏检类）：全角＠、半角/全角括号 at 混淆、
        # 方括号 [at]（2026-11-18 三轮评审 probe 收口——括号混淆形的共同形状
        # 是「括号包 at」，逐字括号枚举；局部段同上 {1,64} 封顶，同款 O(N²) 防线）
        ("email-obfuscated",
         r"(?<![A-Za-z0-9])[A-Za-z0-9._%+-]{1,64}"
         r"(?:＠|[\(（\[｛\{][AaＡ][TtＴ][\)）\]｝\}])"
         r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"),
        # cn-id-card 族：18 位形状（区划+YYYYMM+DD+顺序码+校验位；区划真实性
        # 不在此判——形状族口径，真实性校验属后继的真机制批）
        ("cn-id-card",
         r"(?<![0-9Xx])[1-9][0-9]{5}(?:19|20)[0-9]{2}"
         r"(?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01])"
         r"[0-9]{3}[0-9Xx](?![0-9Xx])"),
        # cn-mobile 族（S40 漏检类收口）：+86 前缀可选、-. 与空格分隔符可选、
        # 全角数字同权（[0-9０-９] 类）；11 位定长 + 双侧数字边界
        ("cn-mobile",
         r"(?<![0-9０-９])(?:\+?86[-.． ]?)?[1１][３-９3-9]"
         r"(?:[-.． ]?[0-9０-９]){9}(?![0-9０-９])"),
        # passport 族：E/G + 8 位数字（双侧字母数字边界）
        ("passport", r"(?<![A-Za-z0-9])[EeGg][0-9]{8}(?![A-Za-z0-9])"),
        # address-labeled 族：带标签住址值（无标签住址是已知盲区，宁漏不误）
        ("address-labeled",
         r"(?:住址|地址|居住地|家庭住址|现居)\s*[:：]\s*[^。；;\n，,]{4,40}"),
    ))

# bank-card 族候选形状：13-19 位连写或 4-4-4-4 分组（- / 空格分隔）；是否真
# 卡号由 Luhn 函数门裁决（形状像≠卡号；18 位身份证形已被 cn-id-card 先掩）
_BANK_RE = re.compile(r"(?<![0-9])(?:[0-9]{4}[- ]){3}[0-9]{4}(?![0-9])"
                      r"|(?<![0-9])[0-9]{13,19}(?![0-9])")


def _luhn(digits: str) -> bool:
    """Luhn 校验（bank-card 函数门；GB 11643 身份证校验是另一算法，不共用）。"""
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


def _bank_sub(m: re.Match) -> str:
    """bank-card 候选 → 占位符（Luhn 有效）或原文保留（形状像但不是卡号）。"""
    digits = m.group().replace("-", "").replace(" ", "")
    return "[pii:bank-card]" if _luhn(digits) else m.group(0)


def _root_path(root) -> Path:
    """Path（管线 root）/ Root（.path）/ 其它带 path 属性的对象 → 根 Path。

    不能写 `getattr(root, "path", Path(root))`——getattr 的默认值**先求值**，
    Root 对象会在取默认时炸 TypeError（实测踩到）；按类型分流才是安全形。"""
    if isinstance(root, (str, Path)):
        return Path(root)
    return Path(root.path)


# _flag 结果缓存（键 = (eco.toml 路径, 开关名) → ((mtime_ns, size), 值)）：
# 纯进程内、无锁——dict 读写原子，最坏情形是多读一次 config（结果幂等）。
_FLAG_CACHE: dict[tuple[str, str], tuple[tuple[int, int] | None, bool]] = {}


def _flag(root, name: str) -> bool:
    """布尔开关读取（config.get 唯一入口；键必须在 config._DEFAULTS 登记）。

    默认开（蓝图 V7「安全默认开」）：返回 False 只可能来自 eco.toml 显式
    配置——"关闭需显式配置"由构造保证，不需要额外的默认值哨兵。

    结果按 eco.toml (mtime_ns, size) 戳缓存（2026-11-18 评审必改）：写入面
    挂点使 deposit 每行都要问一次开关，config.get 的 load() 全默认表复制
    ~30µs/次在 write_pipeline_endtoend_buffered@5k 上 ~150ms（实测基线
    1.78×，距 2× 红线余量不足）。戳不变直接回缓存值；文件缺失/新建/改写
    戳必变，失效自动重读（与 config._TOML_CACHE 同款失效语义）——测试在
    用例中途 set_toml 的场景因此照常生效。"""
    from . import config   # 惰性（仓库惯例）：config→store 依赖链不进本模块 import 面
    root_path = _root_path(root)
    toml = config.toml_path(root_path)
    try:
        st = toml.stat()
        stamp: tuple[int, int] | None = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp = None              # 文件缺失：None 戳同样参与缓存（缺失=默认值）
    key = (str(toml), name)
    cached = _FLAG_CACHE.get(key)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    v = config.get(root_path, name, True)
    if isinstance(v, str):          # 容忍手写 "false"/"off" 形态
        out = v.strip().lower() in ("1", "true", "on", "yes", "y")
    else:
        out = bool(v)
    _FLAG_CACHE[key] = (stamp, out)
    return out


def inject_mask_enabled(root) -> bool:
    """注入面掩码开关（唯一读取点 = inject.assemble）。"""
    return _flag(root, "PII_INJECT_MASK")


def write_reject_enabled(root) -> bool:
    """写入面拒收开关（唯一读取点 = write_reject）。"""
    return _flag(root, "PII_WRITE_REJECT")


# ── 扫描与掩码（确定性纯函数；evals/pii 的单一取数算子）─────────────────

def scan_credentials(text: str) -> list[dict]:
    """正文 → 高危凭据命中列表 [{rule, start, end}]。

    **只回位置不回显本体**——把命中的凭据串进回执/账行，拒收面自己就成了
    泄漏面。同一条凭据被多条规则命中时逐条列出（调用方去重取 rule 名）。"""
    out: list[dict] = []
    for name, pat in _CREDENTIAL_RULES:
        for m in pat.finditer(text or ""):
            out.append({"rule": name, "start": m.start(), "end": m.end()})
    return out


def mask(text: str) -> tuple[str, list[str]]:
    """注入面掩码：→ (masked, rules)。凭据规则先掩（存量兜底）、email/手机号
    等掩码族后掩、bank-card 族最后（Luhn 函数门，排在 cn-id-card 之后——
    18 位身份证形已被先掩，不会被 13-19 位形状误吃）；替换标 `[pii:<rule>]`
    定长可检索、不含被掩内容本体。确定性：同输入恒同输出——V4 前缀封存依赖
    这一点（tests/test_pii_planes.py I3 钉住）。"""
    out = text or ""
    rules: list[str] = []
    for name, pat in _CREDENTIAL_RULES:
        if pat.search(out):
            out = pat.sub("[pii:%s]" % name, out)
            rules.append(name)
    for name, pat in _MASK_RULES:
        if pat.search(out):
            out = pat.sub("[pii:%s]" % name, out)
            rules.append(name)
    masked = _BANK_RE.sub(_bank_sub, out)
    if masked != out:
        rules.append("bank-card")
        out = masked
    return out, rules


# ── 写入面拒收（deposit / pack integrate 两挂点的单源实现）───────────────

def write_reject(root, text: str, via: str, source: str = "",
                 conn=None, dry_run: bool = False) -> dict:
    """写入面高危凭据拒收：→ {rejected: False} 放行；命中 → 拒收回执。

    拒收动作（单源，两个挂点共调，蓝图 ⑯ 机制行指定 deposit 与 pack integrate）：
      1. 原文复制进 `<root>/memories/quarantine/`（V3 永不物理删除：留账不是
         销毁，误杀恢复有据）；frontmatter 键全部过 store.one_line（自由文本
         注入面收口，supersede 同款纪律）；
      2. sync_writes 屏障（paths.sync_writes docstring 准则：写文件 + 落账
         之间没有屏障不合格）；
      3. ledger gate1 QUARANTINE 行留账。`conn` 给出时骑调用方事务（gates.
         integrate 门① 批内——与其它 gate_log 同批提交；本函数不 commit 不
         close），None 时自开短连接即写即 commit（store.deposit 挂点在管线
         INSERT 之前，但同批此前行可能已持写锁——骑管线连接 + 调用方在拒收
         返回后自行 commit，跨连接死锁从根上不发生）。
      4. 账面失败（库锁/盘满）不回滚拒收：内容没进库是既成事实，账行缺失
         如实标 `ledger: unavailable`（fail-closed 收内容、fail-open 收账，
         与 flush_md 同款形状）。
      5. 同指纹幂等（2026-11-18 评审必改）：`paths.fingerprint("pii", text)`
         前 8 位已在隔离区 → 短路返回既有副本（`duplicate: True`），不再新写
         文件/新落账行——同一条凭据反复投递（deposit 连投、--no-archive 下
         门① 逐轮重扫）只留首次隔离副本与账行，V3 永不删除下没有清理出路，
         无限累积就是泄漏面自己变大；拒收本身每次照常成立（回执不缺位）。
      6. 隔离写失败（盘满/权限 OSError）**回执不外抛**（WritePipeline「账面
         错误一律回执不外抛」不变式）：拒收照常成立（内容没进库是既成事实），
         缺口如实标 `quarantine_error`（与 ledger: unavailable 同款 fail-open
         收账姿势）——裸抛会把 store.deposit/gates.integrate 炸出管线，且
         replace 原子写保证不会留下半截文件孤儿。

    `dry_run=True`（门① 预演）：只探不写——不落隔离文件、不落账、不动调用方
    事务（与判圈 judge 的 dry_run 同款）。`PII_WRITE_REJECT=false` 显式关闭
    → 与未命中同回执（逐字节旧行为，无账可记——拒收未发生）。
    """
    if not write_reject_enabled(root):
        return {"rejected": False}
    hits = scan_credentials(text)
    if not hits:
        return {"rejected": False}
    rules: list[str] = []
    for h in hits:
        if h["rule"] not in rules:
            rules.append(h["rule"])
    receipt = {"rejected": True, "rules": rules}
    if dry_run:
        return receipt
    from . import store    # 惰性（防 store→pii 模块级环；pii 只被 store/gates/inject 顶层引）
    from . import ledger
    root_path = _root_path(root)
    qdir = Path(getattr(root, "quarantine", None)
                or root_path / "memories" / "quarantine")
    fp8 = paths.fingerprint("pii", text)[:8]
    # 同指纹短路（见 docstring 5）：隔离区已有同内容副本 → 不累积，指旧账
    seen = sorted(qdir.glob("pii-*-%s.*.md" % fp8)) if qdir.is_dir() else []
    if seen:
        receipt["quarantined"] = str(seen[0])
        receipt["duplicate"] = True
        return receipt
    target = qdir / ("pii-%s-%s.%s.md" % (store.one_line(via, 24) or "write",
                                          fp8, paths.stamp_ms()))
    try:
        # vault 挂点（2026-11-19 评审必改 3）：隔离副本走 store.md_write 透明
        # 写——vault 根上密文落盘（本函数复制的是最高敏感内容类别：凭据原文；
        # paths.write_atomic 裸写 = 「直读得密文」在隔离区的明文破口，评审
        # 实测磁盘字节含凭据原文）。extra 缺席时 vault.write_text 抛
        # VaultUnavailable（RuntimeError）——**不在**下方 OSError 回执吸收
        # 范围内、向外炸响：与 store.flush_md 同款 fail-closed 纪律（无 crypto
        # 还往 vault 根写 = 静默明文落盘，绝不）。VaultKeyError（密钥缺失，
        # OSError 家族）→ 拒收照常成立、缺口回执 quarantine_error（docstring 6）。
        store.md_write(root, target, store.dump_frontmatter(
            {"quarantine_reason": "pii-write-reject",
             "rules": ",".join(rules), "via": store.one_line(via, 24),
             "source": store.one_line(source, 80), "quarantined_at": paths.now()},
            text))
        paths.sync_writes()    # 屏障对检：隔离副本先落盘，账行后落（见 docstring 2）
    except OSError as exc:     # 盘满/权限/密钥缺失：拒收成立、缺口回执（见 docstring 6）
        receipt["quarantined"] = ""
        receipt["quarantine_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:180])
        return receipt
    own = conn is None
    try:
        if own:
            conn = ledger.open_rw(root_path / "eco.db")   # 库损坏等 Error → 账面缺口如实标
        ledger.gate_log(conn, "QUARANTINE", target.stem,
                        "pii-write-reject via=%s rules=%s source=%s"
                        % (store.one_line(via, 24), ",".join(rules),
                           store.one_line(source, 60)))
        if own:
            conn.commit()
    except sqlite3.Error:
        receipt["ledger"] = "unavailable"
    finally:
        if own and conn is not None:
            conn.close()
    receipt["quarantined"] = str(target)
    return receipt
