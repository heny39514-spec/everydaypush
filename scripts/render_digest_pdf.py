#!/usr/bin/env python3
"""Render a daily Electronic Information Frontier Digest JSON file into a student-friendly styled Chinese PDF."""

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
    title = esc(data.get("title", "电子信息前沿日报（大学生易读版）"))
    subtitle = esc(
        data.get("subtitle", "每天 5 分钟 · 看懂通信 / 信号处理 / 芯片前沿 · 攒下复试与就业谈资")
    )
    tags = data.get("tags", [])
    summary_points = data.get("summary", [])
    papers = data.get("papers", [])
    glossary = data.get("glossary", [])
    news_items = data.get("news", [])
    outlook_items = data.get("outlook", [])

    tags_html = "".join(f'<span class="tag">{esc(t)}</span>' for t in tags)
    summary_html = "".join(f"<li>{esc(point)}</li>" for point in summary_points)

    papers_html_parts = []
    for idx, p in enumerate(papers, start=1):
        link = p.get("url", "")
        link_html = (
            f'<a class="source-link" href="{esc(link)}">{esc(link)}</a>'
            if link
            else '<span class="muted">暂无外部链接</span>'
        )
        problem = p.get("problem", "")
        innovation = p.get("innovation", "")
        course_link = p.get("course_link") or p.get("significance", "")

        problem_block = (
            f"""
            <div class="step-row step-problem">
              <span class="step-tag tag-rose">痛点背景</span>
              <span class="step-text">{esc(problem)}</span>
            </div>
            """
            if problem
            else ""
        )
        innovation_block = (
            f"""
            <div class="step-row step-idea">
              <span class="step-tag tag-blue">核心妙招</span>
              <span class="step-text">{esc(innovation)}</span>
            </div>
            """
            if innovation
            else ""
        )
        course_block = (
            f"""
            <div class="step-row step-course">
              <span class="step-tag tag-indigo">课本联动</span>
              <span class="step-text">{esc(course_link)}</span>
            </div>
            """
            if course_link
            else ""
        )

        papers_html_parts.append(
            f"""
            <article class="card paper-card">
              <div class="card-header">
                <span class="badge badge-blue">{esc(p.get("category", "前沿论文"))}</span>
                <span class="meta-pill">{esc(p.get("venue", ""))}</span>
              </div>
              <h3 class="card-title">{idx}. {esc(p.get("title", ""))}</h3>
              <div class="card-meta">作者 / 团队：{esc(p.get("authors", "未知"))}</div>
              {problem_block}
              {innovation_block}
              {course_block}
              <div class="card-footer">原文链接：{link_html}</div>
            </article>
            """
        )
    papers_html = "\n".join(papers_html_parts)

    glossary_section_html = ""
    if glossary:
        g_cards = []
        for g in glossary:
            g_cards.append(
                f"""
                <div class="glossary-card">
                  <div class="glossary-term">{esc(g.get("term", ""))}</div>
                  <div class="glossary-desc">{esc(g.get("explain", ""))}</div>
                </div>
                """
            )
        glossary_section_html = f"""
        <section>
          <div class="section-heading">
            <div class="section-bar purple"></div>
            <h2>二、每日专业黑话小词典（1 分钟攒词汇）</h2>
          </div>
          <div class="glossary-grid">
            {''.join(g_cards)}
          </div>
        </section>
        """

    sec_news_num = "三" if glossary else "二"
    sec_outlook_num = "四" if glossary else "三"

    news_html_parts = []
    for idx, n in enumerate(news_items, start=1):
        takeaway = n.get("takeaway", "")
        takeaway_html = (
            f"""
            <div class="takeaway-box">
              <span class="takeaway-label">学子风向标：</span>{esc(takeaway)}
            </div>
            """
            if takeaway
            else ""
        )
        news_html_parts.append(
            f"""
            <article class="card news-card">
              <div class="card-header">
                <span class="badge badge-teal">{esc(n.get("category", "行业要闻"))}</span>
                <span class="meta-pill">{esc(n.get("source", ""))}</span>
              </div>
              <h3 class="card-title">{idx}. {esc(n.get("headline", ""))}</h3>
              <p class="card-body">{esc(n.get("summary", ""))}</p>
              {takeaway_html}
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
    margin: 15mm 13mm 17mm 13mm;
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
    font-size: 10.2pt;
    line-height: 1.64;
  }}
  .masthead {{
    background: linear-gradient(135deg, #0f2544 0%, #19457a 58%, #2563eb 100%);
    color: #ffffff;
    border-radius: 12px;
    padding: 20px 24px 18px 24px;
    margin-bottom: 16px;
  }}
  .masthead-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 8.8pt;
    letter-spacing: 0.6px;
    color: #bfdbfe;
    margin-bottom: 7px;
  }}
  .masthead h1 {{
    margin: 0 0 5px 0;
    font-size: 19.5pt;
    font-weight: 700;
    letter-spacing: 0.4px;
  }}
  .masthead-sub {{
    font-size: 9.8pt;
    color: #e0f2fe;
    margin-bottom: 11px;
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
    font-size: 8.4pt;
    padding: 2px 9px;
    border-radius: 999px;
  }}
  .summary-box {{
    background: #f0f7ff;
    border-left: 4px solid #2563eb;
    border-radius: 0 9px 9px 0;
    padding: 12px 17px;
    margin-bottom: 18px;
  }}
  .summary-box h2 {{
    margin: 0 0 7px 0;
    font-size: 11.6pt;
    color: #0f2544;
  }}
  .summary-box ul {{
    margin: 0;
    padding-left: 18px;
  }}
  .summary-box li {{
    margin-bottom: 5px;
    font-size: 9.7pt;
  }}
  .section-heading {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 18px 0 11px 0;
    padding-bottom: 5px;
    border-bottom: 2px solid #e2e8f0;
  }}
  .section-bar {{
    width: 5px;
    height: 18px;
    border-radius: 3px;
    background: #2563eb;
  }}
  .section-bar.purple {{
    background: #7c3aed;
  }}
  .section-bar.teal {{
    background: #0d9488;
  }}
  .section-bar.amber {{
    background: #d97706;
  }}
  .section-heading h2 {{
    margin: 0;
    font-size: 13pt;
    color: #0f172a;
  }}
  .card {{
    border: 1px solid #e2e8f0;
    border-radius: 10px;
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
    font-size: 8.4pt;
    color: #64748b;
  }}
  .card-title {{
    margin: 0 0 4px 0;
    font-size: 11pt;
    color: #0f172a;
    line-height: 1.45;
  }}
  .card-meta {{
    font-size: 8.8pt;
    color: #64748b;
    margin-bottom: 8px;
  }}
  .step-row {{
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin-bottom: 6px;
    padding: 6px 9px;
    border-radius: 6px;
    font-size: 9.5pt;
    text-align: justify;
  }}
  .step-problem {{
    background: #fff1f2;
  }}
  .step-idea {{
    background: #f0f9ff;
  }}
  .step-course {{
    background: #eef2ff;
  }}
  .step-tag {{
    flex-shrink: 0;
    font-size: 8pt;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
    margin-top: 2px;
  }}
  .tag-rose {{
    background: #fecdd3;
    color: #9f1239;
  }}
  .tag-blue {{
    background: #bae6fd;
    color: #075985;
  }}
  .tag-indigo {{
    background: #c7d2fe;
    color: #3730a3;
  }}
  .step-text {{
    color: #1e293b;
  }}
  .card-body {{
    margin: 4px 0 0 0;
    font-size: 9.6pt;
    color: #334155;
    text-align: justify;
  }}
  .takeaway-box {{
    margin-top: 7px;
    background: #f0fdfa;
    border-left: 3px solid #0d9488;
    padding: 5px 9px;
    border-radius: 0 5px 5px 0;
    font-size: 9.1pt;
    color: #134e4a;
  }}
  .takeaway-label {{
    font-weight: 700;
  }}
  .card-footer {{
    margin-top: 7px;
    padding-top: 5px;
    border-top: 1px dashed #e2e8f0;
    font-size: 8.2pt;
    color: #64748b;
    word-break: break-all;
  }}
  .source-link {{
    color: #2563eb;
    text-decoration: none;
  }}
  .glossary-grid {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 12px;
  }}
  .glossary-card {{
    background: #faf5ff;
    border: 1px solid #e9d5ff;
    border-left: 4px solid #7c3aed;
    border-radius: 8px;
    padding: 9px 13px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .glossary-term {{
    font-weight: 700;
    font-size: 9.9pt;
    color: #5b21b6;
    margin-bottom: 2px;
  }}
  .glossary-desc {{
    font-size: 9.4pt;
    color: #3b0764;
    text-align: justify;
  }}
  .outlook-item {{
    display: flex;
    gap: 12px;
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 9px;
    padding: 11px 14px;
    margin-bottom: 10px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .outlook-num {{
    font-size: 14.5pt;
    font-weight: 700;
    color: #b45309;
    line-height: 1.2;
    min-width: 26px;
  }}
  .outlook-content h4 {{
    margin: 0 0 3px 0;
    font-size: 10.4pt;
    color: #78350f;
  }}
  .outlook-content p {{
    margin: 0;
    font-size: 9.5pt;
    color: #451a03;
    text-align: justify;
  }}
  .disclaimer {{
    margin-top: 16px;
    padding-top: 9px;
    border-top: 1px solid #e2e8f0;
    font-size: 8pt;
    color: #94a3b8;
    text-align: center;
  }}
</style>
</head>
<body>
  <header class="masthead">
    <div class="masthead-top">
      <span>EE UNDERGRAD FRONTIER DIGEST</span>
      <span>日期：{date_str}</span>
    </div>
    <h1>{title}</h1>
    <div class="masthead-sub">{subtitle}</div>
    <div class="tags">{tags_html}</div>
  </header>

  <section class="summary-box">
    <h2>今日 3 分钟速览（人话版）</h2>
    <ul>{summary_html}</ul>
  </section>

  <section>
    <div class="section-heading">
      <div class="section-bar"></div>
      <h2>一、前沿好论文 · 三步秒懂拆解</h2>
    </div>
    {papers_html}
  </section>

  {glossary_section_html}

  <section>
    <div class="section-heading">
      <div class="section-bar teal"></div>
      <h2>{sec_news_num}、行业大事记 · 和我们有什么关系</h2>
    </div>
    {news_html}
  </section>

  <section>
    <div class="section-heading">
      <div class="section-bar amber"></div>
      <h2>{sec_outlook_num}、学长风向标（学习 · 复试 · 就业建议）</h2>
    </div>
    {outlook_html}
  </section>

  <footer class="disclaimer">
    本简报面向电子信息专业学子每日自动整理生成 · 把前沿论文翻译成听得懂的课本延伸，助力科研入门与升学就业。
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
        '<div style="width:100%;font-size:8px;color:#64748b;padding:0 13mm;'
        'display:flex;justify-content:space-between;font-family:Noto Sans CJK SC,Microsoft YaHei,sans-serif;">'
        f'<span>电子信息前沿日报（大学生易读版） · {html.escape(date_str)}</span>'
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
            margin={"top": "13mm", "bottom": "17mm", "left": "12mm", "right": "12mm"},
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
