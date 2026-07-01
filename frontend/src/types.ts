export type AuthPayload = {
  full_name: string
  email: string
  password: string
}

export type LoginPayload = {
  email: string
  password: string
}

export type User = {
  id: number
  full_name: string
  email: string
}

export type AuthResponse = {
  access_token: string
  token_type: string
  user: User
}

export type JobHuntJob = {
  order: number
  title: string
  company: string
  location: string
  url?: string | null
  match_score: number
  match_reason: string
  company_overview: string
  resume_snapshot: string
  resume_bullets: string[]
  cover_letter: string
  interview_questions: string[]
}

export type JobHuntSessionSummary = {
  id: number
  title: string
  city: string
  resume_filename: string
  result_count: number
  created_at: string
  updated_at: string
}

export type JobHuntSessionDetail = JobHuntSessionSummary & {
  jobs: JobHuntJob[]
}
