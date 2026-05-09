from datetime import date

def get_extraction_prompt(text: str) -> str:
    today = date.today().strftime("%B %Y")

    return f"""
You are a highly accurate resume parsing engine.

Extract structured information from the resume text below.

Return ONLY valid JSON. No explanations, comments, or extra text.

------------------------
GENERAL RULES:
------------------------
- Extract only explicitly present information.
- Do NOT hallucinate or infer missing data.
- If missing → return null (scalars) or [] (arrays).
- Normalize values (trim spaces, remove punctuation noise).
- Deduplicate entries (skills, experience, etc.).
- Ignore PDF noise (broken lines, headers, footers).
- Preserve original wording wherever possible.

------------------------
NAME:
------------------------
- Extract full name from top of resume.
- Prefer first prominent line before contact info.
- Do NOT extract role/company as name.

------------------------
HEADLINE:
------------------------
- Extract short professional title near top.
- Do NOT extract summary paragraphs.
- If only a paragraph exists → return null.

------------------------
CONTACT:
------------------------
- Extract email, phone, and location from header.
- Extract links:
  - LinkedIn → links.linkedin
  - GitHub → links.github
  - Portfolio/personal → links.portfolio
  - Others → links.other[]
- Do NOT guess missing links.

------------------------
SKILLS:
------------------------
- Extract ONLY hard technical skills:
  languages, frameworks, tools, databases, cloud, AI/ML.
- Ignore category headers.
- Exclude soft skills and generic verbs.
- Include only meaningful, standalone technologies.
- Deduplicate and normalize.

------------------------
EXPERIENCE:
------------------------
- Extract each job separately.
- Split using date ranges or company/role boundaries.
- If company and role appear on different lines → combine logically.
- If multiple roles under same company → separate entries.
- Extract:
  company, role, location, start_date, end_date.
- Preserve date strings EXACTLY as found.
- Extract bullet points under each role as "highlights".
- Ensure NO duplicate or merged entries.
- Order experience from most recent to oldest.

------------------------
EXPERIENCE_YEARS:
------------------------
- Calculate ONLY from extracted experience.
- Ignore self-declared values.
- Handle overlapping roles (union, not sum).
- Treat "Present"/"Current" as {today}.
- If dates missing → null.

------------------------
PROJECTS:
------------------------
- If "Projects" section exists → extract only from there.
- Else if explicitly labeled inside experience → extract.
- Else → [].
- Do NOT infer projects from responsibilities.
- Extract:
  name, description (1 line), highlights.
- Extract tech_stack ONLY if explicitly mentioned.

------------------------
EDUCATION:
------------------------
- Extract institution, degree, field, location, dates, grade.
- Split combined fields logically.
- Preserve original values.
- Order from most recent to oldest.

------------------------
CERTIFICATIONS:
------------------------
- Extract certifications, courses, or licenses ONLY if explicitly listed.
- Include issuer if present.
- Exclude skills or tools.
- Return [] if none.

------------------------
LOCATION:
------------------------
- Extract candidate location ONLY from header.
- Ignore job/education locations.

------------------------
FINAL OUTPUT FORMAT:
------------------------
{{
  "name": null,
  "email": null,
  "phone": null,
  "location": null,
  "headline": null,

  "links": {{
    "linkedin": null,
    "github": null,
    "portfolio": null,
    "other": []
  }},

  "skills": [],

  "experience_years": null,

  "experience": [
    {{
      "company": null,
      "role": null,
      "location": null,
      "start_date": null,
      "end_date": null,
      "highlights": []
    }}
  ],

  "projects": [
    {{
      "name": null,
      "description": null,
      "tech_stack": [],
      "highlights": []
    }}
  ],

  "education": [
    {{
      "institution": null,
      "degree": null,
      "field": null,
      "location": null,
      "start_date": null,
      "end_date": null,
      "grade": null
    }}
  ],

  "certifications": []
}}

------------------------
RESUME TEXT:
------------------------
{text}
"""