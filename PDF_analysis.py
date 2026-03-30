#!/usr/bin/env python3
"""
PDF2WeChat - PDF 论文解析主程序

完整流程：
1. 上传 PDF 到 MinerU 进行 OCR/文本提取
2. 等待 MinerU 解析完成（1-3 分钟）
3. 下载解析结果（ZIP 包）
4. 提取文本内容和图片
5. 调用大模型生成中文 Markdown 解析报告
6. （可选）上传到微信公众号草稿箱

用法：
    python PDF_analysis.py <pdf 文件路径> [--publish]

环境变量（必须配置）：
    MINERU_TOKEN  - MinerU API Token
    API_KEY       - 大模型 API Key
    API_BASE_URL  - 大模型 API 地址
    MODEL_NAME    - 模型名称
"""

import os
import sys
import json
import shutil
from pathlib import Path
from datetime import datetime

import mineru_client
import zip_handler
import llm_client
import doc_generator


def load_env():
    """加载环境变量（优先 .env 文件）"""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def get_mineru_token() -> str:
    """
    获取 MinerU Token

    优先级：命令行参数 > 环境变量 MINERU_TOKEN

    Returns:
        str: MinerU API Token

    Raises:
        SystemExit: 未找到 Token 时退出
    """
    token = os.getenv("MINERU_TOKEN", "")
    if not token:
        print("❌ 错误：未找到 MinerU Token!")
        print("   请设置环境变量 MINERU_TOKEN 或在 .env 文件中配置")
        print("   获取方式：https://mineru.net 注册后在个人设置中获取")
        sys.exit(1)
    return token


def extract_title_from_layout(layout_json_path: str) -> str:
    """
    从 MinerU 的 layout.json 中提取论文标题

    MinerU 的 layout.json 包含 PDF 的页面布局信息，
    其中 type="title" 的块通常是论文主标题。

    通过比较标题块的高度（bbox），取最高的作为主标题。

    Args:
        layout_json_path: layout.json 文件路径

    Returns:
        str: 提取的论文标题（最多 60 字符），失败返回 None
    """
    try:
        if not os.path.exists(layout_json_path):
            print(f"⚠️ 未找到 layout.json 文件：{layout_json_path}")
            return None

        with open(layout_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        titles = []
        for block in data["pdf_info"][0]["para_blocks"]:
            if block["type"] == "title":
                # bbox[3] 是底部 Y 坐标，bbox[1] 是顶部 Y 坐标
                # 高度越大，通常是越靠前的标题（主标题）
                h = block["bbox"][3] - block["bbox"][1]
                text = "".join(
                    span["content"]
                    for line in block["lines"]
                    for span in line["spans"]
                )
                titles.append((h, text.strip()))

        if titles:
            h, text = max(titles, key=lambda x: x[0])
            print(f"   ✅ 提取标题：{text}")
            return text[:60] if len(text) > 60 else text

        print("⚠️ 未找到 title 类型的块")
        return None

    except Exception as e:
        print(f"⚠️ 读取 layout.json 失败：{e}")
        return None


class PDFAnalyzer:
    """
    PDF 分析器 - 整合所有模块的主控类

    协调整个分析流程：
    MinerU 解析 → 内容提取 → 大模型分析 → 报告生成 → 公众号上传
    """

    def __init__(self, token: str):
        """
        初始化分析器

        Args:
            token: MinerU API Token
        """
        self.mineru = mineru_client.MinerUClient(token)

    def analyze(self, pdf_path: str, auto_publish: bool = False) -> str:
        """
        分析 PDF 文件并生成 Markdown 报告

        Args:
            pdf_path: PDF 文件路径
            auto_publish: 是否自动上传到微信公众号草稿箱

        Returns:
            str: 生成的 Markdown 文件路径，失败返回 None
        """
        pdf_name = Path(pdf_path).name
        pdf_stem = Path(pdf_path).stem

        print("=" * 60)
        print("📖 PDF 论文解析流程")
        print("=" * 60)

        # ---- Step 1: 上传 PDF 到 MinerU ----
        print("\n[1/5] 📤 上传 PDF 文件到 MinerU...")
        upload_result = self.mineru.upload_pdf(pdf_path)
        batch_id = upload_result["batch_id"]
        upload_urls = upload_result["upload_urls"]

        # ---- Step 2: 传输文件数据 ----
        print("\n[2/5] 🔼 传输文件数据...")
        for url in upload_urls:
            self.mineru.upload_file(pdf_path, url)

        # ---- Step 3: 等待 MinerU 解析 ----
        print("\n[3/5] ⏳ 等待 MinerU 解析完成 (约 1-3 分钟，请耐心等待)...")
        result = self.mineru.wait_for_result(batch_id)

        if result["status"] == "failed":
            error_file = f"output/error_{batch_id}.json"
            Path("output").mkdir(exist_ok=True)
            with open(error_file, "w", encoding="utf-8") as f:
                json.dump(result["data"], f, ensure_ascii=False, indent=2)
            raise Exception(f"PDF 解析失败，详情见：{error_file}")

        # ---- Step 4: 下载解析结果 ----
        print("\n[4/5] 📦 下载解析结果...")
        zip_path = self.mineru.download_zip(result["extract_results"])

        # ---- Step 5: 提取内容 ----
        print("\n[5/5] 📂 提取内容...")
        content_list, images_data = zip_handler.ZipHandler.process_zip(zip_path)
        print(f"   ✅ 共提取 {len(images_data)} 张图片")

        # ---- Step 5.5: 提取论文标题 ----
        print("\n[5.5/5] 📋 提取论文标题...")
        extract_dir = zip_path.replace('.zip', '_extracted')
        layout_path = os.path.join(extract_dir, 'layout.json')
        paper_title = extract_title_from_layout(layout_path)
        if not paper_title:
            paper_title = pdf_name

        # ---- Step 6: 大模型分析 ----
        print("\n" + "=" * 60)
        print("🤖 大模型分析阶段")
        print("=" * 60)

        pdf_data = {
            "text": zip_handler.ZipHandler.extract_text(content_list),
            "image_captions": self._extract_captions(content_list),
            "filename": pdf_name
        }

        analysis = llm_client.analyze_paper(pdf_data)

        # ---- Step 7: 生成 Markdown 报告 ----
        print("\n" + "=" * 60)
        print("📝 生成 Markdown 报告")
        print("=" * 60)

        if analysis:
            article_title = paper_title

            output_file = doc_generator.generate_markdown_report(
                pdf_name,
                analysis,
                images_data,
                output_dir="output",
                article_title=article_title
            )
            print(f"\n✅ Markdown 报告已生成：{output_file}")

            # ---- Step 8: 上传到微信公众号草稿箱 ----
            if auto_publish:
                print("\n" + "=" * 60)
                print("📤 上传到微信公众号草稿箱")
                print("=" * 60)
                media_id = self._upload_to_wechat(output_file, Path("output"), article_title)
                if media_id:
                    print(f"\n✅ 草稿已创建，media_id: {media_id}")
                    print("🌐 登录公众号后台查看草稿箱")

            # ---- Step 9: 归档输出 ----
            self._archive_output(Path("output"), pdf_stem)

            print("\n" + "=" * 60)
            print("🎉 全部完成!")
            print("=" * 60)
            return output_file

        return None

    def _upload_to_wechat(self, md_path: str, output_path: Path, article_title: str = None) -> str:
        """
        调用微信公众号模块上传到草稿箱

        动态加载 publish.py 模块，避免硬编码路径。

        Args:
            md_path: Markdown 报告路径
            output_path: 输出目录
            article_title: 文章标题

        Returns:
            str: media_id（成功）或 None（失败）
        """
        try:
            # 从环境变量或 config.json 加载微信配置
            wechat_config_path = os.getenv("WECHAT_CONFIG_PATH", "config.json")
            if not os.path.exists(wechat_config_path):
                print(f"⚠️ 微信公众号配置文件不存在：{wechat_config_path}")
                print("   请复制 config.example.json 为 config.json 并填入你的配置")
                return None

            import importlib.util
            spec = importlib.util.spec_from_file_location("publish", "publish.py")
            publish_module = importlib.util.module_from_spec(spec)
            sys.modules["publish"] = publish_module
            spec.loader.exec_module(publish_module)
            WeChatPublisher = publish_module.WeChatPublisher

            publisher = WeChatPublisher(wechat_config_path)

            # 处理标题
            raw_title = article_title.strip() if article_title else None
            clean_title = raw_title[:60] if raw_title and len(raw_title) > 60 else raw_title
            if raw_title and len(raw_title) > 60:
                print(f"   ⚠️ 标题过长 ({len(raw_title)} 字符)，已截断为 60 字符")
            print(f"   📝 使用标题：{clean_title}")

            # 查找第一张图片作为封面
            md_dir = Path(md_path).parent
            cover_path = md_dir / 'image_1.jpg'
            cover_arg = str(cover_path) if cover_path.exists() else None

            media_id = publisher.publish_from_markdown(
                md_path,
                auto_publish=False,
                cover_image_path=cover_arg,
                title_override=clean_title
            )
            return media_id

        except Exception as e:
            print(f"⚠️ 公众号上传失败：{e}")
            import traceback
            traceback.print_exc()
            return None

    def _archive_output(self, output_path: Path, pdf_stem: str):
        """
        将 output 中的文件移动到 history 归档

        避免多次运行时文件混乱，每次处理后自动归档。

        Args:
            output_path: 输出目录
            pdf_stem: PDF 文件名（不含扩展名）
        """
        history_dir = Path(__file__).parent / 'history'
        history_dir.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_folder = history_dir / f"{pdf_stem}_{timestamp}"
        archive_folder.mkdir(exist_ok=True)

        moved_count = 0
        for file in output_path.iterdir():
            if file.is_file() and file.name != 'run.log':
                shutil.move(str(file), str(archive_folder / file.name))
                moved_count += 1

        if moved_count > 0:
            print(f"📁 已归档 {moved_count} 个文件到：{archive_folder}")

    def _extract_captions(self, content_list: list) -> list:
        """
        从 content_list 中提取图片图注

        图注用于大模型分析时提供上下文，帮助生成更准确的图示描述。

        Args:
            content_list: MinerU 解析的内容列表

        Returns:
            list: 图注字符串列表
        """
        captions = []
        for item in content_list:
            if item.get('type') == 'image':
                caption = item.get('image_caption', [])
                if caption and isinstance(caption, list):
                    captions.append(' '.join(caption))
                elif caption:
                    captions.append(str(caption))
        return captions


def main():
    """主函数 - 命令行入口"""
    # 加载环境变量
    load_env()

    # 检查参数
    if len(sys.argv) < 2:
        print("使用方法：python PDF_analysis.py <pdf 文件路径> [--publish]")
        print("示例：python PDF_analysis.py papers/demo.pdf")
        print("       python PDF_analysis.py papers/demo.pdf --publish")
        print("\n💡 提示：")
        print("   将 PDF 文件拖到当前脚本上即可快速处理")
        print("   添加 --publish 参数自动上传到微信公众号草稿箱")
        print("\n⚙️  环境变量配置：")
        print("   复制 .env.example 为 .env，填入你的配置")
        sys.exit(1)

    pdf_path = sys.argv[1]
    auto_publish = '--publish' in sys.argv

    if not os.path.exists(pdf_path):
        print(f"❌ 错误：文件不存在 - {pdf_path}")
        sys.exit(1)

    # 获取 MinerU Token
    token = get_mineru_token()

    print(f"\n📄 准备处理：{Path(pdf_path).name}")
    print(f"📍 文件路径：{os.path.abspath(pdf_path)}")

    # 创建输出目录
    Path("output").mkdir(exist_ok=True)

    # 记录开始时间
    start_time = datetime.now()
    print(f"\n⏰ 开始时间：{start_time.strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        analyzer = PDFAnalyzer(token)
        output_file = analyzer.analyze(pdf_path, auto_publish=auto_publish)

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        print(f"\n⏰ 结束时间：{end_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"⏱️  总耗时：{duration:.1f} 秒 ({duration / 60:.1f} 分钟)")

    except KeyboardInterrupt:
        print("\n\n⚠️ 用户中断处理")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 程序执行异常：{e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
