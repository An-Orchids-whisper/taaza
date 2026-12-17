"""AWS Lambda entry point for the API Gateway HTTP API."""
from __future__ import annotations

import base64

from . import api


def handler(event, context):  # noqa: ANN001, ANN201
    request = event.get("requestContext", {}).get("http", {})
    method = request.get("method") or event.get("httpMethod") or "GET"
    path = event.get("rawPath") or event.get("path") or "/"
    body = event.get("body") or b""
    if event.get("isBase64Encoded") and isinstance(body, str):
        body = base64.b64decode(body)
    elif isinstance(body, str):
        body = body.encode()

    status, headers, payload = api.handle(method, path, event.get("rawQueryString", ""), body)
    headers = {**headers, "cache-control": "no-store"}
    return {
        "statusCode": status,
        "headers": headers,
        "body": base64.b64encode(payload).decode() if _binary(headers) else payload.decode("utf-8", "replace"),
        "isBase64Encoded": _binary(headers),
    }


def _binary(headers: dict[str, str]) -> bool:
    ctype = headers.get("content-type", "")
    return not (ctype.startswith("text/") or "json" in ctype or "javascript" in ctype)
