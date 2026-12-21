import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Preformatted,
    KeepTogether,
    HRFlowable
)
from reportlab.pdfgen import canvas


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute total pages and draw
    running header and footer with 'Page X of Y'.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))

        # Running Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(
                54,
                11 * 72 - 36,
                "Real-Time Multimodal AI Assistant — Technical Documentation & Architecture Report"
            )
            self.setStrokeColor(colors.HexColor("#E2E8F0"))
            self.setLineWidth(0.5)
            self.line(54, 11 * 72 - 42, 8.5 * 72 - 54, 11 * 72 - 42)

        # Running Footer (all pages)
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(54, 46, 8.5 * 72 - 54, 46)

        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(8.5 * 72 - 54, 34, page_str)
        self.drawString(
            54,
            34,
            "Confidential & Proprietary • Engineering Master Specification • Python 3.11 / FastAPI / Groq LPU"
        )
        self.restoreState()


def clean_markdown_inline(text: str) -> str:
    """Converts basic markdown inline bold, italics, code to reportlab HTML tags."""
    # Escape XML entities first
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Restore tags if escaped
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)
    text = re.sub(r'`(.*?)`', r'<font face="Courier" color="#0369a1">\1</font>', text)
    return text


def parse_markdown_to_flowables(md_content: str, styles):
    flowables = []
    lines = md_content.split("\n")
    i = 0
    n = len(lines)

    in_code_block = False
    code_lines = []
    code_lang = ""

    in_table = False
    table_lines = []

    def flush_table():
        nonlocal in_table, table_lines
        if not table_lines:
            return
        
        # Process markdown table lines
        parsed_rows = []
        for tl in table_lines:
            # check if separator row
            if re.match(r'^\s*\|?\s*[-:]+[-| :]*$', tl):
                continue
            cells = [c.strip() for c in tl.strip().strip('|').split('|')]
            if cells and any(cells):
                parsed_rows.append(cells)
        
        table_lines = []
        in_table = False

        if not parsed_rows:
            return

        col_count = max(len(r) for r in parsed_rows)
        # Normalize row lengths
        normalized_rows = []
        for r in parsed_rows:
            padded = r + [""] * (col_count - len(r))
            normalized_rows.append(padded)

        # Convert cells to Paragraphs for word wrapping
        col_width = (7.0 * inch) / col_count
        # Custom widths if standard columns
        col_widths = [col_width] * col_count

        table_data = []
        for r_idx, row in enumerate(normalized_rows):
            row_paras = []
            for c_idx, cell in enumerate(row):
                style = styles["TableHeader"] if r_idx == 0 else styles["TableCell"]
                cleaned_cell = clean_markdown_inline(cell)
                row_paras.append(Paragraph(cleaned_cell, style))
            table_data.append(row_paras)

        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t_style = [
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ]
        # Alternating row colors
        for r in range(1, len(table_data)):
            bg = colors.HexColor("#F8FAFC") if r % 2 == 1 else colors.white
            t_style.append(('BACKGROUND', (0, r), (-1, r), bg))

        t.setStyle(TableStyle(t_style))
        flowables.append(Spacer(1, 6))
        flowables.append(t)
        flowables.append(Spacer(1, 10))

    while i < n:
        line = lines[i]

        # 1. Code Block boundary
        if line.strip().startswith("```"):
            if not in_code_block:
                if in_table:
                    flush_table()
                in_code_block = True
                code_lang = line.strip().lstrip("`").strip()
                code_lines = []
            else:
                in_code_block = False
                code_text = "\n".join(code_lines)
                flowables.append(Spacer(1, 4))
                # Truncate lines exceeding 85 chars to prevent PDF overflow
                sanitized_code = "\n".join([
                    l[:85] + ("..." if len(l) > 85 else "") for l in code_text.split("\n")
                ])
                flowables.append(Preformatted(sanitized_code, styles["CodeBlock"]))
                flowables.append(Spacer(1, 8))
                code_lines = []
            i += 1
            continue

        if in_code_block:
            code_lines.append(line)
            i += 1
            continue

        # 2. Markdown Table Detection
        if "|" in line and (line.strip().startswith("|") or line.strip().endswith("|")):
            in_table = True
            table_lines.append(line)
            i += 1
            continue
        elif in_table:
            flush_table()

        stripped = line.strip()

        # 3. Blank lines
        if not stripped:
            i += 1
            continue

        # 4. Horizontal Rule
        if stripped in ["---", "***", "___"]:
            flowables.append(Spacer(1, 6))
            flowables.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=10))
            i += 1
            continue

        # 5. Headings
        if stripped.startswith("# "):
            title_text = clean_markdown_inline(stripped[2:])
            flowables.append(Spacer(1, 10))
            flowables.append(Paragraph(title_text, styles["DocTitle"]))
            flowables.append(Spacer(1, 4))
            flowables.append(HRFlowable(width="100%", thickness=2.5, color=colors.HexColor("#0284C7"), spaceAfter=12))
            i += 1
            continue
        elif stripped.startswith("## "):
            h2_text = clean_markdown_inline(stripped[3:])
            flowables.append(Spacer(1, 12))
            flowables.append(Paragraph(h2_text, styles["Heading2"]))
            flowables.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0EA5E9"), spaceAfter=8))
            i += 1
            continue
        elif stripped.startswith("### "):
            h3_text = clean_markdown_inline(stripped[4:])
            flowables.append(Spacer(1, 8))
            flowables.append(Paragraph(h3_text, styles["Heading3"]))
            flowables.append(Spacer(1, 4))
            i += 1
            continue
        elif stripped.startswith("#### "):
            h4_text = clean_markdown_inline(stripped[5:])
            flowables.append(Spacer(1, 6))
            flowables.append(Paragraph(h4_text, styles["Heading4"]))
            flowables.append(Spacer(1, 2))
            i += 1
            continue

        # 6. Blockquote
        if stripped.startswith("> "):
            bq_text = clean_markdown_inline(stripped[2:])
            # Collect multiple blockquote lines
            bq_content = [bq_text]
            while i + 1 < n and lines[i+1].strip().startswith("> "):
                i += 1
                bq_content.append(clean_markdown_inline(lines[i].strip()[2:]))
            full_bq = " ".join(bq_content)
            
            # Wrap in callout table
            p = Paragraph(full_bq, styles["Blockquote"])
            t = Table([[p]], colWidths=[7.0 * inch])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#F0F9FF")),
                ('LEFTPADDING', (0, 0), (-1, -1), 12),
                ('RIGHTPADDING', (0, 0), (-1, -1), 12),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('LINELEFT', (0, 0), (-1, -1), 3.5, colors.HexColor("#0284C7")),
                ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#BAE6FD")),
            ]))
            flowables.append(Spacer(1, 4))
            flowables.append(t)
            flowables.append(Spacer(1, 8))
            i += 1
            continue

        # 7. Bullet List
        if re.match(r'^[\*\-\•]\s+', stripped) or re.match(r'^\d+\.\s+', stripped):
            bullet_char = "• "
            if re.match(r'^\d+\.\s+', stripped):
                m = re.match(r'^(\d+\.)\s+(.*)', stripped)
                bullet_prefix = f"<b>{m.group(1)}</b> "
                body = m.group(2)
            else:
                bullet_prefix = "&bull; "
                body = re.sub(r'^[\*\-\•]\s+', '', stripped)

            content = clean_markdown_inline(body)
            p = Paragraph(f"{bullet_prefix}{content}", styles["BulletItem"])
            flowables.append(p)
            i += 1
            continue

        # 8. Standard Paragraph
        p_text = clean_markdown_inline(stripped)
        flowables.append(Paragraph(p_text, styles["BodyText"]))
        flowables.append(Spacer(1, 4))
        i += 1

    if in_table:
        flush_table()

    return flowables


def build_pdf():
    workspace = Path(__file__).parent
    readme_path = workspace / "README.md"
    output_pdf_path = workspace / "README.pdf"

    if not readme_path.exists():
        print(f"Error: {readme_path} not found.")
        sys.exit(1)

    print(f"Reading {readme_path}...")
    with open(readme_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    # Create styles
    base_styles = getSampleStyleSheet()
    
    styles = {
        "DocTitle": ParagraphStyle(
            "DocTitle",
            parent=base_styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#0F172A"),
            alignment=0,
            spaceAfter=0
        ),
        "Heading2": ParagraphStyle(
            "Heading2",
            parent=base_styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=8,
            spaceAfter=2,
            keepWithNext=True
        ),
        "Heading3": ParagraphStyle(
            "Heading3",
            parent=base_styles["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#0369A1"),
            spaceBefore=6,
            spaceAfter=2,
            keepWithNext=True
        ),
        "Heading4": ParagraphStyle(
            "Heading4",
            parent=base_styles["Heading4"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=colors.HexColor("#334155"),
            spaceBefore=4,
            spaceAfter=2,
            keepWithNext=True
        ),
        "BodyText": ParagraphStyle(
            "BodyText",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=2
        ),
        "BulletItem": ParagraphStyle(
            "BulletItem",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            leftIndent=14,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=2
        ),
        "Blockquote": ParagraphStyle(
            "Blockquote",
            parent=base_styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#0369A1")
        ),
        "TableHeader": ParagraphStyle(
            "TableHeader",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.white
        ),
        "TableCell": ParagraphStyle(
            "TableCell",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=colors.HexColor("#0F172A")
        ),
        "CodeBlock": ParagraphStyle(
            "CodeBlock",
            parent=base_styles["Code"],
            fontName="Courier",
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#0F172A"),
            backColor=colors.HexColor("#F1F5F9"),
            borderPadding=6,
            spaceBefore=4,
            spaceAfter=6
        )
    }

    doc = SimpleDocTemplate(
        str(output_pdf_path),
        pagesize=letter,
        leftMargin=54,   # 0.75 in
        rightMargin=54,  # 0.75 in
        topMargin=54,    # 0.75 in
        bottomMargin=54  # 0.75 in
    )

    print("Parsing Markdown elements...")
    flowables = parse_markdown_to_flowables(md_text, styles)

    print(f"Compiling PDF into {output_pdf_path}...")
    doc.build(flowables, canvasmaker=NumberedCanvas)
    print(f"Success! Generated {output_pdf_path} ({output_pdf_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_pdf()
