from urllib.parse import unquote


def normalize_path(path: str) -> str:
    decoded = unquote(path)
    parts = [part for part in decoded.split("/") if part]
    if any(part in {".", ".."} for part in parts):
        raise ValueError(f"invalid path: {path}")
    return "/" + "/".join(parts)


def split_parent(path: str) -> tuple[str, str]:
    normalized = normalize_path(path)
    if normalized == "/":
        raise ValueError("root path has no parent")
    parent, _, name = normalized.rpartition("/")
    return parent or "/", name


def join_path(parent: str, name: str) -> str:
    if parent == "/":
        return f"/{name}"
    return f"{parent.rstrip('/')}/{name}"
