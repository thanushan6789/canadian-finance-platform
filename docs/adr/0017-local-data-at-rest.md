# ADR-0017: Protecting local data at rest (Phase 1)
Status: Proposed (needs owner approval)
Context: documents in the vault and backups are AES-256-GCM encrypted by the app. The SQLite database (transactions, balances, extracted text) is NOT encrypted by the app.
Options: (1) Windows BitLocker or Device Encryption on the drive holding %LOCALAPPDATA%\CanadianFinance (no new dependency; protects against lost/stolen device); (2) SQLCipher (adds a native dependency, key management and Alembic/SQLAlchemy driver risk); (3) app-level field encryption (breaks search and SQL aggregation).
Decision (proposed): require (1) for Phase 1 and document it as a prerequisite; evaluate (2) in Phase 2 or if the owner wants protection without full-disk encryption. Do not claim the database is encrypted by the app.
Consequences: extracted document text lives in the SQLite file; anyone with file access while the disk is unlocked can read it. Backups are always encrypted with a user passphrase.
