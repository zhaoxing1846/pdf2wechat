"""
ZIP 文件处理器

功能：
- 解压 MinerU 返回的 ZIP 包
- 从 content_list.json 提取结构化内容
- 提取文本内容和图片数据
- 提取图片图注

MinerU 输出的 ZIP 结构：
├── content_list.json    # 结构化内容列表
├── layout.json          # 页面布局信息
└── images/              # 图片目录
    ├── image_1.jpg
    └── ...
"""

import os
import json
import zipfile
import base64
from typing import Tuple, List, Optional


class ZipHandler:
    """ZIP 文件处理器 - 解压和提取内容"""

    @staticmethod
    def extract_zip(zip_path: str, extract_dir: str = None) -> str:
        """
        解压 ZIP 文件

        Args:
            zip_path: ZIP 文件路径
            extract_dir: 解压目标目录（默认为 zip 文件名去掉 .zip 后缀）

        Returns:
            str: 解压目录路径
        """
        if extract_dir is None:
            extract_dir = zip_path.replace('.zip', '_extracted')

        # 如果已解压过，直接返回（避免重复解压）
        if os.path.exists(extract_dir):
            print(f"使用已存在的解压目录: {extract_dir}")
            return extract_dir

        print(f"\n开始解压: {zip_path}")
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
        print(f"解压完成: {extract_dir}")
        return extract_dir

    @staticmethod
    def find_content_json(extract_dir: str) -> Optional[str]:
        """
        查找 MinerU 输出的 content_list.json 文件

        Args:
            extract_dir: 解压目录

        Returns:
            Optional[str]: JSON 文件路径，未找到返回 None
        """
        json_files = [f for f in os.listdir(extract_dir) if f.endswith('_content_list.json')]
        if not json_files:
            print("未找到 content_list.json 文件")
            return None
        return os.path.join(extract_dir, json_files[0])

    @staticmethod
    def load_content_list(json_path: str) -> List[dict]:
        """
        加载 content_list.json

        MinerU 将 PDF 内容解析为结构化的 JSON 列表，
        每个元素包含 type (text/image/table 等) 和对应内容。

        Args:
            json_path: JSON 文件路径

        Returns:
            List[dict]: 内容列表
        """
        print(f"读取JSON文件: {json_path}")
        with open(json_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    @staticmethod
    def extract_images(extract_dir: str, content_list: List[dict]) -> List[dict]:
        """
        从 content_list 中提取图片数据

        将图片编码为 base64 格式，便于后续上传到公众号。

        Args:
            extract_dir: 解压目录
            content_list: 内容列表

        Returns:
            List[dict]: 图片数据列表，每项包含 base64、mime_type、path、page
        """
        images_dir = os.path.join(extract_dir, 'images')
        if not os.path.exists(images_dir):
            print("未找到 images 文件夹")
            return []

        images_data = []
        for item in content_list:
            if item.get('type') == 'image':
                img_path = item.get('img_path', '')
                if not img_path:
                    continue

                full_img_path = os.path.join(extract_dir, img_path)
                if not os.path.exists(full_img_path):
                    continue

                try:
                    with open(full_img_path, 'rb') as img_file:
                        img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
                        images_data.append({
                            'base64': img_base64,
                            'mime_type': 'image/jpeg',
                            'path': full_img_path,
                            'page': item.get('page_idx', 0)
                        })
                except Exception as e:
                    print(f"读取图片失败: {full_img_path}, {e}")

        print(f"共提取 {len(images_data)} 张图片")
        return images_data

    @staticmethod
    def extract_text(content_list: List[dict]) -> str:
        """
        从 content_list 中提取纯文本内容

        筛选 type == "text" 的条目，拼接为完整文本。

        Args:
            content_list: 内容列表

        Returns:
            str: 拼接后的全文文本
        """
        text_parts = []
        for item in content_list:
            if item.get('type') == 'text':
                text = item.get('text', '')
                if text:
                    text_parts.append(text)
        return '\n\n'.join(text_parts)

    @classmethod
    def process_zip(cls, zip_path: str) -> Tuple[List[dict], List[dict]]:
        """
        一站式处理 ZIP 文件

        解压 → 加载 content_list → 提取图片

        Args:
            zip_path: ZIP 文件路径

        Returns:
            Tuple[List[dict], List[dict]]: (content_list, images_data)
        """
        extract_dir = cls.extract_zip(zip_path)

        json_path = cls.find_content_json(extract_dir)
        if not json_path:
            return [], []

        content_list = cls.load_content_list(json_path)
        images_data = cls.extract_images(extract_dir, content_list)

        return content_list, images_data
