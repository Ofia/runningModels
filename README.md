# RunningModel

Create a visual **identity** once — a character, a person, an object — then generate unlimited
new scenes **and videos** of that same identity, from a browser.

Images: **FLUX.2 Klein 4B**. Videos: **LTX-2.5** (Lightricks, image-to-video with audio). Both run
on rented GPUs via RunPod Serverless.

```
Browser  <-->  Local backend (FastAPI)  <-->  RunPod endpoint 1: FLUX.2 Klein 4B (images)
 (UI)          file management + relay   \->  RunPod endpoint 2: LTX-2.5 (videos)
               no AI, no GPU
```

## What you can do in the UI

- **New Model** — give a prompt (FLUX generates the base image) *or* upload your own image.
- **Prompt bar** — *Image*: new scene of the identity. *Video*: FLUX makes the scene still, LTX animates it.
- **Animate** (on the base image and every gallery image) — opens a dialog: short idea +
  length (2–10s), FPS (24/30), and chips for camera move, shot size, lens, lighting, motion
  energy, style, audio. The chips build a long, detailed prompt (LTX wants paragraphs); the final
  prompt is shown and editable before sending. Options live in `frontend/prompt_options.js`.
- **Use as reference** — make any gallery image the new base image.

## The problem it solves

Keeping a character visually consistent across many generated images normally means training a
LoRA per character — slow, fiddly, and expensive. FLUX.2 Klein supports **multi-reference
editing** natively: pass a reference image alongside a new prompt and the model preserves the
identity while applying the new scene.

So there's no fine-tuning here at all:

- **Creating an identity** → one text-to-image call → saved as `reference.png`
- **Generating a scene** → one image-edit call with `image=[reference.png]` + the new prompt

## Why it's split across three machines

A 2GB local GPU can't run a model that needs ~13GB. So generation happens on a rented GPU, and
everything that *doesn't* need one — the UI, identity bookkeeping, serving images — stays local
and free.

The worker scales to zero when idle (`workers.min = 0`), so a 4090 at $1.34/hr only bills
per-millisecond while a job is actually running.

## Running it

```bash
cp .env.example .env     # RUNPOD_API_KEY, RUNPOD_ENDPOINT_ID, RUNPOD_VIDEO_ENDPOINT_ID
pip install -r backend/requirements.txt
cd backend && uvicorn main:app --port 8001
```

Open http://localhost:8001. (Port 8000 is often taken on this machine by another project.
Avoid `--reload` on Windows: it hung waiting on long video requests and kept serving old code.)

Files live as plain files on disk — no database:

```
data/models/<slug>/
  meta.json          {name, prompt, created_at}
  reference.png      (generated or uploaded)
  generations/<timestamp>.png | .mp4
```

## Stack

- **Frontend** — plain HTML/CSS/JS. No framework, no build step.
- **Backend** — FastAPI. File I/O and an HTTP relay to RunPod. Runs no AI.
- **Image worker** (`worker/`) — loads `Flux2KleinPipeline` once at container start and keeps
  it warm. 24GB GPU.
- **Video worker** (`worker_video/`) — `LTX2ImageToVideoPipeline` from the gated
  `Lightricks/LTX-2.5-Diffusers` repo, distilled recipe, outputs mp4 with audio. 96GB GPU
  (RTX PRO 6000, $3.69/hr), max 1 worker, idle timeout 180s. ~5 min first job after idle,
  ~2.5 min per clip warm.
- Both deployed by RunPod GitHub auto-build on push to `main`.
- **Queue routing** — submits via `/run` and polls `/status/{id}` rather than `/runsync`, because
  a cold start can take minutes and `runsync` times out first.

## Gotchas worth knowing

Documented in full in [`docs/architecture.md`](docs/architecture.md). The ones that cost the most time:

| Problem | Cause | Fix |
|---|---|---|
| `COPY` fails in the RunPod build | RunPod's GitHub-build Docker context is the **repo root**, even when the Dockerfile path points into a subfolder | Write `COPY` paths relative to the repo root |
| Job API 404s | `api.runpod.io` is the console/account API — the job API is `api.runpod.ai` | Pinned correctly in `backend/runpod_client.py` |
| `torchvision` ABI crash on import | The base image ships torch 2.4.0; `diffusers` needs `torch.accelerator` from 2.5+, and force-upgrading torch breaks the bundled `torchvision`/`torchaudio` | Image worker: uninstall both |
| Video worker crash-loop: "Gemma4VideoProcessor requires the Torchvision library" | LTX's Gemma text encoder needs torchvision | Video worker: list `torchvision` next to `torch` in requirements (pip picks the matching build); uninstall only torchaudio |
| Running/loading video worker suddenly replaced | **Every push to `main` rebuilds and rolls out both endpoints**, even for frontend-only changes | Push only when the video endpoint is idle |

## Notes

- Model caching uses RunPod's host-level cached-model feature rather than a Network Volume —
  avoids per-GB-month storage cost and avoids pinning the endpoint to one data center, which
  would shrink the available GPU pool. The video worker points `HF_HUB_CACHE` at
  `/runpod-volume/huggingface-cache/hub` when that dir exists. The LTX repo is gated: the
  endpoint has `HF_TOKEN` set (env var + the console's HF token field).
- FLUX.2 has no safety checker in this stack. Prompts pushing outside the base model's training
  distribution don't error; multi-reference edit mode just returns something close to the
  unmodified reference.
