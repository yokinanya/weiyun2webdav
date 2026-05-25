import base64
from pathlib import Path

from weiyun2webdav.mcp import WeiyunMcpClient
from weiyun2webdav.upload_hash import UploadParams, calc_upload_params

MAX_UPLOAD_ROUNDS = 50


class WeiyunUploadError(RuntimeError):
    pass


async def upload_file(
    file_path: Path,
    mcp: WeiyunMcpClient,
    pdir_key: str | None,
    filename: str,
) -> tuple[str, str]:
    params = _params_with_filename(calc_upload_params(file_path), filename)
    pre_upload_args = params.to_pre_upload_args(pdir_key)
    file_data = file_path.read_bytes()
    for _round in range(MAX_UPLOAD_ROUNDS):
        result = await _upload_round(mcp, pre_upload_args, params, file_data)
        if result:
            return result
    raise WeiyunUploadError(f"upload did not finish after {MAX_UPLOAD_ROUNDS} rounds")


def _params_with_filename(params: UploadParams, filename: str) -> UploadParams:
    return UploadParams(
        filename=filename,
        file_size=params.file_size,
        file_sha=params.file_sha,
        file_md5=params.file_md5,
        block_sha_list=params.block_sha_list,
        check_sha=params.check_sha,
        check_data=params.check_data,
    )


async def _upload_round(
    mcp: WeiyunMcpClient,
    pre_upload_args: dict[str, object],
    params: UploadParams,
    file_data: bytes,
) -> tuple[str, str] | None:
    pre_rsp = await mcp.call("weiyun.upload", pre_upload_args)
    if pre_rsp.get("file_exist"):
        return str(pre_rsp.get("file_id", "")), str(pre_rsp.get("filename", params.filename))
    channel = _next_channel(pre_rsp.get("channel_list", []))
    if channel is None:
        if int(pre_rsp.get("upload_state", 0)) == 2:
            return str(pre_rsp.get("file_id", "")), str(pre_rsp.get("filename", params.filename))
        raise WeiyunUploadError(f"no upload channel: {pre_rsp}")
    upload_rsp = await _upload_chunk(mcp, pre_rsp, channel, params, file_data)
    if int(upload_rsp.get("upload_state", 0)) == 2:
        return str(upload_rsp.get("file_id", "")), str(upload_rsp.get("filename", params.filename))
    return None


def _next_channel(channels: object) -> dict[str, object] | None:
    if not isinstance(channels, list):
        raise WeiyunUploadError(f"invalid channel_list: {channels}")
    for channel in channels:
        if isinstance(channel, dict) and int(channel.get("len", 0)) > 0:
            return channel
    return None


async def _upload_chunk(
    mcp: WeiyunMcpClient,
    pre_rsp: dict[str, object],
    channel: dict[str, object],
    params: UploadParams,
    file_data: bytes,
) -> dict[str, object]:
    offset = int(channel["offset"])
    length = int(channel["len"])
    chunk = file_data[offset : offset + length]
    return await mcp.call(
        "weiyun.upload",
        {
            "filename": params.filename,
            "file_size": params.file_size,
            "file_sha": params.file_sha,
            "block_sha_list": [],
            "check_sha": params.check_sha,
            "upload_key": pre_rsp.get("upload_key", ""),
            "channel_list": _normalize_channels(pre_rsp.get("channel_list", [])),
            "channel_id": int(channel["id"]),
            "ex": pre_rsp.get("ex", ""),
            "file_data": base64.b64encode(chunk).decode("utf-8"),
        },
    )


def _normalize_channels(channels: object) -> list[dict[str, int]]:
    if not isinstance(channels, list):
        raise WeiyunUploadError(f"invalid channel_list: {channels}")
    return [
        {"id": int(item["id"]), "offset": int(item["offset"]), "len": int(item["len"])}
        for item in channels
        if isinstance(item, dict)
    ]
