from pathlib import Path
import shutil
import sys
import tempfile

from PIL import Image, ImageDraw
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


def create_image_only_pdf(path: Path) -> None:
    image_path = path.with_suffix(".png")
    image = Image.new("RGB", (1000, 360), "white")
    draw = ImageDraw.Draw(image)
    draw.text((80, 120), "AI AUDITOR OCR TEST REQUIREMENT", fill="black")
    image.save(image_path)

    pdf = canvas.Canvas(str(path), pagesize=(1000, 360))
    pdf.drawImage(str(image_path), 0, 0, width=1000, height=360)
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

        tesseract_available = bool(shutil.which("tesseract")) or Path("C:/Program Files/Tesseract-OCR/tesseract.exe").exists()
        if tesseract_available:
            image_pdf = temp_path / "image_only_ocr.pdf"
            create_image_only_pdf(image_pdf)
            result = DocumentParser().parse(str(image_pdf))
            text = result.get("text", "").upper()
            if "AUDITOR" not in text or "REQUIREMENT" not in text:
                raise AssertionError(f"Expected OCR text in image-only PDF, got: {text!r}")
            if result.get("ocr_used") is not True:
                raise AssertionError("Expected ocr_used=True for image-only PDF")
            print("[ok] image_only_ocr.pdf: ocr_used")
        else:
            print("[skip] image_only_ocr.pdf: Tesseract OCR is not installed")

    print("[ok] Document parser error regression checks passed")


if __name__ == "__main__":
    main()
