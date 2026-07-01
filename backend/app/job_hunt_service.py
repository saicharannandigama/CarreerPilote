from __future__ import annotations

import io
import json
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests
from docx import Document
from dotenv import load_dotenv
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


load_dotenv()

logger = logging.getLogger("carreerpilote.job_hunt")

OPEN_ROUTER_API = os.getenv("OPEN_ROUTER_API", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini").strip()
TAVILY_API = os.getenv("TAVILY_API", "").strip()
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
TAVILY_URL = "https://api.tavily.com/search"


@dataclass
class ResumeProfile:
    summary: str
    skills: list[str]
    experience_level: str
    target_keywords: list[str]
    strengths: list[str]
    keywords: list[str]


@dataclass
class JobCandidate:
    order: int
    title: str
    company: str
    location: str
    url: str | None
    snippet: str


@dataclass
class JobPackage:
    order: int
    title: str
    company: str
    location: str
    url: str | None
    match_score: int
    match_reason: str
    company_overview: str
    resume_snapshot: str
    resume_bullets: list[str]
    cover_letter: str
    interview_questions: list[str]


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def extract_resume_text(filename: str, raw_bytes: bytes) -> str:
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif suffix == ".docx":
        document = Document(io.BytesIO(raw_bytes))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    else:
        text = raw_bytes.decode("utf-8", errors="ignore")

    text = _normalize_text(text)
    if not text:
        raise ValueError("Resume file could not be read. Please upload a PDF, DOCX, or TXT resume with text content.")
    return text


def _parse_json_payload(raw_text: str) -> Any:
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        match = re.search(r"\[.*\]", raw_text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _openrouter_chat(messages: list[dict[str, str]], response_hint: str = "json") -> str:
    if not OPEN_ROUTER_API:
        raise RuntimeError("OPEN_ROUTER_API is not configured")

    response = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {OPEN_ROUTER_API}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost",
            "X-Title": "CareerPilot AI",
        },
        json={
            "model": OPENROUTER_MODEL,
            "messages": messages,
            "temperature": 0.4,
            "response_format": {"type": response_hint} if response_hint == "json" else None,
        },
        timeout=90,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _tavily_search(query: str, max_results: int = 8) -> list[dict[str, Any]]:
    if not TAVILY_API:
        return []

    response = requests.post(
        TAVILY_URL,
        json={
            "api_key": TAVILY_API,
            "query": query,
            "search_depth": "advanced",
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        },
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()
    return payload.get("results", []) or []


def _dedupe_candidates(candidates: list[JobCandidate]) -> list[JobCandidate]:
    seen: set[str] = set()
    unique: list[JobCandidate] = []
    for candidate in candidates:
        key = (candidate.url or f"{candidate.title}:{candidate.company}").lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def _build_candidates(job_title: str, city: str, resume_profile: ResumeProfile) -> list[JobCandidate]:
    search_queries = [
        f"{job_title} jobs in {city}",
        f"{job_title} hiring {city} site:greenhouse.io OR site:lever.co OR site:workable.com",
        f"{job_title} careers {city}",
    ]

    raw_results: list[dict[str, Any]] = []
    for query in search_queries:
      try:
        raw_results.extend(_tavily_search(query, max_results=6))
      except Exception as exc:  # noqa: BLE001
        logger.warning("Tavily search failed for %s: %s", query, exc)

    candidates: list[JobCandidate] = []
    for order, result in enumerate(raw_results, start=1):
        title = _normalize_text(str(result.get("title") or job_title))
        company = _normalize_text(str(result.get("author") or result.get("source") or _guess_company(title)))
        location = _normalize_text(str(result.get("location") or city))
        url = result.get("url")
        snippet = _normalize_text(str(result.get("content") or result.get("raw_content") or ""))
        candidates.append(JobCandidate(order=order, title=title, company=company, location=location, url=url, snippet=snippet))

    candidates = _dedupe_candidates(candidates)

    if not candidates:
        candidates = [
            JobCandidate(
                order=1,
                title=f"{job_title} at Career Growth Company",
                company="Career Growth Company",
                location=city,
                url=None,
                snippet="Fallback candidate generated because live search returned no results.",
            )
        ]

    return candidates


def _guess_company(title: str) -> str:
    parts = re.split(r"\s+-\s+|\s+at\s+", title, flags=re.IGNORECASE)
    if len(parts) > 1:
        return parts[-1].strip()
    return "CareerPilot Match"


def _summarize_resume(resume_text: str, job_title: str, city: str) -> ResumeProfile:
    snippet = resume_text[:9000]
    prompt = f"""
You are the CareerPilot resume analyst.
Read the resume and return compact JSON only with keys:
summary, skills, experience_level, target_keywords, strengths, keywords.

Context:
Target job title: {job_title}
Target city/state: {city}

Resume:
{snippet}
""".strip()

    try:
        content = _openrouter_chat(
            [
                {"role": "system", "content": "You output valid JSON only."},
                {"role": "user", "content": prompt},
            ]
        )
        payload = _parse_json_payload(content)
        return ResumeProfile(
            summary=str(payload.get("summary", "")),
            skills=list(payload.get("skills", []))[:12],
            experience_level=str(payload.get("experience_level", "Unknown")),
            target_keywords=list(payload.get("target_keywords", []))[:12],
            strengths=list(payload.get("strengths", []))[:8],
            keywords=list(payload.get("keywords", []))[:20],
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Resume analysis fallback used: %s", exc)
        lines = [line.strip() for line in resume_text.split(".") if line.strip()][:3]
        keywords = re.findall(r"[A-Za-z][A-Za-z0-9+#.-]{2,}", resume_text)
        unique_keywords = []
        for keyword in keywords:
            lowered = keyword.lower()
            if lowered not in unique_keywords:
                unique_keywords.append(lowered)
        return ResumeProfile(
            summary=" ".join(lines[:2])[:360],
            skills=unique_keywords[:10],
            experience_level="Fresher" if len(resume_text) < 2500 else "Early career",
            target_keywords=[job_title, city],
            strengths=unique_keywords[:5],
            keywords=unique_keywords[:15],
        )


def _score_candidate(candidate: JobCandidate, resume_profile: ResumeProfile, job_title: str, city: str) -> int:
    score = 0
    haystack = f"{candidate.title} {candidate.company} {candidate.snippet} {candidate.location}".lower()
    terms = [job_title.lower(), city.lower(), *[item.lower() for item in resume_profile.keywords[:10]], *[item.lower() for item in resume_profile.skills[:10]]]
    for term in terms:
        if term and term in haystack:
            score += 12 if term in {job_title.lower(), city.lower()} else 6
    return min(score, 100)


def _choose_top_jobs(candidates: list[JobCandidate], resume_profile: ResumeProfile, job_title: str, city: str) -> list[dict[str, Any]]:
    prompt_candidates = [
        {
            "order": candidate.order,
            "title": candidate.title,
            "company": candidate.company,
            "location": candidate.location,
            "url": candidate.url,
            "snippet": candidate.snippet[:900],
            "local_score": _score_candidate(candidate, resume_profile, job_title, city),
        }
        for candidate in candidates[:15]
    ]

    prompt = f"""
You are the CareerPilot job ranking agent.
Select the best 5 jobs from the provided list for this resume.
Return JSON only with key selected_jobs. Each item must contain order, match_score, and match_reason.

Resume profile:
{json.dumps(resume_profile.__dict__, ensure_ascii=False)}

Job title: {job_title}
City/state: {city}

Candidates:
{json.dumps(prompt_candidates, ensure_ascii=False)}
""".strip()

    try:
        content = _openrouter_chat(
            [
                {"role": "system", "content": "You output valid JSON only."},
                {"role": "user", "content": prompt},
            ]
        )
        payload = _parse_json_payload(content)
        selected_jobs = payload.get("selected_jobs", [])
        if selected_jobs:
            return selected_jobs[:5]
    except Exception as exc:  # noqa: BLE001
        logger.warning("AI ranking fallback used: %s", exc)

    fallback = sorted(
        prompt_candidates,
        key=lambda item: (item["local_score"], len(item["snippet"])),
        reverse=True,
    )[:5]
    return [
        {
            "order": item["order"],
            "match_score": max(item["local_score"], 55),
            "match_reason": "Best local match based on role, city, and resume keyword overlap.",
        }
        for item in fallback
    ]


def _company_research(company: str, title: str, city: str) -> str:
    try:
        results = _tavily_search(f"{company} company culture mission values careers", max_results=4)
        if not results:
            return ""
        return "\n".join(f"- {item.get('title', '')}: {item.get('content', '')}" for item in results if item.get("content"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Company research fallback used: %s", exc)
        return ""


def _generate_job_package(candidate: JobCandidate, resume_profile: ResumeProfile, job_title: str, city: str, match_score: int, match_reason: str) -> JobPackage:
    company_research = _company_research(candidate.company, candidate.title, city)
    prompt = f"""
You are one specialist in the CareerPilot multi-agent system.
Create a polished job recommendation package in JSON only.

Return keys:
company_overview, resume_snapshot, resume_bullets, cover_letter, interview_questions.

Requirements:
- company_overview: 2 to 4 concise sentences
- resume_snapshot: 4 to 6 lines of role-aligned resume rewrite text
- resume_bullets: exactly 5 bullet points
- cover_letter: 3 short paragraphs with a professional tone
- interview_questions: exactly 6 popular interview questions

Resume profile:
{json.dumps(resume_profile.__dict__, ensure_ascii=False)}

Target role: {job_title}
Target city/state: {city}

Selected job:
{json.dumps(candidate.__dict__, ensure_ascii=False)}

Company research:
{company_research or 'Not available'}
""".strip()

    try:
        content = _openrouter_chat(
            [
                {"role": "system", "content": "You output valid JSON only."},
                {"role": "user", "content": prompt},
            ]
        )
        payload = _parse_json_payload(content)
        return JobPackage(
            order=candidate.order,
            title=candidate.title,
            company=candidate.company,
            location=candidate.location,
            url=candidate.url,
            match_score=int(payload.get("match_score", match_score)),
            match_reason=str(payload.get("match_reason", match_reason)),
            company_overview=str(payload.get("company_overview", "")),
            resume_snapshot=str(payload.get("resume_snapshot", "")),
            resume_bullets=[str(item) for item in payload.get("resume_bullets", [])][:5],
            cover_letter=str(payload.get("cover_letter", "")),
            interview_questions=[str(item) for item in payload.get("interview_questions", [])][:6],
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Package generation fallback used: %s", exc)
        return JobPackage(
            order=candidate.order,
            title=candidate.title,
            company=candidate.company,
            location=candidate.location,
            url=candidate.url,
            match_score=match_score,
            match_reason=match_reason,
            company_overview=f"{candidate.company} appears to be a strong fit for this role in {city}.",
            resume_snapshot=f"Tailored summary for {job_title} based on resume strengths and the target role.",
            resume_bullets=[
                f"Align resume headline to {job_title} work.",
                f"Highlight skills relevant to {candidate.company}.",
                f"Emphasize measurable impact and projects.",
                f"Showcase tools matching the job description.",
                f"Keep experience concise and role-specific.",
            ],
            cover_letter=(
                f"Dear Hiring Manager,\n\nI am excited to apply for {candidate.title} at {candidate.company}. "
                f"My background and project experience map well to this opportunity in {city}.\n\n"
                "I would welcome the chance to contribute with focus, speed, and ownership.\n\n"
                "Sincerely,\nCareerPilot Candidate"
            ),
            interview_questions=[
                "Tell us about yourself and your background.",
                f"Why are you interested in {candidate.company}?",
                f"How do you approach problems in a {job_title} role?",
                "Describe a project where you delivered measurable impact.",
                "How do you work under deadlines and changing priorities?",
                "What would your first 90 days look like?",
            ],
        )


def build_job_packages(resume_text: str, job_title: str, city: str) -> tuple[ResumeProfile, list[JobPackage], list[JobCandidate]]:
    resume_profile = _summarize_resume(resume_text, job_title, city)
    candidates = _build_candidates(job_title, city, resume_profile)
    selections = _choose_top_jobs(candidates, resume_profile, job_title, city)

    candidate_lookup = {candidate.order: candidate for candidate in candidates}
    packages: list[JobPackage] = []

    with ThreadPoolExecutor(max_workers=min(5, len(selections) or 1)) as executor:
        future_map = {}
        for selection in selections[:5]:
            candidate = candidate_lookup.get(int(selection.get("order", 0)))
            if not candidate:
                continue
            future = executor.submit(
                _generate_job_package,
                candidate,
                resume_profile,
                job_title,
                city,
                int(selection.get("match_score", 70)),
                str(selection.get("match_reason", "Strong local match.")),
            )
            future_map[future] = candidate.order

        for future in as_completed(future_map):
            packages.append(future.result())

    packages = sorted(packages, key=lambda item: item.match_score, reverse=True)[:5]
    for index, package in enumerate(packages, start=1):
        package.order = index
    return resume_profile, packages, candidates


def package_to_dict(package: JobPackage) -> dict[str, Any]:
    return {
        "order": package.order,
        "title": package.title,
        "company": package.company,
        "location": package.location,
        "url": package.url,
        "match_score": package.match_score,
        "match_reason": package.match_reason,
        "company_overview": package.company_overview,
        "resume_snapshot": package.resume_snapshot,
        "resume_bullets": package.resume_bullets,
        "cover_letter": package.cover_letter,
        "interview_questions": package.interview_questions,
    }


def build_pdf_bytes(job_package: JobPackage, resume_profile: ResumeProfile, job_title: str, city: str) -> bytes:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="CareerPilotTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            textColor=colors.HexColor("#0F1B2D"),
            leading=28,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CareerPilotHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            textColor=colors.HexColor("#114B8A"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CareerPilotBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=10.2,
            leading=14,
            textColor=colors.HexColor("#18243A"),
            spaceAfter=5,
        )
    )

    story: list[Any] = []

    header = Table(
        [[
            Paragraph("CareerPilot AI", styles["CareerPilotTitle"]),
            Paragraph(f"<b>Match Score</b><br/>{job_package.match_score}/100", styles["CareerPilotBody"]),
        ]],
        colWidths=[4.9 * inch, 1.9 * inch],
    )
    header.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EAF2FF")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#B7C8E6")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D5E0F2")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(header)
    story.append(Spacer(1, 0.18 * inch))
    story.append(Paragraph(f"{job_package.title} • {job_package.company} • {job_package.location}", styles["CareerPilotHeading"]))
    if job_package.url:
        story.append(Paragraph(f'<a href="{job_package.url}">{job_package.url}</a>', styles["CareerPilotBody"]))
    story.append(Spacer(1, 0.08 * inch))

    summary_block = Table(
        [[
            Paragraph(
                f"<b>Resume Profile</b><br/>{resume_profile.summary or 'Profile summary unavailable.'}",
                styles["CareerPilotBody"],
            ),
            Paragraph(
                f"<b>Match Reason</b><br/>{job_package.match_reason}",
                styles["CareerPilotBody"],
            ),
        ]],
        colWidths=[3.4 * inch, 3.4 * inch],
    )
    summary_block.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#D7DFEA")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(summary_block)

    story.append(Paragraph("Company Overview", styles["CareerPilotHeading"]))
    story.append(Paragraph(job_package.company_overview or "Company overview unavailable.", styles["CareerPilotBody"]))

    story.append(Paragraph("Tailored Resume Snapshot", styles["CareerPilotHeading"]))
    story.append(Paragraph(job_package.resume_snapshot or "No tailored resume snapshot returned.", styles["CareerPilotBody"]))
    if job_package.resume_bullets:
        for bullet in job_package.resume_bullets:
            story.append(Paragraph(f"• {bullet}", styles["CareerPilotBody"]))

    story.append(Paragraph("Cover Letter", styles["CareerPilotHeading"]))
    for paragraph in (job_package.cover_letter or "").split("\n\n"):
        cleaned = paragraph.strip()
        if cleaned:
            story.append(Paragraph(cleaned.replace("\n", "<br/>") , styles["CareerPilotBody"]))

    story.append(Paragraph("Popular Interview Questions", styles["CareerPilotHeading"]))
    for question in job_package.interview_questions:
        story.append(Paragraph(f"• {question}", styles["CareerPilotBody"]))

    story.append(Spacer(1, 0.16 * inch))
    footer = Table(
        [[Paragraph(f"Target role: {job_title} • Target location: {city}", styles["CareerPilotBody"])]]
    )
    footer.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F8FD")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#D7DFEA")),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(footer)

    document.build(story)
    return buffer.getvalue()