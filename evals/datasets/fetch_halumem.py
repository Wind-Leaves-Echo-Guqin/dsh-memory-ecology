#!/usr/bin/env python3
"""fetch_halumem —— HaluMem 语料 pinned 下载脚本（蓝图 ㊴/M0-G2-1 一批审计）。

钉官方 HF 仓 IAAR-Shanghai/HaluMem 的两个档位（审计表：evals/datasets/audit_batch1.md）：
  - HaluMem-Medium.jsonl —— Halu-Medium（~160k tokens/user，操作级幻觉评测主档）；
  - HaluMem-Long.jsonl   —— Halu-Long（~1M tokens/user，长上下文档）。
源与 license 红线：上游 GitHub MemTensor/HaluMem + HF 数据集均为 **CC-BY-NC-ND-4.0**
（NC/ND：评测研究用途可用；**不得再分发修改副本**——原始数据落 /data/ 绝不入库，
receipts 只发 sha256+指标；引用其论文 arXiv 2511.03506）。

pinned 清单的 sha256 取自 HF LFS oid（2026-11-12 实证），改动即破坏版本锚点
（上限表 ① 钉 2）——要换源必须先改审计表再改这里。

用法（标准库实现，零第三方依赖；语义与 fetch_longmemeval.py 同款——两脚本刻意
互为镜像，不共享模块，改动须两边同步）：
  python evals/datasets/fetch_halumem.py             # 下载缺失/不符的 pinned 文件
  python evals/datasets/fetch_halumem.py --check     # 离线校验：已下载文件 sha256 一致性
  python evals/datasets/fetch_halumem.py --mirror https://hf-mirror.com

退出码：0=全部 pinned 文件在位且 sha256 一致；1=有文件 sha256/大小不符（损坏，
删除重下）；2=--check 有文件缺失（先跑下载，--check 绝不联网）。落盘目录默认
<repo>/data/evals/halumem/（.gitignore 的 /data/ 已盖——ND 红线下原始数据绝不入库）。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_DEST = REPO / "data" / "evals" / "halumem"
DEFAULT_MIRROR = "https://huggingface.co"
HF_REPO = "IAAR-Shanghai/HaluMem"

# ── pinned 清单（sha256/size 实证于 2026-11-12，HF API tree/main 的 LFS oid）──

PINNED: dict[str, dict] = {
    "HaluMem-Medium.jsonl": {
        "sha256": "486fbc130a5c8781a2af27ffa508a1d7855245137aa449c193ac4d29c45634e7",
        "size": 33511525,
        "why": "Halu-Medium 档（20 用户/30,073 对话/3,467 QA，① 挑战轴 ≥82 口径）",
    },
    "HaluMem-Long.jsonl": {
        "sha256": "dfdbed570b402b7b8c17e0d7808fc6f3ae7a53b6144f18feb16bbdd3f55cb0c9",
        "size": 106535674,
        "why": "Halu-Long 档（~1M tokens/user 长上下文档，同 QA 分母）",
    },
}

_CHUNK = 1 << 20  # 流式哈希/下载的缓冲块：1 MiB


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(_CHUNK):
            h.update(block)
    return h.hexdigest()


def check(dest: Path) -> int:
    """离线校验：逐文件比对大小与 sha256，不联网。退出码契约见模块 docstring。"""
    missing, bad = [], []
    for name, pin in PINNED.items():
        path = dest / name
        if not path.is_file():
            missing.append(name)
            print("缺  %s（先跑下载）" % name)
            continue
        actual_size = path.stat().st_size
        if actual_size != pin["size"]:
            bad.append(name)
            print("❌ %s 大小不符：actual=%d pinned=%d" % (name, actual_size, pin["size"]))
            continue
        actual = _file_sha256(path)
        if actual != pin["sha256"]:
            bad.append(name)
            print("❌ %s sha256 不符：actual=%s pinned=%s" % (name, actual, pin["sha256"]))
        else:
            print("✅ %s sha256 一致（%s）" % (name, _mib(pin["size"])))
    if bad:
        print("❌ %d 个文件损坏（删除后重跑下载）" % len(bad), file=sys.stderr)
        return 1
    if missing:
        print("❌ %d 个文件缺失——--check 离线不补，先跑：python %s"
              % (len(missing), Path(__file__).name), file=sys.stderr)
        return 2
    print("✅ pinned 清单 %d/%d 全部在位且 sha256 一致" % (len(PINNED), len(PINNED)))
    return 0


def fetch(dest: Path, mirror: str) -> int:
    """下载缺失/损坏的 pinned 文件：流式落 .part 临时文件，哈希/大小双验后原子改名。"""
    dest.mkdir(parents=True, exist_ok=True)
    url_base = "%s/datasets/%s/resolve/main" % (mirror.rstrip("/"), HF_REPO)
    for name, pin in PINNED.items():
        path = dest / name
        if path.is_file() and path.stat().st_size == pin["size"] \
                and _file_sha256(path) == pin["sha256"]:
            print("✅ %s 已在位（跳过）" % name)
            continue
        url = "%s/%s" % (url_base, name)
        print("⬇ %s（%s）" % (name, _mib(pin["size"])))
        fd, tmp_name = tempfile.mkstemp(prefix=name + ".part-", dir=dest)
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as out:
                got = 0
                while block := resp.read(_CHUNK):
                    out.write(block)
                    got += len(block)
            if got != pin["size"] or _file_sha256(tmp) != pin["sha256"]:
                print("❌ %s 下载后校验不过（got=%d sha=%s）——弃置"
                      % (name, got, _file_sha256(tmp)), file=sys.stderr)
                return 1
            os.replace(tmp, path)  # 原子落位：半截文件永不占用正式名
        finally:
            if tmp.exists():
                tmp.unlink()
        print("✅ %s 落位并过 sha256 校验" % name)
    return check(dest)


def _mib(n: int) -> str:
    return "%.1f MiB" % (n / (1 << 20))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="HaluMem pinned 下载/校验（蓝图 ㊴）")
    ap.add_argument("--check", action="store_true",
                    help="离线校验已下载文件的 sha256（不联网；缺失计 exit 2）")
    ap.add_argument("--dest", default=str(DEFAULT_DEST),
                    help="落盘目录（默认 %s；/data/ 已 ignore，ND 红线不入库）" % DEFAULT_DEST)
    ap.add_argument("--mirror", default=DEFAULT_MIRROR,
                    help="HF 端点（默认 %s；不可达时可用 https://hf-mirror.com）" % DEFAULT_MIRROR)
    a = ap.parse_args()
    if a.check:
        return check(Path(a.dest))
    return fetch(Path(a.dest), a.mirror)


if __name__ == "__main__":
    raise SystemExit(main())
