"""
PDF Upload & Parse Router
File: backend/app/pdf_upload_router.py
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from utils.logger import setup_logger

logger = setup_logger(__name__)
router = APIRouter()


@router.post("/parse-requirements-pdf")
async def parse_requirements_pdf(file: UploadFile = File(...)):
    """Upload a client requirements PDF. Returns extracted fields."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF too large. Maximum 10MB.")
    if len(contents) < 100:
        raise HTTPException(status_code=400, detail="PDF appears to be empty.")

    logger.info(f"Parsing PDF: {file.filename}, {len(contents)} bytes")

    try:
        from services.pdf_parser_service import parse_requirements_pdf_bytes
        result = parse_requirements_pdf_bytes(contents)
    except ImportError:
        raise HTTPException(status_code=500,
            detail="pdfplumber not installed. Run: pip install pdfplumber")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"PDF parse error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to parse PDF: {str(e)}")

    if not result.get("description") and not result.get("title"):
        raise HTTPException(status_code=422,
            detail="Could not extract project requirements from this PDF. "
                   "Please ensure the PDF contains readable text.")

    logger.info(f"PDF parsed: method={result['_parse_method']}, confidence={result['_confidence']:.0%}")

    return JSONResponse({
        "success": True,
        "fields": {k: v for k, v in result.items() if not k.startswith("_")},
        "meta": {
            "parse_method": result["_parse_method"],
            "confidence": result["_confidence"],
            "filename": file.filename,
            "fields_found": [k for k in result if not k.startswith("_") and result[k]],
            "fields_missing": [
                k for k in ["title", "description", "client_industry", "budget_usd", "timeline_weeks"]
                if not result.get(k)
            ],
        }
    })
