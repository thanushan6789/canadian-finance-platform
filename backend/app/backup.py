"""Encrypted backup/restore of a data directory (tar in memory -> AES-GCM). Restore refuses path traversal.
For SQLite, take the DB copy with sqlite3's backup API before calling (do not copy a live WAL file)."""
import io, tarfile
from pathlib import Path
from app import vault_crypto as vc


def create_backup(src: Path, dest_file: Path, passphrase: str) -> str:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                tar.add(p, arcname=p.relative_to(src).as_posix())
    plain = buf.getvalue()
    dest_file.write_bytes(vc.encrypt(plain, passphrase, "backup"))
    return vc.sha256_hex(plain)


def restore_backup(backup_file: Path, dest: Path, passphrase: str, expected_sha256: str | None = None) -> list[str]:
    plain = vc.decrypt(backup_file.read_bytes(), passphrase, "backup", expected_sha256)
    dest = dest.resolve(); dest.mkdir(parents=True, exist_ok=True)
    restored = []
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:gz") as tar:
        for m in tar.getmembers():
            target = (dest / m.name).resolve()
            if not m.isfile() or not str(target).startswith(str(dest)):
                raise vc.VaultError(f"unsafe entry in backup: {m.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(m).read()); restored.append(m.name)
    return restored
