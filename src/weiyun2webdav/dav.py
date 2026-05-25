from pathlib import Path

from fastapi import APIRouter, Request, Response

from weiyun2webdav.auth import basic_auth_token
from weiyun2webdav.dav_xml import multistatus_for_listing, multistatus_for_path
from weiyun2webdav.factory import BackendFactory
from weiyun2webdav.http_io import stream_response, write_temp_file
from weiyun2webdav.models import EntryKind
from weiyun2webdav.paths import normalize_path

DAV_METHODS = "OPTIONS, PROPFIND, GET, PUT, MKCOL, DELETE, MOVE"


def create_dav_router(backend_factory: BackendFactory, tmp_dir: Path, dav_prefix: str) -> APIRouter:
    router = APIRouter()

    @router.api_route("/{path:path}", methods=["OPTIONS"])
    async def options(path: str) -> Response:
        normalize_path(path)
        return Response(status_code=200, headers=_dav_headers())

    @router.api_route("/{path:path}", methods=["PROPFIND"])
    async def propfind(path: str, request: Request) -> Response:
        backend = _backend_from_basic(request, backend_factory)
        try:
            xml = await _propfind_xml(backend, path, request, dav_prefix)
            return Response(
                xml,
                status_code=207,
                media_type="application/xml",
                headers=_dav_headers(),
            )
        finally:
            await backend.close()

    @router.get("/{path:path}")
    async def get_file(path: str, request: Request):
        backend = _backend_from_basic(request, backend_factory)
        stream = await backend.download_stream(normalize_path(path))
        return stream_response(stream, backend.close)

    @router.put("/{path:path}")
    async def put_file(path: str, request: Request) -> Response:
        backend = _backend_from_basic(request, backend_factory)
        tmp_path = await write_temp_file(request, tmp_dir)
        try:
            await backend.upload(normalize_path(path), tmp_path)
            return Response(status_code=201, headers=_dav_headers())
        finally:
            tmp_path.unlink(missing_ok=True)
            await backend.close()

    @router.api_route("/{path:path}", methods=["MKCOL"])
    async def mkcol(path: str, request: Request) -> Response:
        backend = _backend_from_basic(request, backend_factory)
        try:
            await backend.create_dir(normalize_path(path))
            return Response(status_code=201, headers=_dav_headers())
        finally:
            await backend.close()

    @router.delete("/{path:path}")
    async def delete(path: str, request: Request) -> Response:
        backend = _backend_from_basic(request, backend_factory)
        try:
            await backend.delete(normalize_path(path))
            return Response(status_code=204, headers=_dav_headers())
        finally:
            await backend.close()

    @router.api_route("/{path:path}", methods=["MOVE"])
    async def move(path: str, request: Request) -> Response:
        backend = _backend_from_basic(request, backend_factory)
        try:
            destination = _destination_path(request.headers.get("Destination", ""), dav_prefix)
            await backend.move(normalize_path(path), destination)
            return Response(status_code=201, headers=_dav_headers())
        finally:
            await backend.close()

    return router


async def _propfind_xml(backend, path: str, request: Request, dav_prefix: str) -> str:
    target = normalize_path(path)
    depth = request.headers.get("Depth", "1")
    path_ref = await backend.resolve(target)
    if path_ref.kind is EntryKind.DIR and depth != "0":
        return multistatus_for_listing(dav_prefix, await backend.list_dir(target))
    return multistatus_for_path(dav_prefix, path_ref)


def _backend_from_basic(request: Request, backend_factory: BackendFactory):
    return backend_factory(basic_auth_token(request).token)


def _dav_headers() -> dict[str, str]:
    return {
        "DAV": "1, 2",
        "Allow": DAV_METHODS,
        "MS-Author-Via": "DAV",
    }


def _destination_path(destination: str, dav_prefix: str) -> str:
    if not destination:
        raise RuntimeError("Destination header is required")
    marker = dav_prefix
    if marker not in destination:
        raise RuntimeError(f"Destination must target {dav_prefix}: {destination}")
    return normalize_path(destination.split(marker, 1)[1])
