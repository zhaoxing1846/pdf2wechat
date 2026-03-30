"""
PDF2WeChat 配置模块

从环境变量或 .env 文件读取配置。
敏感信息（API Key 等）不存储在此文件中。

使用方式：
1. 复制 .env.example 为 .env
2. 填入你的实际配置值
3. 程序启动时自动读取
"""

import os

# 尝试加载 .env 文件（如果存在 python-dotenv）
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # 未安装 python-dotenv 时，依赖系统环境变量


# ========== 大模型 API 配置 ==========
# 支持任何兼容 OpenAI API 格式的服务
API_BASE_URL = os.getenv("API_BASE_URL", "https://api.openai.com/v1")
API_KEY = os.getenv("API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o")

# ========== 图片处理配置 ==========
MAX_IMAGES = int(os.getenv("MAX_IMAGES", "20"))  # 最多处理图片数量
MAX_IMAGE_SIZE = 2048  # 图片最大尺寸 (像素)
