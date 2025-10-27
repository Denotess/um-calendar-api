# app.py
from pathlib import Path
from fastapi import FastAPI, HTTPException, Response, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import mimetypes, asyncio, os
import getFiles, getLinks
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
API_TOKEN = os.getenv("API_TOKEN")

if not API_TOKEN:
    raise ValueError("API_TOKEN not found in environment variables!")

security = HTTPBearer()

ROOT = Path(__file__).resolve().parent
CAL_DIR = (ROOT / "calendars").resolve()

mimetypes.add_type("text/calendar; charset=utf-8", ".ics")

@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(getFiles.saveFiles)

    task = asyncio.create_task(update_calendars_task())

    yield

    task.cancel()

async def update_calendars_task():
    while True:
        try:
            print(f"[{datetime.now()}] Starting calendar update...")
            await asyncio.to_thread(getFiles.saveFiles)
            print(f"[{datetime.now()}] Update completed")

        except Exception as e:
            print(f"[{datetime.now()}] Error: {e}")
        await asyncio.sleep(3600)  # Update every hour

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid token")
    return credentials.credentials

@app.get("/names.json")
def names_json(token: str = Depends(verify_token)):

    CAL_DIR.mkdir(parents=True, exist_ok=True)
    names = sorted(p.stem for p in CAL_DIR.glob("*.ics"))
    return names

@app.get("/cal/{name}")
def serve_ics(name: str, token: str = Depends(verify_token)):

    safe_name = Path(name).name + ".ics"
    file_path = CAL_DIR / safe_name
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="ICS not found")
    
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": "inline"}

    )

@app.get("/health")
def health_check():
    return {"status": "healthy"}
