# 智能科研助手 (Smart Research Agent)

用户输入论文题目或技术话题后，由 **LangChain Tool Calling（LangGraph `create_agent`）** 自动检索文献、下载 PDF、用 **PyMuPDF** 提取全文并按页入库；第二阶段**单独**调用模型，仅在「摘录区」内写对比报告，并要求带 **[标题，第 p 页]** 引用，从流程上压制幻觉。

## 技术栈

- **网页**：FastAPI + 静态 HTML/CSS/JS（常规浏览器页面，非 Streamlit）
- OpenAI / Anthropic（`langchain-openai` / `langchain-anthropic`）
- **MiniMax**：与官方一致用 **Anthropic SDK 形态**（`ChatAnthropic` + `base_url`），默认 `https://api.minimaxi.com/anthropic`、模型 `MiniMax-M2.7`（[国内文档索引](https://platform.minimaxi.com/docs/llms.txt)；国际见 [MiniMax OpenAI/Anthropic 说明](https://platform.minimax.io/docs/api-reference/text-anthropic-api)）
- LangChain 1.x（`create_agent` + 工具循环）
- Tavily（`langchain-community`，可选）
- arXiv 官方 Python 客户端 + 直链 PDF
- PyMuPDF（`fitz`）按页抽取文本

## 环境

建议使用 **Python 3.11～3.12**（3.14 上 LangChain 可能提示 Pydantic v1 兼容性警告）。

```bash
cd "/Users/whs/Desktop/智能科研助手"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 填入 OPENAI_API_KEY 或 ANTHROPIC_API_KEY；可选 TAVILY_API_KEY
```

## 运行

### 网页（推荐）

在项目根目录执行：

```bash
source .venv/bin/activate
uvicorn web.server:app --host 127.0.0.1 --port 8080
```

浏览器打开 **http://127.0.0.1:8080/** 即可使用完整表单与结果页。使用 MiniMax 时选「MiniMax（Anthropic 兼容）」；`.env` 可与官方文档一致设置 `ANTHROPIC_BASE_URL` + `ANTHROPIC_API_KEY`，或使用 `MINIMAX_*`（见 `.env.example`）。

### 命令行

```bash
source .venv/bin/activate
python main.py "diffusion models image generation 2023" --provider openai
python main.py "你的话题" --provider anthropic -o report.md
```

话题里建议包含**英文关键词**，便于 arXiv 命中。

## 反幻觉设计（要点）

1. **工具阶段**：模型只能通过 `download_pdf_and_index` 把 PDF 正文写入 `ResearchStore`。
2. **报告阶段**：`research/grounded_report.py` 把 `store` 中按页文本拼成「摘录区」，系统提示词要求**只据此**写作并标注页码；摘录没有的信息须写「摘录中未涉及」。
3. **摘要 vs 正文**：Agent 在未索引 PDF 前，只应把 arXiv 返回的摘要当作摘要，不冒充读过正文。

## 速度说明

全流程慢主要来自：**多轮 LLM 工具调用**、**PDF 体积**、**报告阶段长上下文**。已做默认优化：arXiv 客户端请求间隔从 3s 降到 **0.5s**、多篇 PDF **并行下载**（`batch_download_pdfs_and_index`）、Agent 默认只抓 **2 篇**、Tavily 默认 **basic**、报告摘录默认 **12000 字/篇**。MiniMax 默认 **`MiniMax-M2.7`**（若套餐支持可设 `MINIMAX_MODEL=MiniMax-M2.7-highspeed`）。可在 `.env` 中调整 `ARXIV_CLIENT_DELAY_SECONDS`、`RESEARCH_GROUNDING_MAX_CHARS`、`TAVILY_SEARCH_DEPTH`、`MINIMAX_MODEL`。

## 局限

- 扫描版 PDF 无文本层时，PyMuPDF 几乎抽不到字，工具会提示失败。
- Google Scholar 无官方 API；网页侧依赖 Tavily 的公开检索结果，稳定性与覆盖面因网络而异。

## 目录结构

- `web/server.py` — FastAPI 应用与 `/api/research/*` 任务接口
- `web/static/` — `index.html`、`styles.css`、`app.js`
- `main.py` — CLI
- `research/pipeline.py` — Web / CLI 共用流水线
- `research/store.py` — 论文按页摘录存储
- `research/tools.py` — `search_arxiv`、`tavily_search_literature`、`download_pdf_and_index`、`list_indexed_papers`
- `research/agent_runner.py` — `create_agent` 研究阶段
- `research/grounded_report.py` — 基于摘录的对比报告
- `research/llm_factory.py` — OpenAI / Claude 切换
