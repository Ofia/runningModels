import base64
import json
import re
import time
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from runpod_client import generate_image, generate_video  # noqa: E402  (reads env vars at import time)

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data" / "models"
DATA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI()
app.mount("/data", StaticFiles(directory=ROOT_DIR / "data"), name="data")


class CreateModelRequest(BaseModel):
    name: str
    prompt: str = ""
    image_base64: str | None = None  # uploaded base image; if absent, FLUX generates one from prompt


class GenerateRequest(BaseModel):
    prompt: str


class AnimateRequest(BaseModel):
    filename: str  # "reference.png" or a file in generations/
    prompt: str
    seconds: float = Field(10, ge=1, le=10)
    fps: Literal[24, 30] = 24


class SetReferenceRequest(BaseModel):
    filename: str  # file in generations/


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise HTTPException(400, "Invalid name")
    return slug


def image_path(slug: str, filename: str) -> Path:
    # Only bare filenames: blocks "../" path tricks.
    if Path(filename).name != filename:
        raise HTTPException(400, "Invalid filename")
    model_dir = DATA_DIR / slug
    path = model_dir / filename if filename == "reference.png" else model_dir / "generations" / filename
    if path.suffix != ".png" or not path.exists():
        raise HTTPException(404, "Image not found")
    return path


@app.get("/models")
def list_models():
    models = []
    for model_dir in sorted(DATA_DIR.iterdir()):
        meta_path = model_dir / "meta.json"
        if meta_path.exists():
            models.append(json.loads(meta_path.read_text()))
    return models


@app.post("/models")
def create_model(req: CreateModelRequest):
    slug = slugify(req.name)
    model_dir = DATA_DIR / slug
    if model_dir.exists():
        raise HTTPException(409, f"Model '{slug}' already exists")

    if req.image_base64:
        # ponytail: saved as reference.png whatever the format; PIL and browsers sniff it.
        image_bytes = base64.b64decode(req.image_base64)
    elif req.prompt:
        image_bytes = generate_image(req.prompt)
    else:
        raise HTTPException(400, "Give a prompt or an image")

    model_dir.mkdir(parents=True)
    (model_dir / "generations").mkdir()
    (model_dir / "reference.png").write_bytes(image_bytes)

    meta = {"slug": slug, "name": req.name, "prompt": req.prompt, "created_at": time.time()}
    (model_dir / "meta.json").write_text(json.dumps(meta))
    return meta


@app.get("/models/{slug}")
def get_model(slug: str):
    model_dir = DATA_DIR / slug
    meta_path = model_dir / "meta.json"
    if not meta_path.exists():
        raise HTTPException(404, "Model not found")

    meta = json.loads(meta_path.read_text())
    generations = sorted(
        p.name for p in (model_dir / "generations").iterdir() if p.suffix in (".png", ".mp4")
    )
    return {**meta, "generations": generations}


@app.post("/models/{slug}/generate")
def generate(slug: str, req: GenerateRequest):
    model_dir = DATA_DIR / slug
    reference_path = model_dir / "reference.png"
    if not reference_path.exists():
        raise HTTPException(404, "Model not found")

    image_bytes = generate_image(req.prompt, reference_paths=[str(reference_path)])
    filename = f"{int(time.time() * 1000)}.png"
    (model_dir / "generations" / filename).write_bytes(image_bytes)
    return {"filename": filename}


@app.post("/models/{slug}/generate-video")
def generate_video_clip(slug: str, req: GenerateRequest):
    model_dir = DATA_DIR / slug
    reference_path = model_dir / "reference.png"
    if not reference_path.exists():
        raise HTTPException(404, "Model not found")

    # Step 1: FLUX places the identity in the new scene (keeps the look consistent).
    # Step 2: LTX animates that still into a clip.
    still = generate_image(req.prompt, reference_paths=[str(reference_path)])
    video_bytes = generate_video(req.prompt, still)
    filename = f"{int(time.time() * 1000)}.mp4"
    (model_dir / "generations" / filename).write_bytes(video_bytes)
    return {"filename": filename}


@app.post("/models/{slug}/animate")
def animate(slug: str, req: AnimateRequest):
    # Animate an existing image as-is (no FLUX step).
    num_frames = round(req.seconds * req.fps / 8) * 8 + 1  # LTX needs 8k+1 frames
    video_bytes = generate_video(
        req.prompt, image_path(slug, req.filename).read_bytes(), num_frames=num_frames, fps=req.fps
    )
    filename = f"{int(time.time() * 1000)}.mp4"
    (DATA_DIR / slug / "generations" / filename).write_bytes(video_bytes)
    return {"filename": filename}


@app.post("/models/{slug}/reference")
def set_reference(slug: str, req: SetReferenceRequest):
    if req.filename == "reference.png":
        raise HTTPException(400, "Already the reference")
    (DATA_DIR / slug / "reference.png").write_bytes(image_path(slug, req.filename).read_bytes())
    return {"ok": True}


# Mounted last so the API routes above take priority over the SPA catch-all.
app.mount("/", StaticFiles(directory=ROOT_DIR / "frontend", html=True), name="frontend")
