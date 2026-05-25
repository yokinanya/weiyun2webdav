import base64
import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

BLOCK_SIZE = 524288
CHECK_MODULO = 128
UINT32_MASK = 0xFFFFFFFF


def _left_rotate(value: int, bits: int) -> int:
    return ((value << bits) | (value >> (32 - bits))) & UINT32_MASK


class SHA1:
    def __init__(self) -> None:
        self.h0 = 0x67452301
        self.h1 = 0xEFCDAB89
        self.h2 = 0x98BADCFE
        self.h3 = 0x10325476
        self.h4 = 0xC3D2E1F0
        self._message_byte_length = 0
        self._unprocessed = b""

    def update(self, data: bytes) -> None:
        self._unprocessed += data
        self._message_byte_length += len(data)
        while len(self._unprocessed) >= 64:
            self._process_chunk(self._unprocessed[:64])
            self._unprocessed = self._unprocessed[64:]

    def get_state(self) -> str:
        if self._unprocessed:
            raise RuntimeError(f"SHA1 state is not aligned: {len(self._unprocessed)} pending bytes")
        return b"".join(struct.pack("<I", h) for h in self._state()).hex()

    def hexdigest(self) -> str:
        tmp = self._copy()
        data = tmp._unprocessed + b"\x80"
        data += b"\x00" * ((56 - len(data) % 64) % 64)
        data += struct.pack(">Q", tmp._message_byte_length * 8)
        while len(data) >= 64:
            tmp._process_chunk(data[:64])
            data = data[64:]
        return "".join(f"{h:08x}" for h in tmp._state())

    def _state(self) -> tuple[int, int, int, int, int]:
        return self.h0, self.h1, self.h2, self.h3, self.h4

    def _copy(self) -> "SHA1":
        tmp = SHA1.__new__(SHA1)
        tmp.h0, tmp.h1, tmp.h2, tmp.h3, tmp.h4 = self._state()
        tmp._message_byte_length = self._message_byte_length
        tmp._unprocessed = self._unprocessed
        return tmp

    def _process_chunk(self, chunk: bytes) -> None:
        words = _expand_words(chunk)
        a, b, c, d, e = self._state()
        for index, word in enumerate(words):
            f_value, k_value = _round_constants(index, b, c, d)
            temp = (_left_rotate(a, 5) + f_value + e + k_value + word) & UINT32_MASK
            a, b, c, d, e = temp, a, _left_rotate(b, 30), c, d
        self.h0 = (self.h0 + a) & UINT32_MASK
        self.h1 = (self.h1 + b) & UINT32_MASK
        self.h2 = (self.h2 + c) & UINT32_MASK
        self.h3 = (self.h3 + d) & UINT32_MASK
        self.h4 = (self.h4 + e) & UINT32_MASK


@dataclass(frozen=True)
class UploadParams:
    filename: str
    file_size: int
    file_sha: str
    file_md5: str
    block_sha_list: tuple[str, ...]
    check_sha: str
    check_data: str

    def to_pre_upload_args(self, pdir_key: str | None) -> dict[str, object]:
        args: dict[str, object] = {
            "filename": self.filename,
            "file_size": self.file_size,
            "file_sha": self.file_sha,
            "file_md5": self.file_md5,
            "block_sha_list": list(self.block_sha_list),
            "check_sha": self.check_sha,
            "check_data": self.check_data,
        }
        if pdir_key:
            args["pdir_key"] = pdir_key
        return args


def calc_upload_params(file_path: Path) -> UploadParams:
    file_size = file_path.stat().st_size
    last_size = _last_block_size(file_size)
    check_size = _check_block_size(last_size)
    before_size = file_size - last_size
    sha1 = SHA1()
    md5 = hashlib.md5()
    block_sha_list: list[str] = []
    with file_path.open("rb") as file_obj:
        _read_regular_blocks(file_obj, before_size, sha1, md5, block_sha_list)
        check_sha = _read_last_block_prefix(file_obj, last_size, check_size, sha1, md5)
        check_data_bytes = file_obj.read(check_size)
    sha1.update(check_data_bytes)
    md5.update(check_data_bytes)
    file_sha = sha1.hexdigest()
    block_sha_list.append(file_sha)
    return UploadParams(
        filename=file_path.name,
        file_size=file_size,
        file_sha=file_sha,
        file_md5=md5.hexdigest(),
        block_sha_list=tuple(block_sha_list),
        check_sha=check_sha,
        check_data=base64.b64encode(check_data_bytes).decode("utf-8"),
    )


def _expand_words(chunk: bytes) -> list[int]:
    if len(chunk) != 64:
        raise RuntimeError(f"SHA1 chunk must be 64 bytes, got {len(chunk)}")
    words = [struct.unpack(">I", chunk[index * 4 : (index + 1) * 4])[0] for index in range(16)]
    for index in range(16, 80):
        word = words[index - 3] ^ words[index - 8] ^ words[index - 14] ^ words[index - 16]
        words.append(_left_rotate(word, 1))
    return words


def _round_constants(index: int, b_val: int, c_val: int, d_val: int) -> tuple[int, int]:
    if index <= 19:
        return (b_val & c_val) | ((~b_val) & d_val), 0x5A827999
    if index <= 39:
        return b_val ^ c_val ^ d_val, 0x6ED9EBA1
    if index <= 59:
        return (b_val & c_val) | (b_val & d_val) | (c_val & d_val), 0x8F1BBCDC
    return b_val ^ c_val ^ d_val, 0xCA62C1D6


def _last_block_size(file_size: int) -> int:
    size = file_size % BLOCK_SIZE
    return BLOCK_SIZE if size == 0 else size


def _check_block_size(last_block_size: int) -> int:
    size = last_block_size % CHECK_MODULO
    return CHECK_MODULO if size == 0 else size


def _read_regular_blocks(file_obj, before_size: int, sha1: SHA1, md5, output: list[str]) -> None:
    for _offset in range(0, before_size, BLOCK_SIZE):
        data = file_obj.read(BLOCK_SIZE)
        sha1.update(data)
        md5.update(data)
        output.append(sha1.get_state())


def _read_last_block_prefix(file_obj, last_size: int, check_size: int, sha1: SHA1, md5) -> str:
    data = file_obj.read(last_size - check_size)
    sha1.update(data)
    md5.update(data)
    return sha1.get_state()
