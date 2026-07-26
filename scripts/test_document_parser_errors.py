from pathlib import Path
import sys
import tempfile

from reportlab.pdfgen import canvas


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "python_backend"
sys.path.insert(0, str(BACKEND_DIR))

from auditor.parser import DocumentParseError, DocumentParser  # noqa: E402


def assert_parse_error(path: Path, expected_code: str) -> None:
    parser = DocumentParser()
    try:
        parser.parse(str(path))
    except DocumentParseError as exc:
        if exc.code != expected_code:
            raise AssertionError(f"Expected {expected_code}, got {exc.code}: {exc}")
        print(f"[ok] {path.name}: {exc.code}")
        return

    raise AssertionError(f"Expected DocumentParseError for {path}")


def create_blank_pdf(path: Path) -> None:
    pdf = canvas.Canvas(str(path))
    pdf.showPage()
    pdf.save()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ai-auditor-parser-") as temp_dir:
        temp_path = Path(temp_dir)

        empty_txt = temp_path / "empty.txt"
        empty_txt.write_text("\n\t  \n", encoding="utf-8")
        assert_parse_error(empty_txt, "empty_document")

        blank_pdf = temp_path / "blank_scan_like.pdf"
        create_blank_pdf(blank_pdf)
        assert_parse_error(blank_pdf, "pdf_no_text_layer")

    print("[ok] Document parser error regression checks passed")


if __name__ == "__main__":
    main()
