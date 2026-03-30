"""
Markdown 报告生成器

功能：
- 解析大模型输出的分析文本
- 生成排版精美的微信公众号风格 Markdown
- 支持图片嵌入、emoji 装饰、引用块、分隔线
- 自动高亮关键数据（百分比、单位等）

输出格式：
# 论文标题
## 📄 摘要
## ⚡ 一句话概括
## 🔑 研究亮点
## 📊 图示要点
## 💡 结论与展望
"""

import re
from datetime import datetime
from pathlib import Path
import base64


def parse_and_format_content(analysis_text: str) -> dict:
    """
    解析大模型输出的分析文本，提取各章节内容

    支持多种格式：
    - 标准 Markdown 标题（##、###）
    - 无标题的纯文本（兼容模式）
    - 混合列表格式（-、•、数字编号）

    Args:
        analysis_text: 大模型返回的原始分析文本

    Returns:
        dict: 包含各章节内容的字典
            - 摘要: str
            - 一句话概括: str
            - 研究亮点: list[str]
            - 图示要点: list[str]
            - 主要结论: list[str]
            - 未来方向: list[str]
            - 结论与展望: str（兼容旧格式）
    """
    sections = {
        "摘要": "",
        "一句话概括": "",
        "研究亮点": [],
        "图示要点": [],
        "主要结论": [],
        "未来方向": [],
        "结论与展望": ""
    }

    current_section = None
    lines = analysis_text.split('\n')

    for line in lines:
        line_stripped = line.strip()
        if not line_stripped:
            continue

        # ---- 检测 Markdown 标题，切换当前章节 ----
        if line_stripped.startswith('## ') or line_stripped.startswith('### '):
            if "摘要" in line_stripped:
                current_section = "摘要"
                continue
            elif "一句话" in line_stripped and "概括" in line_stripped:
                current_section = "一句话概括"
                continue
            elif "研究亮点" in line_stripped:
                current_section = "研究亮点"
                continue
            elif "图示要点" in line_stripped or ("图" in line_stripped and "要点" in line_stripped):
                current_section = "图示要点"
                continue
            elif "主要结论" in line_stripped:
                current_section = "主要结论"
                continue
            elif "未来" in line_stripped and ("方向" in line_stripped or "展望" in line_stripped):
                current_section = "未来方向"
                continue
            elif not line_stripped.startswith('### ') and "结论" in line_stripped and "展望" in line_stripped:
                # 兼容旧的合并章节格式
                current_section = "结论与展望"
                continue

        # ---- 兼容无 Markdown 格式的情况 ----
        if current_section is None:
            if "摘要" in line_stripped and len(line_stripped) < 20:
                current_section = "摘要"
                continue
            elif "一句话" in line_stripped and "概括" in line_stripped:
                current_section = "一句话概括"
                continue

        # ---- 按章节收集内容 ----
        if current_section == "摘要":
            sections["摘要"] += line_stripped + "\n"

        elif current_section == "一句话概括":
            sections["一句话概括"] += line_stripped + " "

        elif current_section == "研究亮点":
            if line_stripped.startswith(("-", "•", "*", "●")):
                content = line_stripped.lstrip("-•*● ").strip()
                if content:
                    sections["研究亮点"].append(content)
            elif line_stripped and line_stripped[0].isdigit() and "." in line_stripped[:3]:
                content = re.sub(r'^\d+[\.:：]\s*', '', line_stripped)
                if content:
                    sections["研究亮点"].append(content)
            elif sections["研究亮点"] and len(line_stripped) > 10:
                # 多行内容合并到上一条
                sections["研究亮点"][-1] += " " + line_stripped

        elif current_section == "图示要点":
            stripped_line = line_stripped.lstrip("-•* ").strip()
            if not stripped_line:
                continue
            # 清理各种编号格式
            cleaned = re.sub(r'^(?:图\s*)?[0-9a-zA-Z]+\*{0,2}[：:]\s*', '', stripped_line)
            cleaned = re.sub(r'^###\s*图\s*\d+\s*\|?\s*', '', cleaned)
            cleaned = re.sub(r'^\*{1,2}\s*', '', cleaned)
            if cleaned:
                sections["图示要点"].append(cleaned)

        elif current_section == "主要结论":
            cleaned = re.sub(r'^[\-•●■◆]\s*', '', line_stripped)
            cleaned = re.sub(r'^\d+[\.\)]\s*', '', cleaned)
            if cleaned:
                sections["主要结论"].append(cleaned)

        elif current_section == "未来方向":
            cleaned = re.sub(r'^[\-•●■◆]\s*', '', line_stripped)
            cleaned = re.sub(r'^\d+[\.\)]\s*', '', cleaned)
            if cleaned:
                sections["未来方向"].append(cleaned)

        elif current_section == "结论与展望":
            sections["结论与展望"] += line_stripped + "\n"

    return sections


def highlight_sections(text: str) -> str:
    """
    为关键数据添加加粗标记

    高亮内容：
    - 带单位的数值（如 95.3%、3.7V、100nm）
    - 百分比、温度、频率等技术指标

    Args:
        text: 原始文本

    Returns:
        str: 添加高亮后的文本
    """
    patterns = [
        (r'(\d+\.?\d*\s*(?:%|°[CF]|Hz|MHz|GHz|nm|μm|mm|cm|V|mV|A|mA))', r'**\1**'),
    ]
    for pattern, replacement in patterns:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def generate_markdown_report(filename: str, analysis_text: str, images: list = None,
                              output_dir: str = "output", article_title: str = None) -> str:
    """
    生成排版精美的 Markdown 报告

    报告结构：
    1. 标题 + 生成时间
    2. 摘要（中文翻译总结）
    3. 一句话概括
    4. 研究亮点（3-6 条）
    5. 图示要点（含图片嵌入）
    6. 结论与展望（主要结论 + 未来方向）

    Args:
        filename: 原始 PDF 文件名
        analysis_text: 大模型分析结果
        images: 图片数据列表（可选）
        output_dir: 输出目录
        article_title: 自定义文章标题（可选，默认使用 PDF 文件名）

    Returns:
        str: 生成的 Markdown 文件路径
    """
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True, parents=True)

    sections = parse_and_format_content(analysis_text)
    md_content = []

    # ---- 标题部分 ----
    if article_title:
        md_content.append(f"# {article_title}")
    else:
        md_content.append(f"# 📖 论文解析报告")
    md_content.append("")
    md_content.append("---")
    md_content.append("")
    md_content.append(f"> **⏰ 生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md_content.append("")
    md_content.append("---")
    md_content.append("")

    # ---- 摘要 ----
    md_content.append("## 📄 摘要")
    md_content.append("")
    summary = sections["摘要"].strip()
    if summary:
        md_content.append(f"{highlight_sections(summary)}")
    else:
        md_content.append("> 暂无内容")
    md_content.append("")
    md_content.append("---")
    md_content.append("")

    # ---- 一句话概括 ----
    md_content.append("## ⚡ 一句话概括")
    md_content.append("")
    oneliner = sections["一句话概括"].strip()
    if oneliner:
        md_content.append(f"> ***{highlight_sections(oneliner)}***")
    else:
        md_content.append("> 暂无内容")
    md_content.append("")
    md_content.append("---")
    md_content.append("")

    # ---- 研究亮点 ----
    md_content.append("## 🔑 研究亮点")
    md_content.append("")

    highlights = sections["研究亮点"]
    if highlights:
        for i, highlight in enumerate(highlights, 1):
            if not highlight:
                continue

            highlight_clean = highlight.strip('*')

            # 尝试分离标题和内容（按冒号分隔）
            if "：" in highlight_clean or ":" in highlight_clean:
                sep = "：" if "：" in highlight_clean else ":"
                parts = highlight_clean.split(sep, 1)
                title = parts[0].strip().strip('*')
                content = parts[1].strip() if len(parts) > 1 else ""
                md_content.append(f"**{i}. {title}**")
                md_content.append("")
                if content:
                    md_content.append(f"   {highlight_sections(content)}")
                    md_content.append("")
            else:
                md_content.append(f"**{i}.** {highlight_sections(highlight_clean)}")
                md_content.append("")
    else:
        md_content.append("> 暂无内容")
        md_content.append("")

    md_content.append("---")
    md_content.append("")

    # ---- 图示要点 ----
    md_content.append("## 📊 图示要点")
    md_content.append("")

    figure_points = sections["图示要点"]
    has_images = images and len(images) > 0

    if has_images:
        for idx, img in enumerate(images[:15]):  # 最多展示 15 张图片
            # 处理图片路径
            if 'local_path' in img:
                img_filename = img['local_path']
                img_path = output_path / img_filename
                if img_path.exists():
                    md_content.append(f"![图{idx + 1}]({img_filename})")
                    md_content.append("")
            elif 'url' in img:
                md_content.append(f"![图{idx + 1}]({img['url']})")
                md_content.append("")
            elif 'base64' in img:
                # 将 base64 图片保存为文件
                img_filename = f"image_{idx + 1}.jpg"
                img_path = output_path / img_filename
                try:
                    img_b64 = img.get('base64', '')
                    if ',' in img_b64:
                        img_b64 = img_b64.split(',', 1)[1]
                    img_data = base64.b64decode(img_b64)
                    with open(img_path, 'wb') as f:
                        f.write(img_data)
                    md_content.append(f"![图{idx + 1}]({img_filename})")
                    md_content.append("")
                except Exception as e:
                    print(f"保存图片失败 [{img_filename}]: {e}")
                    continue
            else:
                continue

            # 添加图注
            caption = ''
            if idx < len(figure_points) and figure_points[idx]:
                caption = figure_points[idx]
                caption = re.sub(r'^[0-9a-zA-Z]+\*{0,2}[：:]\s*', '', caption)
                caption = caption.strip()
            elif img.get('caption'):
                caption = img['caption']

            if caption:
                md_content.append(f"> *🖼️ 图{idx + 1}: {caption}*")
                md_content.append("")
    elif figure_points:
        for i, point in enumerate(figure_points):
            if point:
                md_content.append(f"### 🖼️ 图{i + 1}")
                md_content.append("")
                md_content.append(f"{point}")
                md_content.append("")
    else:
        md_content.append("> 暂无图片")
        md_content.append("")

    md_content.append("---")
    md_content.append("")

    # ---- 结论与展望 ----
    md_content.append("## 💡 结论与展望")

    main_conclusions = sections.get("主要结论", [])
    future_directions = sections.get("未来方向", [])

    # 兼容旧的合并格式
    if not main_conclusions and not future_directions:
        conclusion_text = sections.get("结论与展望", "").strip()
        if conclusion_text:
            lines = conclusion_text.split('\n')
            current_sub = "main"
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                if "主要结论" in line and len(line) < 20:
                    current_sub = "main"
                    continue
                elif ("未来" in line or "展望" in line) and len(line) < 20:
                    current_sub = "future"
                    continue
                cleaned = re.sub(r'^[\-•●■◆]\s*', '', line)
                cleaned = re.sub(r'^\d+[\.\)]\s*', '', cleaned)
                if cleaned:
                    if current_sub == "main":
                        main_conclusions.append(cleaned)
                    else:
                        future_directions.append(cleaned)

    if main_conclusions:
        md_content.append("### ✅ 主要结论")
        md_content.append("")
        for item in main_conclusions:
            if item:
                md_content.append(f"■ {highlight_sections(item)}")
                md_content.append("")

    if future_directions:
        md_content.append("### 🚀 未来方向")
        md_content.append("")
        for item in future_directions:
            if item:
                md_content.append(f"● {highlight_sections(item)}")
                md_content.append("")
    else:
        md_content.append("> 暂无内容")
        md_content.append("")

    # ---- 保存文件 ----
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_path / f"{Path(filename).stem}_analysis_{timestamp}.md"

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md_content))

    return str(output_file)
