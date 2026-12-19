"""YouTube Shorts publisher: OAuth installed-app flow and resumable upload."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from kural.config import Settings, get_settings
from kural.publish.base import PostResult
from kural.publish.captions import youtube_snippet

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


class YouTubePublisher:
    platform = "youtube"

    def __init__(self, token: dict[str, Any], settings: Settings | None = None) -> None:
        self.token = token
        self.settings = settings or get_settings()

    async def publish(
        self,
        video_path: str,
        thumb_path: str | None,
        captions: dict[str, Any],
        schedule: datetime | None,
    ) -> PostResult:
        try:
            video_id = _upload(self.token, self.settings, video_path, captions, schedule)
        except Exception as exc:
            return PostResult(platform=self.platform, status="failed", error=str(exc))
        return PostResult(
            platform=self.platform,
            status="published" if schedule is None else "scheduled",
            external_id=video_id,
            url=f"https://youtube.com/shorts/{video_id}",
        )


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
