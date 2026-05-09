import json
import re

from openai import OpenAI, OpenAIError, RateLimitError

from app.config import OPENAI_API_KEY
from app.utils.prompts import get_extraction_prompt

client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


class ResumeExtractionError(Exception):
    pass


class ResumeExtractionConfigError(ResumeExtractionError):
    pass


class ResumeExtractionQuotaError(ResumeExtractionError):
    pass


class ResumeExtractionServiceError(ResumeExtractionError):
    pass


SECTION_ALIASES = {
    "skills": {"skills", "technical skills", "core skills", "core competencies", "competencies", "technologies", "tech stack"},
    "projects": {"projects", "personal projects", "academic projects", "key projects"},
    "experience": {"experience", "work experience", "professional experience", "employment history"},
    "education": {"education", "academic background"},
    "summary": {"summary", "profile", "professional summary", "objective"},
}


def _extract_email(text: str) -> str | None:
    match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    return match.group(0) if match else None


def _extract_phone(text: str) -> str | None:
    match = re.search(r"(\+?\d[\d\s\-\(\)]{8,}\d)", text)
    return match.group(0).strip() if match else None


def _extract_name(text: str) -> str | None:
    for line in text.splitlines():
        clean_line = line.strip()
        if not clean_line:
            continue
        if len(clean_line) > 60:
            continue
        if any(char.isdigit() for char in clean_line):
            continue
        if "@" in clean_line:
            continue
        words = clean_line.split()
        if 2 <= len(words) <= 4 and all(word.replace(".", "").isalpha() for word in words):
            return clean_line
    return None


def _normalize_heading(line: str) -> str:
    return re.sub(r"[^a-z\s]", "", line.lower()).strip()


def _canonical_section_name(line: str) -> str | None:
    normalized = _normalize_heading(line.rstrip(":"))
    for canonical_name, aliases in SECTION_ALIASES.items():
        if normalized in aliases:
            return canonical_name
    return None


def _is_heading(line: str) -> bool:
    normalized = _normalize_heading(line.rstrip(":"))
    if not normalized:
        return False
    return _canonical_section_name(line) is not None


def _is_separator(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    return re.search(r"[A-Za-z0-9]", stripped) is None


def _clean_skill_token(token: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", token.strip(" -•|,;:/\t"))
    if not cleaned:
        return None
    if len(cleaned) < 2 or len(cleaned) > 40:
        return None
    if re.fullmatch(r"[\W_]+", cleaned):
        return None
    if cleaned.isdigit():
        return None
    return cleaned


def _split_skill_candidates(line: str) -> list[str]:
    if not re.search(r"[,;|•]", line):
        return []

    normalized = line.replace("|", ",").replace("•", ",")
    if ":" in normalized and _canonical_section_name(normalized.split(":", 1)[0]):
        normalized = normalized.split(":", 1)[1]

    raw_tokens = re.split(r",|;|\u2022|\s{2,}", normalized)
    candidates = []
    for token in raw_tokens:
        cleaned = _clean_skill_token(token)
        if cleaned:
            candidates.append(cleaned)
    return candidates


def _extract_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current_section: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        section_name = _canonical_section_name(line)
        if section_name:
            current_section = section_name
            sections.setdefault(current_section, [])
            continue

        if current_section:
            sections[current_section].append(line)

    return sections


def _unique_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for value in values:
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result


def _extract_skills(text: str) -> list[str]:
    sections = _extract_sections(text)
    skills_lines = sections.get("skills", [])
    skills: list[str] = []

    for line in skills_lines:
        if _is_heading(line):
            break
        if _is_separator(line):
            break
        if len(line) > 120 and skills:
            break
        if not re.search(r"[,;|•]", line):
            continue
        skills.extend(_split_skill_candidates(line))

    if not skills:
        for line in text.splitlines():
            if ":" not in line:
                continue
            label, value = line.split(":", 1)
            if _canonical_section_name(label.strip()) == "skills":
                skills.extend(_split_skill_candidates(value))

    return _unique_preserve_order(skills)


def _extract_experience_years(text: str) -> int | None:
    match = re.search(r"(\d+)\+?\s+years?", text.lower())
    return int(match.group(1)) if match else None


def _extract_projects(text: str) -> list[str]:
    sections = _extract_sections(text)
    project_lines = sections.get("projects", [])
    projects = []

    for line in project_lines:
        if _is_heading(line):
            break
        if _is_separator(line):
            break
        cleaned = line.strip(" -•\t")
        if cleaned and len(cleaned) <= 160:
            projects.append(cleaned)
        if len(projects) >= 5:
            break

    if not projects:
        for line in text.splitlines():
            match = re.search(r"project\s*#?\s*\d+\s*:\s*(.+)", line, flags=re.IGNORECASE)
            if match:
                project_name = match.group(1).strip(" -•\t")
                if project_name:
                    projects.append(project_name)

    if not projects:
        experience_lines = sections.get("experience", [])
        action_pattern = re.compile(
            r"^(built|designed|developed|implemented|led|architected|created|optimized|established|contributed)\b",
            flags=re.IGNORECASE,
        )
        for line in experience_lines:
            cleaned = line.strip(" -•\t")
            if _is_heading(cleaned):
                continue
            if 40 <= len(cleaned) <= 180 and action_pattern.search(cleaned):
                projects.append(cleaned)
            if len(projects) >= 5:
                break

    return _unique_preserve_order(projects)


def _fallback_extract_resume_data(text: str, warning: str | None = None) -> dict:
    result = {
        "name": _extract_name(text),
        "email": _extract_email(text),
        "phone": _extract_phone(text),
        "skills": _extract_skills(text),
        "experience_years": _extract_experience_years(text),
        "projects": _extract_projects(text),
        "extraction_mode": "fallback",
    }
    if warning:
        result["warning"] = warning
    return result

def extract_resume_data(text: str):
    if not OPENAI_API_KEY or client is None:
        return _fallback_extract_resume_data(
            text,
            "OPENAI_API_KEY is missing. Returned locally extracted data instead.",
        )

    prompt = get_extraction_prompt(text)

    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0
        )
    except RateLimitError as exc:
        return _fallback_extract_resume_data(
            text,
            "OpenAI quota exceeded or billing is unavailable. Returned locally extracted data instead.",
        )
    except OpenAIError as exc:
        return _fallback_extract_resume_data(
            text,
            "OpenAI request failed. Returned locally extracted data instead.",
        )

    content = response.choices[0].message.content

    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            parsed["extraction_mode"] = "openai"
        return parsed
    except json.JSONDecodeError as exc:
        return _fallback_extract_resume_data(
            text,
            "The model returned invalid JSON. Returned locally extracted data instead.",
        )
