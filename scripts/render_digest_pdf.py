#!/usr/bin/env python3
"""Render a daily Electronic Information Frontier Digest JSON file into a styled Chinese PDF."""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import pymupdf
from playwright.sync_api import sync_playwright


def esc(value: str) -> str:
    return html.escape(str(value or ""), quote=True)


def build_html(data: dict) -> str:
    date_str = esc(data.get("date", ""))
    title = esc(data.get("title", "电子信息领域前沿日报"))
    subtitle = esc(data.get("subtitle", "突破性论文 · 核心成果 · 行业动态 · 前景研判"))
    tags = data.get("tags", [])
    summary_points = data.get("summary", [])
    papers = data.get("papers", [])
    news_items = data.get("news", [])
    outlook_items = data.get("outlook", [])

    tags_html = "".join(f'<span class="tag">{esc(t)}</span>' for t in tags)

    summary_html = "".join(
        f"<li>{esc(point)}</li>" for point in summary_points
    )

    papers_html_parts = []
    for idx, p in enumerate(papers, start=1):
        link = p.get("url", "")
        link_html = (
            f'<a class="source-link" href="{esc(link)}">{esc(link)}</a>'
            if link
            else '<span class="muted">暂无外部链接</span>'
        )
        papers_html_parts.append(
            f"""
            <article class="card paper-card">
              <div class="card-header">
                <span class="badge badge-blue">{esc(p.get("category", "前沿论文"))}</span>
                <span class="meta-pill">{esc(p.get("venue", ""))}</span>
              </div>
              <h3 class="card-title">{idx}. {esc(p.get("title", ""))}</h3>
              <div class="card-meta">作者 / 机构：{esc(p.get("authors", "未知"))}</div>
              <div class="card-field">
                <span class="field-label">核心创新：</span>
                <span>{esc(p.get("innovation", ""))}</span>
              </div>
              <div class="card-field">
                <span class="field-label">技术意义：</span>
                <span>{esc(p.get("significance", ""))}</span>
              </div>
              <div class="card-footer">参考链接：{link_html}</div>
            </article>
            """
        )
    papers_html = "\n".join(papers_html_parts)

    news_html_parts = []
    for idx, n in enumerate(news_items, start=1):
        news_html_parts.append(
            f"""
            <article class="card news-card">
              <div class="card-header">
                <span class="badge badge-teal">{esc(n.get("category", "行业要闻"))}</span>
                <span class="meta-pill">{esc(n.get("source", ""))}</span>
              </div>
              <h3 class="card-title">{idx}. {esc(n.get("headline", ""))}</h3>
              <p class="card-body">{esc(n.get("summary", ""))}</p>
            </article>
            """
        )
    news_html = "\n".join(news_html_parts)

    outlook_html_parts = []
    for idx, o in enumerate(outlook_items, start=1):
        outlook_html_parts.append(
            f"""
            <div class="outlook-item">
              <div class="outlook-num">0{idx}</div>
              <div class="outlook-content">
                <h4>{esc(o.get("title", ""))}</h4>
                <p>{esc(o.get("analysis", ""))}</p>
              </div>
            </div>
            """
        )
    outlook_html = "\n".join(outlook_html_parts)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<title>{title} - {date_str}</title>
<style>
  @page {{
    size: A4;
    margin: 16mm 14mm 18mm 14mm;
  }}
  * {{
    box-sizing: border-box;
  }}
  body {{
    margin: 0;
    padding: 0;
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "WenQuanYi Zen Hei", "SimHei", sans-serif;
    color: #1e293b;
    background: #ffffff;
    font-size: 10.5pt;
    line-height: 1.62;
  }}
  .masthead {{
    background: linear-gradient(135deg, #0b1f3a 0%, #163b6d 60%, #1d5bbf 100%);
    color: #ffffff;
    border-radius: 12px;
    padding: 22px 26px 20px 26px;
    margin-bottom: 18px;
  }}
  .masthead-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 9pt;
    letter-spacing: 0.8px;
    color: #bfdbfe;
    margin-bottom: 8px;
  }}
  .masthead h1 {{
    margin: 0 0 6px 0;
    font-size: 21pt;
    font-weight: 700;
    letter-spacing: 0.5px;
  }}
  .masthead-sub {{
    font-size: 10pt;
    color: #dbeafe;
    margin-bottom: 12px;
  }}
  .tags {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}
  .tag {{
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.28);
    color: #f8fafc;
    font-size: 8.5pt;
    padding: 2px 9px;
    border-radius: 999px;
  }}
  .summary-box {{
    background: #f1f5f9;
    border-left: 4px solid #1d4ed8;
    border-radius: 0 8px 8px 0;
    padding: 13px 18px;
    margin-bottom: 20px;
  }}
  .summary-box h2 {{
    margin: 0 0 8px 0;
    font-size: 12pt;
    color: #0f2544;
  }}
  .summary-box ul {{
    margin: 0;
    padding-left: 18px;
  }}
  .summary-box li {{
    margin-bottom: 5px;
    font-size: 9.8pt;
  }}
  .section-heading {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 20px 0 12px 0;
    padding-bottom: 6px;
    border-bottom: 2px solid #e2e8f0;
  }}
  .section-bar {{
    width: 5px;
    height: 18px;
    border-radius: 3px;
    background: #1d4ed8;
  }}
  .section-bar.teal {{
    background: #0f766e;
  }}
  .section-bar.amber {{
    background: #b45309;
  }}
  .section-heading h2 {{
    margin: 0;
    font-size: 13.5pt;
    color: #0f172a;
  }}
  .card {{
    border: 1px solid #e2e8f0;
    border-radius: 9px;
    padding: 13px 16px;
    margin-bottom: 12px;
    background: #ffffff;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .paper-card {{
    border-top: 3px solid #2563eb;
  }}
  .news-card {{
    border-top: 3px solid #0d9488;
  }}
  .card-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
  }}
  .badge {{
    font-size: 8.2pt;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 4px;
  }}
  .badge-blue {{
    background: #dbeafe;
    color: #1e40af;
  }}
  .badge-teal {{
    background: #ccfbf1;
    color: #115e59;
  }}
  .meta-pill {{
    font-size: 8.5pt;
    color: #64748b;
  }}
  .card-title {{
    margin: 0 0 5px 0;
    font-size: 11.2pt;
    color: #0f172a;
    line-height: 1.45;
  }}
  .card-meta {{
    font-size: 9pt;
    color: #475569;
    margin-bottom: 7px;
  }}
  .card-field {{
    font-size: 9.7pt;
    margin-bottom: 5px;
    text-align: justify;
  }}
  .field-label {{
    font-weight: 700;
    color: #1e3a8a;
  }}
  .card-body {{
    margin: 4px 0 0 0;
    font-size: 9.7pt;
    color: #334155;
    text-align: justify;
  }}
  .card-footer {{
    margin-top: 7px;
    padding-top: 6px;
    border-top: 1px dashed #e2e8f0;
    font-size: 8.4pt;
    color: #64748b;
    word-break: break-all;
  }}
  .source-link {{
    color: #2563eb;
    text-decoration: none;
  }}
  .outlook-item {{
    display: flex;
    gap: 12px;
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 9px;
    padding: 12px 15px;
    margin-bottom: 10px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .outlook-num {{
    font-size: 15pt;
    font-weight: 700;
    color: #b45309;
    line-height: 1.2;
    min-width: 28px;
  }}
  .outlook-content h4 {{
    margin: 0 0 4px 0;
    font-size: 10.6pt;
    color: #78350f;
  }}
  .outlook-content p {{
    margin: 0;
    font-size: 9.6pt;
    color: #451a03;
    text-align: justify;
  }}
  .disclaimer {{
    margin-top: 18px;
    padding-top: 10px;
    border-top: 1px solid #e2e8f0;
    font-size: 8.2pt;
    color: #94a3b8;
    text-align: center;
  }}
</style>
</head>
<body>
  <header class="masthead">
    <div class="masthead-top">
      <span>ELECTRONIC INFORMATION FRONTIER DAILY</span>
      <span>日期：{date_str}</span>
    </div>
    <h1>{title}</h1>
    <div class="masthead-sub">{subtitle}</div>
    <div class="tags">{tags_html}</div>
  </header>

  <section class="summary-box">
    <h2>今日导读</h2>
    <ul>{summary_html}</ul>
  </section>

  <section>
    <div class="section-heading">
      <div class="section-bar"></div>
      <h2>一、前沿推动性论文与科研成果</h2>
    </div>
    {papers_html}
  </section>

  <section>
    <div class="section-heading">
      <div class="section-bar teal"></div>
      <h2>二、行业要闻与产业动态</h2>
    </div>
    {news_html}
  </section>

  <section>
    <div class="section-heading">
      <div class="section-bar amber"></div>
      <h2>三、趋势洞察与前景研判</h2>
    </div>
    {outlook_html}
  </section>

  <footer class="disclaimer">
    本简报由自动化科研情报助手每日定时检索整理生成，仅供参考学习与科研追踪。
  </footer>
</body>
</html>
"""


def render_pdf(json_path: Path, pdf_path: Path) -> None:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    html_content = build_html(data)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    date_str = data.get("date", "")
    footer_template = (
        '<div style="width:100%;font-size:8px;color:#64748b;padding:0 14mm;'
        'display:flex;justify-content:space-between;font-family:Noto Sans CJK SC,Microsoft YaHei,sans-serif;">'
        f'<span>电子信息领域前沿日报 · {html.escape(date_str)}</span>'
        '<span>第 <span class="pageNumber"></span> / <span class="totalPages"></span> 页</span>'
        "</div>"
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html_content, wait_until="networkidle")
        page.pdf(
            path=str(pdf_path),
            format="A4",
            print_background=True,
            display_header_footer=True,
            header_template="<div></div>",
            footer_template=footer_template,
            margin={"top": "14mm", "bottom": "18mm", "left": "13mm", "right": "13mm"},
        )
        browser.close()

    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)
    first_page_chars = len(doc[0].get_text().strip()) if page_count else 0
    doc.close()

    size_kb = pdf_path.stat().st_size / 1024
    print(f"PDF_OK path={pdf_path} pages={page_count} size_kb={size_kb:.1f} first_page_chars={first_page_chars}")


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python render_digest_pdf.py <input.json> <output.pdf>", file=sys.stderr)
        return 2
    render_pdf(Path(sys.argv[1]), Path(sys.argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
