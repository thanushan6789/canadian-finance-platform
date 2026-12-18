"""Encrypted document storage primitives (AES-256-GCM, scrypt-derived master key, per-file data keys).
Originals are never modified: we store an encrypted copy plus the SHA-256 of the plaintext.
Blob layout: MAGIC | salt16 | wrap_nonce12 | wrapped_key48 | nonce12 | ciphertext+tag.
The passphrase/key is never written to disk by this module."""
import hashlib, os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.exceptions import InvalidTag

MAGIC = b"CFV1"
SCRYPT = dict(length=32, n=2**15, r=8, p=1)


class VaultError(Exception):
    pass


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def derive_master(passphrase: str, salt: bytes) -> bytes:
    if len(passphrase) < 12:
        raise VaultError("passphrase must be at least 12 characters")
    return Scrypt(salt=salt, **SCRYPT).derive(passphrase.encode())


def encrypt(plaintext: bytes, passphrase: str, doc_id: str) -> bytes:
    salt, wrap_nonce, nonce = os.urandom(16), os.urandom(12), os.urandom(12)
    master = derive_master(passphrase, salt)
    file_key = AESGCM.generate_key(256)
    aad = doc_id.encode()
    wrapped = AESGCM(master).encrypt(wrap_nonce, file_key, aad)
    ct = AESGCM(file_key).encrypt(nonce, plaintext, aad)
    return MAGIC + salt + wrap_nonce + wrapped + nonce + ct


def decrypt(blob: bytes, passphrase: str, doc_id: str, expected_sha256: str | None = None) -> bytes:
    if blob[:4] != MAGIC or len(blob) < 4 + 16 + 12 + 48 + 12 + 16:
        raise VaultError("not a vault blob")
    salt, wn, wrapped, nonce, ct = blob[4:20], blob[20:32], blob[32:80], blob[80:92], blob[92:]
    try:
        master = derive_master(passphrase, salt)
        file_key = AESGCM(master).decrypt(wn, wrapped, doc_id.encode())
        plain = AESGCM(file_key).decrypt(nonce, ct, doc_id.encode())
    except InvalidTag:
        raise VaultError("wrong passphrase, wrong document id, or corrupted/tampered data") from None
    if expected_sha256 and sha256_hex(plain) != expected_sha256:
        raise VaultError("integrity check failed (sha256 mismatch)")
    return plain


ALLOWED_EXT = {".pdf", ".csv", ".xlsx", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
MAGIC_BYTES = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff",
               ".xlsx": b"PK", ".tif": (b"II*\x00", b"MM\x00*"), ".tiff": (b"II*\x00", b"MM\x00*")}
MAX_BYTES = 50 * 1024 * 1024


def validate_upload(filename: str, data: bytes) -> str:
    """Return normalized extension or raise. Documents are untrusted: content is never executed."""
    ext = os.path.splitext(filename.lower())[1]
    if ext not in ALLOWED_EXT:
        raise VaultError(f"file type {ext or '(none)'} not allowed")
    if not data or len(data) > MAX_BYTES:
        raise VaultError("file empty or too large")
    sig = MAGIC_BYTES.get(ext)
    if sig and not data.startswith(sig):
        raise VaultError("file content does not match its extension")
    return ext
