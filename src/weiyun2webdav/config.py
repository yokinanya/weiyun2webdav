from dataclasses import dataclass
from os import environ
from pathlib import Path
from tempfile import gettempdir

DEFAULT_MCP_URL = "https://www.weiyun.com/api/v3/mcpserver"
DEFAULT_DAV_PREFIX = "/dav"


@dataclass(frozen=True)
class Settings:
    mcp_url: str
    env_id: str | None
    tmp_dir: Path
    dav_prefix: str


def load_settings() -> Settings:
    return Settings(
        mcp_url=environ.get("WEIYUN_MCP_URL", DEFAULT_MCP_URL),
        env_id=environ.get("WEIYUN_ENV_ID") or None,
        tmp_dir=Path(environ.get("TMP_DIR", gettempdir())),
        dav_prefix=_normalize_prefix(environ.get("DAV_PREFIX", DEFAULT_DAV_PREFIX)),
    )


def _normalize_prefix(value: str) -> str:
    prefix = "/" + value.strip("/")
    if prefix == "/":
        raise RuntimeError("DAV_PREFIX must not be root")
    return prefix
