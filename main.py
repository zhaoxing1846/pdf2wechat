#!/usr/bin/env python3
"""
PDF2WeChat - 主入口

用法：
    python main.py <pdf 文件路径> [--publish]

示例：
    python main.py papers/demo.pdf              # 仅生成 Markdown 报告
    python main.py papers/demo.pdf --publish    # 生成报告并上传到公众号草稿箱
"""

import sys
from PDF_analysis import main

if __name__ == "__main__":
    main()
