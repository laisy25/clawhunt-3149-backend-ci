"""演示文件：故意写入 ruff 违规，用于验证 lint 作业会红。

这个文件只存在于 ci/ruff-violation 分支，不合并进 main。
"""

import json
import os
import sys


def describe_flags() -> str:
    unused_counter = 1
    return "demo"