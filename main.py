import json
import logging

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from redactor import engine
from redactor.validator import (
    MAX_FILE_BYTES,
    MAX_FILE_MB,
    check_magic,
    check_size,
    sanitize_output_filename,
    validate_config,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Cloak", docs_url=None, redoc_url=None)


# ── Security headers on every response ───────────────────────────────────
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"]        = "DENY"
        response.headers["Referrer-Policy"]        = "no-referrer"
        # Prevent browsers from caching API responses that contain file data
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


app.add_middleware(SecurityHeadersMiddleware)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.post("/api/preview")
async def preview(request: Request, file: UploadFile = File(...)):
    # Reject oversized uploads before reading the body
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail=f"File must be under {MAX_FILE_MB} MB.")

    contents = await file.read()
    try:
        check_size(contents)
        check_magic(contents, file.filename or "")
        return engine.get_preview(contents, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Preview failed for file: %s", file.filename)
        raise HTTPException(
            status_code=400,
            detail="Could not read file. Ensure it is a valid, uncorrupted Excel or CSV file.",
        )


@app.post("/api/redact")
async def redact(request: Request, file: UploadFile = File(...), config: str = Form(...)):
    # Reject oversized uploads before reading the body
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail=f"File must be under {MAX_FILE_MB} MB.")

    # Cap the config field to prevent DoS via enormous JSON
    if len(config) > 500_000:
        raise HTTPException(status_code=400, detail="Config payload is too large.")

    contents = await file.read()
    try:
        check_size(contents)
        check_magic(contents, file.filename or "")
        column_config = json.loads(config)
        validate_config(column_config)
        result_bytes = engine.process_file(contents, file.filename, column_config)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Config is not valid JSON.")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Redaction failed for file: %s", file.filename)
        raise HTTPException(
            status_code=500,
            detail="Redaction failed. Ensure the file is a valid, uncorrupted Excel or CSV file.",
        )

    out_name = sanitize_output_filename(file.filename or "output.xlsx")

    if (file.filename or "").lower().endswith(".csv"):
        content_type = "text/csv"
    else:
        content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    return Response(
        content=result_bytes,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )


if __name__ == "__main__":
    import uvicorn

    # Bind to localhost only — not accessible from other machines on the network
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
