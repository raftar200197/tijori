"""Every non-2xx response is {"error": "<code>", "message": "<user-friendly text>"} (+ optional extras
such as max_bytes or retry_after). The app shows `message` to the user."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)

MESSAGES = {
    "bad_request": "Something about that request wasn't right. Please try again.",
    "invalid_request": "Some details are missing or invalid.",
    "not_found": "We couldn't find that.",
    "query_not_found": "That search has expired. Please ask again.",
    "file_missing": "The file didn't finish uploading. Please try again.",
    "no_file": "This item has no file to open.",
    "no_thumbnail": "No preview is available for this item.",
    "bad_cursor": "Couldn't load more items. Please refresh.",
    "unsupported_type": "That file type isn't supported yet.",
    "file_too_large": "File is over 5 MB. Please compress it and try again.",
    "rate_limited": "Too many requests. Please wait a moment and try again.",
    "voice_unavailable": "Voice isn't available right now. Please type your question.",
    "stt_failed": "Couldn't understand the recording. Please try again or type.",
    "tts_failed": "Couldn't play the answer aloud right now.",
    "sensitive_text": "Sensitive details are never read aloud.",
    "admin_key_required": "Not allowed.",
    "admin_disabled": "Not allowed.",
    "method_not_allowed": "That action isn't allowed here.",
    "internal_error": "Something went wrong on our side. Please try again.",
}

STATUS_CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
                405: "method_not_allowed", 413: "file_too_large", 415: "unsupported_type",
                422: "invalid_request", 429: "rate_limited"}


def error_body(status: int, detail) -> dict:
    if isinstance(detail, dict) and detail.get("error"):
        body = dict(detail)
    else:
        code = STATUS_CODES.get(status, "error" if status < 500 else "internal_error")
        body = {"error": code}
        if isinstance(detail, str) and detail and detail not in ("Not Found", "Method Not Allowed"):
            body["message"] = detail
    body.setdefault("message", MESSAGES.get(body["error"], MESSAGES["internal_error"] if status >= 500
                                            else MESSAGES["bad_request"]))
    return body


def install(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        return JSONResponse(error_body(exc.status_code, exc.detail), status_code=exc.status_code,
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        fields = [".".join(str(p) for p in e.get("loc", [])[1:]) or "body" for e in exc.errors()]
        return JSONResponse({"error": "invalid_request", "message": MESSAGES["invalid_request"],
                             "fields": sorted(set(fields))}, status_code=422)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"error": "internal_error", "message": MESSAGES["internal_error"]}, status_code=500)
