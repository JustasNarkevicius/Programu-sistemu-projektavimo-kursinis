"""Markdown -> Word (.docx) konversija architektūros dokumentui.

Turinys imamas iš `docs/architektura.md`, o formatavimas – iš III užduoties
šablono (`Title`, `Heading 1`, `Heading 2` stiliai, A4 puslapis), todėl
dokumentas atrodo kaip šablonas, tik be pildymo pastabų.

Naudojama taip (python-docx nėra projekto priklausomybė, todėl imama laikinai):

    uv run --no-project --with python-docx python tools/md_to_docx.py \
        docs/architektura.md docs/architektura.docx \

"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

TITLE = "Architektūros dokumentas"
CODE_FONT = "Consolas"
BODY_FONT = "Arial"
INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\[[^\]]+\]\([^)]*\))")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]*)\)")
BLOCK_START = re.compile(r"^(?:#{1,4}\s|[-*]\s|\d+\.\s|\||```)")
BORDER_COLOR = "D9D9D9"
HEADER_FILL = "DAEEF3"


def _add_runs(paragraph, text: str, *, bold: bool = False) -> None:
    """Įterpia tekstą su **paryškinimu**, `kodu` ir *kursyvu*."""
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            _add_runs(paragraph, piece[2:-2], bold=True)
            continue
        if piece.startswith("*") and piece.endswith("*") and len(piece) > 2:
            run = paragraph.add_run(piece[1:-1])
            run.italic = True
        elif piece.startswith("`") and piece.endswith("`"):
            run = paragraph.add_run(piece[1:-1])
            run.font.name = CODE_FONT
            run.font.size = Pt(10)
        elif piece.startswith("["):
            match = LINK.match(piece)
            link_text = match.group(1) if match else piece
            run = paragraph.add_run(re.sub(r"[`*]", "", link_text))
        else:
            run = paragraph.add_run(piece)
        if bold:
            run.bold = True


def _flush(paragraphs: list[str], document: Document) -> None:
    """Sujungia markdown eilutes (perlenktas) į vieną pastraipą."""
    if not paragraphs:
        return
    text = " ".join(part.strip() for part in paragraphs)
    _add_runs(document.add_paragraph(), re.sub(r"\s+", " ", text))
    paragraphs.clear()


def _heading(document: Document, text: str, level: int) -> None:
    """Antraštė su skyriaus numeriu (numerius paliekame – į juos nurodo tekstas)."""
    document.add_heading(text.strip(), level=level)


def _borders(table) -> None:
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "5")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), BORDER_COLOR)
        borders.append(element)
    table._tbl.tblPr.append(borders)


def _fill(cell, color: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), color)
    cell._tc.get_or_add_tcPr().append(shading)


def _repeat_header(row) -> None:
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    row._tr.get_or_add_trPr().append(header)


def _table(document: Document, lines: list[str]) -> None:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines
    ]
    if len(rows) > 1 and set(rows[1][0]) <= set("-: "):
        header, body = rows[0], rows[2:]
    else:
        header, body = rows[0], rows[1:]

    table = document.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    _borders(table)
    _repeat_header(table.rows[0])
    for cell, text in zip(table.rows[0].cells, header, strict=False):
        cell.paragraphs[0].text = ""
        _add_runs(cell.paragraphs[0], text, bold=True)
        _fill(cell, HEADER_FILL)
    for row in body:
        cells = table.add_row().cells
        for cell, text in zip(cells, row, strict=False):
            cell.paragraphs[0].text = ""
            _add_runs(cell.paragraphs[0], text)
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(2)
                for run in paragraph.runs:
                    run.font.size = Pt(9.5)
    document.add_paragraph()


def _list_item(
    document: Document, lines: list[str], index: int, first: str, *, style: str
) -> int:
    """Vienas sąrašo punktas su perlenktomis eilutėmis."""
    parts = [first]
    index += 1
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped or BLOCK_START.match(stripped):
            break
        parts.append(stripped)
        index += 1
    paragraph = document.add_paragraph(style=style)
    _add_runs(paragraph, re.sub(r"\s+", " ", " ".join(parts)))
    return index


def _clear_body(document: Document) -> None:
    body = document.element.body
    for child in list(body.iterchildren()):
        if child.tag.endswith("}sectPr"):
            continue
        body.remove(child)


def _page_numbers(document: Document) -> None:
    """Prideda puslapio numerį, jei šablono poraštėje jo dar nėra."""
    for section in document.sections:
        footer = section.footer
        if "PAGE" in footer._element.xml:
            continue
        paragraph = footer.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), "PAGE")
        paragraph._p.append(field)


def convert(source: Path, target: Path, base: Path | None = None) -> None:
    lines = source.read_text(encoding="utf-8").splitlines()
    if base is not None and base.is_file():
        document = Document(str(base))
        _clear_body(document)
    else:
        document = Document()

    style = document.styles["Normal"]
    style.font.name = BODY_FONT
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(4)

    buffer: list[str] = []
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()

        if stripped.startswith("```"):
            _flush(buffer, document)
            index += 1
            code: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index].rstrip())
                index += 1
            index += 1
            for code_line in code:
                paragraph = document.add_paragraph()
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.0
                run = paragraph.add_run(code_line.replace("`", "") or " ")
                run.font.name = CODE_FONT
                run.font.size = Pt(8)
            document.add_paragraph()
            continue

        if stripped.startswith("|"):
            _flush(buffer, document)
            block: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                block.append(lines[index])
                index += 1
            _table(document, block)
            continue

        if not stripped:
            _flush(buffer, document)
            index += 1
            continue

        if stripped in {"---", "***"}:
            _flush(buffer, document)
            index += 1
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            _flush(buffer, document)
            level = len(heading.group(1))
            text = heading.group(2)
            if level == 1 and text.strip() == TITLE:
                document.add_heading(text, level=0)
            else:
                _heading(document, text, level - 1)
            index += 1
            continue

        bullet = re.match(r"^[-*]\s+(.*)$", stripped)
        if bullet:
            _flush(buffer, document)
            index = _list_item(
                document, lines, index, bullet.group(1), style="List Bullet"
            )
            continue

        numbered = re.match(r"^\d+\.\s+(.*)$", stripped)
        if numbered:
            _flush(buffer, document)
            index = _list_item(
                document, lines, index, numbered.group(1), style="List Number"
            )
            continue

        buffer.append(stripped)
        index += 1

    _flush(buffer, document)
    _page_numbers(document)
    document.core_properties.title = TITLE
    document.core_properties.author = "Justas Narkevičius"
    document.core_properties.subject = "Kursinio darbo III etapas"
    target.parent.mkdir(parents=True, exist_ok=True)
    document.save(target)


def main() -> int:
    if len(sys.argv) not in {3, 4}:
        print(__doc__)
        return 2
    base = Path(sys.argv[3]) if len(sys.argv) == 4 else None
    convert(Path(sys.argv[1]), Path(sys.argv[2]), base)
    print(f"Sugeneruota: {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
