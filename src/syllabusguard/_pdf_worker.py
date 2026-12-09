"""One PDF per process. Stdout carries only a bounded JSON array of page text."""
import json
import sys

MAX_PDF_PAGES = 40
MAX_UPLOAD_TEXT_CHARS = 200_000
BUDGET_EXIT = 3


class DocumentBudgetExceeded(ValueError):
    def __init__(self):
        super().__init__("The syllabus exceeds the document processing budget")


def extract_pages(document):
    if document.page_count > MAX_PDF_PAGES:
        raise DocumentBudgetExceeded()
    if document.needs_pass:
        raise ValueError("Password-protected PDF")
    pages = []
    size = 0
    for page in document:
        text = page.get_text()
        size += len(text) + (2 if pages else 0)
        if size > MAX_UPLOAD_TEXT_CHARS:
            raise DocumentBudgetExceeded()
        pages.append(text)
    return pages


def main():
    import pymupdf

    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_display_warnings(False)
    try:
        with pymupdf.open(stream=sys.stdin.buffer.read(), filetype="pdf") as document:
            pages = extract_pages(document)
    except DocumentBudgetExceeded:
        return BUDGET_EXIT
    except Exception:
        return 1
    sys.stdout.buffer.write(json.dumps(pages).encode("ascii"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
