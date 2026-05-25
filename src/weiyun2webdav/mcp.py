import json
from dataclasses import dataclass
from typing import Any

import httpx


class WeiyunMcpError(RuntimeError):
    pass


@dataclass(frozen=True)
class McpConfig:
    url: str
    token: str
    env_id: str | None = None


class WeiyunMcpClient:
    def __init__(self, config: McpConfig, client: httpx.AsyncClient | None = None) -> None:
        self._config = config
        self._client = client or httpx.AsyncClient(timeout=120)
        self._request_id = 0

    async def close(self) -> None:
        await self._client.aclose()

    async def call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self._request_id += 1
        response = await self._client.post(
            self._config.url,
            headers=self._headers(),
            json={
                "jsonrpc": "2.0",
                "id": self._request_id,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
        )
        response.raise_for_status()
        return self._parse_result(response.json())

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "WyHeader": f"mcp_token={self._config.token}",
        }
        if self._config.env_id:
            headers["Cookie"] = f"env_id={self._config.env_id}"
        return headers

    def _parse_result(self, payload: dict[str, Any]) -> dict[str, Any]:
        if "error" in payload:
            raise WeiyunMcpError(str(payload["error"]))
        content = payload.get("result", {}).get("content", [])
        for item in content:
            if item.get("type") == "text":
                result = json.loads(item["text"])
                if result.get("error"):
                    raise WeiyunMcpError(str(result["error"]))
                return result
        return payload.get("result", {})
