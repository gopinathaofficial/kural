"""Request and response models shared by the gateway and engine servers."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

EmotionName = Literal["neutral", "excited", "curious", "serious", "playful", "emphatic"]

DEFAULT_EMOTION_PARAMS: dict[str, dict[str, float]] = {
    "neutral": {"exaggeration": 0.45, "cfg_weight": 0.5, "temperature": 0.7, "speed": 1.0},
    "excited": {"exaggeration": 0.85, "cfg_weight": 0.35, "temperature": 0.85, "speed": 1.06},
    "curious": {"exaggeration": 0.6, "cfg_weight": 0.45, "temperature": 0.8, "speed": 1.0},
    "serious": {"exaggeration": 0.3, "cfg_weight": 0.6, "temperature": 0.6, "speed": 0.96},
    "playful": {"exaggeration": 0.75, "cfg_weight": 0.4, "temperature": 0.9, "speed": 1.04},
    "emphatic": {"exaggeration": 0.95, "cfg_weight": 0.3, "temperature": 0.8, "speed": 0.98},
}


class SynthParams(BaseModel):
    exaggeration: float = 0.45
    cfg_weight: float = 0.5
    temperature: float = 0.7
    speed: float = 1.0


class EnrollSample(BaseModel):
    path: str
    emotion: str = "neutral"


class EnrollRequest(BaseModel):
    profile_id: str
    samples: list[EnrollSample]


class EnrollResponse(BaseModel):
    ok: bool
    embeddings: dict[str, list[float]]


class SynthSegment(BaseModel):
    text: str
    emotion: str = "neutral"
    ref_path: str | None = None
    params: SynthParams = Field(default_factory=SynthParams)


class SynthesizeRequest(BaseModel):
    profile: dict[str, Any] = Field(default_factory=dict)
    segments: list[SynthSegment]
    out_dir: str
    priority: int = 2


class SynthFile(BaseModel):
    path: str
    duration_s: float


class SynthesizeResponse(BaseModel):
    files: list[SynthFile]
    sample_rate: int


class DenoiseRequest(BaseModel):
    in_path: str
    out_path: str


class DenoiseResponse(BaseModel):
    out_path: str
    snr_before: float
    snr_after: float


class SimilarityRequest(BaseModel):
    a_path: str
    b_paths: list[str]


class SimilarityResponse(BaseModel):
    scores: list[float]


class EmbedRequest(BaseModel):
    texts: list[str]


class EmbedResponse(BaseModel):
    vectors: list[list[float]]


class TranscribeRequest(BaseModel):
    path: str
    language: str | None = "en"
    word_timestamps: bool = True


class AlignRequest(BaseModel):
    path: str
    text: str


class FacesRequest(BaseModel):
    video_path: str
    sample_fps: int = 5


class GenerateImageRequest(BaseModel):
    prompt: str
    negative: str | None = None
    width: int = 1024
    height: int = 1024
    steps: int = 4
    seed: int | None = None
    style: str | None = None
    out_path: str


class DepthRequest(BaseModel):
    path: str
    out_path: str


class MatteRequest(BaseModel):
    path: str
    out_path: str


class VideoRequest(BaseModel):
    engine: Literal["wan", "ltx"] = "ltx"
    prompt: str
    image_path: str
    seed: int | None = None
    seconds: float = 5.0
    out_path: str
    upscale: bool = True


class JobRecord(BaseModel):
    id: str
    kind: str
    priority: int
    status: str
    progress: float = 0.0
    result: dict[str, Any] | None = None
    error: str | None = None
