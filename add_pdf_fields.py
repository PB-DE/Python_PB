#!/usr/bin/env python3
"""
add_pdf_fields.py
Adds interactive AcroForm single-line text fields over student answer blanks
across all 5 lab exercise PDFs in `version 03/` while preserving the original
printed underscore lines, Instructor Verification table, and code output cards.
"""

import glob
import os
import re
import tempfile
import fitz

TARGET_GLOB = os.path.join("version 03", "Lab_*_Exercise_*.pdf")


def is_code_card_fill(fill):
    """Detect the #f6f8fa print background of .code-card terminal/code blocks."""
    if not fill or len(fill) < 3:
        return False
    r, g, b = fill[0], fill[1], fill[2]
    return 0.94 <= r <= 0.98 and 0.95 <= g <= 0.985 and 0.96 <= b <= 0.99


def collect_student_blank_rects(page, page_index):
    """Return bounding rects for all student-answer underscore runs on a page."""
    code_rects = [
        d["rect"]
        for d in page.get_drawings()
        if is_code_card_fill(d.get("fill"))
        and d["rect"].width > 100
        and d["rect"].height > 25
    ]

    instr_y = None
    if page_index == 0:
        hits = page.search_for("Instructor Verification")
        if hits:
            instr_y = hits[0].y0

    rects = []
    raw = page.get_text("rawdict")
    for block in raw.get("blocks", []):
        for line in block.get("lines", []):
            chars = [c for sp in line.get("spans", []) for c in sp.get("chars", [])]
            if not chars:
                continue
            txt = "".join(c["c"] for c in chars)
            for match in re.finditer(r"_{3,}", txt):
                s_idx, e_idx = match.start(), match.end()
                x0 = chars[s_idx]["bbox"][0]
                y0 = min(c["bbox"][1] for c in chars[s_idx:e_idx])
                x1 = chars[e_idx - 1]["bbox"][2]
                y1 = max(c["bbox"][3] for c in chars[s_idx:e_idx])
                raw_rect = fitz.Rect(x0, y0, x1, y1)

                if instr_y is not None and raw_rect.y0 >= instr_y:
                    continue
                if any(cr.contains(raw_rect) for cr in code_rects):
                    continue

                pad_left = 0.0 if (s_idx > 0 and txt[s_idx - 1] in "([{:=") else 0.5
                pad_right = 0.0 if (e_idx < len(txt) and txt[e_idx] in ")]},:") else 0.5

                rects.append(
                    fitz.Rect(
                        raw_rect.x0 - pad_left,
                        raw_rect.y0 - 1.5,
                        raw_rect.x1 + pad_right,
                        raw_rect.y1 + 1.0,
                    )
                )

    rects.sort(key=lambda r: (round(r.y0, 1), r.x0))
    return rects


def add_fields_to_pdf(pdf_path):
    """Update a single PDF file in place with interactive single-line text fields."""
    doc = fitz.open(pdf_path)
    lab_match = re.search(r"Lab_(\d+)", os.path.basename(pdf_path))
    lab_tag = f"lab{lab_match.group(1)}" if lab_match else "lab"

    total_added = 0
    for pno, page in enumerate(doc):
        # Idempotency: remove existing widgets before re-creating
        for existing in list(page.widgets() or []):
            page.delete_widget(existing)

        blank_rects = collect_student_blank_rects(page, pno)
        for idx, rect in enumerate(blank_rects, start=1):
            widget = fitz.Widget()
            widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
            widget.field_name = f"{lab_tag}_p{pno + 1}_f{idx}"
            widget.field_label = f"{lab_tag.upper()} Page {pno + 1} Field {idx}"
            widget.rect = rect
            widget.text_font = "Helv"
            if rect.width < 28:
                widget.text_fontsize = 7.0
            elif rect.width < 60:
                widget.text_fontsize = 8.5
            else:
                widget.text_fontsize = 9.5
            widget.text_color = (0.06, 0.09, 0.16)
            widget.fill_color = None
            widget.border_color = (0.58, 0.64, 0.72)
            widget.border_width = 0.6
            widget.field_flags = 0  # single-line text field
            page.add_widget(widget)
            total_added += 1

    # Save atomically via temp file in same directory
    parent_dir = os.path.dirname(pdf_path) or "."
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".pdf", dir=parent_dir)
    os.close(fd)
    try:
        doc.save(tmp_path, garbage=3, deflate=True)
        doc.close()
        os.replace(tmp_path, pdf_path)
    except Exception:
        doc.close()
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise

    return total_added


def main():
    pdf_paths = sorted(glob.glob(TARGET_GLOB))
    if not pdf_paths:
        raise FileNotFoundError(f"No PDFs found matching {TARGET_GLOB}")

    print(f"Adding fillable single-line text fields to {len(pdf_paths)} lab PDFs...")
    for path in pdf_paths:
        count = add_fields_to_pdf(path)
        print(f"  [OK] {path}: {count} single-line text fields added")


if __name__ == "__main__":
    main()
