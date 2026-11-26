# PDF Page Extractor

A small Windows application: give it a PDF, choose the pages to keep, and it
saves a new PDF containing **only those pages**.

For example, if a PDF has 60 pages and you only want pages 20–35, open the PDF,
select `20-35`, and the app writes a new PDF with just those 16 pages next to
the original file.

## Download

**[Download PDFPageExtractor.exe](https://github.com/TafsirFaiyaz/pdf-page-extractor/releases/latest/download/PDFPageExtractor.exe)**

That single `.exe` is the whole app — no Python or other installs needed.
Double-click it to run. (Windows may show a SmartScreen warning for an unsigned
app; click "More info" → "Run anyway".)

See all releases on the [Releases page](https://github.com/TafsirFaiyaz/pdf-page-extractor/releases).

## How to use

1. **Open PDF** — click "Open PDF..." or press Ctrl+O, then pick your PDF.
   Every page appears in the "Pages to keep" list.
2. **Choose the pages to keep** — either:
   - type a range in the entry, e.g. `20-35` or `5, 8-12`, and click
     **Apply range**; or
   - click pages in the list (Ctrl+click or Shift+click for several).
   "Select all" / "Clear selection" also help. The preview shows the first
   selected page.
3. **Make New PDF from Selected Pages** — the new PDF is saved in the same
   folder as the original, named `<original name>_selected_pages.pdf`
   (or `<name>_selected_pages_1.pdf`, `_2.pdf`, ... if a file with that name
   already exists).

The original PDF is never modified.

## Files in this repository

- `pdf_page_extractor.py` — the app source (Tkinter + PyMuPDF).
- `test_app.py` — headless self-tests (`python test_app.py`).
- `README.md` — this file.

## Run from source

Requires Python 3.9+ and the dependencies:

```powershell
pip install pymupdf pillow
python pdf_page_extractor.py
```

## Build the .exe yourself

```powershell
pip install pyinstaller pymupdf pillow
pyinstaller --onefile --windowed --noconfirm -n PDFPageExtractor pdf_page_extractor.py
```

The result is `dist\PDFPageExtractor.exe`.

## License

MIT
