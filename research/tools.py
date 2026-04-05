"""LangChain 工具：Arxiv、Tavily、PDF 下载与索引。"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TYPE_CHECKING

import arxiv
import httpx
from langchain_core.tools import tool

from research.pdf_extract import extract_pages_from_pdf_bytes, is_pdf_magic
from research.store import PaperRecord, ResearchStore

if TYPE_CHECKING:
    pass

_ARXIV_ID_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?|[a-z-]+(?:\.[A-Za-z-]+)?/\d{7}(?:v\d+)?)", re.I)


def _parse_arxiv_id_from_url(url: str) -> str | None:
    m = _ARXIV_ID_RE.search(url)
    return m.group(1) if m else None


def _download_pdf_to_store(store: ResearchStore, pdf_url: str, paper_title: str) -> str:
    """单篇下载+索引；成功返回说明字符串，失败返回以「错误」开头的提示。"""
    pdf_url = pdf_url.strip()
    try:
        with httpx.Client(timeout=90.0, follow_redirects=True, limits=httpx.Limits(max_connections=20)) as client:
            r = client.get(pdf_url, headers={"User-Agent": "SmartResearchAgent/1.0"})
            r.raise_for_status()
            data = r.content
    except Exception as e:
        return f"错误：下载失败 {pdf_url} — {e}"
    if not is_pdf_magic(data):
        return f"错误：{pdf_url} 不是 PDF"
    try:
        pages = extract_pages_from_pdf_bytes(data)
    except Exception as e:
        return f"错误：PDF 解析失败 {pdf_url} — {e}"
    if not pages or not any(p.strip() for p in pages):
        return f"错误：{pdf_url} 无文本层"
    arxiv_id = _parse_arxiv_id_from_url(pdf_url)
    record = PaperRecord(title=paper_title.strip() or "未命名文献", source_url=pdf_url, arxiv_id=arxiv_id, pages=pages)
    store.add_paper(record)
    nchars = sum(len(p) for p in pages)
    head = (pages[0] or "")[:400].replace("\n", " ")
    return (
        f"✓《{record.title}》{len(pages)} 页 / {nchars} 字符 | {pdf_url}\n"
        f"  开头: {head}…"
    )


def build_tools(
    store: ResearchStore,
    tavily_api_key: str | None,
    *,
    arxiv_delay_seconds: float = 0.5,
    tavily_search_depth: str = "basic",
):
    arxiv_client = arxiv.Client(delay_seconds=max(0.0, float(arxiv_delay_seconds)), num_retries=2)

    @tool
    def search_arxiv(query: str, max_results: int = 5) -> str:
        """在 arXiv 上按关键词搜索论文。返回标题、作者、摘要与 PDF 链接。query 用英文关键词效果更好。"""
        max_results = max(1, min(int(max_results), 8))
        search = arxiv.Search(query=query, max_results=max_results, sort_by=arxiv.SortCriterion.Relevance)
        lines: list[str] = []
        for r in arxiv_client.results(search):
            pdf_url = f"https://arxiv.org/pdf/{r.get_short_id()}.pdf"
            lines.append(
                f"- 标题: {r.title.strip()}\n"
                f"  arXiv: {r.get_short_id()}\n"
                f"  作者: {', '.join(a.name for a in r.authors[:8])}\n"
                f"  摘要: {(r.summary or '').strip()[:900]}\n"
                f"  PDF: {pdf_url}\n"
            )
        if not lines:
            return "未找到结果，请换关键词或缩短查询。"
        return "arXiv 检索结果：\n" + "\n".join(lines)

    @tool
    def tavily_search_literature(query: str) -> str:
        """用 Tavily 搜索开放网页。需要 TAVILY_API_KEY。仅在 arXiv 结果明显不足时使用。"""
        if not tavily_api_key:
            return "未配置 TAVILY_API_KEY，跳过网页检索。请使用 search_arxiv 或提供直链 PDF。"
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults

            depth = tavily_search_depth if tavily_search_depth in ("basic", "advanced") else "basic"
            tv = TavilySearchResults(api_key=tavily_api_key, max_results=4, search_depth=depth)
            raw = tv.invoke(query + " research paper PDF arxiv")
        except Exception as e:
            return f"Tavily 调用失败: {e}"
        if not raw:
            return "Tavily 无结果。"
        if isinstance(raw, list):
            parts = []
            for item in raw:
                if isinstance(item, dict):
                    parts.append(f"- {item.get('title','')}\n  URL: {item.get('url','')}\n  {str(item.get('content',''))[:600]}")
                else:
                    parts.append(str(item)[:1000])
            return "Tavily 结果：\n" + "\n".join(parts)
        return str(raw)[:5000]

    @tool
    def download_pdf_and_index(pdf_url: str, paper_title: str) -> str:
        """从 pdf_url 下载 PDF，用 PyMuPDF 提取全文并按页存入索引。若有多篇，优先用 batch_download_pdfs_and_index 一次并行下载更快。"""
        msg = _download_pdf_to_store(store, pdf_url, paper_title)
        if msg.startswith("错误："):
            return msg
        return msg + "\n（多篇时请改用 batch_download_pdfs_and_index 并行下载）"

    @tool
    def batch_download_pdfs_and_index(items_json: str) -> str:
        """并行下载并索引多篇 PDF（比多次单篇调用快很多）。items_json 为 JSON 数组，每项 {"pdf_url":"https://...","paper_title":"标题"}，2～4 篇为宜，最多 4 篇。"""
        try:
            items = json.loads(items_json)
        except json.JSONDecodeError as e:
            return f"JSON 解析失败: {e}。请传入合法 JSON 数组。"
        if not isinstance(items, list):
            return "items_json 必须是 JSON 数组。"
        items = items[:4]
        if len(items) < 1:
            return "至少提供 1 篇。"

        def run_one(raw: object) -> str:
            if not isinstance(raw, dict):
                return "错误：某项不是对象"
            url = raw.get("pdf_url") or raw.get("url")
            title = raw.get("paper_title") or raw.get("title") or ""
            if not url:
                return "错误：缺少 pdf_url"
            return _download_pdf_to_store(store, str(url), str(title))

        lines: list[str] = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(run_one, it) for it in items]
            for f in as_completed(futs):
                lines.append(f.result())

        ok = sum(1 for x in lines if not x.startswith("错误："))
        return f"并行完成：成功 {ok}/{len(lines)} 篇。\n" + "\n".join(lines)

    @tool
    def list_indexed_papers() -> str:
        """列出当前已下载并建立文本索引的论文，便于确认是否足够写对比报告。"""
        return store.summary_for_agent()

    return [
        search_arxiv,
        tavily_search_literature,
        download_pdf_and_index,
        batch_download_pdfs_and_index,
        list_indexed_papers,
    ]
