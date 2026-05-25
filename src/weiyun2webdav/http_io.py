from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import Request


async def write_temp_file(request: Request, tmp_dir: Path) -> Path:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"weiyun-upload-{id(request)}.part"
    with tmp_path.open("wb") as file_obj:
        async for chunk in request.stream():
            file_obj.write(chunk)
    return tmp_path


def stream_response(stream, close_backend: Callable[[], Awaitable[None]] | None = None):
    from starlette.responses import StreamingResponse

    async def body():
        try:
            async with stream as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes():
                    yield chunk
        finally:
            if close_backend:
                await close_backend()

    return StreamingResponse(body(), media_type="application/octet-stream")
