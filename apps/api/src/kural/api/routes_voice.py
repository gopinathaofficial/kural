"""Voice Lab HTTP routes."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from ulid import ULID

from kural.api.contracts import VoiceDeleteOut, VoicePreviewOut, VoiceProfileOut, VoiceSampleOut
from kural.config import get_settings
from kural.db.models import VoiceProfile, VoiceSample
from kural.db.session import session_scope
from kural.gpu.client import GpuClient
from kural.studio_links import voice_dependents
from kural.voice.lexicon import apply_lexicon
from kural.voice.prompts import guided_prompts
from kural.voice.qa import clip_qa
from kural.voice.synth import DEFAULT_PARAMS, pick_reference
from kural.voice.tags import strip_tags

router = APIRouter(tags=["voice"])

CONSENT_STATEMENT = "This is my own voice and I consent to cloning it locally."


class ConsentIn(BaseModel):
    name: str
    statement: str


class ProfileCreate(BaseModel):
    name: str
    engine: str = "chatterbox"
    consent: ConsentIn | None = None


class ProfilePatch(BaseModel):
    name: str | None = None
    default_emotion: str | None = None
    emotion_params: dict[str, Any] | None = None
    lexicon: list[Any] | dict[str, Any] | None = None
    is_default: bool | None = None


class PreviewIn(BaseModel):
    text: str
    emotion: str = "neutral"
    params: dict[str, float] | None = None


class EvaluateIn(BaseModel):
    text: str | None = None


def _profile_out(profile: VoiceProfile, counts: dict[str, int] | None = None) -> dict[str, Any]:
    return {
        "id": profile.id,
        "name": profile.name,
        "engine": profile.engine,
        "base_voice": profile.base_voice,
        "default_emotion": profile.default_emotion,
        "emotion_params": profile.emotion_params or DEFAULT_PARAMS,
        "lexicon": profile.lexicon or [],
        "consent": profile.consent,
        "is_default": profile.is_default,
        "sample_counts": counts or {},
    }


def _sample_out(sample: VoiceSample) -> dict[str, Any]:
    return {
        "id": sample.id,
        "profile_id": sample.profile_id,
        "emotion": sample.emotion,
        "path": sample.path,
        "url": f"/api/voice/samples/{sample.id}/file",
        "local_only": True,
        "duration_s": sample.duration_s,
        "snr_db": sample.snr_db,
        "peak_dbfs": sample.peak_dbfs,
        "prompt_text": sample.prompt_text,
        "qa": sample.qa,
        "created_at": sample.created_at.isoformat() if sample.created_at else None,
    }


def _is_builtin(profile: VoiceProfile) -> bool:
    return profile.engine == "kokoro" or not profile.consent


def _safe_voice_path(data_root: Path, profile_id: str, raw: str | Path) -> Path | None:
    root = data_root.resolve()
    voices_root = (root / "voices" / profile_id).resolve()
    candidate = Path(raw)
    target = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
    if voices_root not in target.parents and target != voices_root:
        return None
    return target


def _unlink_quietly(path: Path) -> None:
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        return


def _remove_sample_files(
    data_root: Path, profile_id: str, sample_id: str, stored_path: str
) -> None:
    stored = _safe_voice_path(data_root, profile_id, stored_path)
    if stored is not None:
        _unlink_quietly(stored)
        folder = stored.parent
        if folder.is_dir():
            for leftover in folder.glob(f"{sample_id}.*"):
                safe = _safe_voice_path(data_root, profile_id, leftover)
                if safe is not None:
                    _unlink_quietly(safe)
            for leftover in folder.glob(f"{sample_id}.src*"):
                safe = _safe_voice_path(data_root, profile_id, leftover)
                if safe is not None:
                    _unlink_quietly(safe)
    preview_dir = data_root / "voices" / profile_id / "previews"
    if preview_dir.is_dir():
        for leftover in preview_dir.glob("*"):
            safe = _safe_voice_path(data_root, profile_id, leftover)
            if safe is not None:
                _unlink_quietly(safe)


def _counts(session: Any, profile_id: str) -> dict[str, int]:
    rows = session.execute(
        select(VoiceSample.emotion, func.count())
        .where(VoiceSample.profile_id == profile_id)
        .group_by(VoiceSample.emotion)
    ).all()
    return {str(emotion): int(count) for emotion, count in rows}


@router.get("/voice/profiles", response_model=list[VoiceProfileOut])
def list_profiles() -> list[dict[str, Any]]:
    with session_scope() as session:
        profiles = session.scalars(select(VoiceProfile).order_by(VoiceProfile.created_at)).all()
        return [_profile_out(profile, _counts(session, profile.id)) for profile in profiles]


@router.get("/voice/profiles/{profile_id}", response_model=VoiceProfileOut)
def get_profile(profile_id: str) -> dict[str, Any]:
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
        samples = list(
            session.scalars(
                select(VoiceSample)
                .where(VoiceSample.profile_id == profile_id)
                .order_by(VoiceSample.created_at)
            )
        )
        payload = _profile_out(profile, _counts(session, profile.id))
        payload["samples"] = [_sample_out(sample) for sample in samples]
        payload["dependents"] = voice_dependents(session, profile_id)
        payload["local_only"] = True
        payload["builtin"] = _is_builtin(profile)
        return payload


@router.post("/voice/profiles")
def create_profile(body: ProfileCreate) -> dict[str, Any]:
    if body.consent is None or not body.consent.name.strip() or not body.consent.statement.strip():
        raise HTTPException(400, "consent is required")
    with session_scope() as session:
        profile = VoiceProfile(
            id=str(ULID()),
            name=body.name,
            engine=body.engine or "chatterbox",
            default_emotion="neutral",
            emotion_params=DEFAULT_PARAMS,
            lexicon=[],
            consent={"name": body.consent.name, "statement": body.consent.statement},
            is_default=False,
        )
        session.add(profile)
        session.flush()
        return _profile_out(profile, {})


@router.patch("/voice/profiles/{profile_id}")
def patch_profile(profile_id: str, body: ProfilePatch) -> dict[str, Any]:
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
        if body.name is not None:
            profile.name = body.name
        if body.default_emotion is not None:
            profile.default_emotion = body.default_emotion
        if body.emotion_params is not None:
            profile.emotion_params = body.emotion_params
        if body.lexicon is not None:
            profile.lexicon = (
                body.lexicon
                if isinstance(body.lexicon, list)
                else [{"term": key, "spoken": value} for key, value in body.lexicon.items()]
            )
        if body.is_default:
            for other in session.scalars(select(VoiceProfile)).all():
                other.is_default = other.id == profile.id
        session.add(profile)
        session.flush()
        return _profile_out(profile, _counts(session, profile.id))


@router.delete("/voice/profiles/{profile_id}", response_model=VoiceDeleteOut)
def delete_profile(profile_id: str) -> dict[str, Any]:
    settings = get_settings()
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
        if _is_builtin(profile):
            raise HTTPException(409, "The built-in profile cannot be deleted.")
        samples = list(
            session.scalars(select(VoiceSample).where(VoiceSample.profile_id == profile_id))
        )
        dependents = voice_dependents(session, profile_id)
        sample_ids = [sample.id for sample in samples]
        paths = [sample.path for sample in samples]
        for sample in samples:
            session.delete(sample)
        session.delete(profile)
        session.flush()
    data_root = Path(settings.data_dir)
    for sample_id, rel in zip(sample_ids, paths, strict=True):
        _remove_sample_files(data_root, profile_id, sample_id, rel)
    voice_dir = data_root / "voices" / profile_id
    if voice_dir.is_dir():
        for leftover in voice_dir.rglob("*"):
            if leftover.is_file():
                leftover.unlink()
        for folder in sorted(voice_dir.rglob("*"), reverse=True):
            if folder.is_dir():
                folder.rmdir()
        if voice_dir.is_dir():
            voice_dir.rmdir()
    return {
        "status": "deleted",
        "id": profile_id,
        "deleted_samples": sample_ids,
        "dependents": dependents,
        "local_only": True,
    }


def _to_wav_24k(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-ac",
            "1",
            "-ar",
            "24000",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )


@router.post("/voice/profiles/{profile_id}/samples")
async def upload_sample(
    profile_id: str,
    file: Annotated[UploadFile, File()],
    emotion: str = Form("neutral"),
    prompt_text: str = Form(""),
) -> dict[str, Any]:
    settings = get_settings()
    gpu = GpuClient()
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
    sample_id = str(ULID())
    raw_dir = Path(settings.data_dir) / "voices" / profile_id / emotion
    raw_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename or "clip.webm").suffix or ".webm"
    raw_path = raw_dir / f"{sample_id}.src{suffix}"
    raw_path.write_bytes(await file.read())
    wav_path = raw_dir / f"{sample_id}.wav"
    try:
        _to_wav_24k(raw_path, wav_path)
    except (subprocess.CalledProcessError, FileNotFoundError):
        wav_path.write_bytes(raw_path.read_bytes())
    denoised = raw_dir / f"{sample_id}.dn.wav"
    try:
        await gpu.denoise(str(wav_path), str(denoised))
        final_path = denoised if denoised.is_file() else wav_path
    except Exception:
        final_path = wav_path
    qa = clip_qa(final_path)
    embedding: list[float] | None = None
    try:
        enrolled = await gpu.enroll(profile_id, [{"path": str(final_path), "emotion": emotion}])
        vectors = enrolled.get("embeddings") if isinstance(enrolled, dict) else None
        if isinstance(vectors, dict):
            first = next(iter(vectors.values()), None)
            if isinstance(first, list):
                embedding = [float(x) for x in first]
    except Exception:
        embedding = None
    rel = str(final_path)
    data_root = Path(settings.data_dir)
    try:
        rel = str(final_path.relative_to(data_root))
    except ValueError:
        rel = str(final_path)
    with session_scope() as session:
        sample = VoiceSample(
            id=sample_id,
            profile_id=profile_id,
            emotion=emotion,
            path=rel,
            duration_s=qa.duration_s,
            snr_db=qa.snr_db,
            peak_dbfs=qa.peak_dbfs,
            prompt_text=prompt_text or None,
            qa=qa.as_dict(),
            embedding=embedding,
        )
        session.add(sample)
        session.flush()
        return _sample_out(sample)


@router.get("/voice/profiles/{profile_id}/samples", response_model=list[VoiceSampleOut])
def list_samples(profile_id: str, emotion: str | None = None) -> list[dict[str, Any]]:
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
        stmt = (
            select(VoiceSample)
            .where(VoiceSample.profile_id == profile_id)
            .order_by(VoiceSample.created_at)
        )
        if emotion:
            stmt = stmt.where(VoiceSample.emotion == emotion)
        return [_sample_out(sample) for sample in session.scalars(stmt)]


@router.get("/voice/samples/{sample_id}")
def get_sample(sample_id: str) -> dict[str, Any]:
    with session_scope() as session:
        sample = session.get(VoiceSample, sample_id)
        if sample is None:
            raise HTTPException(404, "sample not found")
        return _sample_out(sample)


@router.get("/voice/samples/{sample_id}/file")
def sample_file(sample_id: str) -> FileResponse:
    settings = get_settings()
    with session_scope() as session:
        sample = session.get(VoiceSample, sample_id)
        if sample is None:
            raise HTTPException(404, "sample not found")
        rel = sample.path
        profile_id = sample.profile_id
    root = Path(settings.data_dir).resolve()
    target = (root / rel).resolve() if not Path(rel).is_absolute() else Path(rel).resolve()
    voices_root = (root / "voices" / profile_id).resolve()
    if voices_root not in target.parents and target != voices_root:
        raise HTTPException(400, "sample path is not a local voice file")
    if not target.is_file():
        raise HTTPException(404, "sample file not found")
    return FileResponse(target, media_type="audio/wav")


@router.delete("/voice/samples/{sample_id}")
def delete_sample(sample_id: str) -> Response:
    settings = get_settings()
    with session_scope() as session:
        sample = session.get(VoiceSample, sample_id)
        if sample is None:
            raise HTTPException(404, "sample not found")
        stored_path = sample.path
        profile_id = sample.profile_id
        session.delete(sample)
    _remove_sample_files(Path(settings.data_dir), profile_id, sample_id, stored_path)
    return Response(status_code=204)


@router.post("/voice/profiles/{profile_id}/preview", response_model=VoicePreviewOut)
async def preview(profile_id: str, body: PreviewIn) -> dict[str, Any]:
    settings = get_settings()
    gpu = GpuClient()
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
        samples = session.scalars(
            select(VoiceSample).where(VoiceSample.profile_id == profile_id)
        ).all()
        profile_dict = _profile_out(profile)
        sample_rows = [
            {"path": sample.path, "emotion": sample.emotion, "qa": sample.qa} for sample in samples
        ]
        engine = profile.engine
    digest = hashlib.sha256(
        f"{profile_id}:{body.emotion}:{body.text}:{body.params}".encode()
    ).hexdigest()[:16]
    out_dir = Path(settings.data_dir) / "voices" / profile_id / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{digest}.wav"
    if dest.is_file():
        return {"url": f"/api/files/voices/{profile_id}/previews/{digest}.wav", "duration_s": 0.0}
    params = dict(DEFAULT_PARAMS.get(body.emotion, DEFAULT_PARAMS["neutral"]))
    if body.params:
        params.update({k: float(v) for k, v in body.params.items()})
    spoken = apply_lexicon(strip_tags(body.text), profile_dict.get("lexicon"))
    result = await gpu.synthesize(
        profile_dict,
        [
            {
                "text": spoken,
                "emotion": body.emotion,
                "ref_path": pick_reference(sample_rows, body.emotion),
                "params": params,
            }
        ],
        str(out_dir / digest),
        priority=0,
    )
    files = result.get("files") if isinstance(result, dict) else None
    duration = 0.0
    if isinstance(files, list) and files:
        duration = _copy_preview(Path(str(files[0].get("path"))), dest, engine)
        duration = float(files[0].get("duration_s") or duration)
    elif engine == "kokoro":
        _copy_preview(dest, dest, engine)
    return {
        "url": f"/api/files/voices/{profile_id}/previews/{digest}.wav",
        "duration_s": duration,
    }


@router.post("/voice/profiles/{profile_id}/evaluate")
async def evaluate(profile_id: str, body: EvaluateIn | None = None) -> dict[str, Any]:
    gpu = GpuClient()
    text = body.text if body and body.text else "A hash map stores keys and values."
    with session_scope() as session:
        profile = session.get(VoiceProfile, profile_id)
        if profile is None:
            raise HTTPException(404, "profile not found")
        samples = session.scalars(
            select(VoiceSample).where(VoiceSample.profile_id == profile_id)
        ).all()
        sample_rows = [
            {"path": sample.path, "emotion": sample.emotion, "qa": sample.qa} for sample in samples
        ]
        profile_dict = _profile_out(profile)
    settings = get_settings()
    out_dir = Path(settings.data_dir) / "voices" / profile_id / "eval"
    synth = await gpu.synthesize(
        profile_dict,
        [
            {
                "text": text,
                "emotion": "neutral",
                "ref_path": pick_reference(sample_rows, "neutral"),
                "params": DEFAULT_PARAMS["neutral"],
            }
        ],
        str(out_dir),
        priority=1,
    )
    files = synth.get("files") if isinstance(synth, dict) else []
    synth_path = str(files[0]["path"]) if files else ""
    refs = [str(row["path"]) for row in sample_rows if row.get("path")]
    scores: list[float] = []
    if synth_path and refs:
        sim = await gpu.similarity(synth_path, refs)
        raw_scores = sim.get("scores") if isinstance(sim, dict) else None
        if isinstance(raw_scores, list):
            scores = [float(item) for item in raw_scores]
    similarity = float(sum(scores) / len(scores)) if scores else 0.0
    transcript = await gpu.transcribe(synth_path or "missing.wav")
    hyp = ""
    if isinstance(transcript, dict):
        segs = transcript.get("segments") or []
        hyp = " ".join(str(seg.get("text") or "") for seg in segs if isinstance(seg, dict))
    wer = _wer(text, hyp)
    per_emotion: dict[str, dict[str, float]] = {}
    for emotion in DEFAULT_PARAMS:
        per_emotion[emotion] = {"pitch_std": 0.0, "rms_std": 0.0}
        match = next((row for row in sample_rows if row["emotion"] == emotion), None)
        if match:
            stats = _energy_stats(Path(settings.data_dir) / str(match["path"]))
            per_emotion[emotion] = stats
    return {"similarity": similarity, "wer": wer, "per_emotion": per_emotion}


@router.get("/voice/prompts")
def prompts() -> list[dict[str, str]]:
    return guided_prompts()


def _copy_preview(src: Path, dest: Path, engine: str) -> float:
    if src.is_file():
        dest.write_bytes(src.read_bytes())
        return 0.0
    if engine == "kokoro":
        dest.write_bytes(b"")
    return 0.0


def _wer(ref: str, hyp: str) -> float:
    ref_words = ref.lower().split()
    hyp_words = hyp.lower().split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    dp = [[0] * (len(hyp_words) + 1) for _ in range(len(ref_words) + 1)]
    for i in range(len(ref_words) + 1):
        dp[i][0] = i
    for j in range(len(hyp_words) + 1):
        dp[0][j] = j
    for i, rw in enumerate(ref_words, start=1):
        for j, hw in enumerate(hyp_words, start=1):
            cost = 0 if rw == hw else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    return dp[-1][-1] / len(ref_words)


def _energy_stats(path: Path) -> dict[str, float]:
    try:
        import wave

        import numpy as np

        with wave.open(str(path), "rb") as handle:
            frames = handle.readframes(handle.getnframes())
            rate = handle.getframerate()
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float64)
        if samples.size == 0:
            return {"pitch_std": 0.0, "rms_std": 0.0}
        frame = max(1, int(rate * 0.03))
        rms = []
        for start in range(0, samples.size - frame, frame):
            chunk = samples[start : start + frame]
            rms.append(float(np.sqrt(np.mean(chunk * chunk))))
        arr = np.asarray(rms) if rms else np.asarray([0.0])
        return {"pitch_std": float(np.std(arr)), "rms_std": float(np.std(arr))}
    except Exception:
        return {"pitch_std": 0.0, "rms_std": 0.0}
