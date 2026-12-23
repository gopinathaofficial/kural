/* Generated from the Kural FastAPI OpenAPI document. Do not edit. */

export type AccessOut = {
  "enabled": boolean;
  "configured": boolean;
  "signed_in": boolean;
};

export type AccountOut = {
  "id": string | null;
  "account_id": string | null;
  "platform": string;
  "connected": boolean;
  "display_name": string;
  "expires_at": string | null;
  "scopes": Array<string>;
  "quota"?: AccountQuota | null;
  "reconnect"?: boolean | null;
};

export type AccountQuota = {
  "used": number;
  "limit": number;
};

export type ActIn = {
  "action": "approve" | "change" | "pause" | "resume" | "stop";
  "note"?: string;
};

export type AnalyticsCoverage = {
  "live_posts": number;
  "with_metrics": number;
  "missing": number;
};

export type AnalyticsSyncOut = {
  "last_sync": string | null;
  "coverage": AnalyticsCoverage;
  "definition": string;
  "synced"?: number | null;
};

export type ApproveBody = {
  "version"?: number | null;
  "render"?: boolean;
};

export type AssetFile = {
  "url"?: string | null;
  "path"?: string | null;
  "kind"?: string | null;
  "role"?: string | null;
  "mime"?: string | null;
  "alt"?: string | null;
  "sha256"?: string | null;
};

export type AssetOut = {
  "id": string;
  "title": string;
  "project_id": string;
  "kind": string;
  "status": string;
  "current_version": number;
  "doc": Record<string, unknown>;
  "versions"?: Array<VersionOut> | null;
  "files": Array<AssetFile>;
  "thumb_url"?: string | null;
  "approved"?: boolean | null;
};

export type AttachBody = {
  "project_id": string;
};

export type AttachMediaBody = {
  "media_id": string;
};

export type AttachMediaOut = {
  "status": string;
  "project_id": string;
  "media_id": string;
  "media_ids": Array<string>;
};

export type AuditOut = {
  "id": string;
  "at": string;
  "trace_id": string | null;
  "actor": string;
  "action": string;
  "target": string;
  "outcome": string;
  "detail": Record<string, unknown>;
};

export type AutofillBody = {
  "week_start": string;
};

export type Body_create_document_api_kb_documents_post = {
  "file"?: string | null;
  "url"?: string | null;
  "repo"?: string | null;
  "title"?: string | null;
};

export type Body_upload_sample_api_voice_profiles__profile_id__samples_post = {
  "file": string;
  "emotion"?: string;
  "prompt_text"?: string;
};

export type BrandKitIn = {
  "name"?: string | null;
  "handle"?: string | null;
  "mark"?: string | null;
  "colors"?: Record<string, string> | null;
  "fonts"?: Record<string, string> | null;
  "logoPath"?: string | null;
  "captionStyle"?: "karaoke" | "bold_pop" | "minimal" | null;
  "watermark"?: BrandWatermark | null;
  "intro"?: BrandSting | null;
  "outro"?: BrandSting | null;
  "pillars"?: Array<Pillar> | null;
  "active"?: boolean | null;
};

export type BrandSting = {
  "enabled"?: boolean;
  "duration_s"?: number;
  "sting_path"?: string | null;
};

export type BrandWatermark = {
  "enabled"?: boolean;
  "position"?: "tl" | "tr" | "bl" | "br";
  "opacity"?: number;
};

export type BriefOut = {
  "topic"?: string | null;
  "pillar"?: string | null;
  "audience"?: string | null;
  "angle"?: string | null;
  "formats"?: Array<string> | null;
  "source"?: BriefSource | null;
  "target_seconds"?: number | null;
};

export type BriefSource = {
  "kind": string;
  "value": string;
};

export type CalendarOut = {
  "posts": Array<DeliveryOut>;
  "unscheduled": Array<UnscheduledOut>;
  "balance"?: Record<string, unknown> | null;
  "timezone"?: string | null;
  "publish_dry_run"?: boolean | null;
};

export type CapabilitiesOut = {
  "publish_dry_run": boolean;
  "platforms": Record<string, unknown>;
  "gpu_url"?: string | null;
  "cpu_alternatives": Array<string>;
};

export type ChatBody = {
  "conversation_id"?: string | null;
  "message": string;
};

export type ConsentIn = {
  "name": string;
  "statement": string;
};

export type ConsentOut = {
  "name"?: string | null;
  "statement"?: string | null;
};

export type CreateProjectBody = {
  "formats"?: Array<string> | null;
  "auto_pack"?: boolean;
  "title": string;
  "pillar"?: string | null;
  "idea_id"?: string | null;
  "source": SourceIn;
  "target_seconds"?: number | null;
  "audience"?: string;
  "angle"?: string;
};

export type CreateProjectOut = {
  "project_id": string;
  "run_id": string;
  "job_id"?: string | null;
};

export type CreateRunBody = {
  "topic": string;
  "audience"?: string;
  "angle"?: string;
  "target_seconds"?: number;
  "auto_approve"?: boolean;
  "formats"?: Array<string> | null;
};

export type DeliveryOut = {
  "id": string;
  "platform": string;
  "format": string | null;
  "status": string;
  "scheduled_at": string | null;
  "asset_id"?: string | null;
  "asset_version"?: number | null;
  "title"?: string | null;
  "pillar"?: string | null;
  "thumbnail"?: string | null;
  "url"?: string | null;
  "error"?: string | null;
  "mode"?: string | null;
  "account_id"?: string | null;
  "timezone"?: string | null;
  "snapshot"?: DeliverySnapshot | null;
  "caption"?: unknown;
  "publish_dry_run"?: boolean | null;
  "attempts"?: number | null;
  "external_id"?: string | null;
  "outcome"?: string | null;
};

export type DeliverySnapshot = {
  "version"?: number | null;
  "mode"?: string | null;
  "account_id"?: string | null;
  "timezone"?: string | null;
  "caption"?: unknown;
  "doc"?: Record<string, unknown> | null;
  "asset_version_id"?: string | null;
  "files"?: Array<AssetFile> | null;
};

export type DetachMediaOut = {
  "status": string;
  "media_ids": Array<string>;
  "project_id"?: string | null;
  "media_id"?: string | null;
};

export type EditCreate = {
  "media_id": string;
  "output"?: string;
  "project_id"?: string | null;
};

export type EditOut = {
  "id": string;
  "media_id": string;
  "asset_id"?: string | null;
  "status"?: string | null;
};

export type EditPatch = {
  "words"?: Array<Word> | null;
  "output"?: string | null;
  "captions"?: boolean | null;
  "caption_style"?: string | null;
  "intro"?: boolean | null;
  "outro"?: boolean | null;
  "punch_ins"?: boolean | null;
  "music"?: string | null;
  "overlays"?: Array<Record<string, unknown>> | null;
};

export type EditRenderOut = {
  "edit_id": string;
  "job_id": string | null;
  "status": string;
  "edit_status"?: string | null;
  "progress": number | null;
  "error": string | null;
  "version": number;
  "reviewed_version"?: number | null;
  "output_path"?: string | null;
  "output_url"?: string | null;
  "asset_id"?: string | null;
  "project_id"?: string | null;
  "result"?: Record<string, unknown> | null;
  "qa"?: QaOut | null;
};

export type EmotionParams = {
  "exaggeration": number;
  "cfg_weight": number;
  "temperature": number;
  "speed": number;
};

export type EvaluateIn = {
  "text"?: string | null;
};

export type ExportOut = {
  "asset_id": string;
  "version": number;
  "files": Array<AssetFile>;
  "manifest"?: Record<string, unknown> | null;
};

export type FilmIn = {
  "topic": string;
  "style"?: "auto" | "3d" | "paper" | "2d";
  "seconds"?: number;
  "notes"?: string;
};

export type FilmOut = {
  "id": string;
  "topic": string;
  "stage": string;
  "status": string;
  "state": Record<string, unknown>;
  "trace_id": string | null;
  "created_at": string;
  "updated_at": string;
};

export type FormatsOut = {
  "formats": Record<string, unknown>;
};

export type GpuDetail = {
  "cuda"?: boolean | null;
  "device"?: string | null;
  "vram_total_mb"?: number | null;
  "status"?: string | null;
  "asr_ok"?: boolean | null;
  "asr_error"?: string | null;
};

export type HTTPValidationError = {
  "detail"?: Array<ValidationError>;
};

export type HealthLiveOut = {
  "status": string;
};

export type HealthReadyOut = {
  "status": string;
  "db": boolean;
  "redis": boolean;
  "gpu": boolean;
  "asr"?: boolean | null;
  "gpu_required": boolean;
  "cpu_alternatives": Array<string>;
  "publish_dry_run": boolean;
};

export type HealthStatus = {
  "status": string;
  "db": boolean;
  "redis": boolean;
  "searxng": boolean;
  "renderer": boolean;
  "gpu": boolean;
  "asr"?: boolean | null;
  "browser": boolean;
  "gpu_detail"?: GpuDetail | null;
};

export type IdeaCreate = {
  "title": string;
  "summary"?: string | null;
  "pillar"?: string | null;
};

export type IdeaOut = {
  "id": string;
  "title": string;
  "summary": string;
  "pillar": string | null;
  "status": string;
  "score": Record<string, number>;
  "sources": Array<IdeaSource>;
  "kind"?: string | null;
  "detected_at"?: string | null;
  "position": number;
  "created_at"?: string | null;
  "updated_at"?: string | null;
  "project_ids": Array<string>;
};

export type IdeaPatch = {
  "status"?: string | null;
  "position"?: number | null;
  "pillar"?: string | null;
  "title"?: string | null;
};

export type IdeaSource = {
  "id"?: string | null;
  "source_type": string;
  "url": string;
  "title": string;
};

export type IllustrateBody = {
  "prompt": string;
  "width"?: number;
  "height"?: number;
  "seed"?: number | null;
  "slide_index"?: number | null;
};

export type InboxItemOut = {
  "id": string;
  "platform": string;
  "author": string;
  "text": string;
  "kind": string;
  "reply_draft": string | null;
  "reply_status": string;
  "make_idea"?: boolean | null;
  "post_id"?: string | null;
  "owner_post_id"?: string | null;
  "account_id"?: string | null;
  "ts"?: string | null;
  "external_id"?: string | null;
  "like_count"?: number | null;
};

export type InboxPatch = {
  "reply_draft"?: string | null;
  "reply_status"?: string | null;
};

export type InstagramTokenBody = {
  "token": string;
  "ig_user_id"?: string | null;
};

export type JobEventOut = {
  "event_id": number;
  "job_id": string;
  "status": string;
  "progress": number | null;
  "error": string | null;
  "created_at": string | null;
};

export type JobIdOut = {
  "job_id": string;
};

export type JobOut = {
  "id": string;
  "kind": string;
  "status": string;
  "progress": number | null;
  "error": string | null;
  "created_at": string | null;
  "started_at"?: string | null;
  "finished_at"?: string | null;
  "attempt"?: number | null;
  "payload"?: JobPayload | null;
  "result"?: JobResult | null;
  "parent_id"?: string | null;
  "operation_key"?: string | null;
};

export type JobPayload = {
  "project_id"?: string | null;
  "run_id"?: string | null;
  "asset_id"?: string | null;
  "reviewed_version"?: number | null;
  "media_id"?: string | null;
  "edit_id"?: string | null;
};

export type JobResult = {
  "status"?: string | null;
  "asset_id"?: string | null;
  "kind"?: string | null;
  "part"?: number | null;
  "instruction"?: string | null;
  "base_version"?: number | null;
  "before"?: Record<string, unknown> | null;
  "after"?: Record<string, unknown> | null;
  "accepted_version"?: number | null;
};

export type KbJsonBody = {
  "url"?: string | null;
  "repo"?: string | null;
  "title"?: string | null;
};

export type KnowledgeDocOut = {
  "id": string;
  "title": string;
  "kind": string;
  "chunks": number;
  "source"?: string | null;
  "created_at"?: string | null;
  "ingestion_state"?: string | null;
  "usage_count"?: number | null;
  "usage"?: Array<KnowledgeUsage> | null;
  "exclusions"?: KnowledgeExclusions | null;
  "provenance"?: KnowledgeProvenance | null;
  "path"?: string | null;
  "meta"?: Record<string, unknown> | null;
};

export type KnowledgeExclusions = {
  "excluded"?: boolean | null;
  "excluded_project_ids"?: Array<string> | null;
};

export type KnowledgeProvenance = {
  "kind"?: string | null;
  "source"?: string | null;
  "path"?: string | null;
};

export type KnowledgeUsage = {
  "id": string;
  "title": string;
  "via"?: string | null;
};

export type LexiconRow = {
  "term": string;
  "spoken": string;
};

export type MediaAssetRef = {
  "id": string;
  "project_id": string;
  "title": string;
  "kind"?: string | null;
};

export type MediaEditRef = {
  "id": string;
  "asset_id"?: string | null;
  "status"?: string | null;
};

export type MediaOut = {
  "id": string;
  "filename": string;
  "kind": string;
  "duration_s": number | null;
  "tags": Array<string>;
  "proxy_url": string | null;
  "thumb_url": string | null;
  "created_at"?: string | null;
  "probe"?: ProbeOut | null;
  "transcript"?: TranscriptOut | null;
  "project_ids": Array<string>;
  "usage"?: MediaUsageOut | null;
  "path"?: string | null;
  "size_bytes"?: number | null;
};

export type MediaPatch = {
  "tags"?: Array<string>;
};

export type MediaProjectRef = {
  "id": string;
  "title": string;
};

export type MediaUsageOut = {
  "projects"?: Array<MediaProjectRef> | null;
  "edits"?: Array<MediaEditRef> | null;
  "assets"?: Array<MediaAssetRef> | null;
};

export type MoveBody = {
  "at": string;
};

export type NewPasswordIn = {
  "password": string;
};

export type OpenBody = {
  "url": string;
};

export type PackBody = {
  "formats": Array<string>;
  "run_id"?: string | null;
};

export type PasswordIn = {
  "password": string;
};

export type PersonaBody = {
  "tone"?: string | null;
  "audience"?: string | null;
  "do"?: Array<string> | null;
  "dont"?: Array<string> | null;
  "banned_phrases"?: Array<string> | null;
  "sample_posts"?: Array<string> | null;
  "signature_cta"?: string | null;
};

export type PickBody = {
  "index": number;
};

export type Pillar = {
  "key": string;
  "label": string;
  "accent": string;
  "icon": string;
};

export type PreviewIn = {
  "text": string;
  "emotion"?: string;
  "params"?: Record<string, number> | null;
};

export type ProbeOut = {
  "width"?: number | null;
  "height"?: number | null;
};

export type ProfileCreate = {
  "name": string;
  "engine"?: string;
  "consent"?: ConsentIn | null;
};

export type ProfilePatch = {
  "name"?: string | null;
  "default_emotion"?: string | null;
  "emotion_params"?: Record<string, unknown> | null;
  "lexicon"?: Array<unknown> | Record<string, unknown> | null;
  "is_default"?: boolean | null;
};

export type ProjectBody = {
  "formats"?: Array<string> | null;
  "auto_pack"?: boolean;
  "title"?: string;
  "pillar"?: string | null;
  "idea_id"?: string | null;
  "source"?: SourceIn | null;
  "target_seconds"?: number | null;
  "audience"?: string;
  "angle"?: string;
};

export type ProjectDetailOut = {
  "id": string;
  "title": string;
  "status": string;
  "pillar": string | null;
  "idea_id": string | null;
  "brief": BriefOut | null;
  "asset_counts": Record<string, number>;
  "asset_count": number;
  "run_id": string | null;
  "run_status": string | null;
  "created_at": string | null;
  "updated_at": string | null;
  "attached_media_ids": Array<string>;
  "assets": Array<AssetOut>;
  "run"?: ProjectRunOut | null;
  "report"?: ReportOut | null;
};

export type ProjectMediaItem = {
  "id": string;
  "kind": string;
  "filename": string;
  "duration_s"?: number | null;
  "thumb_url"?: string | null;
  "proxy_url"?: string | null;
};

export type ProjectMediaOut = {
  "project_id": string;
  "media_ids": Array<string>;
  "media": Array<ProjectMediaItem>;
};

export type ProjectOut = {
  "id": string;
  "title": string;
  "status": string;
  "pillar": string | null;
  "idea_id": string | null;
  "brief": BriefOut | null;
  "asset_counts": Record<string, number>;
  "asset_count": number;
  "run_id": string | null;
  "run_status": string | null;
  "created_at": string | null;
  "updated_at": string | null;
  "attached_media_ids": Array<string>;
};

export type ProjectRunOut = {
  "id": string;
  "status"?: string | null;
  "topic"?: string | null;
  "cost_usd"?: number | null;
  "error"?: string | null;
};

export type PublishBody = {
  "platforms": Array<string>;
  "scheduled_at"?: string | null;
  "captions"?: Record<string, unknown> | null;
};

export type QaOut = {
  "passed"?: boolean | null;
};

export type RadarScanOut = {
  "created": string;
  "job_id"?: string | null;
};

export type RegenDecisionBody = {
  "expected_version"?: number | null;
  "job_id": string;
};

export type RenderBody = {
  "project_id"?: string | null;
};

export type ReportOut = {
  "summary"?: string | null;
};

export type RerollBody = {
  "variant"?: number;
};

export type ResearchPage = {
  "items": Array<ResearchSummary>;
  "total": number;
  "page": number;
  "page_size": number;
};

export type ResearchSummary = {
  "id": string;
  "project_id": string | null;
  "topic": string;
  "created_at": string | null;
  "status": string;
  "source_types": Array<string>;
};

export type ResumeBody = {
  "action": string;
  "payload"?: Record<string, unknown> | null;
};

export type RevisionBody = {
  "expected_version"?: number | null;
};

export type RunnerOut = {
  "online": boolean;
  "info": Record<string, unknown>;
};

export type SampleQa = {
  "ok"?: boolean | null;
  "reasons"?: Array<string> | null;
  "clipped"?: boolean | null;
  "silence_ratio"?: number | null;
};

export type ScanBody = {
  "pillars"?: Array<string> | null;
};

export type ScheduleBody = {
  "asset_id": string;
  "platform": string;
  "format": string;
  "at": string;
  "caption_variant"?: Record<string, unknown> | null;
  "account_id"?: string | null;
};

export type ScriptOut = {
  "id": string;
  "version": number;
  "reel_doc": Record<string, unknown>;
};

export type SettingsPatch = {
  "brand"?: string | null;
  "handle"?: string | null;
  "voice"?: string | null;
};

export type SourceIn = {
  "kind": "topic" | "url" | "repo" | "media";
  "value": string;
};

export type StepOut = {
  "span_id": string;
  "parent_id": string | null;
  "service": string;
  "kind": string;
  "name": string;
  "actor": string;
  "run_id": string | null;
  "status": string;
  "error": string | null;
  "started_at": string;
  "ms": number;
  "attrs": Record<string, unknown>;
};

export type TaskBody = {
  "goal": string;
  "start_url"?: string | null;
};

export type TemplateIn = {
  "name": string;
  "spec"?: Record<string, unknown>;
};

export type TraceDetailOut = {
  "trace_id": string;
  "summary": string;
  "steps": Array<StepOut>;
};

export type TraceOut = {
  "trace_id": string;
  "name": string;
  "actor": string;
  "started_at": string;
  "steps": number;
  "errors": number;
  "ms": number;
  "run_id"?: string | null;
};

export type TranscriptOut = {
  "segments"?: Array<TranscriptSegment> | null;
};

export type TranscriptSegment = {
  "text": string;
  "start"?: number | null;
  "end"?: number | null;
};

export type UnscheduleOut = {
  "status": string;
  "id": string;
};

export type UnscheduledOut = {
  "id": string;
  "title": string;
  "kind": string;
  "pillar"?: string | null;
};

export type UploadInit = {
  "filename": string;
  "size": number;
  "mime"?: string;
};

export type ValidationError = {
  "loc": Array<string | number>;
  "msg": string;
  "type": string;
  "input"?: unknown;
  "ctx"?: Record<string, unknown>;
};

export type ValidationIssue = {
  "message"?: string | null;
};

export type ValidationOut = {
  "violations"?: Array<ValidationIssue> | null;
};

export type VersionBody = {
  "expected_version"?: number | null;
  "doc": Record<string, unknown>;
};

export type VersionOut = {
  "id": string;
  "asset_id": string;
  "version": number;
  "created_at": string | null;
  "created_by": string;
  "doc": Record<string, unknown>;
  "files": Array<AssetFile>;
  "critic"?: Record<string, unknown> | null;
  "validation": ValidationOut | null;
  "source_run_id": string | null;
  "parent_version_id": string | null;
  "approved": boolean;
  "manifest": Record<string, unknown> | null;
};

export type VoiceDeleteOut = {
  "status": string;
  "id": string;
  "deleted_samples"?: Array<string> | null;
  "dependents"?: Array<VoiceDependentOut> | null;
  "local_only"?: boolean | null;
};

export type VoiceDependentOut = {
  "project_id": string;
  "project_title": string;
  "asset_id"?: string | null;
  "asset_title"?: string | null;
};

export type VoicePreviewOut = {
  "url": string;
};

export type VoiceProfileOut = {
  "id": string;
  "name": string;
  "engine": string;
  "is_default": boolean;
  "base_voice"?: string | null;
  "default_emotion"?: string | null;
  "sample_counts": Record<string, number>;
  "emotion_params": Record<string, EmotionParams>;
  "lexicon": Array<LexiconRow | string>;
  "consent"?: ConsentOut | null;
  "samples"?: Array<VoiceSampleOut> | null;
  "dependents"?: Array<VoiceDependentOut> | null;
  "local_only"?: boolean | null;
  "builtin"?: boolean | null;
};

export type VoiceSampleOut = {
  "id": string;
  "profile_id": string;
  "emotion": string;
  "url": string;
  "local_only"?: boolean | null;
  "duration_s"?: number | null;
  "snr_db"?: number | null;
  "peak_dbfs"?: number | null;
  "prompt_text"?: string | null;
  "created_at"?: string | null;
  "qa"?: SampleQa | null;
  "path"?: string | null;
};

export type Word = {
  "w": string;
  "start": number;
  "end": number;
  "removed"?: boolean;
  "reason"?: "silence" | "filler" | "retake" | "user" | null;
};

export type kural__api__routes_assets__RegenBody = {
  "expected_version"?: number | null;
  "instruction"?: string;
  "part"?: number | null;
};

export type kural__api__routes_kb__ExclusionBody = {
  "excluded"?: boolean;
  "project_id"?: string | null;
};

export type kural__api__routes_scripts__RegenBody = {
  "instruction"?: string;
};

export type kural__api__routes_studio__ExclusionBody = {
  "source_id": string;
  "excluded"?: boolean;
};

export type Schemas = {
  AccessOut: AccessOut;
  AccountOut: AccountOut;
  AccountQuota: AccountQuota;
  ActIn: ActIn;
  AnalyticsCoverage: AnalyticsCoverage;
  AnalyticsSyncOut: AnalyticsSyncOut;
  ApproveBody: ApproveBody;
  AssetFile: AssetFile;
  AssetOut: AssetOut;
  AttachBody: AttachBody;
  AttachMediaBody: AttachMediaBody;
  AttachMediaOut: AttachMediaOut;
  AuditOut: AuditOut;
  AutofillBody: AutofillBody;
  Body_create_document_api_kb_documents_post: Body_create_document_api_kb_documents_post;
  Body_upload_sample_api_voice_profiles__profile_id__samples_post: Body_upload_sample_api_voice_profiles__profile_id__samples_post;
  BrandKitIn: BrandKitIn;
  BrandSting: BrandSting;
  BrandWatermark: BrandWatermark;
  BriefOut: BriefOut;
  BriefSource: BriefSource;
  CalendarOut: CalendarOut;
  CapabilitiesOut: CapabilitiesOut;
  ChatBody: ChatBody;
  ConsentIn: ConsentIn;
  ConsentOut: ConsentOut;
  CreateProjectBody: CreateProjectBody;
  CreateProjectOut: CreateProjectOut;
  CreateRunBody: CreateRunBody;
  DeliveryOut: DeliveryOut;
  DeliverySnapshot: DeliverySnapshot;
  DetachMediaOut: DetachMediaOut;
  EditCreate: EditCreate;
  EditOut: EditOut;
  EditPatch: EditPatch;
  EditRenderOut: EditRenderOut;
  EmotionParams: EmotionParams;
  EvaluateIn: EvaluateIn;
  ExportOut: ExportOut;
  FilmIn: FilmIn;
  FilmOut: FilmOut;
  FormatsOut: FormatsOut;
  GpuDetail: GpuDetail;
  HTTPValidationError: HTTPValidationError;
  HealthLiveOut: HealthLiveOut;
  HealthReadyOut: HealthReadyOut;
  HealthStatus: HealthStatus;
  IdeaCreate: IdeaCreate;
  IdeaOut: IdeaOut;
  IdeaPatch: IdeaPatch;
  IdeaSource: IdeaSource;
  IllustrateBody: IllustrateBody;
  InboxItemOut: InboxItemOut;
  InboxPatch: InboxPatch;
  InstagramTokenBody: InstagramTokenBody;
  JobEventOut: JobEventOut;
  JobIdOut: JobIdOut;
  JobOut: JobOut;
  JobPayload: JobPayload;
  JobResult: JobResult;
  KbJsonBody: KbJsonBody;
  KnowledgeDocOut: KnowledgeDocOut;
  KnowledgeExclusions: KnowledgeExclusions;
  KnowledgeProvenance: KnowledgeProvenance;
  KnowledgeUsage: KnowledgeUsage;
  LexiconRow: LexiconRow;
  MediaAssetRef: MediaAssetRef;
  MediaEditRef: MediaEditRef;
  MediaOut: MediaOut;
  MediaPatch: MediaPatch;
  MediaProjectRef: MediaProjectRef;
  MediaUsageOut: MediaUsageOut;
  MoveBody: MoveBody;
  NewPasswordIn: NewPasswordIn;
  OpenBody: OpenBody;
  PackBody: PackBody;
  PasswordIn: PasswordIn;
  PersonaBody: PersonaBody;
  PickBody: PickBody;
  Pillar: Pillar;
  PreviewIn: PreviewIn;
  ProbeOut: ProbeOut;
  ProfileCreate: ProfileCreate;
  ProfilePatch: ProfilePatch;
  ProjectBody: ProjectBody;
  ProjectDetailOut: ProjectDetailOut;
  ProjectMediaItem: ProjectMediaItem;
  ProjectMediaOut: ProjectMediaOut;
  ProjectOut: ProjectOut;
  ProjectRunOut: ProjectRunOut;
  PublishBody: PublishBody;
  QaOut: QaOut;
  RadarScanOut: RadarScanOut;
  RegenDecisionBody: RegenDecisionBody;
  RenderBody: RenderBody;
  ReportOut: ReportOut;
  RerollBody: RerollBody;
  ResearchPage: ResearchPage;
  ResearchSummary: ResearchSummary;
  ResumeBody: ResumeBody;
  RevisionBody: RevisionBody;
  RunnerOut: RunnerOut;
  SampleQa: SampleQa;
  ScanBody: ScanBody;
  ScheduleBody: ScheduleBody;
  ScriptOut: ScriptOut;
  SettingsPatch: SettingsPatch;
  SourceIn: SourceIn;
  StepOut: StepOut;
  TaskBody: TaskBody;
  TemplateIn: TemplateIn;
  TraceDetailOut: TraceDetailOut;
  TraceOut: TraceOut;
  TranscriptOut: TranscriptOut;
  TranscriptSegment: TranscriptSegment;
  UnscheduleOut: UnscheduleOut;
  UnscheduledOut: UnscheduledOut;
  UploadInit: UploadInit;
  ValidationError: ValidationError;
  ValidationIssue: ValidationIssue;
  ValidationOut: ValidationOut;
  VersionBody: VersionBody;
  VersionOut: VersionOut;
  VoiceDeleteOut: VoiceDeleteOut;
  VoiceDependentOut: VoiceDependentOut;
  VoicePreviewOut: VoicePreviewOut;
  VoiceProfileOut: VoiceProfileOut;
  VoiceSampleOut: VoiceSampleOut;
  Word: Word;
  kural__api__routes_assets__RegenBody: kural__api__routes_assets__RegenBody;
  kural__api__routes_kb__ExclusionBody: kural__api__routes_kb__ExclusionBody;
  kural__api__routes_scripts__RegenBody: kural__api__routes_scripts__RegenBody;
  kural__api__routes_studio__ExclusionBody: kural__api__routes_studio__ExclusionBody;
};
