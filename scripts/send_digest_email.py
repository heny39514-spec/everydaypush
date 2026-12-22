#!/usr/bin/env python3
"""Send the generated daily Electronic Information PDF digest via SMTP."""

from __future__ import annotations

import json
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python send_digest_email.py <digest.json> <report.pdf>", file=sys.stderr)
        return 2

    json_path = Path(sys.argv[1])
    pdf_path = Path(sys.argv[2])

    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "465").strip() or "465")
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    mail_to = os.environ.get("MAIL_TO", "").strip() or smtp_user

    if not (smtp_host and smtp_user and smtp_pass and mail_to):
        print(
            "[INFO] SMTP secrets (SMTP_HOST/SMTP_USER/SMTP_PASS/MAIL_TO) not fully configured; skipping email delivery."
        )
        return 0

    if not pdf_path.exists():
        print(f"[ERROR] PDF not found: {pdf_path}", file=sys.stderr)
        return 1

    data = json.loads(json_path.read_text(encoding="utf-8"))
    date_str = data.get("date", "")
    summary_lines = data.get("summary", [])
    bullets = "\n".join(f"- {line}" for line in summary_lines)

    msg = EmailMessage()
    msg["Subject"] = f"【电子信息前沿日报】{date_str} 突破性论文与行业前景"
    msg["From"] = smtp_user
    msg["To"] = mail_to
    msg.set_content(
        f"早上好！\n\n这是为你整理的 {date_str} 电子信息领域前沿日报（完整排版见附件 PDF）。\n\n"
        f"今日导读：\n{bullets}\n\n"
        f"— GitHub Actions 自动推送\n"
    )

    pdf_bytes = pdf_path.read_bytes()
    msg.add_attachment(
        pdf_bytes,
        maintype="application",
        subtype="pdf",
        filename=pdf_path.name,
    )

    context = ssl.create_default_context()
    if smtp_port == 465:
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=30) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)

    print(f"EMAIL_OK to={mail_to} attachment={pdf_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
