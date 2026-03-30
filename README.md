# PDF2WeChat - PDF 论文解析 → 微信公众号草稿箱

> 🤖 自动解析 PDF 科研论文，生成中文 Markdown 报告，上传到微信公众号草稿箱

## ✨ 功能特性

- 📤 上传 PDF 到 [MinerU](https://mineru.net) 进行 OCR/文本提取
- 🤖 调用大模型（兼容 OpenAI API）生成中文解析报告
- 📝 自动生成微信公众号风格的 Markdown（带 emoji、引用块、高亮）
- 🖼️ 自动提取论文图片并上传到公众号
- 📦 一键创建草稿到公众号后台

## 📁 项目结构

```
pdf2wechat/
├── PDF_analysis.py       # 主程序入口
├── main.py               # 快捷入口
├── config.py             # 配置文件（大模型 API）
├── config.example.json   # 微信公众号配置模板
├── mineru_client.py      # MinerU API 客户端
├── llm_client.py         # 大模型调用客户端
├── zip_handler.py        # ZIP 解压和内容提取
├── doc_generator.py      # Markdown 报告生成器
├── publish.py            # 微信公众号上传模块
├── requirements.txt      # Python 依赖
├── .env.example          # 环境变量模板
└── README.md
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入你的配置
```

需要配置的环境变量：

| 变量名 | 说明 | 示例 |
|--------|------|------|
| `MINERU_TOKEN` | MinerU API Token（在 [mineru.net](https://mineru.net) 注册获取） | `eyJ0eX...` |
| `API_KEY` | 大模型 API Key（兼容 OpenAI 格式） | `sk-xxx` |
| `API_BASE_URL` | 大模型 API 地址 | `https://api.openai.com/v1` |
| `MODEL_NAME` | 模型名称 | `gpt-4o` |
| `WECHAT_APP_ID` | 微信公众号 AppID | `wx...` |
| `WECHAT_APP_SECRET` | 微信公众号 AppSecret | `xxxx` |

### 3. 使用

```bash
# 基本用法：解析 PDF 生成 Markdown 报告
python PDF_analysis.py your_paper.pdf

# 自动上传到微信公众号草稿箱
python PDF_analysis.py your_paper.pdf --publish
```

## 📋 输出

- **Markdown 报告**：`output/` 目录下，包含：
  - 中文摘要
  - 一句话概括
  - 研究亮点（3-6 条）
  - 图示要点（图片翻译）
  - 结论与展望
- **微信草稿**：自动创建到公众号后台草稿箱（需配置 `--publish`）

## ⚠️ 注意事项

- MinerU Token 有效期有限，过期后需重新获取
- 大模型 API 需支持较长的上下文（建议 128K+）
- 微信公众号需要开通"草稿箱"接口权限
- 上传图片大小限制：封面图 < 1MB

## 📄 License

MIT
