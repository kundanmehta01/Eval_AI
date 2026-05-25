"""
Upload Route
============
Handles:
  1. Single file upload (PDF or TXT)
  2. ZIP upload (bulk — extracts and processes each file)

Pipeline:
  Upload → Save → Extract Text (OCR service) → Create StudentAnswer → Return
"""
import json
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.question import Question
from app.models.student_answer import StudentAnswer
from app.models.user import User
from app.schemas.student_answer import StudentAnswerResponse
from app.services.ocr_service import extract_text_from_file
from app.services.storage_service import get_storage_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/upload", tags=["Upload"])

ALLOWED_TYPES = {
    "application/pdf",
    "text/plain",
    "application/zip",
    "application/x-zip-compressed",
    "multipart/x-zip",
}
MAX_FILE_SIZE_MB = 50
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


@router.post("/single", response_model=StudentAnswerResponse, status_code=status.HTTP_201_CREATED)
async def upload_single(
    question_id: int = Form(...),
    student_identifier: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload a single PDF or TXT answer file."""
    await _verify_question(db, question_id)

    content = await file.read()
    _validate_file(file.filename or "", len(content))

    storage = get_storage_service()
    file_path = storage.save_file(content, file.filename or "upload.pdf")

    # Extract text
    extraction = extract_text_from_file(file_path)
    answer_text = extraction.get("text")
    needs_ocr = extraction.get("needs_ocr", False)

    answer = StudentAnswer(
        question_id=question_id,
        student_identifier=student_identifier,
        answer_text=answer_text,
        file_path=file_path,
        needs_ocr=needs_ocr,
        status="extracted" if answer_text else "pending",
    )
    db.add(answer)
    await db.commit()
    await db.refresh(answer)

    if needs_ocr:
        logger.info(f"StudentAnswer {answer.id} flagged as needs_ocr.")

    return answer


@router.post("/bulk", status_code=status.HTTP_201_CREATED)
async def upload_bulk(
    question_id: int = Form(...),
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a ZIP file containing multiple student answer PDFs/images.
    Returns a list of created StudentAnswer records.
    """
    await _verify_question(db, question_id)

    content = await file.read()
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {MAX_FILE_SIZE_MB}MB.",
        )

    storage = get_storage_service()
    zip_path = storage.save_file(content, file.filename or "bulk.zip")

    # Extract files from ZIP
    try:
        extracted_paths = storage.extract_zip(zip_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"ZIP extraction failed: {str(e)}")

    if not extracted_paths:
        raise HTTPException(
            status_code=400,
            detail="No valid files found in ZIP (expected PDF, PNG, JPG, JPEG, TIFF).",
        )

    created: List[StudentAnswerResponse] = []

    for idx, file_path in enumerate(extracted_paths):
        import os
        student_id = f"student_{idx + 1}_{os.path.basename(file_path)}"

        extraction = extract_text_from_file(file_path)
        answer_text = extraction.get("text")
        needs_ocr = extraction.get("needs_ocr", False)

        answer = StudentAnswer(
            question_id=question_id,
            student_identifier=student_id,
            answer_text=answer_text,
            file_path=file_path,
            needs_ocr=needs_ocr,
            status="extracted" if answer_text else "pending",
        )
        db.add(answer)
        created.append(answer)

    await db.commit()

    answer_ids = [a.id for a in created if a.id]
    
    if background_tasks and answer_ids:
        from app.services.evaluation_task import bulk_evaluate_background
        background_tasks.add_task(bulk_evaluate_background, answer_ids, current_user.id)

    return {
        "total_uploaded": len(created),
        "needs_ocr": sum(1 for a in created if a.needs_ocr),
        "message": f"Processed {len(created)} files from ZIP. AI evaluation started in background.",
        "answer_ids": answer_ids,
    }


@router.post("/text", response_model=StudentAnswerResponse, status_code=status.HTTP_201_CREATED)
async def upload_text(
    question_id: int = Form(...),
    student_identifier: str = Form(...),
    answer_text: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Directly submit plain text answer — no file needed."""
    await _verify_question(db, question_id)

    answer = StudentAnswer(
        question_id=question_id,
        student_identifier=student_identifier,
        answer_text=answer_text.strip(),
        status="extracted",
        needs_ocr=False,
    )
    db.add(answer)
    await db.commit()
    await db.refresh(answer)
    return answer


@router.post("/exam-sheet", status_code=status.HTTP_201_CREATED)
async def upload_exam_sheet(
    exam_id: int = Form(...),
    student_identifier: str = Form(...),
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a full student answer sheet (PDF).
    The AI will automatically split the document and map the answers to the respective questions.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported for full exam sheets.")

    content = await file.read()
    _validate_file(file.filename or "", len(content))

    # Get all questions for the exam
    result = await db.execute(select(Question).where(Question.exam_id == exam_id).order_by(Question.order))
    questions = result.scalars().all()

    if not questions:
        raise HTTPException(status_code=404, detail="No questions found for this exam.")

    questions_list = [{"id": q.id, "question_text": q.question_text} for q in questions]

    storage = get_storage_service()
    file_path = storage.save_file(content, file.filename or f"exam_{exam_id}_sheet.pdf")

    try:
        from app.services.ocr_service import extract_text_from_file
        extraction = extract_text_from_file(file_path)
        full_text = extraction.get("text", "")
        needs_ocr_flag = extraction.get("needs_ocr", False)

        from app.services.paper_parser_service import split_student_answer_sheet
        answer_mapping = split_student_answer_sheet(full_text, questions_list)
    except Exception as e:
        logger.error(f"Failed to split exam sheet: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to analyze and split the answer sheet.")

    created: List[StudentAnswerResponse] = []

    for q in questions:
        q_id_str = str(q.id)
        extracted_text = answer_mapping.get(q_id_str, "")

        answer = StudentAnswer(
            question_id=q.id,
            student_identifier=student_identifier,
            answer_text=extracted_text,
            file_path=file_path,
            needs_ocr=needs_ocr_flag,
            status="extracted" if extracted_text else "pending",
        )
        db.add(answer)
        created.append(answer)

    await db.commit()

    answer_ids = [a.id for a in created if a.id]
    
    if background_tasks and answer_ids:
        from app.services.evaluation_task import bulk_evaluate_background
        background_tasks.add_task(bulk_evaluate_background, answer_ids, current_user.id)

    return {
        "message": f"Successfully split and created {len(created)} answers. AI evaluation started.",
        "answer_ids": answer_ids,
    }


# ── Helpers ──────────────────────────────────────────────────────────────────

def _validate_file(filename: str, size: int) -> None:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed_exts = {"pdf", "txt", "zip"}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{ext}'. Allowed: PDF, TXT, ZIP.",
        )
    if size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {MAX_FILE_SIZE_MB}MB.",
        )


async def _verify_question(db: AsyncSession, question_id: int) -> None:
    result = await db.execute(select(Question).where(Question.id == question_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found.")
