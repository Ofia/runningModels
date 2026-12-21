import base64
import os
import time

import requests

RUNPOD_API_KEY = os.environ["RUNPOD_API_KEY"]
RUNPOD_ENDPOINT_ID = os.environ["RUNPOD_ENDPOINT_ID"]
RUNPOD_VIDEO_ENDPOINT_ID = os.environ.get("RUNPOD_VIDEO_ENDPOINT_ID")
HEADERS = {"Authorization": f"Bearer {RUNPOD_API_KEY}"}

# ponytail: plain poll loop, cold starts can take minutes so runsync's own
# timeout isn't long enough — upgrade to webhooks if this ever feels slow.
POLL_INTERVAL_SECONDS = 2
IMAGE_TIMEOUT_SECONDS = 300
VIDEO_TIMEOUT_SECONDS = 1800  # LTX-2.5: cold start + several minutes per clip


def _b64_file(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _run_job(endpoint_id: str, job_input: dict, timeout: int) -> dict:
    base_url = f"https://api.runpod.ai/v2/{endpoint_id}"
    resp = requests.post(f"{base_url}/run", headers=HEADERS, json={"input": job_input}, timeout=30)
    job = resp.json()
    if "id" not in job:
        raise RuntimeError(f"RunPod /run rejected job ({resp.status_code}): {job}")
    job_id = job["id"]

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = requests.get(f"{base_url}/status/{job_id}", headers=HEADERS, timeout=30).json()
        if status["status"] == "COMPLETED":
            return status["output"]
        if status["status"] in ("FAILED", "CANCELLED", "TIMED_OUT"):
            raise RuntimeError(f"RunPod job {status['status']}: {status.get('error')}")
        time.sleep(POLL_INTERVAL_SECONDS)

    raise TimeoutError(f"RunPod job did not finish within {timeout}s")


def generate_image(prompt: str, reference_paths: list[str] | None = None) -> bytes:
    job_input = {"prompt": prompt}
    if reference_paths:
        job_input["reference_images"] = [_b64_file(p) for p in reference_paths]
    output = _run_job(RUNPOD_ENDPOINT_ID, job_input, IMAGE_TIMEOUT_SECONDS)
    return base64.b64decode(output["image_base64"])


def generate_video(prompt: str, image_bytes: bytes, num_frames: int | None = None, fps: int | None = None) -> bytes:
    if not RUNPOD_VIDEO_ENDPOINT_ID:
        raise RuntimeError("RUNPOD_VIDEO_ENDPOINT_ID is not set in .env")
    job_input = {"prompt": prompt, "image": base64.b64encode(image_bytes).decode("utf-8")}
    if num_frames:
        job_input["num_frames"] = num_frames
    if fps:
        job_input["fps"] = fps
    output = _run_job(RUNPOD_VIDEO_ENDPOINT_ID, job_input, VIDEO_TIMEOUT_SECONDS)
    return base64.b64decode(output["video_base64"])
