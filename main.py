
from fastapi import FastAPI

app = FastAPI(
    title="Smart Device AI Assistant",
    description="API for device troubleshooting and video translation",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "message": "Welcome to Smart Device AI Assistant API",
        "status": "running"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/diagnose")
def diagnose(device: str, problem: str):
    return {
        "device": device,
        "problem": problem,
        "message": "Your request was received successfully."
    }
