import base64
from dataclasses import dataclass

from fastapi import Request


class AuthError(RuntimeError):
    pass


@dataclass(frozen=True)
class ClientAuth:
    token: str


def basic_auth_token(request: Request) -> ClientAuth:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("basic "):
        raise AuthError("WebDAV Basic authorization is required")
    raw = base64.b64decode(header.split(" ", 1)[1]).decode("utf-8")
    _username, separator, password = raw.partition(":")
    if not separator or not password:
        raise AuthError("WebDAV Basic password must be the Weiyun MCP token")
    return ClientAuth(password)
