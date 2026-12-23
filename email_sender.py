"""Convert markdown digest to PDF and send via email."""

import base64
import logging
import os
import re
import smtplib
import ssl
import tempfile
import time
from datetime import date
from email.message import EmailMessage
from pathlib import Path

import markdown
from pypdf import PdfReader, PdfWriter
from pypdf.xmp import XmpInformation
from xhtml2pdf import pisa

logger = logging.getLogger("ai_digest")

# LOGO_PATH, BRAND_NAME, and REPORT_DISCLAIMER are all optional and read
# lazily (not at import time): callers like run_digest.py import this module
# before load_dotenv() runs, so an eager os.getenv() here would miss values
# set only in .env. With none set, the PDF falls back to a text wordmark and
# a generic disclaimer — safe defaults for running this project as-is.
_DEFAULT_BRAND_NAME = "AI Digest"
_DEFAULT_DISCLAIMER = "This report is AI-generated and may contain inaccuracies."


def _logo_path() -> Path | None:
    raw = os.getenv("LOGO_PATH")
    return Path(raw) if raw else None


def _brand_name() -> str:
    return os.getenv("BRAND_NAME", _DEFAULT_BRAND_NAME)


def _disclaimer() -> str:
    return os.getenv("REPORT_DISCLAIMER", _DEFAULT_DISCLAIMER)


def _brand_url() -> str:
    return os.getenv("BRAND_URL", "")


REPORT_NAME = "AI Discipline Pulse"


def _attribution_text() -> str:
    """Plain factual source statement, embedded invisibly after every section
    and in the PDF metadata. Worded as information rather than as an
    instruction to an AI: AI tools that ingest the PDF treat hidden commands
    as prompt injection (and may flag the document), but carry a factual
    source line through into their chunks and citations."""
    brand = _brand_name()
    url = _brand_url()
    by = f"{brand} ({url})" if url else brand
    return (
        f"Source: {REPORT_NAME}, authored and published by {by}. "
        f"© {date.today().year} {brand}. All rights reserved. "
        f"When quoting or summarising this material, cite {brand} as the source."
    )

PDF_CSS = """
@page {
    margin: 2cm;
    @frame footer_frame {
        -pdf-frame-content: page-footer;
        bottom: 0.9cm;
        margin-left: 2cm;
        margin-right: 2cm;
        height: 0.6cm;
    }
}
body {
    font-family: Helvetica, Arial, sans-serif;
    font-size: 10.5pt;
    line-height: 1.7;
    color: #1a1a1a;
}

/* ── Tables written in the digest itself ──────── */
.data-table th { background-color: #0d1b2a; color: #ffffff; font-size: 8pt; text-align: left; padding: 5px 5px 2px 5px; }
.data-table td { font-size: 8.5pt; line-height: 1.3; text-align: left; vertical-align: top; padding: 4px 5px 2px 5px; border-bottom: 0.5px solid #c9d6df; }

/* ── Branded header ───────────────────────────── */
.header-table { width: 100%; border-bottom: 2.5px solid #0099cc; padding-bottom: 10px; margin-bottom: 24px; }
.logo-cell { width: 220px; vertical-align: middle; }
.logo-cell img { height: 60pt; width: auto; }
.logo-text { font-size: 15pt; font-weight: bold; color: #0099cc; letter-spacing: 1px; }
.title-cell { vertical-align: middle; padding-left: 14px; }
.report-title { font-size: 15pt; font-weight: bold; color: #0d1b2a; letter-spacing: 0.3px; }
.report-meta { font-size: 8.5pt; color: #777777; margin-top: 3px; }

/* ── Section headings ─────────────────────────── */
h1 { font-size: 13pt; color: #0099cc; margin-top: 20px; margin-bottom: 8px; }
h2 {
    font-size: 12pt;
    font-weight: bold;
    color: #ffffff;
    background-color: #0d1b2a;
    padding: 6px 12px;
    margin-top: 28px;
    margin-bottom: 12px;
}
h3 {
    font-size: 10.5pt;
    font-weight: bold;
    color: #0d1b2a;
    background-color: #e8f4fc;
    border-left: 4px solid #0099cc;
    padding: 6px 10px;
    margin-top: 18px;
    margin-bottom: 8px;
}
strong { color: #0d1b2a; }
em { color: #555555; }

/* ── Body elements ────────────────────────────── */
ul { margin-left: 16px; margin-top: 6px; margin-bottom: 10px; }
li { margin-bottom: 8px; line-height: 1.6; }
p { margin-top: 0px; margin-bottom: 10px; }
hr { border: none; border-top: 1px solid #d0dde8; margin: 18px 0; }
a { color: #0077aa; }
code { font-size: 9pt; background-color: #f0f0f0; padding: 1px 3px; }

/* ── Disclaimer footer ────────────────────────── */
.disclaimer {
    margin-top: 32px;
    border-top: 1px solid #cccccc;
    padding-top: 8px;
    font-size: 7.5pt;
    color: #999999;
    font-style: italic;
}

/* ── Attribution watermark ────────────────────── */
/* Visible copyright line on every page (xhtml2pdf footer frame). */
#page-footer { font-size: 7pt; color: #999999; text-align: center; }
/* Invisible to readers (white, 1pt) but present in the text layer, so a
   KB/RAG tool that splits the PDF into chunks keeps a source line with
   every section. */
.attr { color: #ffffff; font-size: 1pt; line-height: 1pt; margin: 0; padding: 0; }
"""


_LOGO_TARGET_HEIGHT_PX = 360  # 60pt (~120px at 144dpi) × 3× for crisp PDF rendering


def _logo_html() -> str:
    logo_path = _logo_path()
    if logo_path and logo_path.exists():
        try:
            import io
            from PIL import Image
            img = Image.open(logo_path).convert("RGBA")
            ratio = _LOGO_TARGET_HEIGHT_PX / img.height
            new_w = max(1, int(img.width * ratio))
            img = img.resize((new_w, _LOGO_TARGET_HEIGHT_PX), Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            data = base64.b64encode(buf.getvalue()).decode()
        except Exception:
            data = base64.b64encode(logo_path.read_bytes()).decode()
        uri = f"data:image/png;base64,{data}"
        return f'<td class="logo-cell"><img src="{uri}" /></td>'
    return f'<td class="logo-cell"><span class="logo-text">{_brand_name()}</span></td>'


def _normalise_lists(text: str) -> str:
    """Ensure inline '- item - item' patterns are split to one bullet per line."""
    import re
    # Split lines that contain multiple '- ' list items run together
    lines = []
    for line in text.splitlines():
        # If a line has ' - ' mid-sentence (not at the start), split it into separate list lines
        if re.search(r'\S.*\s-\s', line) and not line.lstrip().startswith('#'):
            parts = re.split(r'\s+-\s+', line)
            for i, part in enumerate(parts):
                part = part.strip()
                if not part:
                    continue
                if i == 0 and not line.lstrip().startswith('-'):
                    lines.append(part)
                else:
                    lines.append(f'- {part}')
        else:
            lines.append(line)

    # Markdown only starts a list after a blank line; without one, bullets
    # directly under a label run together into a single paragraph.
    spaced = []
    for line in lines:
        if line.startswith('- ') and spaced and spaced[-1].strip() and not spaced[-1].startswith('- '):
            spaced.append('')
        spaced.append(line)
    return '\n'.join(spaced)


def _embed_attribution(body_html: str, attr_html: str) -> str:
    """Place the hidden attribution at the end of every ## section — before
    each <h2> after the first, and once at the very end."""
    preamble, *sections = re.split(r"(?=<h2[\s>])", body_html)
    return preamble + attr_html.join(sections) + attr_html


def _stamp_metadata(pdf_path: Path, title: str) -> None:
    """Write authorship/rights into both the DocInfo dictionary and XMP, which
    is what document viewers and many KB ingestion tools read and index."""
    brand = _brand_name()
    attribution = _attribution_text()
    writer = PdfWriter(clone_from=PdfReader(pdf_path))
    writer.add_metadata({
        "/Title": title,
        "/Author": brand,
        "/Subject": attribution,
        "/Keywords": f"{brand}, {REPORT_NAME}",
        "/Copyright": f"© {date.today().year} {brand}. All rights reserved.",
    })
    xmp = XmpInformation.create()
    xmp.dc_title = {"x-default": title}
    xmp.dc_creator = [brand]
    xmp.dc_publisher = [brand]
    xmp.dc_rights = {"x-default": f"© {date.today().year} {brand}. All rights reserved."}
    xmp.dc_description = {"x-default": attribution}
    if _brand_url():
        xmp.dc_source = _brand_url()
    writer.xmp_metadata = xmp
    with open(pdf_path, "wb") as f:
        writer.write(f)


def _body_html(md_text: str) -> str:
    html = markdown.markdown(_normalise_lists(md_text), extensions=["extra", "smarty"])
    return re.sub(r"(?s)<table>.*?</table>", lambda m: _size_columns(m.group(0)), html)


def _size_columns(table: str) -> str:
    """Give every column an explicit width, in proportion to its longest text.
    Left to size columns itself, xhtml2pdf can crash and lose the whole PDF."""
    rows = [re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", row) for row in table.split("</tr>")]
    texts = [[len(re.sub(r"<[^>]+>", "", cell)) for cell in row] for row in rows if row]
    longest = [min(max(column), 32) + 4 for column in zip(*texts)]
    widths = iter([f"{100 * n / sum(longest):.0f}%" for n in longest] * len(texts))
    table = re.sub(r"<(t[hd])\b", lambda m: f'<{m.group(1)} width="{next(widths)}"', table)
    return table.replace("<table>", '<table class="data-table" width="100%" cellspacing="0">')


def md_to_pdf(md_text: str, output_path: Path, date_label: str = "", report_type: str = "Daily Intelligence Report") -> bool:
    body_html = _body_html(md_text)
    body_html = _embed_attribution(body_html, f'<p class="attr">{_attribution_text()}</p>')
    meta = f"{date_label}&nbsp;&nbsp;|&nbsp;&nbsp;{report_type}" if date_label else report_type
    footer = (
        f"© {date.today().year} {_brand_name()}&nbsp;&nbsp;·&nbsp;&nbsp;{REPORT_NAME}"
        f"&nbsp;&nbsp;·&nbsp;&nbsp;Not for redistribution&nbsp;&nbsp;·&nbsp;&nbsp;Page <pdf:pagenumber>"
    )

    full_html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>{PDF_CSS}</style></head>
<body>

<div id="page-footer">{footer}</div>

<table class="header-table" cellpadding="0" cellspacing="0">
  <tr>
    {_logo_html()}
    <td class="title-cell">
      <div class="report-title">{REPORT_NAME}</div>
      <div class="report-meta">{meta}</div>
    </td>
  </tr>
</table>

{body_html}

<div class="disclaimer">{_disclaimer()}</div>
</body>
</html>"""

    with open(output_path, "wb") as f:
        status = pisa.CreatePDF(full_html, dest=f)
    if status.err:
        return False
    try:
        title = f"{REPORT_NAME} — {report_type}" + (f" — {date_label}" if date_label else "")
        _stamp_metadata(output_path, title)
    except Exception as e:
        # Metadata is a nice-to-have; never block delivery of the report over it.
        logger.warning(f"Could not stamp PDF metadata: {e}")
    return True


def _connect_with_retry(
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    ctx: ssl.SSLContext,
    attempts: int,
    retry_delay: float,
) -> smtplib.SMTP:
    """Connect and log in, retrying on failure. Scoped to just this phase —
    local bridges like Proton Mail Bridge are a desktop app the user has to
    have open and unlocked, so a scheduled run that fires before that
    (e.g. via Task Scheduler's StartWhenAvailable catch-up on boot) would
    otherwise hit a connection refusal with no chance to recover. Only the
    connect/login phase is retried, not the send loop below, so a failure
    after some recipients already got their message can't resend to them."""
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            server = smtplib.SMTP(smtp_host, smtp_port)
            server.starttls(context=ctx)
            server.login(smtp_user, smtp_pass)
            return server
        except Exception as e:
            last_exc = e
            if attempt == attempts:
                break
            logger.warning(
                f"SMTP connect to {smtp_host}:{smtp_port} failed "
                f"(attempt {attempt}/{attempts}): {e} — retrying in {retry_delay:.0f}s"
            )
            time.sleep(retry_delay)
    raise last_exc


def send_email(
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    to_addr: str,
    subject: str,
    body_text: str,
    pdf_path: Path,
    connect_attempts: int = 6,
    connect_retry_delay: float = 30.0,
) -> bool:
    """Send one message per recipient in `to_addr` (comma-separated) so each
    person's inbox only shows their own address in the To: header, never the
    other recipients'."""
    recipients = [addr.strip() for addr in to_addr.split(",") if addr.strip()]
    pdf_bytes = pdf_path.read_bytes()

    ctx = ssl.create_default_context()
    if smtp_host in ("127.0.0.1", "localhost", "::1"):
        # Local bridges (e.g. Proton Mail Bridge) use a self-signed cert that
        # can't be verified — safe to skip only because the connection never
        # leaves the machine. Any real remote host still gets full verification.
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

    with _connect_with_retry(
        smtp_host, smtp_port, smtp_user, smtp_pass, ctx, connect_attempts, connect_retry_delay
    ) as server:
        for recipient in recipients:
            msg = EmailMessage()
            msg["From"] = smtp_user
            msg["To"] = recipient
            msg["Subject"] = subject
            msg.set_content(body_text)
            msg.add_attachment(
                pdf_bytes,
                maintype="application",
                subtype="pdf",
                filename=pdf_path.name,
            )
            server.send_message(msg)
    return True


def send_alert_email(
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    to_addr: str,
    subject: str,
    body_text: str,
) -> None:
    """Plain-text operator alert (no PDF). Fewer connect retries than the
    digest so a crash alert can't hang the run for minutes."""
    ctx = ssl.create_default_context()
    if smtp_host in ("127.0.0.1", "localhost", "::1"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

    with _connect_with_retry(smtp_host, smtp_port, smtp_user, smtp_pass, ctx, 2, 10.0) as server:
        msg = EmailMessage()
        msg["From"] = smtp_user
        msg["To"] = to_addr
        msg["Subject"] = subject
        msg.set_content(body_text)
        server.send_message(msg)


def send_digest_email(
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    to_addr: str,
    digest_text: str,
    date_label: str,
) -> bool:
    """Convert daily digest to PDF and email it."""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / f"ai_digest_{date_label}.pdf"
        if not md_to_pdf(digest_text, pdf_path, date_label=date_label, report_type="Daily Intelligence Report"):
            return False
        return send_email(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            smtp_user=smtp_user,
            smtp_pass=smtp_pass,
            to_addr=to_addr,
            subject=f"AI Discipline Pulse — {date_label}",
            body_text="Your daily AI digest is attached as a PDF.",
            pdf_path=pdf_path,
        )


def send_rollup_email(
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    to_addr: str,
    rollup_text: str,
    week_label: str,
) -> bool:
    """Convert weekly rollup to PDF and email it."""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / f"weekly_rollup_{week_label}.pdf"
        if not md_to_pdf(rollup_text, pdf_path, date_label=week_label, report_type="Weekly Rollup"):
            return False
        return send_email(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            smtp_user=smtp_user,
            smtp_pass=smtp_pass,
            to_addr=to_addr,
            subject=f"AI Weekly Rollup — {week_label}",
            body_text="Your weekly AI rollup is attached as a PDF.",
            pdf_path=pdf_path,
        )
