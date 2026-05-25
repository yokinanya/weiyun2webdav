from weiyun2webdav.upload_hash import calc_upload_params


def test_upload_hash_file_sha_is_last_block(tmp_path) -> None:
    file_path = tmp_path / "sample.txt"
    file_path.write_bytes(b"hello weiyun")
    params = calc_upload_params(file_path)
    assert params.file_sha == params.block_sha_list[-1]
    assert params.file_size == len(b"hello weiyun")
    assert params.filename == "sample.txt"
