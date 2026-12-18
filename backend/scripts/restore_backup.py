"""Restore an encrypted backup into a NEW folder (never overwrites your live data).
    python scripts/restore_backup.py <backup.enc> <empty-target-folder> [expected_sha256]
You are prompted for the passphrase. Then point FINANCE_DATA_DIR at the target folder to use it."""
import getpass, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from app.backup import restore_backup

if len(sys.argv) < 3:
    sys.exit(__doc__)
target = Path(sys.argv[2])
if target.exists() and any(target.iterdir()):
    sys.exit("target folder must be empty or not exist")
names = restore_backup(Path(sys.argv[1]), target, getpass.getpass("Backup passphrase: "), sys.argv[3] if len(sys.argv) > 3 else None)
print(f"restored {len(names)} files to {target}")
