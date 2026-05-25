"""
Database Initialization & Seed Data
=====================================
Creates all tables and inserts a default admin + demo exam on first run.
"""
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base, engine
from app.core.security import get_password_hash
from app.models import User, Exam, Question, Criteria

logger = logging.getLogger(__name__)


async def create_tables() -> None:
    """Create all tables if they don't exist."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified.")


async def seed_data(db: AsyncSession) -> None:
    """Insert demo data if database is empty."""
    # Check if any user exists
    result = await db.execute(select(User).limit(1))
    existing = result.scalar_one_or_none()
    if existing:
        logger.info("Database already seeded. Skipping.")
        return

    logger.info("Seeding database with demo data...")

    # ── Demo Teacher ──────────────────────────────────────────────────────────
    teacher = User(
        name="Dr. Priya Sharma",
        email="teacher@evalai.com",
        hashed_password=get_password_hash("Teacher@123"),
        role="teacher",
    )
    db.add(teacher)
    await db.flush()  # Get teacher.id

    # ── Demo Exam ─────────────────────────────────────────────────────────────
    exam = Exam(
        title="Computer Networks — Mid-Term 2024",
        description="Tests understanding of OSI model, TCP/IP, and networking fundamentals.",
        teacher_id=teacher.id,
    )
    db.add(exam)
    await db.flush()

    # ── Demo Question ─────────────────────────────────────────────────────────
    question = Question(
        exam_id=exam.id,
        question_text="Explain the OSI model and the function of each layer.",
        model_answer=(
            "The OSI (Open Systems Interconnection) model has 7 layers: "
            "Physical, Data Link, Network, Transport, Session, Presentation, and Application. "
            "The Physical layer handles hardware transmission. "
            "Data Link handles error detection and MAC addressing. "
            "Network layer routes packets using IP addresses. "
            "Transport layer ensures reliable delivery via TCP/UDP. "
            "Session layer manages connections between applications. "
            "Presentation layer handles encryption and data formatting. "
            "Application layer provides network services to end-users."
        ),
        total_marks=10,
        order=1,
    )
    db.add(question)
    await db.flush()

    # ── Criteria ──────────────────────────────────────────────────────────────
    criteria_data = [
        {
            "concept": "OSI model has 7 layers",
            "marks": 2,
            "min_similarity": 0.60,
            "keywords": ["layer", "seven", "7", "OSI"],
            "order": 1,
        },
        {
            "concept": "Physical layer handles hardware and electrical transmission",
            "marks": 1,
            "min_similarity": 0.55,
            "keywords": ["physical", "hardware", "electrical", "bits"],
            "order": 2,
        },
        {
            "concept": "Network layer routes packets using IP addresses",
            "marks": 2,
            "min_similarity": 0.60,
            "keywords": ["network", "routing", "IP", "packets"],
            "order": 3,
        },
        {
            "concept": "Transport layer provides reliable delivery via TCP or UDP",
            "marks": 2,
            "min_similarity": 0.60,
            "keywords": ["transport", "TCP", "UDP", "reliable", "delivery"],
            "order": 4,
        },
        {
            "concept": "Application layer provides network services to users",
            "marks": 3,
            "min_similarity": 0.55,
            "keywords": ["application", "HTTP", "FTP", "user", "services"],
            "order": 5,
        },
    ]

    for c in criteria_data:
        db.add(
            Criteria(
                question_id=question.id,
                concept=c["concept"],
                marks=c["marks"],
                min_similarity=c["min_similarity"],
                keywords=c["keywords"],
                order=c["order"],
            )
        )

    await db.commit()
    logger.info(
        "✅ Seed complete. "
        "Teacher: teacher@evalai.com / Teacher@123"
    )
