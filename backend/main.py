import json
import os
import re
import secrets
import shutil
import tempfile
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pptx import Presentation
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

import slide_images
import tts

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

STATIC = BASE / "static"
SLIDES_DIR, AUDIO_DIR = STATIC / "slides", STATIC / "audio"
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", BASE.parent / "frontend" / "dist"))
for d in (SLIDES_DIR, AUDIO_DIR):
    d.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
MAX_SLIDES = int(os.getenv("MAX_SLIDES", "40"))
FILE_TTL_HOURS = float(os.getenv("FILE_TTL_HOURS", "24"))
LIMITS = {  # per visitor IP per hour; 0 = unlimited
    "upload": int(os.getenv("LIMIT_UPLOADS_PER_HOUR", "20")),
    "script": int(os.getenv("LIMIT_SCRIPTS_PER_HOUR", "150")),
    "audio": int(os.getenv("LIMIT_AUDIO_PER_HOUR", "80")),
}
OWNER_COOKIE = "ss_owner"

app = FastAPI(title="Slidesync.ai")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# ---------- database ----------
engine = create_engine(f"sqlite:///{BASE / 'tts_history.db'}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class SynthesisHistory(Base):
    __tablename__ = "synthesis_history"
    id = Column(Integer, primary_key=True, index=True)
    ssml = Column(Text, nullable=False)
    owner = Column(String, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class SharedProject(Base):
    __tablename__ = "shared_projects"
    id = Column(String, primary_key=True, index=True)
    project_data = Column(Text, nullable=False)
    owner = Column(String, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


Base.metadata.create_all(bind=engine)
with engine.begin() as conn:  # older local databases have no owner column
    for table in ("synthesis_history", "shared_projects"):
        if "owner" not in {c["name"] for c in inspect(conn).get_columns(table)}:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN owner VARCHAR"))

# ---------- Groq (optional) ----------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
groq_client = None
if GROQ_API_KEY:
    from groq import AsyncGroq
    groq_client = AsyncGroq(api_key=GROQ_API_KEY)


# ---------- helpers ----------
def owner_id(request: Request, response: Response) -> str:
    """Anonymous per-browser id, so each visitor only sees their own projects."""
    oid = request.cookies.get(OWNER_COOKIE)
    if not oid or not re.fullmatch(r"[0-9a-f]{32}", oid):
        oid = secrets.token_hex(16)
    response.set_cookie(OWNER_COOKIE, oid, max_age=60 * 60 * 24 * 365, httponly=True, samesite="lax")
    return oid


_hits = defaultdict(deque)


def rate_limit(request: Request, kind: str):
    limit = LIMITS.get(kind, 0)
    if not limit:
        return
    fwd = request.headers.get("x-forwarded-for", "")
    ip = fwd.split(",")[0].strip() or (request.client.host if request.client else "?")
    q, now = _hits[(kind, ip)], time.time()
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, f"This demo allows {limit} {kind} requests per hour. Please try again later.")
    q.append(now)


def cleanup_old_files():
    cutoff = time.time() - FILE_TTL_HOURS * 3600
    for folder in (SLIDES_DIR, AUDIO_DIR):
        for p in folder.iterdir():
            try:
                if p.stat().st_mtime < cutoff:
                    shutil.rmtree(p) if p.is_dir() else p.unlink()
            except OSError:
                pass


def plain_script(slide_text: str) -> str:
    """Narration without an LLM: speaker notes if there are any, otherwise the slide text."""
    m = re.search(r"Notes:\n(.*)$", slide_text, re.S)
    notes = (m.group(1) if m else "").strip()
    content = slide_text.split("Notes:")[0]
    content = re.sub(r"^Slide \d+ Content:\n?", "", content).strip()
    body = notes or content
    lines = [l.strip(" •-\t") for l in body.splitlines() if l.strip()]
    text_out = " ".join(l if l[-1] in ".!?:;" else l + "." for l in lines)
    return text_out or "This slide has no text."


# ---------- models ----------
class ScriptRequest(BaseModel):
    text: str
    previous_context: str = ""


class AudioRequest(BaseModel):
    ssml: str


class ShareRequest(BaseModel):
    project_id: str | None = None
    project_data: str


# ---------- endpoints ----------
@app.get("/api/health")
async def health():
    return {"ok": True}


@app.get("/api/config")
async def config():
    return {"ai_scripts": groq_client is not None, "tts_engine": tts.engine_name() if tts._kokoro or tts._kokoro_error else "kokoro (loads on first use)",
            "max_upload_mb": MAX_UPLOAD_MB, "max_slides": MAX_SLIDES}


@app.post("/api/upload-ppt")
async def upload_ppt(request: Request, response: Response, file: UploadFile = File(...)):
    owner_id(request, response)
    rate_limit(request, "upload")
    if not file.filename.lower().endswith(".pptx"):
        raise HTTPException(status_code=400, detail="Only .pptx files are supported")
    content = await file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Please upload a .pptx under {MAX_UPLOAD_MB} MB.")
    cleanup_old_files()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pptx") as tmp:
        tmp.write(content)
        tmp_path = tmp.name
    try:
        prs = Presentation(tmp_path)
        if len(prs.slides) > MAX_SLIDES:
            raise HTTPException(413, f"Please upload a deck with at most {MAX_SLIDES} slides.")
        session_id = str(uuid.uuid4())
        out_dir = SLIDES_DIR / session_id
        out_dir.mkdir(parents=True, exist_ok=True)
        have_image = await run_in_threadpool(slide_images.render_all, tmp_path, prs, str(out_dir))

        slides_data = []
        for i, slide in enumerate(prs.slides):
            slide_text = [shape.text for shape in slide.shapes if hasattr(shape, "text")]
            notes = ""
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text
            slides_data.append({
                "slide_number": i + 1,
                "text": "\n".join(slide_text),
                "notes": notes,
                "image_url": f"/static/slides/{session_id}/slide_{i + 1}.png" if (i + 1) in have_image else None,
            })
        return {"slides": slides_data}
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not read this presentation: {e}")
    finally:
        os.remove(tmp_path)


SYSTEM_PROMPT = """You are an expert presentation script writer. Turn the slide content into an engaging,
conversational narration that a text-to-speech voice will read aloud.
Rules:
- Output ONLY the words to be spoken: plain text, no SSML, no XML tags, no markdown, no headings, no stage directions.
- 30 to 40 seconds of speech (about 75-100 words).
- Natural spoken English; spell out symbols and abbreviations the way a presenter would say them.
- Do not start with "Slide N" and do not repeat earlier slides; continue the talk naturally."""


@app.post("/api/generate-script")
async def generate_script(req: ScriptRequest, request: Request, response: Response):
    owner_id(request, response)
    if groq_client is None:
        return {"ssml": plain_script(req.text), "source": "notes"}
    rate_limit(request, "script")
    prompt = f"Here is the slide content:\n\n{req.text[:6000]}\n\n"
    if req.previous_context:
        prompt += f"Script of the PREVIOUS slides, for flow only:\n{req.previous_context[-3000:]}\n\n"
    prompt += "Write the narration for the CURRENT slide."
    try:
        completion = await groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=1024,
        )
        out = completion.choices[0].message.content.strip()
        out = re.sub(r"^```\w*\n?|```$", "", out).strip()
        return {"ssml": tts.to_plain_text(out) or plain_script(req.text), "source": "groq"}
    except Exception as e:  # noqa: BLE001 - never block the user on the LLM
        print("Groq failed, using notes:", e)
        return {"ssml": plain_script(req.text), "source": "notes"}


@app.post("/api/synthesize")
async def synthesize_audio(req: AudioRequest, request: Request, response: Response):
    oid = owner_id(request, response)
    rate_limit(request, "audio")
    name = f"{uuid.uuid4().hex}.wav"
    try:
        engine_used = await run_in_threadpool(tts.synthesize, req.ssml, str(AUDIO_DIR / name))
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Speech synthesis failed: {e}")
    db = SessionLocal()
    try:
        db.add(SynthesisHistory(ssml=req.ssml, owner=oid))
        db.commit()
    finally:
        db.close()
    return {"audio_url": f"/static/audio/{name}", "engine": engine_used}


@app.post("/api/audio")
async def save_audio(request: Request, response: Response, file: UploadFile = File(...)):
    """Store a WAV the browser voiced itself (Kokoro in the browser), so share links can play it."""
    owner_id(request, response)
    rate_limit(request, "audio")
    data = await file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Audio clip is too large.")
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise HTTPException(400, "Expected a WAV file.")
    name = f"{uuid.uuid4().hex}.wav"
    (AUDIO_DIR / name).write_bytes(data)
    return {"audio_url": f"/static/audio/{name}", "engine": "kokoro (browser)"}


@app.get("/api/history")
async def get_history(request: Request, response: Response):
    oid = owner_id(request, response)
    db = SessionLocal()
    try:
        records = (db.query(SynthesisHistory).filter(SynthesisHistory.owner == oid)
                   .order_by(SynthesisHistory.created_at.desc()).limit(200).all())
        return [{"id": r.id, "ssml": r.ssml, "created_at": r.created_at.isoformat()} for r in records]
    finally:
        db.close()


@app.post("/api/share")
async def share_project(req: ShareRequest, request: Request, response: Response):
    oid = owner_id(request, response)
    if len(req.project_data) > 2_000_000:
        raise HTTPException(413, "Project is too large to save.")
    db = SessionLocal()
    try:
        existing = db.query(SharedProject).filter(SharedProject.id == req.project_id).first() if req.project_id else None
        if existing and existing.owner == oid:
            existing.project_data = req.project_data
            share_id = existing.id
        else:  # new project, or someone else's id: never overwrite another visitor's project
            share_id = uuid.uuid4().hex[:8]
            db.add(SharedProject(id=share_id, project_data=req.project_data, owner=oid))
        db.commit()
        return {"share_id": share_id}
    finally:
        db.close()


@app.get("/api/share/{share_id}")
async def get_shared_project(share_id: str):
    db = SessionLocal()
    try:
        shared = db.query(SharedProject).filter(SharedProject.id == share_id).first()
        if not shared:
            raise HTTPException(status_code=404, detail="Shared project not found")
        return {"project_data": shared.project_data}
    finally:
        db.close()


@app.get("/api/projects")
async def get_projects(request: Request, response: Response):
    oid = owner_id(request, response)
    db = SessionLocal()
    try:
        projects = (db.query(SharedProject).filter(SharedProject.owner == oid)
                    .order_by(SharedProject.created_at.desc()).all())
        result = []
        for p in projects:
            try:
                data = json.loads(p.project_data)
            except json.JSONDecodeError:
                continue
            slides = data.get("slides", [])
            result.append({
                "id": p.id,
                "file_name": data.get("fileName") or data.get("file_name") or "Untitled Project",
                "slide_count": len(slides),
                "image_url": slides[0].get("image_url") if slides else None,
                "created_at": p.created_at.isoformat(),
            })
        return result
    finally:
        db.close()


# ---------- built React app (production) ----------
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
