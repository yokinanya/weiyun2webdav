from pathlib import Path

from fastapi.testclient import TestClient

from weiyun2webdav.config import Settings
from weiyun2webdav.main import create_app

TOKEN = "client-token"


class FakeBackend:
    def __init__(self) -> None:
        self.uploaded: tuple[str, bytes] | None = None

    async def close(self) -> None:
        return None

    async def upload(self, path: str, file_path: Path) -> tuple[str, str]:
        self.uploaded = (path, file_path.read_bytes())
        return "file-id", "name.txt"


class FakeBackendFactory:
    def __init__(self, backend: FakeBackend) -> None:
        self.backend = backend
        self.tokens: list[str] = []

    def __call__(self, token: str) -> FakeBackend:
        self.tokens.append(token)
        return self.backend


def test_webdav_put_writes_temp_file_before_upload(tmp_path) -> None:
    backend = FakeBackend()
    factory = FakeBackendFactory(backend)
    client = TestClient(create_app(_settings(tmp_path), factory))  # type: ignore[arg-type]
    response = client.put("/dav/a.txt", content=b"payload", auth=("weiyun", TOKEN))
    assert response.status_code == 201
    assert backend.uploaded == ("/a.txt", b"payload")
    assert factory.tokens == [TOKEN]


def test_webdav_requires_basic_auth(tmp_path) -> None:
    client = TestClient(create_app(_settings(tmp_path), FakeBackendFactory(FakeBackend())))  # type: ignore[arg-type]
    response = client.put("/dav/a.txt", content=b"payload")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Basic realm="weiyun2webdav"'


def test_webdav_options_declares_dav_support(tmp_path) -> None:
    client = TestClient(create_app(_settings(tmp_path), FakeBackendFactory(FakeBackend())))  # type: ignore[arg-type]
    response = client.request("OPTIONS", "/dav/")
    assert response.status_code == 200
    assert response.headers["dav"] == "1, 2"
    assert "PROPFIND" in response.headers["allow"]


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        mcp_url="http://mcp.local",
        env_id=None,
        tmp_dir=tmp_path,
        dav_prefix="/dav",
    )


def test_webdav_can_mount_under_custom_prefix(tmp_path) -> None:
    backend = FakeBackend()
    factory = FakeBackendFactory(backend)
    settings = Settings(
        mcp_url="http://mcp.local",
        env_id=None,
        tmp_dir=tmp_path,
        dav_prefix="/weiyun/dav",
    )
    client = TestClient(create_app(settings, factory))  # type: ignore[arg-type]
    response = client.put("/weiyun/dav/a.txt", content=b"payload", auth=("weiyun", TOKEN))
    assert response.status_code == 201
    assert backend.uploaded == ("/a.txt", b"payload")
