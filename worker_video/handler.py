import base64
import io
import os
import tempfile

# RunPod's "Cached model" feature puts HF repos here; use it if present, else download normally.
# Must be set before importing diffusers/huggingface_hub.
_RUNPOD_HF_CACHE = "/runpod-volume/huggingface-cache/hub"
if os.path.isdir(_RUNPOD_HF_CACHE):
    os.environ["HF_HUB_CACHE"] = _RUNPOD_HF_CACHE

import runpod  # noqa: E402
import torch
from diffusers import LTX2ImageToVideoPipeline
from diffusers.pipelines.ltx2.utils import DEFAULT_NEGATIVE_PROMPT, DISTILLED_SIGMA_VALUES
from diffusers.utils import encode_video
from PIL import Image

# Gated repo: needs HF_TOKEN env var on the endpoint (account must have accepted the license).
MODEL_ID = "Lightricks/LTX-2.5-Diffusers"
FPS = 24

pipe = LTX2ImageToVideoPipeline.from_pretrained(MODEL_ID, dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()  # 22B transformer + 12B text encoder: swap between CPU and GPU
pipe.vae.enable_tiling()


def _size_for(image: Image.Image) -> tuple[int, int]:
    # Width/height must be divisible by 32.
    if image.width > image.height:
        return 960, 544
    if image.height > image.width:
        return 544, 960
    return 768, 768


def handler(job):
    data = job["input"]
    image = Image.open(io.BytesIO(base64.b64decode(data["image"]))).convert("RGB")
    width, height = _size_for(image)
    fps = int(data.get("fps", FPS))

    # Distilled recipe: explicit sigma schedule, all guidance off (per the model card).
    video, audio = pipe(
        image=image,
        prompt=data["prompt"],
        negative_prompt=DEFAULT_NEGATIVE_PROMPT,
        width=width,
        height=height,
        num_frames=data.get("num_frames", 241),  # must be 8k+1; 241 @ 24fps = 10s
        frame_rate=float(fps),
        sigmas=DISTILLED_SIGMA_VALUES,
        guidance_scale=1.0,
        audio_guidance_scale=1.0,
        stg_scale=0.0,
        audio_stg_scale=0.0,
        modality_scale=1.0,
        audio_modality_scale=1.0,
        output_type="np",
        return_dict=False,
    )

    path = os.path.join(tempfile.mkdtemp(), "out.mp4")
    encode_video(
        video[0],
        fps=fps,
        output_path=path,
        audio=audio[0].float().cpu(),
        audio_sample_rate=pipe.vocoder.config.output_sampling_rate,
    )
    with open(path, "rb") as f:
        return {"video_base64": base64.b64encode(f.read()).decode("utf-8")}


runpod.serverless.start({"handler": handler})
