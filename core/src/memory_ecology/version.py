"""version —— 版本八处对齐自检的**兼容导入面**。

A2A §B5 的「版本号多处对齐，机制化（一条命令校验）」实现本体（collect/report
与全部扫描器）在 v3.4.2 热点 cli_startup_import_chain 里**并入了
`__main__.py`**：每次 `python -m memory_ecology` spawn 都按模块付一次
find_spec/stat/open 的 import 税（实测 ~1ms/文件），把实现放进被 runpy
执行的那个入口文件，快路径就少加载一个模块。tests/tools 从本模块导入的
路径不变——这里是 re-export，不是第二份实现（改口径只改 `__main__.py`）。

re-export 用 PEP 562 模块级 `__getattr__` **延迟**到首次取用，并带 **guarded
防双执行**：`python -m` 的 runpy 慢路径已把入口文件按 `__main__` 执行过（其
`__spec__` 仍记真名 `memory_ecology.__main__`），此时若再正规导入，同一份代码
会在 `memory_ecology.__main__` 名下**二次执行**（模块双实例）——按 spec 识别
后直接复用 `__main__` 实例，把这个窗口在机制上关死（覆盖慢路径 cli.cmd_version
取 report 的场景，不只是「不取用就不触发」）。
"""

import sys

from . import __version__

__all__ = ["__version__", "collect", "report"]


def __getattr__(name: str):
    if name in ("collect", "report"):
        main = sys.modules.get("__main__")
        spec = getattr(main, "__spec__", None)
        if spec is not None and spec.name == __package__ + ".__main__":
            return getattr(main, name)          # `-m` 已执行过：复用，不二次执行
        from . import __main__ as _m
        return getattr(_m, name)                # 常规 import：正规加载实现本体
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
