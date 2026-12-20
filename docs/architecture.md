# RunningModel — Architecture

A browser UI for creating visual "identities" (a character/person/object) once
and generating many new scenes and videos of that same identity, using
FLUX.2 Klein 4B (images) and LTX-2.5 (image-to-video).

## Three stations

```
Browser  <-->  Local backend (FastAPI)  <-->  RunPod endpoint "runningModels"       (FLUX.2 Klein 4B)
 (UI)           (file management +       \->  RunPod endpoint "runningModels-video" (LTX-2.5)
                 RunPod relay, no AI)
```

1. **Browser** (`frontend/`) — plain HTML/CSS/JS, no framework, no build step.
   Left sidebar lists identities + "New Model" button. Main panel shows the
   selected identity's reference image, a gallery of every scene generated
   for it, and a prompt bar.

2. **Local backend** (`backend/`) — FastAPI. Manages identity folders on
   disk, relays generation requests to RunPod, serves images back to the
   browser as static files. Runs no AI itself — just file I/O and HTTP
   relay.

3. **RunPod Serverless worker** (`worker/`) — the only piece touching a GPU.
   Loads `Flux2KleinPipeline` once at container startup and keeps it warm
   across requests. Receives a prompt (+ optional reference image) over
   RunPod's job API, returns a generated PNG.

4. **RunPod video worker** (`worker_video/`) — `LTX2ImageToVideoPipeline`
   (gated repo `Lightricks/LTX-2.5-Diffusers`, needs `HF_TOKEN`). Input:
   `{image, prompt, num_frames?, fps?}` (`num_frames` must be 8k+1; default
   241 = 10s @ 24fps). Distilled recipe: `DISTILLED_SIGMA_VALUES`, all
   guidance at 1.0/0.0. Output: base64 mp4 with generated audio. Uses CPU
   offload + VAE tiling; resolution 960x544 / 544x960 / 768x768 by aspect.

## Backend API

| Route | Does |
|---|---|
| `GET /models`, `GET /models/{slug}` | list identities / one identity + its generations (.png, .mp4) |
| `POST /models` | `{name, prompt}` → FLUX base image, or `{name, image_base64}` → uploaded base image |
| `POST /models/{slug}/generate` | FLUX scene with reference.png |
| `POST /models/{slug}/generate-video` | FLUX scene still → LTX animates it |
| `POST /models/{slug}/animate` | `{filename, prompt, seconds 1–10, fps 24\|30}` → LTX animates that exact image (no FLUX) |
| `POST /models/{slug}/reference` | `{filename}` → copy a gallery image over reference.png |

Filenames are validated as bare names (no `../`). Uploads are sent as base64
JSON (no `python-multipart` dependency).

## Frontend flows

- New Model dialog: prompt *or* upload.
- Animate dialog (`animate-dialog` in `index.html`): idea + length + FPS +
  chip groups defined in `frontend/prompt_options.js`. Each chip adds a fixed
  sentence; an identity-keeping sentence is always appended. The composed
  prompt is shown in an editable textarea (rebuilt on any option change).
  No LLM involved — a Claude "prompt enhancer" is a possible next step.

## Why it has to be split this way

The local machine's GPU (2GB VRAM) can't run a model that needs ~13GB, so
generation must happen on a rented GPU. Everything that *doesn't* need a GPU
(identity bookkeeping, the UI, serving images) stays local and free.

## Identity consistency

FLUX.2 Klein natively supports **multi-reference editing**: pass one or more
reference images alongside a prompt, and the model keeps the visual identity
from those references while applying the new scene/prompt. This is the whole
mechanism — no LoRA, no fine-tuning per identity.

- Creating an identity = one **text-to-image** call (no reference yet) ->
  saved as `reference.png`.
- Generating a new scene = one **image-edit** call with `image=[reference.png]`
  + the new prompt -> saved into `generations/`.

## Data layout

```
data/models/<slug>/
  meta.json            # {name, prompt, created_at}
  reference.png
  generations/
    <timestamp>.png | <timestamp>.mp4
```

Plain files on disk — no database. `data/` is gitignored; nothing generated
here ever leaves the local machine except the RunPod API calls needed to
produce each image.

## Dependencies

**Backend** (`backend/requirements.txt`)
- `fastapi`, `uvicorn[standard]` — HTTP server
- `python-dotenv` — loads `RUNPOD_API_KEY` / `RUNPOD_ENDPOINT_ID` /
  `RUNPOD_VIDEO_ENDPOINT_ID` from `.env`
- `requests` — calls RunPod's job API
- `pip-system-certs` — makes `requests` trust the OS certificate store
  (needed on this machine; see "Known gotchas" below)

**Worker** (`worker/requirements.txt`, inside the RunPod container only)
- `torch>=2.5.0` — the base image ships 2.4.0, which lacks the
  `torch.accelerator` API `diffusers` needs
- `diffusers>=0.32.0` — provides `Flux2KleinPipeline`
- `transformers`, `accelerate`, `sentencepiece`, `pillow` — model/image
  plumbing
- `runpod` — the serverless worker SDK (`runpod.serverless.start(...)`)
- `torchvision` and `torchaudio` are explicitly **uninstalled** in the
  Dockerfile — see gotchas.

**Video worker** (`worker_video/requirements.txt`)
- `torch>=2.7.0` + `torchvision` (listed together so pip installs a matching
  pair — the Gemma processor needs torchvision); `torchaudio` uninstalled
- `diffusers` from git main (LTX-2.5 not in a release yet), `transformers`,
  `accelerate`, `sentencepiece`, `av` (mp4 + audio encoding), `pillow`, `runpod`

## Deployment model

- **Where**: RunPod Serverless, deployed via GitHub auto-build (pushes to
  `Ofia/runningModels` → RunPod builds `worker/Dockerfile` automatically).
- **GPU**: `ADA_24` pool (RTX 4090, 24GB) — $1.34/hr, billed per-millisecond,
  only while a job is actually running.
- **Scaling**: `workers.min = 0` (scales to zero when idle — no cost while
  not generating), `workers.max = 1` (single user, no need for concurrency).
- **Routing**: `QUEUE` type — the backend submits via `/run` and polls
  `/status/{id}` (see `backend/runpod_client.py`), not `/runsync`, because
  cold starts (model load) can take minutes and `runsync`'s own timeout
  isn't long enough.
- **Model caching**: using RunPod's built-in "Cached model" host-level
  caching for the HF repo, not a Network Volume — avoids both the
  per-GB-month storage cost and pinning the endpoint to a single data
  center (which would shrink the GPU pool down to its availability there).
- **No HF token configured** on the image endpoint — the model is public, so
  it works unauthenticated, just with slower/rate-limited downloads.
- **Video endpoint** `runningModels-video` (id `baq4ulhmt7k1qn`): built from
  `worker_video/Dockerfile`, 96GB tier (RTX PRO 6000, $3.69/hr), max 1 /
  active 0 workers, idle timeout 180s, init + execution timeout 1800s,
  container disk 100GB, cached model `Lightricks/LTX-2.5-Diffusers`,
  `HF_TOKEN` env var + HF token field set. First job after idle ≈ 5 min
  (model load), warm clip ≈ 2.5 min.

## Known gotchas (worth knowing before touching `worker/` again)

- **RunPod's GitHub-build Docker context is the repo root**, even when the
  "Dockerfile path" field points into a subdirectory. `COPY` paths in
  `worker/Dockerfile` must be written relative to the repo root (e.g.
  `COPY worker/handler.py .`), not relative to the Dockerfile's own folder.
- **The job API lives at `api.runpod.ai`** — not `api.runpod.io`, which is
  the console/account API. Easy to mix up; `backend/runpod_client.py` is
  pinned to the right one.
- **The base image's `torchvision`/`torchaudio` are compiled against its
  bundled torch build.** Force-upgrading `torch` via pip (needed for
  `diffusers`) breaks both at import time with an ABI mismatch. Fix: just
  uninstall them — the handler doesn't use either. **Exception: the video
  worker** needs torchvision (Gemma processor) — removing it crash-looped
  every worker start. Keep it, listed next to torch.
- **Every push to `main` rebuilds and rolls out both endpoints**, even
  frontend-only commits, replacing running/loading workers. Push only when
  the video endpoint is idle.
- **`uvicorn --reload` on Windows** waited for an in-flight 3-minute video
  request before reloading and kept serving old code meanwhile. Run without
  `--reload` and restart manually.
- **FLUX.2 has no safety_checker/moderation step anywhere in this stack.**
  Prompts that push toward content the base model's training data excluded
  don't error — the multi-reference edit mode just tends to return
  something very close to the unmodified reference image instead.
