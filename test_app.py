"""Quick checks for pdf_page_extractor.py (run without interaction).

Usage:  python test_app.py
"""

import os
import tkinter as tk

import pymupdf as fitz
from pdf_page_extractor import ExtractorApp, messagebox

# Silence dialogs (this test drives the app programmatically).
messagebox.showinfo = lambda *a, **k: print("[info]", a)
messagebox.showwarning = lambda *a, **k: print("[warn]", a)
messagebox.showerror = lambda *a, **k: print("[error]", a)


def test_parse_page_range() -> None:
    parse = ExtractorApp.parse_page_range
    assert parse("20-35", 60) == list(range(20, 36)), parse("20-35", 60)
    assert parse("5, 8-12", 60) == [5, 8, 9, 10, 11, 12]
    assert parse("  1 , 3  ", 60) == [1, 3]
    assert parse("", 60) == []
    assert parse("abc", 60) == []
    assert parse("35-20", 60) == list(range(20, 36))  # swapped bounds
    assert parse("70", 60) == []  # out of range
    assert parse("0-3", 60) == [1, 2, 3]  # 0 filtered out
    assert parse("1, 1, 2", 60) == [1, 2]  # deduplicated
    print("parse_page_range OK")


def test_describe_pages() -> None:
    describe = ExtractorApp.describe_pages
    assert describe([2, 20, 21, 22, 35]) == "2, 20-22, 35", describe([2, 20, 21, 22, 35])
    assert describe([5]) == "5"
    assert describe([]) == ""
    print("describe_pages OK")


def make_test_pdf(name: str = "extract_input.pdf") -> None:
    doc = fitz.open()
    doc.new_page(width=100, height=100)  # page 1
    doc.new_page(width=200, height=200)  # page 2
    doc.new_page(width=300, height=300)  # page 3
    doc.save(name)
    doc.close()


def test_extract_pages() -> None:
    make_test_pdf()
    ExtractorApp.extract_pages("extract_input.pdf", "extract_output.pdf", [2, 3])
    out = fitz.open("extract_output.pdf")
    assert out.page_count == 2, out.page_count
    assert out[0].rect.width == 200, out[0].rect  # page 2 first
    assert out[1].rect.width == 300, out[1].rect  # page 3 second
    out.close()
    orig = fitz.open("extract_input.pdf")
    assert orig.page_count == 3  # original untouched
    orig.close()
    print("extract_pages OK")


def test_gui() -> None:
    root = tk.Tk()
    app = ExtractorApp(root)
    root.update_idletasks()

    doc = fitz.open("extract_input.pdf")
    app.doc = doc
    app.path = "extract_input.pdf"
    app.page_numbers = list(range(1, doc.page_count + 1))
    for number in app.page_numbers:
        app.listbox.insert(tk.END, f"Page {number}")
    app.listbox.selection_clear(0, tk.END)

    # range apply -> selects pages 2..3
    app.range_entry.insert(0, "2-3")
    app._apply_range()
    assert app._selected_pages() == [2, 3], app._selected_pages()
    root.update()
    assert app.canvas.find_all(), "preview should show an image"
    assert app.scale > 0

    # extract
    app.extract_and_save()
    root.update()
    assert os.path.exists("extract_input_selected_pages.pdf"), "output PDF missing"
    out = fitz.open("extract_input_selected_pages.pdf")
    assert out.page_count == 2, out.page_count
    out.close()
    print("gui extract OK, status:", app.status_label.cget("text"))

    # no selection -> warning path
    app._clear_selection()
    app.extract_and_save()
    root.destroy()
    print("test_gui OK")


if __name__ == "__main__":
    test_parse_page_range()
    test_describe_pages()
    test_extract_pages()
    test_gui()
    print("All tests passed.")
