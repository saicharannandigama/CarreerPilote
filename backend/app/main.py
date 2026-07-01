import json
import logging
from datetime import datetime

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import desc
from sqlalchemy.orm import Session

from .auth import ALGORITHM, SECRET_KEY, create_access_token, hash_password, verify_password
from .database import Base, ensure_schema, engine, get_db
from .job_hunt_service import (
    JobPackage,
    ResumeProfile,
    build_job_packages,
    build_pdf_bytes,
    extract_resume_text,
    package_to_dict,
)
from .models import JobHuntSession, User
from .schemas import (
    JobHuntJob,
    JobHuntSessionCreateResponse,
    JobHuntSessionDetail,
    JobHuntSessionSummary,
    TokenData,
    UserCreate,
    UserLogin,
    UserRead,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("carreerpilote.api")

Base.metadata.create_all(bind=engine)
ensure_schema()

app = FastAPI(title="CareerPilot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def normalize_text(value: str) -> str:
    return " ".join(value.split()).strip()


def serialize_user(user: User) -> UserRead:
    return UserRead.model_validate(user)


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email.lower()).first()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        if not email:
            raise credentials_exception
    except JWTError as exc:
        raise credentials_exception from exc

    user = get_user_by_email(db, email)
    if not user:
        raise credentials_exception
    return user


def session_jobs_from_record(session: JobHuntSession) -> list[JobHuntJob]:
    raw_jobs = json.loads(session.results_json or "[]")
    return [JobHuntJob.model_validate(job) for job in raw_jobs]


def serialize_session_summary(session: JobHuntSession) -> JobHuntSessionSummary:
    return JobHuntSessionSummary(
        id=session.id,
        title=session.title,
        city=session.city,
        resume_filename=session.resume_filename,
        result_count=len(session_jobs_from_record(session)),
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat(),
    )


def serialize_session_detail(session: JobHuntSession) -> JobHuntSessionDetail:
    jobs = session_jobs_from_record(session)
    return JobHuntSessionDetail(
        id=session.id,
        title=session.title,
        city=session.city,
        resume_filename=session.resume_filename,
        result_count=len(jobs),
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat(),
        jobs=jobs,
    )


def job_package_from_payload(payload: dict[str, object]) -> JobPackage:
    return JobPackage(
        order=int(payload.get("order", 1)),
        title=str(payload.get("title", "")),
        company=str(payload.get("company", "")),
        location=str(payload.get("location", "")),
        url=payload.get("url") if isinstance(payload.get("url"), str) else None,
        match_score=int(payload.get("match_score", 0)),
        match_reason=str(payload.get("match_reason", "")),
        company_overview=str(payload.get("company_overview", "")),
        resume_snapshot=str(payload.get("resume_snapshot", "")),
        resume_bullets=[str(item) for item in (payload.get("resume_bullets") or [])],
        cover_letter=str(payload.get("cover_letter", "")),
        interview_questions=[str(item) for item in (payload.get("interview_questions") or [])],
    )


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/auth/signup", response_model=TokenData)
def signup(payload: UserCreate, db: Session = Depends(get_db)):
    email = payload.email.lower()
    existing_user = get_user_by_email(db, email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.email)
    return TokenData(access_token=token, user=serialize_user(user))


@app.post("/api/auth/login", response_model=TokenData)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = get_user_by_email(db, payload.email.lower())
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(user.email)
    return TokenData(access_token=token, user=serialize_user(user))


@app.get("/api/auth/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)):
    return serialize_user(current_user)


@app.get("/api/job-hunts", response_model=list[JobHuntSessionSummary])
def list_job_hunts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = (
        db.query(JobHuntSession)
        .filter(JobHuntSession.user_id == current_user.id)
        .order_by(desc(JobHuntSession.created_at))
        .all()
    )
    return [serialize_session_summary(session) for session in sessions]


@app.get("/api/job-hunts/{session_id}", response_model=JobHuntSessionDetail)
def get_job_hunt(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(JobHuntSession)
        .filter(JobHuntSession.id == session_id, JobHuntSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Job hunt session not found")
    return serialize_session_detail(session)


@app.post("/api/job-hunts", response_model=JobHuntSessionCreateResponse)
async def create_job_hunt(
    job_title: str = Form(...),
    city: str = Form(...),
    resume_file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        raw_bytes = await resume_file.read()
        resume_text = extract_resume_text(resume_file.filename or "resume.txt", raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Resume extraction failed")
        raise HTTPException(status_code=500, detail="Unable to read the resume file") from exc

    session = JobHuntSession(
        user_id=current_user.id,
        title=normalize_text(job_title),
        city=normalize_text(city),
        resume_filename=resume_file.filename or "resume",
        resume_text=resume_text,
        resume_profile_json="{}",
        results_json="[]",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    try:
        resume_profile, packages, _ = build_job_packages(resume_text, session.title, session.city)
        session.resume_profile_json = json.dumps(resume_profile.__dict__, ensure_ascii=False)
        session.results_json = json.dumps([package_to_dict(package) for package in packages], ensure_ascii=False)
        session.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(session)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Job hunt generation failed")
        raise HTTPException(status_code=502, detail="Unable to generate job hunt recommendations") from exc

    jobs = session_jobs_from_record(session)
    return JobHuntSessionCreateResponse(
        id=session.id,
        title=session.title,
        city=session.city,
        resume_filename=session.resume_filename,
        result_count=len(jobs),
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat(),
        jobs=jobs,
    )


@app.get("/api/job-hunts/{session_id}/jobs/{job_order}/pdf")
def download_job_pdf(
    session_id: int,
    job_order: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(JobHuntSession)
        .filter(JobHuntSession.id == session_id, JobHuntSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Job hunt session not found")

    job_payloads = json.loads(session.results_json or "[]")
    selected_payload = next((item for item in job_payloads if int(item.get("order", 0)) == job_order), None)
    if not selected_payload:
        raise HTTPException(status_code=404, detail="Job package not found")

    package = job_package_from_payload(selected_payload)
    profile_data = json.loads(session.resume_profile_json or "{}")
    resume_profile = ResumeProfile(
        summary=str(profile_data.get("summary", session.resume_text[:320])),
        skills=[str(item) for item in profile_data.get("skills", [])],
        experience_level=str(profile_data.get("experience_level", "Unknown")),
        target_keywords=[str(item) for item in profile_data.get("target_keywords", [])],
        strengths=[str(item) for item in profile_data.get("strengths", [])],
        keywords=[str(item) for item in profile_data.get("keywords", [])],
    )

    pdf_bytes = build_pdf_bytes(package, resume_profile, session.title, session.city)
    filename = f"CareerPilot-{session.title[:40].replace(' ', '-')}-{package.company[:30].replace(' ', '-')}.pdf"
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
