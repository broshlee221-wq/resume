from pydantic import BaseModel

class ResumeResponse(BaseModel):
    skills: list
    experience_years: int | None
    projects: list