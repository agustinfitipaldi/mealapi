from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import menus

app = FastAPI(
    title="mealapi",
    description="UCSB Dining Hall Menu API",
    version="1.0.0"
)

# CORS for mobile apps
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this in production if needed
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(menus.router)

@app.get("/")
def root():
    return {"status": "ok", "message": "mealapi"}

@app.get("/health")
def health():
    return {"status": "healthy"}
