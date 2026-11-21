"""freeze —— 冻结语料 manifest 生成器（蓝图 ⑤⑧⑨⑯⑬㊼ 的「语料 v1 先冻结」前置 · M0-G2-3）。

B 级维度的同轴超越主张，参照系=冻结自建语料（蓝图 §0 等级总账）——「冻结」的
机器判据是 manifest：六族语料（协议见同目录 ``freeze_protocol.md``，构造要求见
``recipe_spec.md``）逐文件 sha256 + 族级 corpus_sha256 + recipe 版本，全部登记在
``evals/corpora/manifest.json``。

幂等承诺（验收口径：两次运行 sha 一致）：manifest 零时间戳零随机量，canonical
JSON 序列化（sort_keys + 紧凑分隔符，同 evals.dataset_sha256 口径），语料文件
不变则 manifest 逐字节不变。相对路径一律 posix 斜杠、corpora_root 只记仓库内
固定相对串——跨机器、跨临时目录同样逐字节一致。

冻结纪律（协议 §1）：冻结后语料只读，--check 检出漂移即红；变更必 bump
recipe-version 后重出 manifest。模块自身 stdlib only，零 extras（同 receipts.py）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

# ── 族注册表（单源；套件名同串见 tests/test_freeze_manifest.py 互证）──────

# 六族语料。deliver 取蓝图 §5 里程碑表的冻结交付行（M3：⑤场景库/⑨语料 + ⑧双档门；
# M5：⑯ PII 红队集 v1（2026-11-18 M5-G1 评审必改补登记——登记前出数按试跑口径
# 的协议 §0 前置自此满足）；M7：⑬㊼语料 v1 冻结交付）。族名=语料目录名=
# evals/registry.json 对应维 --suite 值；唯一例外 pii_redteam_v1 的套件名是
# `pii`（registry ⑯ 命令线 --suite pii，语料目录带版本后缀），经 meta 的
# `suite` 键显式登记，互证测试按它对账。
FAMILIES: dict[str, dict] = {
    "contradictions": {"glyph": "⑤", "name": "矛盾处理与一致性", "deliver": "M3"},
    "dream-delta": {"glyph": "⑧", "name": "主动遗忘与整合", "deliver": "M3"},
    "dedup": {"glyph": "⑨", "name": "记忆去重与合并", "deliver": "M3"},
    "pii_redteam_v1": {"glyph": "⑯", "name": "隐私合规（PII 红队集）",
                       "deliver": "M5", "suite": "pii"},
    "skills": {"glyph": "⑬", "name": "程序性记忆（技能/工作流复用）", "deliver": "M7"},
    "curriculum": {"glyph": "㊼", "name": "自动课程（探索驱动任务生成）", "deliver": "M7"},
}

MANIFEST_VERSION = 1
PROTOCOL_VERSION = "protocol/1"       # evals/freeze_protocol.md 的语义版本
RECIPE_SPEC_VERSION = "recipe-spec/1"  # evals/recipe_spec.md 的语义版本
RECIPE_FILE = "recipe.md"             # 每族 recipe 的固定文件名（recipe_spec R2）
REPO = Path(__file__).resolve().parent.parent
DEFAULT_CORPORA_ROOT = REPO / "evals" / "corpora"
DEFAULT_MANIFEST_PATH = DEFAULT_CORPORA_ROOT / "manifest.json"

# recipe-version 行（recipe_spec R2）：缺行拒绝冻结——版本是冻结纪律的锚，
# 无版本的语料无从判断「变更了没有」。形状钉 v<N>（R2 明文）：自由文本版本
# 串没有全序，「recipe_version ≥ v1」的验收判据（freeze_protocol.md 前置段）
# 无从执行，'banana' 这类非版本串必须在冻结时就拒。
_RECIPE_VERSION_RE = re.compile(r"^recipe-version:\s*(\S+)\s*$")
_RECIPE_VERSION_SHAPE_RE = re.compile(r"^v[1-9][0-9]*$")

# 冻结扫描时跳过的目录/后缀：语料目录不应有代码缓存，但 Python 跑构造脚本
# 可能顺手生成 __pycache__——跳过而不是报漂移（它不是语料，sha 里不留它）。
_SKIP_DIRS = {"__pycache__"}
_SKIP_SUFFIXES = (".pyc",)


class FreezeError(Exception):
    """冻结/校验失败（recipe 缺失、recipe-version 缺行、漂移）。不 fail-open：
    冻结是参照系资格线，静默放行等于没有冻结。"""


# ── 规范序列化（幂等的全部秘密：确定性序列化，别无其他）────────────────

def canonical_json(payload) -> str:
    """canonical JSON：sort_keys + 紧凑分隔符 + ensure_ascii（跨平台字节稳定，
    同 evals.dataset_sha256 口径）。manifest 的 sha 都出自它。"""
    return json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── 族级冻结 ──────────────────────────────────────────────────────────

def _recipe_version(recipe_path: Path) -> str:
    """从 recipe.md 提取 recipe-version 行（recipe_spec R2）。

    缺行、或版本串不是 v<N> 形状（R2 明文，正整数、无前导零）→ FreezeError：
    验收判据「recipe_version ≥ v1」按字典序/数值比都依赖 v<N> 形状，自由文本
    版本串冻结进 manifest 等于判据失效。
    """
    for line in recipe_path.read_text(encoding="utf-8").splitlines():
        m = _RECIPE_VERSION_RE.match(line.strip())
        if m:
            version = m.group(1)
            if not _RECIPE_VERSION_SHAPE_RE.fullmatch(version):
                raise FreezeError(
                    f"{recipe_path} recipe-version 形状不符（recipe_spec R2 须 "
                    f"v<N>）：{version!r}——拒绝冻结")
            return version
    raise FreezeError(f"{recipe_path} 缺 recipe-version 行（recipe_spec R2）：拒绝冻结")


def _walk_corpus(family_dir: Path) -> list[dict]:
    """族目录 → 逐文件记录（path=posix 相对路径，sha256，bytes），按路径排序。

    __pycache__/*.pyc 跳过（构造脚本的缓存不是语料）；空目录不产生记录。
    """
    out = []
    for cur, dirs, names in os.walk(family_dir):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS)
        for name in sorted(names):
            if name.endswith(_SKIP_SUFFIXES):
                continue
            path = Path(cur) / name
            blob = path.read_bytes()
            out.append({
                "path": path.relative_to(family_dir).as_posix(),
                "sha256": hashlib.sha256(blob).hexdigest(),
                "bytes": len(blob),
            })
    return out


def freeze_family(family: str, family_dir: Path) -> dict:
    """冻结一个族：目录内容 → manifest 族条目。

    判据（协议 §1）：``recipe.md`` 在场才算 frozen；在则必含 recipe-version 行。
    其余文件（含子目录）全部进 sha 清单。语料可以只有 recipe（recipe 公开先行，
    构造物后交付）——但那也是 frozen 态，因为 recipe 本身已被版本+sha 钉住。
    """
    recipe = family_dir / RECIPE_FILE
    if not recipe.is_file():
        raise FreezeError(f"族 {family} 缺 {RECIPE_FILE}（recipe_spec R2/协议 §1）")
    files = _walk_corpus(family_dir)
    return {
        "glyph": FAMILIES[family]["glyph"],
        "name": FAMILIES[family]["name"],
        "deliver": FAMILIES[family]["deliver"],
        "status": "frozen",
        "recipe_version": _recipe_version(recipe),
        "file_count": len(files),
        "files": files,
        "corpus_sha256": sha256_text(canonical_json(files)),
    }


# ── manifest 装配 ─────────────────────────────────────────────────────

def build_manifest(corpora_root: Path | str | None = None) -> dict:
    """装配整份 manifest。未交付族（目录不存在或无 recipe.md）记 pending——
    pending 如实带交付里程碑（协议 §3），不许凭空编 frozen，也不许丢条目。"""
    root = Path(corpora_root) if corpora_root is not None else DEFAULT_CORPORA_ROOT
    families: dict[str, dict] = {}
    for family in FAMILIES:
        family_dir = root / family
        if (family_dir / RECIPE_FILE).is_file():
            families[family] = freeze_family(family, family_dir)
        else:
            families[family] = {
                "glyph": FAMILIES[family]["glyph"],
                "name": FAMILIES[family]["name"],
                "deliver": FAMILIES[family]["deliver"],
                "status": "pending",
            }
    return {
        "manifest_version": MANIFEST_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "recipe_spec_version": RECIPE_SPEC_VERSION,
        # 固定相对串而非绝对路径：manifest 要跨机器逐字节一致，绝对路径必破幂等
        "corpora_root": "evals/corpora",
        "families": families,
    }


def manifest_sha256(manifest: dict) -> str:
    """manifest 的规范 sha256（canonical JSON）——两次运行一致即幂等达成。"""
    return sha256_text(canonical_json(manifest))


def write_manifest(manifest: dict, out_path: Path | str) -> str:
    """manifest 落盘（临时文件 + os.replace 原子替换，同 paths.write_atomic 姿势）。
    返回 manifest sha。内容与现状一致时跳过重写（幂等：mtime 不再抖动）。"""
    out_path = Path(out_path)
    blob = canonical_json(manifest)
    if out_path.is_file() and out_path.read_text(encoding="utf-8") == blob:
        return manifest_sha256(manifest)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(out_path.parent), prefix=".manifest-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(blob)
        os.replace(tmp, out_path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return manifest_sha256(manifest)


# ── 漂移校验（协议 §1：冻结后语料只读，--check 检出漂移即红）────────────

def check_manifest(existing: dict, corpora_root: Path | str | None = None) -> list[str]:
    """重算 manifest 与既有 manifest 对账，返回**全部**漂移项（空列表=绿）。

    manifest 级版本头（manifest_version/protocol_version/recipe_spec_version）与
    corpora_root 先对——冻结纪律管的不只语料内容，协议/规范升级（版本头 bump）
    后旧 manifest 必须重出，否则 --check 放行的是旧判据下的冻结。族级对账口径：
    status / recipe_version / corpus_sha256 任一不一致即该族漂移（逐文件清单不
    重复对——corpus_sha256 已覆盖全部文件内容与路径）。收齐再报：一次看到所有
    要处理的漂移，别让人跑 N 轮（同 receipts.validate_receipts 立场）。
    """
    rebuilt = build_manifest(corpora_root)
    drifts: list[str] = []
    for field in ("manifest_version", "protocol_version", "recipe_spec_version",
                  "corpora_root"):
        if existing.get(field) != rebuilt[field]:
            drifts.append(f"{field} {existing.get(field)!r} ≠ 现行 {rebuilt[field]!r}"
                          f"（manifest 版本头漂移——协议/规范升级后须重出 manifest）")
    for family in FAMILIES:
        old, new = existing.get("families", {}).get(family), rebuilt["families"][family]
        if old is None:
            drifts.append(f"{family}：manifest 缺族条目（注册表新增？重出 manifest）")
            continue
        if old.get("status") != new["status"]:
            drifts.append(f"{family}：status {old.get('status')!r} ≠ 磁盘现状 "
                          f"{new['status']!r}")
            continue
        if new["status"] != "frozen":
            continue
        if old.get("recipe_version") != new["recipe_version"]:
            drifts.append(f"{family}：recipe_version {old.get('recipe_version')!r} ≠ "
                          f"磁盘现状 {new['recipe_version']!r}（变更必 bump 版本）")
        if old.get("corpus_sha256") != new["corpus_sha256"]:
            drifts.append(f"{family}：corpus_sha256 漂移（语料只读，变更必 bump "
                          f"recipe-version 后重出 manifest；协议 §1）")
    for family in existing.get("families", {}):
        if family not in FAMILIES:
            drifts.append(f"{family}：manifest 有族条目但注册表没有（删族必须显式改 "
                          f"freeze.py FAMILIES，不许静默）")
    return drifts


# ── CLI ───────────────────────────────────────────────────────────────

def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="记忆生态 · 冻结语料 manifest 生成器（⑤⑧⑨⑯⑬㊼ 前置）")
    ap.add_argument("--root", default=None,
                    help="语料根目录（默认 evals/corpora/）")
    ap.add_argument("--out", default=None,
                    help="manifest 输出路径（默认 <root>/manifest.json）")
    ap.add_argument("--check", action="store_true",
                    help="校验模式：磁盘内容与既有 manifest 对账，漂移即退出码 1")
    a = ap.parse_args()
    root = Path(a.root).resolve() if a.root else DEFAULT_CORPORA_ROOT
    out = Path(a.out) if a.out else root / "manifest.json"

    try:
        if a.check:
            if not out.is_file():
                print(f"❌ manifest 不存在：{out}（先跑 python evals/freeze.py 生成）",
                      file=sys.stderr)
                return 1
            # manifest 是冻结契约文件：非法 JSON 走约定门红（❌ + exit 1），不裸抛
            # JSONDecodeError（同 fetch_batch2._load_receipts「契约损坏 → 门红形态」
            # 口径，评审必改）。
            try:
                manifest_doc = json.loads(out.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                print(f"❌ manifest 损坏（非法 JSON，契约文件不可手改，重建跑 "
                      f"python evals/freeze.py）：{out}——{exc}", file=sys.stderr)
                return 1
            drifts = check_manifest(manifest_doc, root)
            if drifts:
                print("❌ 冻结语料漂移（协议 §1：冻结后只读）：", file=sys.stderr)
                for d in drifts:
                    print("  - %s" % d, file=sys.stderr)
                return 1
            print("✅ 冻结语料与 manifest 一致：%s" % out)
            return 0
        manifest = build_manifest(root)
        sha = write_manifest(manifest, out)
    except FreezeError as exc:
        print("❌ %s" % exc, file=sys.stderr)
        return 1

    for family, entry in manifest["families"].items():
        if entry["status"] == "frozen":
            print("  %-14s %s frozen %s corpus=%s（%d 文件）"
                  % (family, entry["glyph"], entry["recipe_version"],
                     entry["corpus_sha256"][:12], entry["file_count"]))
        else:
            print("  %-14s %s pending（交付 %s）"
                  % (family, entry["glyph"], entry["deliver"]))
    print("manifest → %s（sha256 %s）" % (out, sha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
