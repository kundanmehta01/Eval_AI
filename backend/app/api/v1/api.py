from fastapi import APIRouter

from app.api.v1.routes import (
    auth,
    criteria,
    evaluation,
    exam,
    health,
    question,
    review,
    upload,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(exam.router)
api_router.include_router(question.router)
api_router.include_router(criteria.router)
api_router.include_router(upload.router)
api_router.include_router(evaluation.router)
api_router.include_router(review.router)
