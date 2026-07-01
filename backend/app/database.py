from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker


SQLALCHEMY_DATABASE_URL = "sqlite:///./carreerpilote.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_schema():
    inspector = inspect(engine)
    if "job_hunt_sessions" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("job_hunt_sessions")}
    statements = []

    if "resume_profile_json" not in columns:
        statements.append(
            "ALTER TABLE job_hunt_sessions ADD COLUMN resume_profile_json TEXT NOT NULL DEFAULT '{}'"
        )

    if "results_json" not in columns:
        statements.append("ALTER TABLE job_hunt_sessions ADD COLUMN results_json TEXT NOT NULL DEFAULT '[]'")

    if "updated_at" not in columns:
        statements.append("ALTER TABLE job_hunt_sessions ADD COLUMN updated_at DATETIME")

    if statements:
        with engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
