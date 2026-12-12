
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.field import router as field_router
from app.score import router as score_router

app = FastAPI(title="RIP Risk Intelligence Platform")
app.include_router(score_router)
app.include_router(field_router)  

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # front-end address
    allow_methods=["*"],
    allow_headers=["*"],
)

 
@app.get("/")
def home():
    return {"message": "RIP Platform is running"}

@app.get("/health")
def health():
    return {"status": "ok"}
    