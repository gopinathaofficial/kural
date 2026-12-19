"""Vision engine server: MediaPipe face detection on sampled frames (CPU).

Protocol (engine, proxied by the gateway as /vision/faces):
  GET  /health
  POST /faces  {video_path, sample_fps:5}
       -> {faces_path}  JSON file of [{t, boxes:[{x,y,w,h,score}]}]
       boxes are normalised 0-1.

Start: python -m kural_gpu.engines.vision --socket /tmp/vision.sock
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
HF_HOME = Path(os.environ.get("HF_HOME", "/root/.cache/huggingface"))
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_detector/"
    "blaze_face_short_range/float16/1/blaze_face_short_range.tflite"
)
app = FastAPI(title="Kural Vision", version="0.1.0")
_detector: Any = None


class FacesIn(BaseModel):
    video_path: str
    sample_fps: int = 5


def _resolve(path: str) -> Path:
    candidate = Path(path)
    if candidate.is_file():
        return candidate
    rooted = DATA_DIR / path
    if rooted.is_file():
        return rooted
    raise HTTPException(404, f"video not found: {path}")


def _model_path() -> Path:
    dest = HF_HOME / "mediapipe" / "blaze_face_short_range.tflite"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.is_file():
        urllib.request.urlretrieve(MODEL_URL, dest)
    return dest


def _get_detector() -> Any:
    global _detector
    if _detector is not None:
        return _detector
    from mediapipe.tasks.python import vision
    from mediapipe.tasks.python.core import base_options as mp_base

    options = vision.FaceDetectorOptions(
        base_options=mp_base.BaseOptions(model_asset_path=str(_model_path())),
        min_detection_confidence=0.4,
    )
    _detector = vision.FaceDetector.create_from_options(options)
    return _detector


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": "vision"}


@app.post("/faces")
@app.post("/vision/faces")
def faces(body: FacesIn) -> dict[str, Any]:
    import cv2
    import mediapipe as mp

    video = _resolve(body.video_path)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise HTTPException(400, "could not open video")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0) or 30.0
    sample_fps = max(1, int(body.sample_fps or 5))
    step = max(1, round(fps / sample_fps))
    detector = _get_detector()
    samples: list[dict[str, Any]] = []
    index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if index % step == 0:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = detector.detect(image)
            height, width = frame.shape[:2]
            boxes: list[dict[str, float]] = []
            for det in result.detections or []:
                box = det.bounding_box
                score = float(det.categories[0].score) if det.categories else 0.0
                boxes.append(
                    {
                        "x": float(box.origin_x) / max(width, 1),
                        "y": float(box.origin_y) / max(height, 1),
                        "w": float(box.width) / max(width, 1),
                        "h": float(box.height) / max(height, 1),
                        "score": score,
                    }
                )
            samples.append({"t": round(index / fps, 3), "boxes": boxes})
        index += 1
    cap.release()
    out = video.with_name("faces.json")
    out.write_text(json.dumps(samples), encoding="utf-8")
    try:
        rel = str(out.resolve().relative_to(DATA_DIR.resolve()))
    except ValueError:
        rel = str(out)
    return {"faces_path": rel}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", default="")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    import uvicorn

    if args.socket:
        uvicorn.run(app, uds=args.socket, log_level="info")
    else:
        uvicorn.run(app, host="127.0.0.1", port=args.port or 7102, log_level="info")


if __name__ == "__main__":
    main()
