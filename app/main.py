
from fastapi import FastAPI
from app.api.routes import router

app = FastAPI(
    title="AI SRE Agent",
    description="AI-powered infrastructure incident investigation",
    version="1.0.0"
)

app.include_router(router)
