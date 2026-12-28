#!/usr/bin/env python3
import argparse
import io
import re
import sys
import numpy as np
import pymupdf
from PIL import Image
from rapidocr import RapidOCR, ModelType, OCRVersion


def group_boxes_into_lines(
    boxes,
    txts,
    scores,
    y_tolerance: int = 12,
    min_conf: float = 0.50,
) -> str:
    if boxes is None or len(boxes) == 0:
        return ""

    items = []
    for box, text, conf in zip(boxes, txts, scores):
        if float(conf) < min_conf:
            continue
        x_min = float(min(pt[0] for pt in box))
        y_center = float(sum(pt[1] for pt in box)) / len(box)
        items.append((y_center, x_min, text.strip()))

    items.sort(key=lambda item: item[0])

    lines = []
    current_line = []
    current_y = None

    for y, x, text in items:
        if current_y is None or abs(y - current_y) <= y_tolerance:
            current_line.append((x, text))
            current_y = y if current_y is None else (current_y + y) / 2.0
        else:
            current_line.sort(key=lambda t: t[0])
            lines.append(" ".join(t[1] for t in current_line))
            current_line = [(x, text)]
            current_y = y

    if current_line:
        current_line.sort(key=lambda t: t[0])
        lines.append(" ".join(t[1] for t in current_line))

    return "\n".join(lines)


def clean_legal_text(text: str) -> str:
    text = re.sub(r'(?m)^[\s\$S]+(\d+[º°]\.?)', r'§ \1', text)
    text = re.sub(r'^\s*000\d{5,7}\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(
        r'([a-zà-ÿ])-\n\s*(se|me|te|lhe|lhes|nos|vos|o|a|os|as|lo|la|los|las)\b',
        r'\1-\2',
        text,
    )
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def pdf_to_clean_text(
    pdf_path: str,
    txt_path: str,
    start_page: int = 1,
    end_page: int | None = None,
    margin_top: float = 0.12,
    margin_bottom: float = 0.09,
    margin_left: float = 0.0,
    margin_right: float = 0.0,
    lang: str = "pt",
    dpi: int = 200,
    y_tolerance: int = 12,
    min_conf: float = 0.50,
    use_dml: bool = True,
    use_cls: bool = False,
    apply_legal_cleanup: bool = True,
):
    engine = RapidOCR(
        params={
            "EngineConfig.onnxruntime.use_dml": use_dml,
            "Det.ocr_version": OCRVersion.PPOCRV6,
            "Det.model_type": ModelType.MEDIUM,
            "Rec.ocr_version": OCRVersion.PPOCRV6,
            "Rec.lang_type": lang,
            "Rec.model_type": ModelType.MEDIUM,
        }
    )

    doc = pymupdf.open(pdf_path)
    total_pages = len(doc)

    # Clamp page range (1-based inclusive -> 0-based slice)
    first_idx = max(0, start_page - 1)
    last_idx = total_pages if end_page is None else min(total_pages, end_page)

    if first_idx >= last_idx:
        print(
            f"Error: Invalid page range ({start_page} to {end_page or total_pages}) "
            f"for a {total_pages}-page document.",
            file=sys.stderr,
        )
        sys.exit(1)

    extracted_pages = []

    for page_num in range(first_idx, last_idx):
        print(f"\rProcessing page {page_num + 1}/{last_idx} (of {total_pages})...", end="", flush=True)

        page = doc[page_num]
        rect = page.rect

        crop_rect = pymupdf.Rect(
            rect.x0 + (rect.width * margin_left),
            rect.y0 + (rect.height * margin_top),
            rect.x1 - (rect.width * margin_right),
            rect.y1 - (rect.height * margin_bottom),
        )

        pix = page.get_pixmap(dpi=dpi, clip=crop_rect)
        img = np.array(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))

        result = engine(img, use_det=True, use_cls=use_cls, use_rec=True)
        raw_text = group_boxes_into_lines(
            result.boxes,
            result.txts,
            result.scores,
            y_tolerance=y_tolerance,
            min_conf=min_conf,
        )
        final_text = clean_legal_text(raw_text) if apply_legal_cleanup else raw_text.strip()

        if final_text:
            extracted_pages.append(final_text)

    print()
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(extracted_pages) + "\n")

    print(f"Done! Extracted {len(extracted_pages)} pages to {txt_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract and clean text from PDFs using RapidOCR.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Required I/O
    parser.add_argument("-i", "--input", required=True, help="Path to the input PDF file.")
    parser.add_argument("-o", "--output", required=True, help="Path to the output text file.")

    # Page range
    parser.add_argument("-s", "--start", type=int, default=1, help="Start page (1-based, inclusive).")
    parser.add_argument("-e", "--end", type=int, default=None, help="End page (1-based, inclusive). Defaults to last page.")

    # Margins (fractions of page width/height)
    parser.add_argument("--margin-top", type=float, default=0.12, help="Top margin to crop (0.0 to 1.0).")
    parser.add_argument("--margin-bottom", type=float, default=0.09, help="Bottom margin to crop (0.0 to 1.0).")
    parser.add_argument("--margin-left", type=float, default=0.0, help="Left margin to crop (0.0 to 1.0).")
    parser.add_argument("--margin-right", type=float, default=0.0, help="Right margin to crop (0.0 to 1.0).")

    # OCR settings
    parser.add_argument("-l", "--lang", default="pt", help="Recognition language code (e.g., pt, en, es).")
    parser.add_argument("--dpi", type=int, default=200, help="Rendering DPI for PDF pages.")
    parser.add_argument("--min-conf", type=float, default=0.50, help="Minimum OCR confidence threshold.")
    parser.add_argument("--y-tolerance", type=int, default=12, help="Vertical pixel tolerance to group boxes into lines.")
    parser.add_argument("--use-cls", action="store_true", help="Enable text angle classification (for rotated text).")
    parser.add_argument("--no-dml", action="store_true", help="Disable DirectML GPU acceleration.")

    # Post-processing
    parser.add_argument("--no-clean", action="store_true", help="Skip legal-text regex cleanup.")

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    # Basic margin sanity check
    if args.margin_top + args.margin_bottom >= 1.0 or args.margin_left + args.margin_right >= 1.0:
        print("Error: Combined opposite margins must be less than 1.0.", file=sys.stderr)
        sys.exit(1)

    pdf_to_clean_text(
        pdf_path=args.input,
        txt_path=args.output,
        start_page=args.start,
        end_page=args.end,
        margin_top=args.margin_top,
        margin_bottom=args.margin_bottom,
        margin_left=args.margin_left,
        margin_right=args.margin_right,
        lang=args.lang,
        dpi=args.dpi,
        y_tolerance=args.y_tolerance,
        min_conf=args.min_conf,
        use_dml=not args.no_dml,
        use_cls=args.use_cls,
        apply_legal_cleanup=not args.no_clean,
    )
