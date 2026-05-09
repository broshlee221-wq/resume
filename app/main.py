from fastapi import FastAPI
from app.routes import resume

app = FastAPI()

app.include_router(resume.router, prefix="/resume")

@app.get("/")
def root():
    return {"message": "Resume Parser API Running"}