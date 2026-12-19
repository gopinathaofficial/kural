"""Read a single multipart file without requiring python-multipart."""

from __future__ import annotations

import re
from email.parser import BytesParser
from email.policy import default as email_policy

from fastapi import HTTPException, Request

_BOUNDARY = re.compile(r"boundary=([^;]+)", re.IGNORECASE)


async def read_multipart_file(request: Request, field: str = "file") -> tuple[str, str, bytes]:
    content_type = request.headers.get("content-type", "")
    if "multipart/form-data" not in content_type.lower():
        raise HTTPException(400, "expected multipart form upload")
    match = _BOUNDARY.search(content_type)
    if not match:
        raise HTTPException(400, "missing multipart boundary")
    body = await request.body()
    header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode()
    message = BytesParser(policy=email_policy).parsebytes(header + body)
    if not message.is_multipart():
        raise HTTPException(400, "invalid multipart body")
    for part in message.iter_parts():
        disposition = part.get("Content-Disposition", "")
        name_match = re.search(r'name="([^"]+)"', disposition)
        filename_match = re.search(r'filename="([^"]*)"', disposition)
        name = name_match.group(1) if name_match else ""
        if name != field and filename_match is None:
            continue
        if name and name != field:
            continue
        filename = filename_match.group(1) if filename_match else "upload"
        raw = part.get_payload(decode=True)
        payload = raw if isinstance(raw, bytes) else b""
        mime = str(part.get_content_type() or "application/octet-stream")
        return str(filename), mime, payload
    raise HTTPException(400, f"missing file field '{field}'")
