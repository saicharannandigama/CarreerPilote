from pydantic import BaseModel, ConfigDict, EmailStr, Field


class JobHuntJob(BaseModel):
    order: int
    title: str
    company: str
    location: str
    url: str | None = None
    match_score: int
    match_reason: str
    company_overview: str
    resume_snapshot: str
    resume_bullets: list[str]
    cover_letter: str
    interview_questions: list[str]


class JobHuntSessionCreateResponse(BaseModel):
    id: int
    title: str
    city: str
    resume_filename: str
    result_count: int
    created_at: str
    updated_at: str
    jobs: list[JobHuntJob]


class JobHuntSessionSummary(BaseModel):
    id: int
    title: str
    city: str
    resume_filename: str
    result_count: int
    created_at: str
    updated_at: str


class JobHuntSessionDetail(JobHuntSessionCreateResponse):
    pass


class JobHuntJob(BaseModel):
    order: int
    title: str
    company: str
    location: str
    url: str | None = None
    match_score: int
    match_reason: str
    company_overview: str
    resume_snapshot: str
    resume_bullets: list[str]
    cover_letter: str
    interview_questions: list[str]


class JobHuntSessionCreateResponse(BaseModel):
    id: int
    title: str
    city: str
    resume_filename: str
    result_count: int
    created_at: str
    updated_at: str
    jobs: list[JobHuntJob]


class JobHuntSessionSummary(BaseModel):
    id: int
    title: str
    city: str
    resume_filename: str
    result_count: int
    created_at: str
    updated_at: str


class JobHuntSessionDetail(JobHuntSessionCreateResponse):
    pass


class UserBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserRead(UserBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class TokenData(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead

