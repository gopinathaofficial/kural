"""YouTube publisher: Shorts and long-form, thumbnails, captions, playlists."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

from kural.config import Settings, get_settings
from kural.publish.base import PostResult, PublishRequest
from kural.publish.captions import youtube_snippet
from kural.publish.srt import to_srt, words_from_timeline

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


class YouTubePublisher:
    platform = "youtube"
    supported_formats: ClassVar[set[str]] = {"short", "video", "reel"}

    def __init__(
        self,
        token: dict[str, Any],
        settings: Settings | None = None,
        youtube: Any | None = None,
    ) -> None:
        self.token = token
        self.settings = settings or get_settings()
        self._youtube = youtube

    async def publish(
        self,
        req: PublishRequest | str,
        thumb_path: str | None = None,
        captions: dict[str, Any] | None = None,
        schedule: datetime | None = None,
    ) -> PostResult:
        warning: str | None = None
        try:
            if isinstance(req, PublishRequest):
                video_id, warning = _upload_request(self, req)
                is_short = req.format in {"short", "reel"}
                scheduled = req.schedule_at
            else:
                video_id = _upload(self.token, self.settings, req, captions or {}, schedule)
                is_short = True
                scheduled = schedule
                if thumb_path:
                    warning = _set_thumbnail(self._client(), video_id, thumb_path)
        except Exception as exc:
            return PostResult(platform=self.platform, status="failed", error=str(exc))
        path = "shorts" if is_short else "watch?v="
        url = (
            f"https://youtube.com/shorts/{video_id}"
            if is_short
            else f"https://youtube.com/watch?v={video_id}"
        )
        del path
        return PostResult(
            platform=self.platform,
            status="published" if scheduled is None else "scheduled",
            external_id=video_id,
            url=url,
            warning=warning,
        )

    async def delete(self, external_id: str) -> None:
        youtube = self._client()
        youtube.videos().delete(id=external_id).execute()

    def _client(self) -> Any:
        if self._youtube is not None:
            return self._youtube
        from googleapiclient.discovery import build

        creds = credentials_from_token(self.token, self.settings)
        return build("youtube", "v3", credentials=creds, cache_discovery=False)


def oauth_flow(settings: Settings | None = None) -> Any:
    from google_auth_oauthlib.flow import Flow

    cfg = settings or get_settings()
    if not cfg.yt_client_id or not cfg.yt_client_secret.get_secret_value():
        raise RuntimeError("YT_CLIENT_ID and YT_CLIENT_SECRET must be set")
    client_config = {
        "web": {
            "client_id": cfg.yt_client_id,
            "client_secret": cfg.yt_client_secret.get_secret_value(),
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [cfg.yt_redirect_uri],
        }
    }
    flow = Flow.from_client_config(client_config, scopes=SCOPES)
    flow.redirect_uri = cfg.yt_redirect_uri
    return flow


def credentials_from_token(token: dict[str, Any], settings: Settings | None = None) -> Any:
    from google.oauth2.credentials import Credentials

    cfg = settings or get_settings()
    return Credentials(  # type: ignore[no-untyped-call]
        token=token.get("token") or token.get("access_token"),
        refresh_token=token.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=cfg.yt_client_id,
        client_secret=cfg.yt_client_secret.get_secret_value(),
        scopes=SCOPES,
    )


def _upload_request(publisher: YouTubePublisher, req: PublishRequest) -> tuple[str, str | None]:
    from googleapiclient.http import MediaFileUpload

    youtube = publisher._client()
    video = next((item.path for item in req.files if item.mime.startswith("video")), "")
    if not video and req.files:
        video = req.files[0].path
    thumb = next(
        (
            item.path
            for item in req.files
            if item.role in {"thumb", "thumbnail"} or item.path.endswith("thumb.png")
        ),
        None,
    )
    snippet = youtube_snippet(req.caption, "Gopinath video")
    if req.format in {"short", "reel"} and "#shorts" not in snippet["title"].lower():
        snippet["title"] = f"{snippet['title']} #Shorts"[:100]
    if req.format == "video":
        snippet["title"] = snippet["title"].replace(" #shorts", "").replace(" #Shorts", "")
    status: dict[str, Any] = {
        "privacyStatus": publisher.settings.yt_privacy_status or "private",
        "selfDeclaredMadeForKids": False,
    }
    if req.schedule_at is not None:
        status["privacyStatus"] = "private"
        status["publishAt"] = req.schedule_at.isoformat()
    body = {"snippet": snippet, "status": status}
    media = MediaFileUpload(video, mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _status, response = request.next_chunk()
    video_id = str(response.get("id") or "")
    if not video_id:
        raise RuntimeError(f"YouTube upload returned no id: {json.dumps(response)}")
    warning = None
    if thumb:
        warning = _set_thumbnail(youtube, video_id, thumb)
    srt_path = _srt_for(req)
    if srt_path:
        _insert_captions(youtube, video_id, srt_path)
    playlist_id = str((req.caption or {}).get("playlist_id") or "")
    if playlist_id:
        youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        ).execute()
    return video_id, warning


def _srt_for(req: PublishRequest) -> str | None:
    caption = req.caption or {}
    if caption.get("srt"):
        path = Path(str(caption["srt"]))
        return str(path) if path.is_file() else None
    words = caption.get("words")
    timeline_path = caption.get("timeline")
    if not words and timeline_path and Path(str(timeline_path)).is_file():
        payload = json.loads(Path(str(timeline_path)).read_text(encoding="utf-8"))
        words = words_from_timeline(payload)
    if not words:
        for item in req.files:
            candidate = Path(item.path).with_name("timeline.json")
            if candidate.is_file():
                payload = json.loads(candidate.read_text(encoding="utf-8"))
                words = words_from_timeline(payload)
                break
    if not words:
        return None
    srt = to_srt(list(words) if isinstance(words, list) else [])
    out = Path(req.files[0].path).with_suffix(".srt") if req.files else Path("/tmp/kural.srt")
    out.write_text(srt, encoding="utf-8")
    return str(out)


def _set_thumbnail(youtube: Any, video_id: str, thumb_path: str) -> str | None:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    try:
        youtube.thumbnails().set(
            videoId=video_id, media_body=MediaFileUpload(thumb_path, mimetype="image/png")
        ).execute()
    except HttpError as exc:
        if getattr(exc, "resp", None) is not None and int(exc.resp.status) == 403:
            return "YouTube thumbnail upload returned 403; channel may be unverified"
        raise
    except Exception as exc:
        message = str(exc)
        if "403" in message:
            return "YouTube thumbnail upload returned 403; channel may be unverified"
        raise
    return None


def _insert_captions(youtube: Any, video_id: str, srt_path: str) -> None:
    from googleapiclient.http import MediaFileUpload

    youtube.captions().insert(
        part="snippet",
        body={"snippet": {"videoId": video_id, "language": "en", "name": "English"}},
        media_body=MediaFileUpload(srt_path, mimetype="application/octet-stream"),
    ).execute()


def _upload(
    token: dict[str, Any],
    settings: Settings,
    video_path: str,
    captions: dict[str, Any],
    schedule: datetime | None,
) -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = credentials_from_token(token, settings)
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    snippet = youtube_snippet(captions, "Kural reel")
    status: dict[str, Any] = {
        "privacyStatus": settings.yt_privacy_status or "private",
        "selfDeclaredMadeForKids": False,
    }
    if schedule is not None:
        status["privacyStatus"] = "private"
        status["publishAt"] = schedule.isoformat()
    body = {"snippet": snippet, "status": status}
    media = MediaFileUpload(
        video_path, mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024
    )
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _status, response = request.next_chunk()
    video_id = str(response.get("id") or "")
    if not video_id:
        raise RuntimeError(f"YouTube upload returned no id: {json.dumps(response)}")
    return video_id
