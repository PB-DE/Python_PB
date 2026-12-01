#!/usr/bin/env python3
"""
tests/verify_pdf_fields.py
Verifies that all 5 lab exercise PDFs in `version 03/` contain interactive
single-line AcroForm text fields on student answer lines, preserve the printed
underscore lines underneath, avoid overlaps, and leave Instructor Verification
and Example Terminal Output cards non-editable.
"""

import os
import fitz

EXPECTED_FIELD_COUNTS = {
    "version 03/Lab_01_Exercise_L01_L02.pdf": 37,
    "version 03/Lab_02_Exercise_L03_L04.pdf": 33,
    "version 03/Lab_03_Exercise_L05_L06.pdf": 37,
    "version 03/Lab_04_Exercise_L07_L08.pdf": 46,
    "version 03/Lab_05_Exercise_L09_L10.pdf": 18,
}


def verify_pdf(pdf_path, expected_count):
    assert os.path.exists(pdf_path), f"Missing PDF: {pdf_path}"
    doc = fitz.open(pdf_path)

    all_names = set()
    total_widgets = 0

    for pno, page in enumerate(doc):
        widgets = list(page.widgets() or [])
        total_widgets += len(widgets)

        # Ensure Instructor Verification on Page 1 has zero widgets below it
        if pno == 0:
            instr_hits = page.search_for("Instructor Verification")
            assert instr_hits, f"{pdf_path} Page 1 missing 'Instructor Verification'"
            instr_y = instr_hits[0].y0
            for w in widgets:
                assert w.rect.y0 < instr_y, (
                    f"{pdf_path} Page 1 has widget in Instructor Verification area: {w.field_name} at y={w.rect.y0}"
                )

        # Ensure code/example cards (#f6f8fa) contain zero widgets
        code_rects = [
            d["rect"]
            for d in page.get_drawings()
            if d.get("fill")
            and 0.94 <= d["fill"][0] <= 0.98
            and 0.95 <= d["fill"][1] <= 0.985
            and 0.96 <= d["fill"][2] <= 0.99
            and d["rect"].width > 100
            and d["rect"].height > 25
        ]

        for i, w in enumerate(widgets):
            assert w.field_type == fitz.PDF_WIDGET_TYPE_TEXT, (
                f"{pdf_path} {w.field_name} is not a text widget"
            )
            assert (w.field_flags & fitz.PDF_TX_FIELD_IS_MULTILINE) == 0, (
                f"{pdf_path} {w.field_name} should be single-line, not multiline"
            )
            assert w.fill_color is None, (
                f"{pdf_path} {w.field_name} should keep transparent fill so line stays visible"
            )
            assert w.field_name not in all_names, (
                f"{pdf_path} duplicate field name: {w.field_name}"
            )
            all_names.add(w.field_name)

            for cr in code_rects:
                assert not cr.contains(w.rect), (
                    f"{pdf_path} P{pno + 1} widget {w.field_name} inside code/example card"
                )

            # Check non-overlap between widgets on the same page
            for j in range(i + 1, len(widgets)):
                assert not w.rect.intersects(widgets[j].rect), (
                    f"{pdf_path} P{pno + 1} overlapping widgets: {w.field_name} & {widgets[j].field_name}"
                )

        # Confirm original underscore text is still preserved on the page
        text = page.get_text("text")
        if pno == 0:
            assert "____" in text, f"{pdf_path} P1 printed underscore lines missing"

    assert total_widgets == expected_count, (
        f"{pdf_path}: expected {expected_count} fields, found {total_widgets}"
    )

    # Test programmatic write/read round-trip in memory on first widget
    p0 = doc[0]
    first_widget = next(iter(p0.widgets()))
    first_widget.field_value = "Test Student"
    first_widget.update()
    data = doc.tobytes()
    reopened = fitz.open("pdf", data)
    reloaded_p0 = reopened[0]
    reloaded_val = next(iter(reloaded_p0.widgets())).field_value
    assert reloaded_val == "Test Student", f"{pdf_path} round-trip value mismatch: {reloaded_val}"
    reopened.close()
    doc.close()

    print(f"PASS: {pdf_path} ({total_widgets} single-line fields, round-trip OK)")


def main():
    for path, count in EXPECTED_FIELD_COUNTS.items():
        verify_pdf(path, count)
    print("\nAll 5 fillable PDF lab sheets verified successfully!")


if __name__ == "__main__":
    main()
