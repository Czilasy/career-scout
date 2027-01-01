"""测试包入口：统一 ``tests.*`` 模块身份，挂载进程级模板库与睡眠探测钩子（Spec 053）。

本文件只做进程级一次性初始化，不定义业务断言，不被产品代码引用。
"""

from __future__ import annotations

from .db_template import (
    install_real_sleep_probe,
    install_task_store_template_hook,
)

install_task_store_template_hook()
install_real_sleep_probe()
