"""PDF Page Extractor — a small Windows desktop application.

Open a PDF, choose the pages to keep, and it saves a new PDF containing
only the chosen pages. The result is saved in the same folder as the
original file, named "<original name>_selected_pages.pdf".

Run:   python pdf_page_extractor.py
"""

from __future__ import annotations

import os
import tempfile

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:  # PyMuPDF 2.x names the module "pymupdf"; older versions call it "fitz".
    import pymupdf as fitz
except ImportError:
    import fitz

CANVAS_W = 480
CANVAS_H = 380

ABOUT_TEXT = """PDF Page Extractor

A small Windows tool: give it a PDF, choose the pages to keep,
and it saves a new PDF containing only those pages.

How to use:
1. Open a PDF with the Open PDF button (or Ctrl+O).
2. In the "Pages to keep" list, select the pages to keep in the output:
   click a page, or Ctrl+click / Shift+click several.
   Alternatively, type something like "20-35" or "5, 8-12" in the
   range entry and click "Apply range" — the pages in the range become
   selected.
3. Click "Make New PDF from Selected Pages" — the new PDF is saved in
   the same folder as the original, named "<name>_selected_pages.pdf"
   (or "<name>_selected_pages_1.pdf", "_2.pdf", ... when a file with
   that name already exists).

The original PDF is not modified.
"""


class ExtractorApp:
    """Tkinter GUI: extract the selected pages of a PDF into a new file."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("PDF Page Extractor")
        root.minsize(780, 560)

        self.doc = None  # fitz.Document for the opened PDF
        self.path: str | None = None  # path of the opened PDF
        self.page_numbers: list[int] = []  # 1-based page numbers
        self.scale = 1.0  # preview: page points per canvas pixel
        self.photo = None  # keeps the preview image alive
        self._photo_source = None
        self._temp_images: list[str] = []

        # ---- menus ----
        menubar = tk.Menu(root)
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Open PDF...", command=self.open_pdf, accelerator="Ctrl+O")
        file_menu.add_command(label="Exit", command=root.quit)
        menubar.add_cascade(label="File", menu=file_menu)
        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="About", command=self.show_about, accelerator="Ctrl+I")
        menubar.add_cascade(label="Help", menu=help_menu)
        root.config(menu=menubar)
        root.bind_all("<Control-o>", lambda _event: self.open_pdf())
        root.bind_all("<Control-i>", lambda _event: self.show_about())

        # ---- toolbar ----
        toolbar = ttk.Frame(root)
        toolbar.pack(fill="x", padx=6, pady=(6, 0))
        ttk.Button(toolbar, text="Open PDF...", command=self.open_pdf).pack(side="left", padx=(0, 6))
        ttk.Button(
            toolbar, text="Make New PDF from Selected Pages", command=self.extract_and_save
        ).pack(side="left")
        self.status_label = ttk.Label(
            toolbar,
            text="Open a PDF with the Open PDF button, select pages, then make the new PDF.",
            anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        # ---- main area: page list | preview ----
        main = ttk.Frame(root)
        main.pack(fill="both", expand=True, padx=6, pady=(4, 6))
        paned = ttk.PanedWindow(main, orient="horizontal")
        paned.pack(fill="both", expand=True)

        # left: "Pages to keep"
        left = ttk.Frame(paned)
        paned.add(left)
        left.columnconfigure(0, weight=1)
        ttk.Label(left, text="Pages to keep").pack(anchor="w", padx=2, pady=(4, 2))
        self.listbox = tk.Listbox(left, selectmode=tk.EXTENDED, height=14)
        self.listbox.pack(fill="both", expand=True, padx=2)
        self.listbox.bind("<<ListboxSelect>>", lambda _event: self._on_listbox_select())
        scrollbar = ttk.Scrollbar(left, orient="vertical", command=self.listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.listbox["yscrollcommand"] = scrollbar.set
        buttons = ttk.Frame(left)
        buttons.pack(fill="x", padx=2, pady=(0, 4))
        ttk.Button(buttons, text="Select all", command=self._select_all).pack(side="left")
        ttk.Button(buttons, text="Clear selection", command=self._clear_selection).pack(
            side="left", padx=(6, 0)
        )
        range_row = ttk.Frame(left)
        range_row.pack(fill="x", padx=2, pady=(2, 4))
        ttk.Label(range_row, text="Range, e.g. 20-35 or 5, 8-12:").pack(side="left", padx=(0, 2))
        self.range_entry = ttk.Entry(range_row, width=12)
        self.range_entry.pack(side="left", padx=(0, 4))
        self.range_entry.bind("<Return>", lambda _event: self._apply_range())
        ttk.Button(range_row, text="Apply range", command=self._apply_range).pack(side="left", padx=(4, 0))

        # right: preview of the first selected page
        right = ttk.Frame(paned)
        paned.add(right)
        right.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(
            right, width=CANVAS_W, height=CANVAS_H, bg="#f4f4f4", highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

    # ------------------------------------------------------------ status

    def set_status(self, message: str) -> None:
        self.status_label.config(text=message)

    # ------------------------------------------------------------ selection

    def _selected_pages(self) -> list[int]:
        if not self.doc:
            return []
        return sorted({self.page_numbers[i] for i in self.listbox.curselection()})

    def _preview_page(self) -> int | None:
        pages = self._selected_pages()
        return pages[0] if pages else None

    def _set_selection(self, pages: list[int]) -> None:
        """Select exactly the given 1-based pages in the listbox."""
        selected = set(pages)
        self.listbox.selection_clear(0, tk.END)
        for index, page_no in enumerate(self.page_numbers):
            if page_no in selected:
                self.listbox.selection_set(index)

    def _on_listbox_select(self) -> None:
        self._update_preview()

    def _select_all(self) -> None:
        if not self.page_numbers:
            return
        self.listbox.selection_set(0, tk.END)
        self._update_preview()

    def _clear_selection(self) -> None:
        self.listbox.selection_clear(0, tk.END)
        self._update_preview()

    # ------------------------------------------------------------ range input

    @staticmethod
    def parse_page_range(text: str, page_count: int) -> list[int]:
        """Parse user input like '20-35', '5, 8-12' into sorted page numbers.

        Page numbers are 1-based; out-of-range pages are dropped.
        """
        pages: list[int] = []
        for part in text.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                first, _, last = part.partition("-")
                try:
                    start, end = int(first), int(last)
                except ValueError:
                    continue
                if start > end:
                    start, end = end, start
                pages.extend(range(start, end + 1))
            else:
                try:
                    pages.append(int(part))
                except ValueError:
                    continue
        return sorted({p for p in pages if 1 <= p <= page_count})

    @staticmethod
    def describe_pages(pages: list[int]) -> str:
        """Compress sorted pages into a display form: "2, 20-35"."""
        parts = []
        start = prev = None
        for page in pages:
            if start is None:
                start = prev = page
            elif page == prev + 1:
                prev = page
            else:
                parts.append(f"{start}-{prev}" if start != prev else str(start))
                start = prev = page
        if start is not None:
            parts.append(f"{start}-{prev}" if start != prev else str(start))
        return ", ".join(parts)

    def _apply_range(self) -> None:
        if self.doc is None:
            messagebox.showwarning("No PDF open", "Open a PDF first using the Open PDF button.")
            return
        pages = self.parse_page_range(self.range_entry.get(), len(self.page_numbers))
        if not pages:
            messagebox.showwarning(
                "No pages in range", "Enter valid page numbers, e.g. '20-35' or '5, 8-12'."
            )
            return
        self._set_selection(pages)
        self._update_preview()
        self.set_status(f"Selected pages: {self.describe_pages(pages)}")
        self.range_entry.delete(0, tk.END)

    # ------------------------------------------------------------ opening

    def open_pdf(self) -> None:
        path = filedialog.askopenfilename(
            title="Select PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            doc = fitz.open(path)
        except Exception as exc:
            messagebox.showerror("Cannot open PDF", f"{path}\n\n{exc}")
            return
        if doc.page_count == 0:
            doc.close()
            messagebox.showwarning("Empty PDF", f"{path} contains no pages.")
            return
        self.doc = doc
        self.path = path
        self.page_numbers = list(range(1, doc.page_count + 1))
        self.listbox.delete(0, tk.END)
        for number in self.page_numbers:
            self.listbox.insert(tk.END, f"Page {number}")
        self.listbox.selection_clear(0, tk.END)
        self.range_entry.delete(0, tk.END)
        self._update_preview()
        self.set_status(
            f"Opened {os.path.basename(path)}. "
            "Select pages to keep, then click Make New PDF from Selected Pages."
        )

    # ------------------------------------------------------------ preview

    def _update_preview(self) -> None:
        if self.doc is None:
            self._clear_canvas()
            return
        page_no = self._preview_page()
        if page_no is None:
            self._clear_canvas()
            return
        self._show_page_on_canvas(self.doc[page_no - 1])

    def _clear_canvas(self) -> None:
        self.canvas.delete("all")

    def _canvas_size(self) -> tuple[int, int]:
        """Current canvas size in pixels.

        Falls back to the configured size while the window has not been
        laid out yet (``winfo_width`` returns 1 before that).
        """
        canvas = self.canvas
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w <= 1:
            w = canvas.cget("width") or CANVAS_W
        if h <= 1:
            h = canvas.cget("height") or CANVAS_H
        return int(w), int(h)

    def _show_page_on_canvas(self, page) -> None:
        pix = page.get_pixmap()
        canvas_w, canvas_h = self._canvas_size()
        scale = min(canvas_w / max(pix.width, 1), canvas_h / max(pix.height, 1))
        self.scale = scale
        photo = self._pixmap_to_photo(pix, scale)
        self.canvas.delete("all")
        if photo is not None:
            self.photo = photo
            self.canvas.create_image(0, 0, image=photo, anchor="nw")

    def _pixmap_to_photo(self, pix, scale: float):
        """Return a tk photo of the pixmap scaled to fit the canvas."""
        try:
            from PIL import ImageTk  # type: ignore
        except ImportError:
            ImageTk = None
        if ImageTk is not None:
            try:
                image = pix.pil_image()
                self._photo_source = image
                width = max(1, round(image.width * scale))
                height = max(1, round(image.height * scale))
                if (width, height) != (image.width, image.height):
                    image = image.resize((width, height))
                return ImageTk.PhotoImage(image)
            except Exception:
                self._photo_source = None
        # Fallback: write a PNG to a temp file and load it with tk.
        fd, path = tempfile.mkstemp(suffix=".png", prefix="pdf_page_extractor_preview_")
        os.close(fd)
        try:
            pix.save(path)
            photo = tk.PhotoImage(file=path)
        except Exception:
            try:
                os.unlink(path)
            except OSError:
                pass
            return None
        self._temp_images.append(path)
        return photo

    # ------------------------------------------------------------ extraction

    @staticmethod
    def extract_pages(
        source: str, destination: str, page_numbers: list[int]
    ) -> None:
        """Save a new PDF containing only the given 1-based pages."""
        doc = fitz.open(source)
        try:
            doc.select([p - 1 for p in page_numbers])
            doc.save(destination)
        finally:
            doc.close()

    def _output_path(self) -> str:
        assert self.path
        folder = os.path.dirname(os.path.abspath(self.path))
        stem = os.path.splitext(os.path.basename(self.path))[0]
        base = os.path.join(folder, f"{stem}_selected_pages.pdf")
        candidate = base
        n = 0
        while os.path.exists(candidate):
            n += 1
            candidate = os.path.join(folder, f"{stem}_selected_pages_{n}.pdf")
        return candidate

    def extract_and_save(self) -> None:
        if self.doc is None or not self.path:
            messagebox.showwarning("No PDF open", "Open a PDF first using the Open PDF button.")
            return
        pages = self._selected_pages()
        if not pages:
            messagebox.showwarning(
                "No pages selected", "Select at least one page in the Pages to keep list."
            )
            return
        try:
            out_path = self._output_path()
            self.extract_pages(self.path, out_path, pages)
        except Exception as exc:
            messagebox.showerror("Extraction failed", f"{exc}")
            return
        self.set_status(f"New PDF saved: {os.path.basename(out_path)} ({len(pages)} page(s))")
        messagebox.showinfo("Done", f"New PDF with {len(pages)} page(s):\n{out_path}")

    # ------------------------------------------------------------ misc

    def show_about(self) -> None:
        messagebox.showinfo("About PDF Page Extractor", ABOUT_TEXT)


def main() -> None:
    root = tk.Tk()
    ExtractorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
