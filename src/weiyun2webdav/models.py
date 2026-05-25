from dataclasses import dataclass
from enum import Enum


class EntryKind(Enum):
    DIR = "dir"
    FILE = "file"


@dataclass(frozen=True)
class DirEntry:
    name: str
    dir_key: str
    parent_key: str
    ctime_ms: int
    mtime_ms: int


@dataclass(frozen=True)
class FileEntry:
    name: str
    file_id: str
    parent_key: str
    size: int
    ctime_ms: int
    mtime_ms: int


@dataclass(frozen=True)
class ResolvedPath:
    path: str
    kind: EntryKind
    parent_key: str
    dir_key: str | None = None
    file_id: str | None = None
    name: str = ""
    size: int = 0
    mtime_ms: int = 0


@dataclass(frozen=True)
class DirectoryListing:
    path: str
    parent_key: str
    dirs: tuple[DirEntry, ...]
    files: tuple[FileEntry, ...]
