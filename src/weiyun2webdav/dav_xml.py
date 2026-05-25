from html import escape

from weiyun2webdav.http_dates import http_date_from_ms
from weiyun2webdav.models import DirectoryListing, ResolvedPath
from weiyun2webdav.paths import join_path


def multistatus_for_listing(prefix: str, listing: DirectoryListing) -> str:
    responses = [_dir_response(_href(prefix, listing.path), 0, 0)]
    for entry in listing.dirs:
        href = _href(prefix, join_path(listing.path, entry.name))
        responses.append(_dir_response(href, entry.mtime_ms, 0))
    for entry in listing.files:
        href = _href(prefix, join_path(listing.path, entry.name))
        responses.append(_file_response(href, entry.mtime_ms, entry.size))
    return _multistatus(responses)


def multistatus_for_path(prefix: str, path_ref: ResolvedPath) -> str:
    href = _href(prefix, path_ref.path)
    if path_ref.dir_key:
        return _multistatus([_dir_response(href, path_ref.mtime_ms, path_ref.size)])
    return _multistatus([_file_response(href, path_ref.mtime_ms, path_ref.size)])


def _multistatus(responses: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<D:multistatus xmlns:D="DAV:">'
        + "".join(responses)
        + "</D:multistatus>"
    )


def _dir_response(href: str, mtime_ms: int, size: int) -> str:
    return _response(
        href,
        "<D:resourcetype><D:collection/></D:resourcetype>",
        mtime_ms,
        size,
    )


def _file_response(href: str, mtime_ms: int, size: int) -> str:
    return _response(href, "<D:resourcetype/>", mtime_ms, size)


def _response(href: str, resource_type: str, mtime_ms: int, size: int) -> str:
    return (
        "<D:response>"
        f"<D:href>{escape(href)}</D:href>"
        "<D:propstat><D:prop>"
        f"{resource_type}"
        f"<D:getcontentlength>{size}</D:getcontentlength>"
        f"<D:getlastmodified>{http_date_from_ms(mtime_ms)}</D:getlastmodified>"
        "</D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>"
        "</D:response>"
    )


def _href(prefix: str, path: str) -> str:
    if path == "/":
        return prefix.rstrip("/") + "/"
    return prefix.rstrip("/") + path
