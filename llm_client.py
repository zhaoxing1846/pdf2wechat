"""
大模型客户端 - 调用兼容 OpenAI API 的大模型分析论文

功能：
- 构建提示词（包含论文文本和图片图注）
- 调用大模型 API 进行中文解析
- 返回结构化的 Markdown 格式分析结果

支持任何兼容 OpenAI Chat Completions API 的服务，
包括 OpenAI、Azure OpenAI、国内各大模型平台等。
"""

import time
from openai import OpenAI
import config


def build_messages(text: str, image_captions: list = None) -> list:
    """
    构建大模型 API 请求消息

    提示词设计为让大模型输出标准格式的中文 Markdown 解析报告，
    包括摘要、研究亮点、图示要点、结论等部分。

    Args:
        text: 论文全文文本（从 MinerU 解析结果提取）
        image_captions: 图片图注列表（可选）

    Returns:
        list: OpenAI API 格式的消息列表
    """
    # 拼接图片图注信息
    captions_text = ""
    if image_captions:
        captions_text = "\n\n📷 论文图片图注:\n"
        for i, caption in enumerate(image_captions, 1):
            captions_text += f"- 图{i}: {caption}\n"

    # 主提示词 - 要求输出特定格式的中文解析
    prompt = f"""以下是一篇科研论文的内容，请对其进行详细解析。

📝 论文文本内容:
{text}
{captions_text}

---

请严格按以下 **Markdown 格式** 输出论文解析结果:

## 摘要
[将论文摘要翻译成中文并总结，约 200-300 字，需涵盖研究背景、方法、主要发现]

## 一句话概括
[用一句话高度概括论文的核心贡献，30-50 字]

## 研究亮点
- **亮点 1 标题**：亮点说明内容
- **亮点 2 标题**：亮点说明内容
- **亮点 3 标题**：亮点说明内容
[必须列出 3-6 个研究亮点，使用"-"开头，**粗体标题**：说明 的格式]

## 图示要点
请根据上面提供的图片图注，用中文描述每张图的主要内容 (图 1、图 2、图 3 等)

## 结论与展望
[总结论文的主要结论，并提出未来可能的研究方向]

⚠️ 重要要求:
1. **必须**使用指定的 Markdown 格式
2. **研究亮点**必须有 3-6 条，每条以"- **标题**：说明"格式
3. **图示要点**直接翻译上面图注为中文，不要自己编造
4. **结论与展望**分"### ✅ 主要结论"和"### 🚀 未来方向"两部分，用"-"列出各点
5. 保持专业、简洁的中文表达"""

    return [{"role": "user", "content": prompt}]


def analyze_paper(pdf_data: dict) -> str:
    """
    调用大模型分析论文

    Args:
        pdf_data: 包含以下字段的字典：
            - text: 论文全文文本
            - image_captions: 图片图注列表
            - filename: 文件名

    Returns:
        str: 大模型返回的 Markdown 格式分析结果

    Raises:
        Exception: API 调用失败时抛出
    """
    # 初始化 OpenAI 客户端（兼容任何 OpenAI 格式 API）
    client = OpenAI(
        api_key=config.API_KEY,
        base_url=config.API_BASE_URL
    )

    text = pdf_data.get("text", "")
    image_captions = pdf_data.get("image_captions", [])

    messages = build_messages(text, image_captions)

    print(f"\n🤖 正在调用 {config.MODEL_NAME} 分析论文...")
    print(f"   文本长度：{len(text)} 字符")
    print(f"   图片图注：{len(image_captions)} 张")
    print(f"   (大模型响应较慢，请耐心等待)")

    # 短暂延时，避免频繁请求
    time.sleep(1)

    try:
        print("   发送请求到大模型，等待响应中...")
        response = client.chat.completions.create(
            model=config.MODEL_NAME,
            messages=messages,
            max_tokens=4096,      # 最大输出 token 数
            temperature=0.7,      # 温度：0.7 平衡创造性和准确性
            timeout=600           # 超时：10 分钟（长论文需要更长时间）
        )

        result = response.choices[0].message.content
        if not result:
            return "分析结果为空"

        print("\n✅ 大模型分析完成!")
        return result

    except Exception as e:
        print(f"\n❌ 大模型调用失败：{e}")
        raise
