<p align="center"><img src="docs/banner.png" alt="Slidesync.ai: narrate your slides in minutes" width="100%" /></p>

<p align="center"><a href="https://slidesync-84ot.onrender.com"><b>▶ Live demo: slidesync-84ot.onrender.com</b></a><br/><sub>Free hosting: if it has been idle, the first load takes about a minute.</sub></p>

# Slidesync.ai

**Slidesync.ai** is an interactive web application that transforms your static PowerPoint presentations into professional, narrated audio experiences in seconds.

Simply upload a `.pptx` file, and Slidesync will automatically extract your slides and speaker notes, write a narration script for each slide, voice it with a free open-source AI voice, and generate a view-only link you can share with anyone.

## Key Features
- **Instant Extraction**: Drag and drop PowerPoint files to instantly extract slides and speaker notes.
- **AI Scripts**: Groq (`openai/gpt-oss-120b`) turns slide content into a natural spoken narration. Without a Groq key, your speaker notes are read instead.
- **Free AI Voice**: [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache-2.0) runs on the server through ONNX Runtime. No API key, no per-character cost. Falls back to `espeak-ng` if the model can't load.
- **Shareable Links**: Generate view-only links to share your narrated presentations.
- **Private Project Dashboard**: Each browser gets an anonymous id, so visitors only see their own projects.
- **Beautiful UI**: A custom-built, glassmorphic React interface designed for a premium user experience.

## Tech Stack
- **Frontend**: React (Vite), Vanilla CSS, Lucide Icons
- **Backend**: Python, FastAPI, SQLite
- **Presentation Processing**: `python-pptx`, Pillow slide previews (optional `aspose.slides` for exact renders)
- **Voice**: Kokoro-82M via `kokoro-onnx`, `espeak-ng` fallback
- **Scripts**: Groq (optional)

## Local Development

### 1. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python tts.py                  # downloads the Kokoro model once (~115 MB) into backend/models
uvicorn main:app --reload
```
Optional: create `backend/.env` with `GROQ_API_KEY=...` for AI-written scripts.

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite forwards `/api` and `/static` to the backend on port 8000.

## Deploy for free (Render)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Saisinare/Slidesync.ai)

The repo has a `Dockerfile` (builds the React app, bakes in the Kokoro model, serves everything from FastAPI) and a `render.yaml` Blueprint:

1. Sign in at [render.com](https://render.com) with GitHub, then **New → Blueprint** and pick this repo (or use the button above).
2. Optionally paste `GROQ_API_KEY` for AI-written scripts, then **Apply**.
3. The app is live at `https://slidesync-xxxx.onrender.com` after the first build.

Public-demo safeguards: per-visitor projects, uploads capped at 15 MB / 40 slides, and hourly per-IP limits on scripts and audio.
Free-plan caveats: the service sleeps after ~15 minutes idle (first visit takes ~1 minute), voice generation is slow on the
free CPU (expect several seconds per slide), and uploaded files, audio and share links reset when the service restarts.
