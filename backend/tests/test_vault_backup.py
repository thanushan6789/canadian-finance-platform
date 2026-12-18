import tarfile, io
import pytest
from app import vault_crypto as vc
from app.backup import create_backup, restore_backup

PW = "synthetic-passphrase-1"


def test_roundtrip_and_ciphertext_hides_plaintext():
    data = b"%PDF-1.4 synthetic statement 12345"
    blob = vc.encrypt(data, PW, "doc-1")
    assert b"synthetic statement" not in blob
    assert vc.decrypt(blob, PW, "doc-1", vc.sha256_hex(data)) == data


def test_wrong_passphrase_wrong_id_and_tamper_fail():
    blob = vc.encrypt(b"abc", PW, "doc-1")
    with pytest.raises(vc.VaultError): vc.decrypt(blob, "another-passphrase-2", "doc-1")
    with pytest.raises(vc.VaultError): vc.decrypt(blob, PW, "doc-2")
    bad = bytearray(blob); bad[-1] ^= 1
    with pytest.raises(vc.VaultError): vc.decrypt(bytes(bad), PW, "doc-1")


def test_sha_mismatch_detected():
    blob = vc.encrypt(b"abc", PW, "d")
    with pytest.raises(vc.VaultError): vc.decrypt(blob, PW, "d", "0" * 64)


def test_unique_ciphertext_per_encryption():
    assert vc.encrypt(b"abc", PW, "d") != vc.encrypt(b"abc", PW, "d")


def test_upload_validation():
    assert vc.validate_upload("a.PDF", b"%PDF-1.7 x") == ".pdf"
    for name, data in [("a.exe", b"MZ"), ("a.pdf", b"not pdf"), ("a.csv", b"")]:
        with pytest.raises(vc.VaultError): vc.validate_upload(name, data)


def test_backup_restore_roundtrip(tmp_path):
    src = tmp_path / "src"; (src / "vault").mkdir(parents=True)
    (src / "db.sqlite3").write_bytes(b"synthetic-db"); (src / "vault" / "x.bin").write_bytes(b"synthetic-blob")
    out = tmp_path / "b.enc"
    sha = create_backup(src, out, PW)
    assert b"synthetic-db" not in out.read_bytes()
    dst = tmp_path / "dst"
    names = restore_backup(out, dst, PW, sha)
    assert sorted(names) == ["db.sqlite3", "vault/x.bin"] and (dst / "vault" / "x.bin").read_bytes() == b"synthetic-blob"
    with pytest.raises(vc.VaultError): restore_backup(out, tmp_path / "d2", "wrong-passphrase-9")


def test_restore_rejects_path_traversal(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        info = tarfile.TarInfo("../evil.txt"); info.size = 1; t.addfile(info, io.BytesIO(b"x"))
    f = tmp_path / "evil.enc"; f.write_bytes(vc.encrypt(buf.getvalue(), PW, "backup"))
    with pytest.raises(vc.VaultError): restore_backup(f, tmp_path / "dst", PW)
    assert not (tmp_path / "evil.txt").exists()
