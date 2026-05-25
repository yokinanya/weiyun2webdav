from collections.abc import Callable

from weiyun2webdav.backend import WeiyunBackend
from weiyun2webdav.config import Settings
from weiyun2webdav.mcp import McpConfig, WeiyunMcpClient

BackendFactory = Callable[[str], WeiyunBackend]


def create_backend_factory(settings: Settings) -> BackendFactory:
    def build(token: str) -> WeiyunBackend:
        return WeiyunBackend(
            WeiyunMcpClient(
                McpConfig(
                    url=settings.mcp_url,
                    token=token,
                    env_id=settings.env_id,
                )
            )
        )

    return build
