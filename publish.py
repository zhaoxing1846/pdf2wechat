"""
微信公众号发布模块

功能：
- 获取/刷新 access_token（自动缓存，有效期约 2 小时）
- 上传文章内图片（返回微信 CDN URL）
- 上传封面图（永久素材，返回 media_id）
- 将 Markdown 转换为 HTML 并替换本地图片为微信 CDN 链接
- 创建草稿到公众号草稿箱
- 发布文章（可选）

微信公众号 API 文档：
https://developers.weixin.qq.com/doc/offiaccount/Getting_Started/Overview.html
"""

import requests
import markdown
import re
import os
import json
import time
import io
import sys
from pathlib import Path

# Windows 终端编码兼容
if sys.platform == 'win32':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    except Exception:
        pass


class WeChatPublisher:
    """
    微信公众号发布器

    负责整个发布流程：图片上传 → Markdown 转 HTML → 创建草稿 → 发布
    """

    def __init__(self, config_path: str = 'config.json'):
        """
        初始化发布器

        Args:
            config_path: 配置文件路径，需包含 app_id 和 app_secret
        """
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)

        self.app_id = self.config.get('app_id', '')
        self.app_secret = self.config.get('app_secret', '')
        self.access_token = self.config.get('access_token', '')
        self.token_time = self.config.get('access_token_time', 0)
        self.base_url = 'https://api.weixin.qq.com/cgi-bin'

        if not self.app_id or not self.app_secret:
            raise Exception('❌ config.json 中 app_id 或 app_secret 为空，请检查配置！')

    def save_config(self):
        """保存当前 token 到配置文件（缓存机制）"""
        self.config['access_token'] = self.access_token
        self.config['access_token_time'] = self.token_time
        with open('config.json', 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def get_access_token(self) -> str:
        """
        获取微信公众号 access_token

        Token 有效期约 7200 秒，此方法会自动缓存并在过期后刷新。

        Returns:
            str: access_token
        """
        now = time.time()
        # token 有效期 7200 秒，提前 200 秒刷新
        if self.access_token and now - self.token_time < 7000:
            return self.access_token

        url = f'{self.base_url}/token'
        params = {
            'grant_type': 'client_credential',
            'appid': self.app_id,
            'secret': self.app_secret
        }
        print(f'🔑 正在获取 access_token (AppID: {self.app_id[:10]}...)')

        try:
            resp = requests.get(url, params=params, timeout=10)
            data = resp.json()

            if 'access_token' in data:
                self.access_token = data['access_token']
                self.token_time = now
                self.save_config()
                print('✅ 获取 access_token 成功')
                return self.access_token
            else:
                err_code = data.get('errcode', '未知')
                err_msg = data.get('errmsg', '未知错误')
                print(f'❌ 获取 access_token 失败：[{err_code}] {err_msg}')
                raise Exception(f'获取 access_token 失败：{data}')
        except requests.exceptions.RequestException as e:
            raise Exception(f'网络请求失败：{e}')

    def markdown_to_html(self, md_path: str) -> str:
        """
        将 Markdown 文件转换为带样式的 HTML

        添加基础排版样式，适配微信公众号的阅读体验。

        Args:
            md_path: Markdown 文件路径

        Returns:
            str: HTML 内容
        """
        with open(md_path, 'r', encoding='utf-8') as f:
            md_content = f.read()

        # 使用 Python-Markdown 转换，支持表格、代码高亮、目录
        html = markdown.markdown(md_content, extensions=['extra', 'codehilite', 'toc'])

        # 包裹排版样式
        style = '<section style="font-size: 16px; line-height: 1.8; color: #333;">'
        html = style + html + '</section>'
        return html

    def upload_image(self, img_path: str) -> str:
        """
        上传文章内容中的图片

        上传后返回微信 CDN URL，用于替换 Markdown 中的本地图片路径。

        Args:
            img_path: 本地图片路径

        Returns:
            str: 微信 CDN 图片 URL，失败返回 None
        """
        token = self.get_access_token()
        url = f'{self.base_url}/media/uploadimg?access_token={token}'

        if not os.path.exists(img_path):
            print(f'⚠️ 图片文件不存在：{img_path}')
            return None

        print(f'📤 上传图片：{img_path}')
        try:
            with open(img_path, 'rb') as f:
                files = {'media': f}
                resp = requests.post(url, files=files, timeout=30)
            data = resp.json()

            if 'url' in data:
                print(f'✅ 图片上传成功：{data["url"]}')
                return data['url']
            else:
                print(f'❌ 图片上传失败：{data}')
                return None
        except Exception as e:
            print(f'❌ 上传异常：{e}')
            return None

    def upload_cover_image(self, img_path: str) -> str:
        """
        上传封面图（永久素材）

        封面图需要通过永久素材接口上传，返回 media_id 用于创建草稿。

        Args:
            img_path: 封面图路径（建议 900x383 像素，< 1MB）

        Returns:
            str: media_id，失败返回 None
        """
        token = self.get_access_token()
        url = f'{self.base_url}/material/add_material?access_token={token}&type=image'

        if not os.path.exists(img_path):
            print(f'⚠️ 封面图文件不存在：{img_path}')
            return None

        print(f'📤 上传封面图：{img_path}')
        try:
            with open(img_path, 'rb') as f:
                files = {'media': f}
                resp = requests.post(url, files=files, timeout=30)
            data = resp.json()

            if 'media_id' in data:
                print(f'✅ 封面图上传成功，media_id: {data["media_id"]}')
                return data['media_id']
            else:
                print(f'❌ 封面图上传失败：{data}')
                return None
        except Exception as e:
            print(f'❌ 上传异常：{e}')
            return None

    def replace_local_images(self, html: str, md_dir: str) -> str:
        """
        将 HTML 中的本地图片路径替换为微信 CDN URL

        解析 <img> 标签，上传本地图片，替换 src 属性。

        Args:
            html: HTML 内容
            md_dir: Markdown 文件所在目录（用于解析相对路径）

        Returns:
            str: 替换后的 HTML
        """
        pattern = r'<img[^>]+src=["\']([^"\']+)["\'][^>]*>'
        matches = re.findall(pattern, html)

        for img_src in matches:
            # 跳过已经是网络 URL 的图片
            if img_src.startswith(('http://', 'https://')):
                continue

            # 处理 Windows 路径分隔符
            img_src_normalized = img_src.replace('\\', '/')
            local_path = os.path.join(md_dir, img_src_normalized)
            wechat_url = self.upload_image(local_path)

            if wechat_url:
                html = html.replace(img_src, wechat_url)

        return html

    def create_draft(self, title: str, content: str, thumb_media_id: str = None) -> str:
        """
        创建草稿到公众号草稿箱

        Args:
            title: 文章标题（最多 64 字符）
            content: HTML 内容
            thumb_media_id: 封面图 media_id（可选）

        Returns:
            str: media_id，失败返回 None
        """
        token = self.get_access_token()
        url = f'{self.base_url}/draft/add?access_token={token}'

        article = {
            'title': title,
            'content': content,
            'author': '',
            'digest': ''
        }

        if thumb_media_id:
            article['thumb_media_id'] = thumb_media_id
            article['show_cover_pic'] = 1

        data = {'articles': [article]}

        print(f'📝 创建草稿：{title}')
        headers = {'Content-Type': 'application/json; charset=utf-8'}
        resp = requests.post(
            url,
            data=json.dumps(data, ensure_ascii=False).encode('utf-8'),
            headers=headers,
            timeout=30
        )
        result = resp.json()

        if 'media_id' in result:
            print(f'✅ 草稿创建成功，media_id: {result["media_id"]}')
            return result['media_id']
        else:
            print(f'❌ 草稿创建失败：{result}')
            return None

    def publish(self, media_id: str) -> str:
        """
        发布草稿（发布到公众号）

        Args:
            media_id: 草稿的 media_id

        Returns:
            str: publish_id，失败返回 None
        """
        token = self.get_access_token()
        url = f'{self.base_url}/freepublish/submit?access_token={token}'
        data = {'media_id': media_id}

        resp = requests.post(url, json=data, timeout=30)
        result = resp.json()

        if 'publish_id' in result:
            print(f'✅ 发布成功，publish_id: {result["publish_id"]}')
            return result['publish_id']
        else:
            print(f'❌ 发布失败：{result}')
            return None

    def publish_from_markdown(self, md_path: str, auto_publish: bool = False,
                                cover_image_path: str = None, title_override: str = None) -> str:
        """
        从 Markdown 文件一键发布到公众号

        完整流程：
        1. Markdown → HTML 转换
        2. 上传本地图片，替换为 CDN URL
        3. 处理标题（截断到 60 字符）
        4. 上传封面图
        5. 创建草稿
        6. （可选）直接发布

        Args:
            md_path: Markdown 文件路径
            auto_publish: 是否直接发布（False 则只创建草稿）
            cover_image_path: 封面图路径（可选）
            title_override: 自定义标题（可选，默认使用文件名）

        Returns:
            str: media_id
        """
        md_file = Path(md_path)
        if not md_file.exists():
            raise FileNotFoundError(f'文件不存在：{md_path}')

        print(f'📄 处理文件：{md_path}')

        # Markdown → HTML
        html = self.markdown_to_html(md_path)

        # 替换本地图片为微信 CDN
        html = self.replace_local_images(html, str(md_file.parent))

        # 处理标题
        raw_title = title_override if title_override else md_file.stem
        title = raw_title[:60] if len(raw_title) > 60 else raw_title
        if len(raw_title) > 60:
            print(f'⚠️ 标题过长 ({len(raw_title)} 字符)，已截断为 60 字符：{title}')

        # 上传封面图
        thumb_media_id = ''
        if cover_image_path:
            thumb_media_id = self.upload_cover_image(cover_image_path)
        else:
            # 尝试自动查找第一张图片作为封面
            images_dir = md_file.parent / 'images'
            if images_dir.exists():
                images = (
                    list(images_dir.glob('*.jpg'))
                    + list(images_dir.glob('*.png'))
                    + list(images_dir.glob('*.jpeg'))
                )
                if images:
                    thumb_media_id = self.upload_cover_image(str(images[0]))

        # 创建草稿
        media_id = self.create_draft(title, html, thumb_media_id)

        if media_id and auto_publish:
            self.publish(media_id)
        elif media_id:
            print('📝 草稿已创建，请登录公众号后台手动发布')

        return media_id


if __name__ == '__main__':
    """命令行测试入口"""
    try:
        publisher = WeChatPublisher()
        publisher.publish_from_markdown('articles/example.md', auto_publish=False)
    except Exception as e:
        print(f'\n❌ 脚本执行失败：{e}')
