"""v15.5: the configuration hash of a preparation does not depend on the checkout's line endings (core.autocrlf on Windows)."""
from marketdata.utils.files import compute_file_sha256, compute_text_sha256


def test_text_hash_is_the_same_for_crlf_and_lf(tmp_path):
    lf, crlf = tmp_path / "lf.json", tmp_path / "crlf.json"
    lf.write_bytes(b'{\n  "a": 1\n}\n')
    crlf.write_bytes(b'{\r\n  "a": 1\r\n}\r\n')
    assert compute_text_sha256(lf) == compute_text_sha256(crlf) == compute_file_sha256(lf)
    assert compute_file_sha256(crlf) != compute_file_sha256(lf)  # the raw hash, used for data files kept byte for byte, still differs
