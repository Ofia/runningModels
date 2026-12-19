FROM runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04

WORKDIR /app

# Build context is the repo root (RunPod GitHub build), so paths include worker_video/.
COPY worker_video/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y torchvision torchaudio

COPY worker_video/handler.py .

CMD ["python3", "-u", "handler.py"]
