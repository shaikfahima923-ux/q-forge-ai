
from io import BytesIO

from fastapi import HTTPException
from pypdf import PdfReader
from pptx import Presentation


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from an uploaded PDF."""

    try:
        reader = PdfReader(BytesIO(file_bytes))

        text_parts = []

        for page in reader.pages:
            page_text = page.extract_text()

            if page_text:
                text_parts.append(page_text)

        extracted_text = "\n".join(text_parts).strip()

        if not extracted_text:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in the PDF.",
            )

        return extracted_text

    except HTTPException:
        raise

    except Exception as exc:
        print("PDF EXTRACTION ERROR:", repr(exc))

        raise HTTPException(
            status_code=400,
            detail="Could not read the PDF file.",
        )


def extract_text_from_pptx(file_bytes: bytes) -> str:
    """Extract text from an uploaded PowerPoint."""

    try:
        presentation = Presentation(BytesIO(file_bytes))

        text_parts = []

        for slide_number, slide in enumerate(
            presentation.slides,
            start=1,
        ):
            slide_text = []

            for shape in slide.shapes:
                if shape.has_text_frame:
                    text = shape.text.strip()

                    if text:
                        slide_text.append(text)

            if slide_text:
                text_parts.append(
                    f"Slide {slide_number}:\n"
                    + "\n".join(slide_text)
                )

        extracted_text = "\n\n".join(text_parts).strip()

        if not extracted_text:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in the PPTX.",
            )

        return extracted_text

    except HTTPException:
        raise

    except Exception as exc:
        print("PPTX EXTRACTION ERROR:", repr(exc))

        raise HTTPException(
            status_code=400,
            detail="Could not read the PowerPoint file.",
        )


def extract_document_text(
    filename: str,
    file_bytes: bytes,
) -> str:
    """Select the correct extractor based on file extension."""

    extension = filename.lower().rsplit(".", 1)[-1]

    if extension == "pdf":
        return extract_text_from_pdf(file_bytes)

    if extension == "pptx":
        return extract_text_from_pptx(file_bytes)

    raise HTTPException(
        status_code=415,
        detail="Only PDF and PPTX files are supported.",
    )
