"""Course enrollment REST API using FastAPI, SQLAlchemy and Neon PostgreSQL."""
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, UniqueConstraint, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

load_dotenv()


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_student_course"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), nullable=False)
    course: Mapped[Course] = relationship()


class StudentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class CourseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(default="", max_length=500)


class EnrollmentCreate(BaseModel):
    student_id: int = Field(gt=0)
    course_id: int = Field(gt=0)


def create_app(database_url: str | None = None) -> FastAPI:
    url = database_url or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is missing. Copy .env.example to .env and add the Neon connection string.")
    # Neon supplies postgresql://, but SQLAlchemy needs an explicit Psycopg 3 driver.
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]

    engine = create_engine(url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Small learning project: create tables on start. Use Alembic migrations in production.
        Base.metadata.create_all(bind=engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="Course Enrollment API (Neon PostgreSQL)",
        version="2.0.0",
        description="Students, courses and enrollments persisted in NeonDB.",
        lifespan=lifespan,
    )

    def get_db():
        with SessionLocal() as db:
            yield db

    @app.get("/health", tags=["Health"])
    def health(db: Session = Depends(get_db)):
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}

    @app.post("/students", status_code=status.HTTP_201_CREATED, tags=["Students"])
    def create_student(payload: StudentCreate, db: Session = Depends(get_db)):
        student = Student(name=payload.name)
        db.add(student)
        db.commit()
        db.refresh(student)
        return {"id": student.id, "name": student.name}

    @app.post("/courses", status_code=status.HTTP_201_CREATED, tags=["Courses"])
    def create_course(payload: CourseCreate, db: Session = Depends(get_db)):
        course = Course(**payload.model_dump())
        db.add(course)
        db.commit()
        db.refresh(course)
        return {"id": course.id, "title": course.title, "description": course.description}

    @app.get("/courses", tags=["Courses"])
    def get_courses(db: Session = Depends(get_db)):
        courses = db.scalars(select(Course).order_by(Course.id)).all()
        return [{"id": c.id, "title": c.title, "description": c.description} for c in courses]

    @app.post("/enroll", status_code=status.HTTP_201_CREATED, tags=["Enrollments"])
    def enroll(payload: EnrollmentCreate, db: Session = Depends(get_db)):
        if db.get(Student, payload.student_id) is None:
            raise HTTPException(status_code=404, detail="Student not found")
        if db.get(Course, payload.course_id) is None:
            raise HTTPException(status_code=404, detail="Course not found")
        if db.scalar(select(Enrollment.id).where(
            Enrollment.student_id == payload.student_id,
            Enrollment.course_id == payload.course_id,
        )) is not None:
            raise HTTPException(status_code=409, detail="Student is already enrolled in this course")

        enrollment = Enrollment(**payload.model_dump())
        db.add(enrollment)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            # A second concurrent request may race the pre-check; rely on DB uniqueness.
            if getattr(exc.orig, "sqlstate", None) == "23505" or "UNIQUE constraint failed" in str(exc.orig):
                raise HTTPException(status_code=409, detail="Student is already enrolled in this course") from exc
            raise
        db.refresh(enrollment)
        return {"enrollment_id": enrollment.id, "student_id": enrollment.student_id, "course_id": enrollment.course_id}

    @app.get("/students/{student_id}/courses", tags=["Enrollments"])
    def student_courses(student_id: int, db: Session = Depends(get_db)):
        if db.get(Student, student_id) is None:
            raise HTTPException(status_code=404, detail="Student not found")
        rows = db.execute(
            select(Enrollment.id, Course.id, Course.title, Course.description)
            .join(Course, Enrollment.course_id == Course.id)
            .where(Enrollment.student_id == student_id)
            .order_by(Enrollment.id)
        ).all()
        return {"student_id": student_id, "courses": [
            {"enrollment_id": row[0], "course_id": row[1], "title": row[2], "description": row[3]}
            for row in rows
        ]}

    @app.delete("/enroll/{enrollment_id}", tags=["Enrollments"])
    def cancel_enrollment(enrollment_id: int, db: Session = Depends(get_db)):
        enrollment = db.get(Enrollment, enrollment_id)
        if enrollment is None:
            raise HTTPException(status_code=404, detail="Enrollment not found")
        db.delete(enrollment)
        db.commit()
        return {"message": "Enrollment deleted successfully", "enrollment_id": enrollment_id}

    return app


# Normal startup uses NeonDB DATABASE_URL from .env.
# Tests may call create_app() with a separate, temporary test database.
app = create_app()
