"""
MinerU API 客户端

功能：
- 上传 PDF 文件到 MinerU 云端进行 OCR/文本提取
- 轮询等待解析结果
- 下载解析结果的 ZIP 包

MinerU 官网：https://mineru.net
API 文档：https://mineru.net/apiManage/docs
"""

import requests
import time
import os
from pathlib import Path
from urllib.parse import unquote


class MinerUClient:
    """MinerU API 客户端 - 负责 PDF 上传、解析、下载"""

    def __init__(self, token: str):
        """
        初始化客户端

        Args:
            token: MinerU API Token（JWT 格式），在 mineru.net 注册后获取
        """
        self.token = token
        self.upload_url = "https://mineru.net/api/v4/file-urls/batch"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }

    def upload_pdf(self, file_path: str, is_ocr: bool = False, model_version: str = "pipeline") -> dict:
        """
        申请 PDF 上传地址

        Args:
            file_path: PDF 文件路径
            is_ocr: 是否启用 OCR 模式（扫描版 PDF 建议开启）
            model_version: 解析模型版本，默认 "pipeline"

        Returns:
            dict: 包含 batch_id 和 upload_urls 的字典
        """
        # 构建上传请求
        files_info = [{
            "name": os.path.basename(file_path),
            "data_id": "pdf_upload",  # 自定义标识符
            "is_ocr": is_ocr
        }]

        data = {
            "files": files_info,
            "model_version": model_version
        }

        print("   📡 申请上传地址...")
        response = requests.post(self.upload_url, headers=self.headers, json=data)

        if response.status_code != 200:
            raise Exception(f"申请上传 URL 失败，HTTP 状态码：{response.status_code}")

        result = response.json()
        if result.get("code") != 0:
            raise Exception(f"申请上传 URL 失败：{result.get('msg')}")

        return {
            "batch_id": result["data"]["batch_id"],
            "upload_urls": result["data"]["file_urls"]
        }

    def upload_file(self, file_path: str, upload_url: str) -> bool:
        """
        将 PDF 文件上传到指定的预签名 URL

        Args:
            file_path: 本地 PDF 文件路径
            upload_url: MinerU 返回的预签名上传 URL

        Returns:
            bool: 上传是否成功
        """
        with open(file_path, 'rb') as f:
            response = requests.put(upload_url, data=f)

        if response.status_code == 200:
            print(f"   ✅ {os.path.basename(file_path)} 上传完成")
            return True
        else:
            print(f"   ❌ 上传失败，状态码：{response.status_code}")
            return False

    def wait_for_result(self, batch_id: str, max_attempts: int = 30, interval: int = 60) -> dict:
        """
        轮询等待 MinerU 解析结果

        MinerU 处理 PDF 需要一定时间（通常 1-3 分钟），
        此函数每 interval 秒查询一次状态，直到完成或失败。

        Args:
            batch_id: 批次 ID（来自 upload_pdf）
            max_attempts: 最大查询次数，默认 30 次
            interval: 查询间隔（秒），默认 60 秒

        Returns:
            dict: 包含 status ("done"/"failed") 和 extract_results 的字典

        Raises:
            Exception: 达到最大查询次数仍未完成时抛出
        """
        query_url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"

        for attempt in range(1, max_attempts + 1):
            print(f"   查询进度 [{attempt}/{max_attempts}]...", end=" ")

            try:
                response = requests.get(query_url, headers=self.headers, timeout=30)
            except Exception as e:
                print(f"请求异常：{e}")
                time.sleep(interval)
                continue

            if response.status_code != 200:
                print(f"HTTP {response.status_code}")
                time.sleep(interval)
                continue

            result = response.json()
            if result.get("code") != 0:
                print(f"API 错误：{result.get('msg')}")
                time.sleep(interval)
                continue

            data_field = result.get("data")
            if not data_field:
                print("数据为空，等待...")
                time.sleep(interval)
                continue

            extract_results = data_field.get("extract_result", [])
            if not extract_results:
                print("无结果，等待...")
                time.sleep(interval)
                continue

            # 检查所有文件的状态
            all_done = all(item.get("state") == "done" for item in extract_results)
            any_failed = any(item.get("state") == "failed" for item in extract_results)

            if all_done:
                print("✅ 解析完成!")
                return {"status": "done", "data": result, "extract_results": extract_results}
            elif any_failed:
                print("❌ 有文件解析失败")
                return {"status": "failed", "data": result, "extract_results": extract_results}
            else:
                # 仍在处理中，打印状态后继续等待
                states = [f"{item['file_name']}: {item.get('state', 'unknown')}" for item in extract_results]
                print(f"⏳ 处理中：{', '.join(states)}")
                print(f"      {interval} 秒后重试...")
                time.sleep(interval)

        raise Exception(f"达到最大查询次数 ({max_attempts})，任务可能仍在处理中")

    def download_zip(self, extract_results: list, output_dir: str = "output") -> str:
        """
        下载解析结果的 ZIP 包

        ZIP 包含：content_list.json（结构化内容）、images/（图片）、layout.json 等

        Args:
            extract_results: MinerU 返回的解析结果列表
            output_dir: 下载保存目录

        Returns:
            str: 下载文件的路径
        """
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        for item in extract_results:
            zip_url = item.get("full_zip_url")
            if not zip_url:
                print(f"   ⚠️ 文件 {item.get('file_name')} 无下载链接，跳过")
                continue

            # 从 URL 中提取文件名
            filename = os.path.basename(unquote(zip_url.split('?')[0]))
            if not filename.endswith('.zip'):
                filename = f"{item.get('file_name', 'output')}.zip"

            download_path = os.path.join(output_dir, filename)
            print(f"   📥 下载：{filename}")

            response = requests.get(zip_url, stream=True)
            response.raise_for_status()

            with open(download_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            print(f"   ✅ 下载完成：{download_path}")
            return download_path

        raise Exception("无可用下载链接")
