import asyncio

from weiyun2webdav.backend import WeiyunBackend


class FakeMcp:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def close(self) -> None:
        return None

    async def call(self, tool: str, args: dict) -> dict:
        self.calls.append((tool, args))
        if tool == "weiyun.list" and args["dir_key"] == "":
            return {
                "pdir_key": "root",
                "finish_flag": True,
                "dir_list": [{"dir_name": "folder", "dir_key": "dir1"}],
                "file_list": [{"filename": "root.txt", "file_id": "file0", "file_size": 1}],
            }
        if tool == "weiyun.list" and args["dir_key"] == "dir1":
            return {
                "pdir_key": "dir1",
                "finish_flag": True,
                "dir_list": [],
                "file_list": [{"filename": "a.txt", "file_id": "file1", "file_size": 9}],
            }
        return {}


def test_backend_resolve_maps_path_to_file_id_and_parent_key() -> None:
    async def run() -> None:
        backend = WeiyunBackend(FakeMcp())  # type: ignore[arg-type]
        resolved = await backend.resolve("/folder/a.txt")
        assert resolved.file_id == "file1"
        assert resolved.parent_key == "dir1"

    asyncio.run(run())


def test_backend_delete_uses_file_id_and_parent_key() -> None:
    async def run() -> None:
        fake = FakeMcp()
        backend = WeiyunBackend(fake)  # type: ignore[arg-type]
        await backend.delete("/folder/a.txt")
        assert fake.calls[-1] == (
            "weiyun.delete",
            {"file_list": [{"file_id": "file1", "pdir_key": "dir1"}]},
        )

    asyncio.run(run())
