#!/usr/bin/env python3
"""fetch_longmemeval —— LongMemEval-S 语料 pinned 下载脚本（蓝图 ㊴/M0-G2-1 一批审计）。

只钉一批承重口径要用的两个文件（审计表：evals/datasets/audit_batch1.md）：
  - longmemeval_s_cleaned.json —— S 档语料（500 题 haystack，① 主张轴）；
  - longmemeval_oracle.json   —— 金证据子集口径对照（钉 1 分母协议）。
源 = 官方 HF 仓 xiaowu0162/longmemeval-cleaned（上游 README 下载指令指向它，
2025-09 去噪清洗版；v1 原始仓 xiaowu0162/longmemeval 不钉）。M 档（2.55 GiB）与
V2 全量（7.12 GiB，判可得但归挑战轴另批预算）**不进本清单**——存储预算在审计表
里记账，超预算的体积不悄悄进机器。

pinned 清单的 sha256 取自 HF LFS oid（2026-11-12 实证），改动即破坏版本锚点
（上限表 ① 钉 2：数据集版本/sha 双方入 receipts）——要换源必须先改审计表再改这里。

用法（标准库实现，零第三方依赖）：
  python evals/datasets/fetch_longmemeval.py            # 下载缺失/不符的 pinned 文件
  python evals/datasets/fetch_longmemeval.py --check    # 离线校验：已下载文件 sha256 一致性
  python evals/datasets/fetch_longmemeval.py --mirror https://hf-mirror.com
                                                        # huggingface.co 不可达时换镜像

退出码：0=全部 pinned 文件在位且 sha256 一致；1=有文件 sha256/大小不符（损坏，
删除重下）；2=--check 有文件缺失（先跑下载，--check 绝不联网）。落盘目录默认
<repo>/data/evals/longmemeval/（.gitignore 的 /data/ 已盖——原始数据绝不入库）。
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
DEFAULT_DEST = REPO / "data" / "evals" / "longmemeval"
DEFAULT_MIRROR = "https://huggingface.co"
HF_REPO = "xiaowu0162/longmemeval-cleaned"

# ── pinned 清单（sha256/size 实证于 2026-11-12，HF API tree/main 的 LFS oid）──

PINNED: dict[str, dict] = {
    "longmemeval_s_cleaned.json": {
        "sha256": "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442",
        "size": 277383467,
        "why": "LongMemEval-S 语料（S 档 500 题 haystack，① 主张轴）",
    },
    "longmemeval_oracle.json": {
        "sha256": "821a2034d219ab45846873dd14c14f12cfe7776e73527a483f9dac095d38620c",
        "size": 15388478,
        "why": "金证据子集口径对照（钉 1 分母协议；v1 与 cleaned 逐字节同物）",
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
    ap = argparse.ArgumentParser(description="LongMemEval-S pinned 下载/校验（蓝图 ㊴）")
    ap.add_argument("--check", action="store_true",
                    help="离线校验已下载文件的 sha256（不联网；缺失计 exit 2）")
    ap.add_argument("--dest", default=str(DEFAULT_DEST),
                    help="落盘目录（默认 %s；/data/ 已 ignore，原始数据不入库）" % DEFAULT_DEST)
    ap.add_argument("--mirror", default=DEFAULT_MIRROR,
                    help="HF 端点（默认 %s；不可达时可用 https://hf-mirror.com）" % DEFAULT_MIRROR)
    a = ap.parse_args()
    if a.check:
        return check(Path(a.dest))
    return fetch(Path(a.dest), a.mirror)


if __name__ == "__main__":
    raise SystemExit(main())
