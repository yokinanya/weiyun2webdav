import pytest

from weiyun2webdav.paths import join_path, normalize_path, split_parent


def test_normalize_path_decodes_and_removes_empty_parts() -> None:
    assert normalize_path("/a//b%20c/") == "/a/b c"


def test_normalize_path_rejects_parent_segments() -> None:
    with pytest.raises(ValueError):
        normalize_path("/a/../b")


def test_split_parent() -> None:
    assert split_parent("/a/b.txt") == ("/a", "b.txt")


def test_join_path_root() -> None:
    assert join_path("/", "file.txt") == "/file.txt"
