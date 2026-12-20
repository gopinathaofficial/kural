"""Studio HTTP contracts. OpenAPI is generated from these models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class StudioModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class IdeaSource(StudioModel):
    id: str | None = None
    source_type: str
    url: str
    title: str


class IdeaOut(StudioModel):
    id: str
    title: str
    summary: str
    pillar: str | None
    status: str
    score: dict[str, float]
    sources: list[IdeaSource]
    kind: str | None = None
    detected_at: str | None = None
    position: int
    created_at: str | None = None
    updated_at: str | None = None
    project_ids: list[str]


class BriefSource(StudioModel):
    kind: str
    value: str


class BriefOut(StudioModel):
    topic: str | None = None
    pillar: str | None = None
    audience: str | None = None
    angle: str | None = None
    formats: list[str] | None = None
    source: BriefSource | None = None
    target_seconds: int | None = None


class ProjectOut(StudioModel):
    id: str
    title: str
    status: str
    pillar: str | None
    idea_id: str | None
    brief: BriefOut | None
    asset_counts: dict[str, int]
    asset_count: int
    run_id: str | None
    run_status: str | None
    created_at: str | None
    updated_at: str | None
    attached_media_ids: list[str]


class AssetFile(StudioModel):
    url: str | None = None
    path: str | None = None
    kind: str | None = None
    role: str | None = None
    mime: str | None = None
    alt: str | None = None
    sha256: str | None = None


class ValidationIssue(StudioModel):
    message: str | None = None


class ValidationOut(StudioModel):
    violations: list[ValidationIssue] | None = None


class VersionOut(StudioModel):
    id: str
    asset_id: str
    version: int
    created_at: str | None
    created_by: str
    doc: dict[str, Any]
    files: list[AssetFile]
    critic: dict[str, Any] | None = None
    validation: ValidationOut | None
    source_run_id: str | None
    parent_version_id: str | None
    approved: bool
    manifest: dict[str, Any] | None


class AssetOut(StudioModel):
    id: str
    title: str
    project_id: str
    kind: str
    status: str
    current_version: int
    doc: dict[str, Any]
    versions: list[VersionOut] | None = None
    files: list[AssetFile]
    thumb_url: str | None = None
    approved: bool | None = None


class ProjectRunOut(StudioModel):
    id: str
    status: str | None = None
    topic: str | None = None
    cost_usd: float | None = None
    error: str | None = None


class ReportOut(StudioModel):
    summary: str | None = None


class ProjectDetailOut(ProjectOut):
    assets: list[AssetOut]
    run: ProjectRunOut | None = None
    report: ReportOut | None = None


class CreateProjectOut(StudioModel):
    project_id: str
    run_id: str
    job_id: str | None = None


class JobIdOut(StudioModel):
    job_id: str


class JobPayload(StudioModel):
    project_id: str | None = None
    run_id: str | None = None
    asset_id: str | None = None
    reviewed_version: int | None = None
    media_id: str | None = None
    edit_id: str | None = None


class JobResult(StudioModel):
    status: str | None = None
    asset_id: str | None = None
    kind: str | None = None
    part: int | None = None
    instruction: str | None = None
    base_version: int | None = None
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
    accepted_version: int | None = None


class JobOut(StudioModel):
    id: str
    kind: str
    status: str
    progress: float | None
    error: str | None
    created_at: str | None
    started_at: str | None = None
    finished_at: str | None = None
    attempt: int | None = None
    payload: JobPayload | None = None
    result: JobResult | None = None
    parent_id: str | None = None
    operation_key: str | None = None


class JobEventOut(StudioModel):
    event_id: int
    job_id: str
    status: str
    progress: float | None
    error: str | None
    created_at: str | None


class MediaProjectRef(StudioModel):
    id: str
    title: str


class MediaEditRef(StudioModel):
    id: str
    asset_id: str | None = None
    status: str | None = None


class MediaAssetRef(StudioModel):
    id: str
    project_id: str
    title: str
    kind: str | None = None


class MediaUsageOut(StudioModel):
    projects: list[MediaProjectRef] | None = None
    edits: list[MediaEditRef] | None = None
    assets: list[MediaAssetRef] | None = None


class TranscriptSegment(StudioModel):
    text: str
    start: float | None = None
    end: float | None = None


class TranscriptOut(StudioModel):
    segments: list[TranscriptSegment] | None = None


class ProbeOut(StudioModel):
    width: int | None = None
    height: int | None = None


class MediaOut(StudioModel):
    id: str
    filename: str
    kind: str
    duration_s: float | None
    tags: list[str]
    proxy_url: str | None
    thumb_url: str | None
    created_at: str | None = None
    probe: ProbeOut | None = None
    transcript: TranscriptOut | None = None
    project_ids: list[str]
    usage: MediaUsageOut | None = None
    path: str | None = None
    size_bytes: int | None = None


class ProjectMediaItem(StudioModel):
    id: str
    kind: str
    filename: str
    duration_s: float | None = None
    thumb_url: str | None = None
    proxy_url: str | None = None


class ProjectMediaOut(StudioModel):
    project_id: str
    media_ids: list[str]
    media: list[ProjectMediaItem]


class AttachMediaOut(StudioModel):
    status: str
    project_id: str
    media_id: str
    media_ids: list[str]


class DetachMediaOut(StudioModel):
    status: str
    media_ids: list[str]
    project_id: str | None = None
    media_id: str | None = None


class CapabilitiesOut(StudioModel):
    publish_dry_run: bool
    platforms: dict[str, Any]
    gpu_url: str | None = None
    cpu_alternatives: list[str]


class FormatsOut(StudioModel):
    formats: dict[str, Any]


class HealthLiveOut(StudioModel):
    status: str


class HealthReadyOut(StudioModel):
    status: str
    db: bool
    redis: bool
    gpu: bool
    asr: bool | None = None
    gpu_required: bool
    cpu_alternatives: list[str]
    publish_dry_run: bool


class AccountQuota(StudioModel):
    used: int
    limit: int


class AccountOut(StudioModel):
    id: str | None
    account_id: str | None
    platform: str
    connected: bool
    display_name: str
    expires_at: str | None
    scopes: list[str]
    quota: AccountQuota | None = None
    reconnect: bool | None = None


class SampleQa(StudioModel):
    ok: bool | None = None
    reasons: list[str] | None = None
    clipped: bool | None = None
    silence_ratio: float | None = None


class VoiceSampleOut(StudioModel):
    id: str
    profile_id: str
    emotion: str
    url: str
    local_only: bool | None = None
    duration_s: float | None = None
    snr_db: float | None = None
    peak_dbfs: float | None = None
    prompt_text: str | None = None
    created_at: str | None = None
    qa: SampleQa | None = None
    path: str | None = None


class VoiceDependentOut(StudioModel):
    project_id: str
    project_title: str
    asset_id: str | None = None
    asset_title: str | None = None


class EmotionParams(StudioModel):
    exaggeration: float
    cfg_weight: float
    temperature: float
    speed: float


class LexiconRow(StudioModel):
    term: str
    spoken: str


class ConsentOut(StudioModel):
    name: str | None = None
    statement: str | None = None


class VoiceProfileOut(StudioModel):
    id: str
    name: str
    engine: str
    is_default: bool
    base_voice: str | None = None
    default_emotion: str | None = None
    sample_counts: dict[str, int]
    emotion_params: dict[str, EmotionParams]
    lexicon: list[LexiconRow | str]
    consent: ConsentOut | None = None
    samples: list[VoiceSampleOut] | None = None
    dependents: list[VoiceDependentOut] | None = None
    local_only: bool | None = None
    builtin: bool | None = None


class VoiceDeleteOut(StudioModel):
    status: str
    id: str
    deleted_samples: list[str] | None = None
    dependents: list[VoiceDependentOut] | None = None
    local_only: bool | None = None


class VoicePreviewOut(StudioModel):
    url: str


class InboxItemOut(StudioModel):
    id: str
    platform: str
    author: str
    text: str
    kind: str
    reply_draft: str | None
    reply_status: str
    make_idea: bool | None = None
    post_id: str | None = None
    owner_post_id: str | None = None
    account_id: str | None = None
    ts: str | None = None
    external_id: str | None = None
    like_count: int | None = None


class DeliverySnapshot(StudioModel):
    version: int | None = None
    mode: str | None = None
    account_id: str | None = None
    timezone: str | None = None
    caption: Any = None
    doc: dict[str, Any] | None = None
    asset_version_id: str | None = None
    files: list[AssetFile] | None = None


class DeliveryOut(StudioModel):
    id: str
    platform: str
    format: str | None
    status: str
    scheduled_at: str | None
    asset_id: str | None = None
    asset_version: int | None = None
    title: str | None = None
    pillar: str | None = None
    thumbnail: str | None = None
    url: str | None = None
    error: str | None = None
    mode: str | None = None
    account_id: str | None = None
    timezone: str | None = None
    snapshot: DeliverySnapshot | None = None
    caption: Any = None
    publish_dry_run: bool | None = None
    attempts: int | None = None
    external_id: str | None = None
    outcome: str | None = None


class UnscheduledOut(StudioModel):
    id: str
    title: str
    kind: str
    pillar: str | None = None


class CalendarOut(StudioModel):
    posts: list[DeliveryOut]
    unscheduled: list[UnscheduledOut]
    balance: dict[str, Any] | None = None
    timezone: str | None = None
    publish_dry_run: bool | None = None


class UnscheduleOut(StudioModel):
    status: str
    id: str


class KnowledgeUsage(StudioModel):
    id: str
    title: str
    via: str | None = None


class KnowledgeExclusions(StudioModel):
    excluded: bool | None = None
    excluded_project_ids: list[str] | None = None


class KnowledgeProvenance(StudioModel):
    kind: str | None = None
    source: str | None = None
    path: str | None = None


class KnowledgeDocOut(StudioModel):
    id: str
    title: str
    kind: str
    chunks: int
    source: str | None = None
    created_at: str | None = None
    ingestion_state: str | None = None
    usage_count: int | None = None
    usage: list[KnowledgeUsage] | None = None
    exclusions: KnowledgeExclusions | None = None
    provenance: KnowledgeProvenance | None = None
    path: str | None = None
    meta: dict[str, Any] | None = None


class AnalyticsCoverage(StudioModel):
    live_posts: int
    with_metrics: int
    missing: int


class AnalyticsSyncOut(StudioModel):
    last_sync: str | None
    coverage: AnalyticsCoverage
    definition: str
    synced: int | None = None


class EditOut(StudioModel):
    id: str
    media_id: str
    asset_id: str | None = None
    status: str | None = None


class QaOut(StudioModel):
    passed: bool | None = None


class EditRenderOut(StudioModel):
    edit_id: str
    job_id: str | None
    status: str
    edit_status: str | None = None
    progress: float | None
    error: str | None
    version: int
    reviewed_version: int | None = None
    output_path: str | None = None
    output_url: str | None = None
    asset_id: str | None = None
    project_id: str | None = None
    result: dict[str, Any] | None = None
    qa: QaOut | None = None


class ExportOut(StudioModel):
    asset_id: str
    version: int
    files: list[AssetFile]
    manifest: dict[str, Any] | None = None


class RadarScanOut(StudioModel):
    created: str
    job_id: str | None = None


class ScriptOut(StudioModel):
    id: str
    version: int
    reel_doc: dict[str, Any]
