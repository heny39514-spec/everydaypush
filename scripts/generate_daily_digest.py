#!/usr/bin/env python3
"""Fetch latest Electronic Information papers & industry news and summarize into digest JSON via Gemini API."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import ssl
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import certifi  # type: ignore
except Exception:
    certifi = None

TZ_SHANGHAI = dt.timezone(dt.timedelta(hours=8))

ARXIV_CATEGORIES = [
    ("eess.SP", "信号处理 / 无线通信"),
    ("eess.AS", "语音与音频信号处理"),
    ("cs.IT", "信息论与通信"),
    ("eess.SY", "系统与控制 / 电子系统"),
]

RSS_FEEDS = [
    ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss"),
    ("Semiconductor Engineering", "https://semiengineering.com/feed/"),
    ("EE Times", "https://www.eetimes.com/feed/"),
    ("Phys.org Tech", "https://phys.org/rss-feed/technology-news/"),
]

USER_AGENT = "EI-Daily-Digest-Bot/1.0 (+https://github.com/actions)"


def _ssl_context() -> ssl.SSLContext:
    if certifi is not None:
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


def http_get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
        return resp.read()


def clean_text(text: str, max_len: int = 420) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        return text[: max_len - 1].rstrip() + "…"
    return text


def fetch_arxiv_papers(per_cat: int = 6) -> list[dict]:
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    results: list[dict] = []
    seen_ids: set[str] = set()

    for cat, label in ARXIV_CATEGORIES:
        query = urllib.parse.quote(f"cat:{cat}")
        url = (
            f"https://export.arxiv.org/api/query?search_query={query}"
            f"&sortBy=submittedDate&sortOrder=descending&max_results={per_cat}"
        )
        try:
            raw = http_get(url, timeout=25)
            root = ET.fromstring(raw)
            for entry in root.findall("atom:entry", ns):
                entry_id = (entry.findtext("atom:id", "", ns) or "").strip()
                if not entry_id or entry_id in seen_ids:
                    continue
                seen_ids.add(entry_id)
                title = clean_text(entry.findtext("atom:title", "", ns), 220)
                summary = clean_text(entry.findtext("atom:summary", "", ns), 500)
                published = (entry.findtext("atom:published", "", ns) or "")[:10]
                authors = [
                    (a.findtext("atom:name", "", ns) or "").strip()
                    for a in entry.findall("atom:author", ns)
                ]
                authors_str = ", ".join(authors[:5]) + (" 等" if len(authors) > 5 else "")
                arxiv_short = entry_id.rsplit("/", 1)[-1]
                results.append(
                    {
                        "category_hint": label,
                        "venue": f"arXiv:{arxiv_short} ({cat}, {published})",
                        "title": title,
                        "authors": authors_str,
                        "abstract": summary,
                        "url": entry_id.replace("http://", "https://"),
                    }
                )
        except Exception as exc:
            print(f"[WARN] Failed fetching arXiv {cat}: {exc}", file=sys.stderr)
    return results


def fetch_rss_news(per_feed: int = 5) -> list[dict]:
    results: list[dict] = []
    seen_titles: set[str] = set()

    for source_name, feed_url in RSS_FEEDS:
        try:
            raw = http_get(feed_url, timeout=20)
            root = ET.fromstring(raw)
            items = root.findall(".//item")
            if not items:
                items = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            count = 0
            for item in items:
                title = clean_text(
                    item.findtext("title")
                    or item.findtext("{http://www.w3.org/2005/Atom}title")
                    or "",
                    180,
                )
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                desc = clean_text(
                    item.findtext("description")
                    or item.findtext("{http://www.w3.org/2005/Atom}summary")
                    or "",
                    400,
                )
                link = (
                    item.findtext("link")
                    or item.findtext("{http://www.w3.org/2005/Atom}id")
                    or ""
                ).strip()
                results.append(
                    {
                        "source": source_name,
                        "headline": title,
                        "summary": desc,
                        "url": link,
                    }
                )
                count += 1
                if count >= per_feed:
                    break
        except Exception as exc:
            print(f"[WARN] Failed fetching RSS {source_name}: {exc}", file=sys.stderr)
    return results


def _build_digest_prompt(date_str: str, papers_raw: list[dict], news_raw: list[dict]) -> str:
    return f"""你是电子信息领域（无线通信、6G、数字信号处理、语音/雷达信号处理、集成电路与半导体芯片、光电子、AI 硬件）的资深科研与产业情报分析师。
今天是 {date_str}（北京时间）。请从下方抓取到的最新 arXiv 论文和电子信息行业新闻中，精选最具推动性与代表性的内容，输出严格符合 Schema 的中文 JSON 简报。

要求：
1. 全部内容使用流畅、专业、准确的简体中文撰写（论文英文原标题可保留，必要时可在括号中补充中文译名）。
2. 从候选论文中精选 4-5 篇最具创新性或行业推动力的论文（优先覆盖无线通信/6G、信号处理/语音DSP、芯片/硬件或信息论交叉方向），严格基于提供的候选内容，不要编造不存在的论文或链接。
3. 从候选新闻中精选 4-5 条电子信息、半导体、通信或芯片相关的重要行业动态，提炼为精炼的中文要闻。
4. 结合今日论文与新闻，撰写 3 条有深度的「趋势洞察与前景研判」（涵盖技术演进、产业链机会或科研方向建议）。
5. 严格只输出合法 JSON，不要包含 Markdown 代码块围栏或多余说明。

JSON Schema：
{{
  "date": "{date_str}",
  "title": "电子信息领域前沿日报",
  "subtitle": "无线通信 · 数字信号处理 · 集成电路与芯片 · 产业趋势研判",
  "tags": ["关键词1", "关键词2", "关键词3", "关键词4", "关键词5"],
  "summary": ["今日导读1", "今日导读2", "今日导读3", "今日导读4"],
  "papers": [
    {{
      "category": "细分方向标签",
      "venue": "arXiv 编号与分类",
      "title": "论文标题",
      "authors": "作者列表",
      "innovation": "1-2句概括核心创新点",
      "significance": "1-2句概括技术意义与应用价值",
      "url": "原文链接"
    }}
  ],
  "news": [
    {{
      "category": "新闻分类标签",
      "source": "媒体来源",
      "headline": "中文新闻标题",
      "summary": "2-3句中文事件概述与影响分析"
    }}
  ],
  "outlook": [
    {{
      "title": "趋势研判标题",
      "analysis": "2-3句深度趋势与前景分析"
    }}
  ]
}}

--- 候选论文 ({len(papers_raw)} 篇) ---
{json.dumps(papers_raw, ensure_ascii=False, indent=2)}

--- 候选行业新闻 ({len(news_raw)} 条) ---
{json.dumps(news_raw, ensure_ascii=False, indent=2)}
"""


def _parse_json_response(text: str, date_str: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    parsed = json.loads(text)
    parsed["date"] = date_str
    return parsed


def call_openai_digest(
    date_str: str,
    papers_raw: list[dict],
    news_raw: list[dict],
    api_key: str,
    base_url: str = "https://api.openai.com/v1",
    model: str = "gpt-4o-mini",
) -> dict:
    prompt = _build_digest_prompt(date_str, papers_raw, news_raw)
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "你是一个严谨的电子信息领域科研情报助手，只输出合法 JSON。"},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90, context=_ssl_context()) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    text = body["choices"][0]["message"]["content"]
    return _parse_json_response(text, date_str)


def call_gemini_digest(
    date_str: str,
    papers_raw: list[dict],
    news_raw: list[dict],
    api_key: str,
    model: str = "gemini-2.5-flash",
) -> dict:
    prompt = _build_digest_prompt(date_str, papers_raw, news_raw)
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90, context=_ssl_context()) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    text = body["candidates"][0]["content"]["parts"][0]["text"]
    return _parse_json_response(text, date_str)


def build_fallback_digest(date_str: str, papers_raw: list[dict], news_raw: list[dict]) -> dict:
    papers = [
        {
            "category": p["category_hint"],
            "venue": p["venue"],
            "title": p["title"],
            "authors": p["authors"],
            "innovation": p["abstract"],
            "significance": "（未配置 GEMINI_API_KEY 或调用失败，当前为原始摘要直出模式；配置 Secret 后将自动生成中文深度解读。）",
            "url": p["url"],
        }
        for p in papers_raw[:5]
    ]
    news = [
        {
            "category": "行业要闻",
            "source": n["source"],
            "headline": n["headline"],
            "summary": n["summary"] or n["url"],
        }
        for n in news_raw[:5]
    ]
    return {
        "date": date_str,
        "title": "电子信息领域前沿日报",
        "subtitle": "无线通信 · 数字信号处理 · 集成电路与芯片 · 产业趋势研判",
        "tags": ["arXiv eess.SP", "arXiv eess.AS", "cs.IT", "IEEE Spectrum", "半导体"],
        "summary": [
            f"本期自动抓取了 {len(papers_raw)} 篇最新电子信息方向 arXiv 论文与 {len(news_raw)} 条行业资讯。",
            "当前运行于基础抓取回退模式；在 GitHub 仓库 Secrets 中配置 GEMINI_API_KEY 即可启用中文深度总结与前景研判。",
        ],
        "papers": papers,
        "news": news,
        "outlook": [
            {
                "title": "启用 Gemini API 获取每日中文趋势研判",
                "analysis": "在 GitHub Repository Settings → Secrets and variables → Actions 中添加 GEMINI_API_KEY，下次定时运行将自动完成中文翻译、核心创新提炼与行业前景分析。",
            }
        ],
    }


def main() -> int:
    date_str = (
        sys.argv[1]
        if len(sys.argv) >= 2 and sys.argv[1]
        else dt.datetime.now(TZ_SHANGHAI).strftime("%Y-%m-%d")
    )
    out_json = (
        Path(sys.argv[2])
        if len(sys.argv) >= 3
        else Path("daily_reports") / f"digest_{date_str}.json"
    )
    out_json.parent.mkdir(parents=True, exist_ok=True)

    print(f"[INFO] Fetching arXiv papers & RSS news for {date_str}...")
    papers_raw = fetch_arxiv_papers(per_cat=6)
    news_raw = fetch_rss_news(per_feed=5)
    print(f"[INFO] Collected {len(papers_raw)} papers and {len(news_raw)} news items.")

    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    openai_base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip() or "https://api.openai.com/v1"
    openai_model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    digest = None
    if openai_key:
        try:
            print(f"[INFO] Summarizing with OpenAI-compatible API ({openai_model} @ {openai_base})...")
            digest = call_openai_digest(date_str, papers_raw, news_raw, openai_key, openai_base, openai_model)
        except Exception as exc:
            print(f"[WARN] OpenAI API call failed ({exc}).", file=sys.stderr)

    if digest is None and gemini_key:
        try:
            print(f"[INFO] Summarizing with Gemini ({gemini_model})...")
            digest = call_gemini_digest(date_str, papers_raw, news_raw, gemini_key, gemini_model)
        except Exception as exc:
            print(f"[WARN] Gemini API call failed ({exc}).", file=sys.stderr)

    if digest is None:
        print("[WARN] No LLM API succeeded; using fallback digest mode.", file=sys.stderr)
        digest = build_fallback_digest(date_str, papers_raw, news_raw)

    out_json.write_text(json.dumps(digest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DIGEST_JSON_OK path={out_json} papers={len(digest.get('papers', []))} news={len(digest.get('news', []))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
