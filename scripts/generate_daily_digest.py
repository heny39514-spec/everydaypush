#!/usr/bin/env python3
"""Fetch latest Electronic Information papers & industry news and summarize into an undergraduate-friendly Chinese digest JSON."""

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


def clean_text(text: str, max_len: int = 900) -> str:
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
                title = clean_text(entry.findtext("atom:title", "", ns), 240)
                summary = clean_text(entry.findtext("atom:summary", "", ns), 1000)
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
                    200,
                )
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                desc = clean_text(
                    item.findtext("description")
                    or item.findtext("{http://www.w3.org/2005/Atom}summary")
                    or "",
                    600,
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
    return f"""你是一位非常擅长把硬核科研讲得通俗有趣的「电子信息工程专业金牌学长 / 助教」。
你的读者是**电子信息类本科大学生**（学过《信号与系统》《通信原理》《数字信号处理》《数电/模电》等基础课，正在准备考研复试、做课程项目/毕设或关注就业方向，但看到满篇生僻英文缩写和晦涩学术长句会头大）。

今天是 {date_str}（北京时间）。请从下方抓取到的最新 arXiv 论文和行业新闻中，精选最值得大学生了解的内容，输出严格符合 Schema 的简体中文 JSON 简报。

【写作铁律——务必遵守】：
1. **说人话、打比方、拒绝学术官腔**：
   - 严禁堆砌未解释的专业黑话！任何前沿英文缩写（如 OTFS、MIMO、ISAC、CPO、ASR、RVQ 等）首次出现时，必须顺手用括号或半句话讲清它是什么。
   - 严禁出现“未披露性能不作推定”“围绕……展开议题”这类生硬的机器审稿腔。语言要像优秀的科普公众号或学长讲课一样自然、清楚、有画面感。
2. **前沿论文（精选 4 篇）采用「三步秒懂拆解法」**：
   - `title`：先写一个通俗易懂的**中文译题**，括号里附上英文原题。
   - `problem`（**它解决什么痛点？**）：用生活场景或大家熟悉的体验开头（例如高铁上信号断续、嘈杂食堂语音降噪、芯片发热费电），2 句话讲明白以前的技术卡在哪里。
   - `innovation`（**作者想出了什么妙招？**）：不甩复杂公式，用 2-3 句直白的话把核心思路讲透（让人看完能发出“哦！原来是这个思路”的感叹）。
   - `course_link`（**课本联动 & 实用启发**）：明确点出这篇论文和本科哪门课的哪个知识点挂钩（比如《通信原理》的 OFDM/多普勒频移/调制解调、《数字信号处理》的 FFT/语谱图/滤波器、《数电》的门电路功耗等），并告诉同学在**考研复试面试、课程设计或选科研方向**时可以怎么借用这个知识点。
   - 严格基于候选论文内容，不编造不存在的论文或链接。
3. **每日专业黑话小词典（`glossary`，精选 3 个词）**：
   - 从今天简报涉及的概念里挑出 3 个最重要的高频专业词/缩写，每个词用“一句人话定义 + 一个接地气的比喻”彻底讲懂，帮大学生每天花 1 分钟攒下硬核词汇量。
4. **行业要闻（精选 4 条）**：
   - `summary` 用大白话讲清楚发生了什么事；
   - `takeaway`（**学子风向标**）：用 1 句话点明这条新闻对电子信息专业同学意味着什么（比如哪个细分岗位需求在涨、哪类芯片/通信技术正在成为风口）。
5. **专业风向标（`outlook`，写 2-3 条）**：
   - 结合今日内容，站在本科生「选读研方向 / 准备复试谈资 / 关注就业赛道」的角度给出真诚、接地气的建议。
6. 严格只输出合法 JSON，不要包含 Markdown 代码块围栏。

JSON Schema：
{{
  "date": "{date_str}",
  "title": "电子信息前沿日报（大学生易读版）",
  "subtitle": "每天 5 分钟 · 看懂通信 / 信号处理 / 芯片前沿 · 攒下复试与就业谈资",
  "tags": ["通俗标签1", "通俗标签2", "通俗标签3", "通俗标签4", "通俗标签5"],
  "summary": [
    "今日看点1（一句大白话讲清一个突破或行业大事）",
    "今日看点2",
    "今日看点3",
    "今日看点4"
  ],
  "papers": [
    {{
      "category": "细分方向（如：无线通信 / 6G高速波形）",
      "venue": "arXiv 编号与日期",
      "title": "接地气的中文标题（English Original Title）",
      "authors": "作者列表",
      "problem": "用大白话和生活场景讲清楚：以前遇到什么痛点？",
      "innovation": "用直白易懂的话讲清楚：作者用了什么巧妙思路解决的？",
      "course_link": "对应本科《某某课》的哪个知识点？复试/做项目有什么启发？",
      "url": "原文链接"
    }}
  ],
  "glossary": [
    {{
      "term": "术语缩写与中文名（如：OTFS 正交时频空调制）",
      "explain": "一句人话定义 + 一个生活比喻，保证大二大三同学秒懂"
    }}
  ],
  "news": [
    {{
      "category": "新闻分类（如：芯片制造 / AI算力 / 通信产业）",
      "source": "媒体来源",
      "headline": "通俗清晰的中文新闻标题",
      "summary": "2-3句大白话讲清事件来龙去脉",
      "takeaway": "对电子信息同学的启示（就业/读研/行业趋势）"
    }}
  ],
  "outlook": [
    {{
      "title": "接地气的建议标题",
      "analysis": "2-3句面向本科生的读研选方向、复试准备或求职赛道分析"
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
        "temperature": 0.35,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": "你是电子信息工程专业的金牌助教学长，擅长把前沿论文和芯片通信新闻讲得让本科生一听就懂，且只输出合法 JSON。",
            },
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
    with urllib.request.urlopen(req, timeout=110, context=_ssl_context()) as resp:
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
            "temperature": 0.35,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=110, context=_ssl_context()) as resp:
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
            "problem": "（未配置大模型 API Key，当前显示原始英文摘要）",
            "innovation": p["abstract"],
            "course_link": "配置 OPENAI_API_KEY 或 GEMINI_API_KEY 后将自动生成本科课本联动与通俗拆解。",
            "url": p["url"],
        }
        for p in papers_raw[:4]
    ]
    news = [
        {
            "category": "行业要闻",
            "source": n["source"],
            "headline": n["headline"],
            "summary": n["summary"] or n["url"],
            "takeaway": "",
        }
        for n in news_raw[:4]
    ]
    return {
        "date": date_str,
        "title": "电子信息前沿日报（大学生易读版）",
        "subtitle": "每天 5 分钟 · 看懂通信 / 信号处理 / 芯片前沿",
        "tags": ["arXiv eess.SP", "arXiv eess.AS", "cs.IT", "IEEE Spectrum", "半导体"],
        "summary": [
            f"本期自动抓取了 {len(papers_raw)} 篇最新电子信息方向 arXiv 论文与 {len(news_raw)} 条行业资讯。",
            "当前为无 API Key 回退模式；配置密钥后将自动生成大学生通俗解读与课本知识点联动。",
        ],
        "papers": papers,
        "glossary": [],
        "news": news,
        "outlook": [
            {
                "title": "配置大模型密钥解锁通俗解读",
                "analysis": "在 GitHub Repository Secrets 中配置 OPENAI_API_KEY 或 GEMINI_API_KEY 即可启用学长级通俗讲解。",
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
