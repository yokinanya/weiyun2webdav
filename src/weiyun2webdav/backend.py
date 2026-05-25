import time
from pathlib import Path

import httpx

from weiyun2webdav.mcp import WeiyunMcpClient
from weiyun2webdav.models import DirectoryListing, DirEntry, EntryKind, FileEntry, ResolvedPath
from weiyun2webdav.paths import normalize_path, split_parent
from weiyun2webdav.upload import upload_file

LIST_LIMIT = 50
CACHE_TTL_SECONDS = 15


class WeiyunBackendError(RuntimeError):
    pass


class WeiyunBackend:
    def __init__(self, mcp: WeiyunMcpClient, http: httpx.AsyncClient | None = None) -> None:
        self._mcp = mcp
        self._http = http or httpx.AsyncClient(timeout=None, follow_redirects=True)
        self._cache: dict[str, tuple[float, DirectoryListing]] = {}

    async def close(self) -> None:
        await self._http.aclose()
        await self._mcp.close()

    async def list_dir(self, path: str) -> DirectoryListing:
        normalized = normalize_path(path)
        cached = self._fresh_cache(normalized)
        if cached:
            return cached
        listing = await self._load_dir(normalized)
        self._cache[normalized] = (time.monotonic(), listing)
        return listing

    async def resolve(self, path: str) -> ResolvedPath:
        normalized = normalize_path(path)
        if normalized == "/":
            root = await self.list_dir("/")
            return ResolvedPath(
                "/",
                EntryKind.DIR,
                root.parent_key,
                dir_key=root.parent_key,
                name="",
            )
        parent, name = split_parent(normalized)
        listing = await self.list_dir(parent)
        return _find_entry(normalized, name, listing)

    async def create_dir(self, path: str) -> None:
        parent, name = split_parent(path)
        parent_ref = await self.resolve(parent)
        response = await self._mcp.call(
            "weiyun.create_dir",
            {"pdir_key": _dir_key(parent_ref), "dir_name": name},
        )
        if response.get("dir_name") != name:
            raise WeiyunBackendError(f"directory name changed by backend: {response}")
        self._cache.clear()

    async def delete(self, path: str) -> None:
        target = await self.resolve(path)
        args = _delete_args(target)
        await self._mcp.call("weiyun.delete", args)
        self._cache.clear()

    async def move(self, source: str, destination: str) -> None:
        source_ref = await self.resolve(source)
        dst_parent, dst_name = split_parent(destination)
        dst_parent_ref = await self.resolve(dst_parent)
        await self._move_resolved(source_ref, _dir_key(dst_parent_ref), dst_name)
        self._cache.clear()

    async def upload(self, path: str, file_path: Path) -> tuple[str, str]:
        parent, name = split_parent(path)
        parent_ref = await self.resolve(parent)
        result = await upload_file(file_path, self._mcp, _dir_key(parent_ref), name)
        self._cache.clear()
        return result

    async def download_stream(self, path: str):
        file_ref = await self.resolve(path)
        if file_ref.kind is not EntryKind.FILE or not file_ref.file_id:
            raise WeiyunBackendError(f"not a file: {path}")
        result = await self._mcp.call(
            "weiyun.download",
            {"items": [{"file_id": file_ref.file_id, "pdir_key": file_ref.parent_key}]},
        )
        item = _single_download_item(result)
        return self._http.stream("GET", item["https_download_url"], headers=_cookie_header(item))

    async def _load_dir(self, path: str) -> DirectoryListing:
        dir_key, pdir_key = await self._list_keys(path)
        dirs: list[DirEntry] = []
        files: list[FileEntry] = []
        offset = 0
        while True:
            response = await self._mcp.call(
                "weiyun.list",
                {"limit": LIST_LIMIT, "offset": offset, "dir_key": dir_key, "pdir_key": pdir_key},
            )
            pdir = str(response.get("pdir_key", pdir_key or dir_key))
            dirs.extend(_parse_dirs(response.get("dir_list", []), pdir))
            files.extend(_parse_files(response.get("file_list", []), pdir))
            if response.get("finish_flag", True):
                return DirectoryListing(path, pdir, tuple(dirs), tuple(files))
            offset += LIST_LIMIT

    async def _list_keys(self, path: str) -> tuple[str, str]:
        if path == "/":
            return "", ""
        parent, name = split_parent(path)
        parent_listing = await self.list_dir(parent)
        for entry in parent_listing.dirs:
            if entry.name == name:
                return entry.dir_key, parent_listing.parent_key
        raise WeiyunBackendError(f"directory not found: {path}")

    async def _move_resolved(self, source: ResolvedPath, dst_key: str, dst_name: str) -> None:
        if source.kind is EntryKind.DIR:
            await self._mcp.call(
                "weiyun.move_dir",
                {
                    "dir_key": source.dir_key,
                    "src_pdir_key": source.parent_key,
                    "dst_pdir_key": dst_key,
                    "dir_name": dst_name,
                },
            )
            return
        await self._mcp.call(
            "weiyun.move_file",
            {
                "file_id": source.file_id,
                "src_pdir_key": source.parent_key,
                "dst_pdir_key": dst_key,
                "filename": dst_name,
            },
        )

    def _fresh_cache(self, path: str) -> DirectoryListing | None:
        cached = self._cache.get(path)
        if not cached:
            return None
        created_at, listing = cached
        if time.monotonic() - created_at > CACHE_TTL_SECONDS:
            del self._cache[path]
            return None
        return listing


def _parse_dirs(items: object, parent_key: str) -> list[DirEntry]:
    return [
        DirEntry(
            name=str(item["dir_name"]),
            dir_key=str(item["dir_key"]),
            parent_key=parent_key,
            ctime_ms=int(item.get("dir_ctime", 0)),
            mtime_ms=int(item.get("dir_mtime", 0)),
        )
        for item in _dict_items(items)
    ]


def _parse_files(items: object, parent_key: str) -> list[FileEntry]:
    return [
        FileEntry(
            name=str(item["filename"]),
            file_id=str(item["file_id"]),
            parent_key=parent_key,
            size=int(item.get("file_size", 0)),
            ctime_ms=int(item.get("file_ctime", 0)),
            mtime_ms=int(item.get("file_mtime", 0)),
        )
        for item in _dict_items(items)
    ]


def _dict_items(items: object) -> list[dict]:
    if not isinstance(items, list):
        raise WeiyunBackendError(f"invalid list response: {items}")
    return [item for item in items if isinstance(item, dict)]


def _find_entry(path: str, name: str, listing: DirectoryListing) -> ResolvedPath:
    for entry in listing.dirs:
        if entry.name == name:
            return ResolvedPath(path, EntryKind.DIR, listing.parent_key, entry.dir_key, name=name)
    for entry in listing.files:
        if entry.name == name:
            return ResolvedPath(
                path,
                EntryKind.FILE,
                listing.parent_key,
                file_id=entry.file_id,
                name=name,
                size=entry.size,
                mtime_ms=entry.mtime_ms,
            )
    raise WeiyunBackendError(f"path not found: {path}")


def _dir_key(path_ref: ResolvedPath) -> str:
    if path_ref.kind is not EntryKind.DIR or not path_ref.dir_key:
        raise WeiyunBackendError(f"not a directory: {path_ref.path}")
    return path_ref.dir_key


def _delete_args(target: ResolvedPath) -> dict[str, object]:
    if target.kind is EntryKind.DIR:
        return {"dir_list": [{"dir_key": target.dir_key, "pdir_key": target.parent_key}]}
    return {"file_list": [{"file_id": target.file_id, "pdir_key": target.parent_key}]}


def _single_download_item(result: dict[str, object]) -> dict[str, str]:
    items = result.get("items")
    if not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        raise WeiyunBackendError(f"invalid download response: {result}")
    return {str(key): str(value) for key, value in items[0].items()}


def _cookie_header(item: dict[str, str]) -> dict[str, str]:
    cookie = item.get("cookie", "")
    return {"Cookie": cookie} if cookie else {}
