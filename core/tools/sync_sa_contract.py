#!/usr/bin/env python3
"""双仓 sa 契约测试防漂移（评审三轮残余必改 #2）。

tests/test_sa_contract.py 有两份副本：本仓（D 仓，**golden 单源**）与镜像仓
（缺省 C:/Users/qy160/dsh-memory-ecology 的 core/tests/test_sa_contract.py）。
两份曾只靠注释里的人工待办维系，已实际漂移过一次（镜像侧漏 golden[6]、
文件头停留在「此刻预期红」与 ROLE_PENDING=False 自相矛盾）。本工具把同步
变成可执行对账，不再依赖人眼：

  · --check：剥掉两侧 SA-CONTRACT-DIVERGENCE 标记段后 sha256 对拍。
    不一致 → 退出码 1 并打印首个分歧行；镜像文件缺失 → 退出码 2。
    两侧都没有标记段时（终态）退化为整文件逐字节对拍。
  · --sync：以 D 侧为准重写镜像副本——差异段**之外**整段照搬，差异段内
    保留镜像侧自己的内容（当前 = golden[6] 缺席说明：镜像仓 core 3.4.1
    尚无 auto_prune，钉不了 gate all 的逐字节输出）。镜像侧还没有标记段
    （首次同步）则在 D 侧差异段的位置植入缺省缺席说明段。
  · --full：差异段也照搬（整文件逐字节）——**终态专用**：两仓 core 同步
    3.4.2、两侧标记行删除后再用；现在用了会让镜像侧重放它钉不住的
    gate all（必红）。

只动 tests/test_sa_contract.py 这一个文件；stdlib-only；不联网。
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

D_SIDE = Path(__file__).resolve().parent.parent / "tests" / "test_sa_contract.py"
MIRROR_DEFAULT = Path("C:/Users/qy160/dsh-memory-ecology/core/tests/test_sa_contract.py")

BEGIN = ">>> SA-CONTRACT-DIVERGENCE"
END = "<<< SA-CONTRACT-DIVERGENCE"

# 首次同步时给镜像侧植入的缺省差异段（golden[6] 缺席说明；标记行与 D 侧同文）。
MIRROR_SEGMENT_DEFAULT = """    # >>> SA-CONTRACT-DIVERGENCE（两仓唯一差异段：剥掉本段（含标记行）后，
    #     两仓副本必须逐字节一致；对拍/同步见 tools/sync_sa_contract.py）
    # golden[6]（gate all，D 仓独有）在本仓缺席：core（3.4.1）尚无 auto_prune
    # 字段，钉不了 gate all 的逐字节输出。两仓 core 同步 3.4.2 后：D 侧删掉
    # 标记行（golden[6] 保留为普通内容），再跑 tools/sync_sa_contract.py
    # --sync --full 整文件收口。
    # <<< SA-CONTRACT-DIVERGENCE
"""


def split_divergence(text: str) -> tuple[str, str, str] | None:
    """→ (差异段前, 差异段含标记行, 差异段后)；无标记 → None，不成对 → ValueError。

    标记行按「strip 后以 `# >>>`/`# <<<` 开头」识别——对行尾 CRLF/LF 与缩进
    都宽容，但标记段必须出现在顶层缩进位置（GOLDEN 列表字面量内部）。
    """
    lines = text.splitlines(keepends=True)
    bi = ei = None
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("# " + BEGIN) and bi is None:
            bi = i
        elif s.startswith("# " + END) and ei is None:
            ei = i
    if bi is None and ei is None:
        return None
    if bi is None or ei is None or ei < bi:
        raise ValueError("SA-CONTRACT-DIVERGENCE 标记不成对（begin=%s end=%s）" % (bi, ei))
    return "".join(lines[:bi]), "".join(lines[bi:ei + 1]), "".join(lines[ei + 1:])


def strip_divergence(text: str) -> str:
    sp = split_divergence(text)
    return text if sp is None else sp[0] + sp[2]


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def first_diff_line(a: str, b: str) -> str:
    """两个剥段后文本的首个分歧行（人眼对账起点）。"""
    la, lb = a.splitlines(), b.splitlines()
    for i in range(min(len(la), len(lb))):
        if la[i] != lb[i]:
            return "第 %d 行起分歧：\n  D: %s\n  C: %s" % (i + 1, la[i].strip(), lb[i].strip())
    if len(la) != len(lb):
        return "行数不一致：D=%d C=%d（第 %d 行起）" % (len(la), len(lb), min(len(la), len(lb)) + 1)
    return "未知分歧（sha 不同但逐行相同？）"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="剥段后 sha256 对拍（只读）")
    ap.add_argument("--sync", action="store_true", help="以 D 侧为准重写镜像副本")
    ap.add_argument("--full", action="store_true",
                    help="--sync 时差异段也照搬（终态：两仓 core 同版本后）")
    ap.add_argument("--mirror", type=Path, default=MIRROR_DEFAULT,
                    help="镜像仓副本路径（缺省 C 仓 core/tests/）")
    args = ap.parse_args()
    if not args.check and not args.sync:
        ap.error("给 --check 或 --sync（可叠加 --full）")

    try:
        # newline=""：不做换行翻译，按原字节比对/回写（两份现在都是 LF）
        with open(D_SIDE, "r", encoding="utf-8", newline="") as f:
            d_text = f.read()
        with open(args.mirror, "r", encoding="utf-8", newline="") as f:
            m_text = f.read()
    except FileNotFoundError as exc:
        print("文件缺失：%s" % exc.filename)
        return 2

    if args.check or not args.sync:
        ok = sha256(strip_divergence(d_text)) == sha256(strip_divergence(m_text))
        print("check：D=%s C=%s" % (D_SIDE, args.mirror))
        print("  剥段后 sha256：%s vs %s → %s" % (
            sha256(strip_divergence(d_text))[:16],
            sha256(strip_divergence(m_text))[:16],
            "一致 ✅" if ok else "漂移 ❌"))
        if not ok:
            print("  " + first_diff_line(strip_divergence(d_text), strip_divergence(m_text)))
        return 0 if ok else 1

    # --sync
    sp_d = split_divergence(d_text)
    sp_m = split_divergence(m_text)
    if args.full or sp_d is None:
        new = d_text
    elif sp_m is not None:
        new = sp_d[0] + sp_m[1] + sp_d[2]     # 保留镜像侧自己的差异段内容
    else:
        new = sp_d[0] + MIRROR_SEGMENT_DEFAULT + sp_d[2]   # 首次同步：植入缺席说明
    if new == m_text:
        print("sync：镜像侧已是最新（未写）")
        return 0
    args.mirror.write_bytes(new.encode("utf-8"))
    print("sync：已按 D 侧重写 %s（%d 字节）" % (args.mirror, len(new.encode("utf-8"))))
    print("收尾必做：到镜像仓跑 python core/tests/test_sa_contract.py 自验")
    return 0


if __name__ == "__main__":
    sys.exit(main())
