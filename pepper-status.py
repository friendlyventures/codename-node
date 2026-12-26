"""Report aggregate enrollment only. See PEPPER.md before running."""

import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from contextlib import closing


def archives(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError
    yield root
    people = root / "people"
    try:
        people.lstat()
    except FileNotFoundError:
        return
    if people.is_symlink():
        raise ValueError
    for person in people.iterdir():
        if person.is_symlink() or not person.is_dir():
            raise ValueError
        if re.fullmatch(r"\.retired-[0-9a-f]{64}", person.name):
            continue
        if not re.fullmatch(r"[0-9a-f]{64}", person.name):
            raise ValueError
        yield person


def inspect(folder, now):
    path = folder / "node.sqlite"
    if path.is_symlink() or not path.is_file():
        raise ValueError
    # Never ignore a live WAL. A read-only mount prevents SQLite creating
    # shared-memory files. For a stopped, checkpointed copy, avoid even that.
    readonly = os.statvfs(path).f_flag & os.ST_RDONLY
    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = folder / (path.name + suffix)
        if sidecar.is_symlink() or (sidecar.exists() and not readonly):
            raise ValueError
    uri = path.absolute().as_uri() + "?mode=ro"
    if not readonly:
        uri += "&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        db.executescript("PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; BEGIN;")
        if (db.execute("PRAGMA application_id").fetchone() != (0,)
                or db.execute("PRAGMA user_version").fetchone()[0] not in (4, 5)
                or db.execute("SELECT count(*) FROM account WHERE singleton=1").fetchone() != (1,)):
            raise ValueError
        if db.execute("SELECT 1 FROM retirement").fetchone():
            return None
        db.row_factory = sqlite3.Row
        return db.execute("""
            SELECT
              EXISTS(SELECT 1 FROM passkey WHERE singleton=1 AND length(credential)>0)
              AND EXISTS(SELECT 1 FROM pepper_passkey
                         WHERE singleton=1 AND signed_in=1 AND length(credential)>0) AS confirmed,
              count(*) AS devices, count(p.device) AS routes,
              EXISTS(SELECT 1 FROM push_routes r JOIN devices old ON old.id=r.device
                     WHERE NOT EXISTS(SELECT 1 FROM pepper_devices q WHERE q.device=old.digest))
                AS old_alerts,
              (SELECT count(*) FROM contact_invites
               WHERE peer IS NOT NULL AND expires>?1 AND peer NOT IN (SELECT id FROM peers)) AS incoming,
              (SELECT count(*) FROM contact_requests
               WHERE expires>?1 AND peer NOT IN (SELECT id FROM peers)) AS outgoing,
              (SELECT count(*) FROM messages WHERE status='saved') AS saved,
              (SELECT count(*) FROM group_work) AS group_jobs,
              (SELECT count(*) FROM bot_events WHERE expires>?1) AS bot_jobs,
              (SELECT count(*) FROM push_jobs WHERE expires>?1) AS alert_jobs
            FROM pepper_devices e JOIN devices d ON d.digest=e.device
            LEFT JOIN push_routes p ON p.device=d.id
        """, (now,)).fetchone()


def main(args):
    if len(args) != 2 or not re.fullmatch(r"[1-9][0-9]?", args[1]):
        print("Usage: python3 pepper-status.py ARCHIVE EXPECTED_ACTIVE_ACCOUNTS", file=sys.stderr)
        return 2
    now = time.time_ns() // 1_000_000
    try:
        rows = [inspect(folder, now) for folder in archives(Path(args[0]))]
    except (OSError, ValueError, sqlite3.Error):
        print("Cannot verify every archive. Check the read-only mount, schema and roster.", file=sys.stderr)
        return 2
    active = [row for row in rows if row is not None]
    confirmed = sum(row["confirmed"] for row in active)
    with_device = sum(row["devices"] > 0 for row in active)
    incoming = sum(row["incoming"] for row in active)
    outgoing = sum(row["outgoing"] for row in active)
    complete = (int(args[1]) == len(active) == confirmed == with_device
                and incoming == outgoing == 0)
    print(json.dumps({
        "checked_unix_ms": now, "enrollment_checks_passed": complete,
        "expected_active": int(args[1]), "active": len(active),
        "confirmed": confirmed, "accounts_with_pepper_device": with_device,
        "pepper_devices": sum(row["devices"] for row in active),
        "optional_push_routes": sum(row["routes"] for row in active),
        "accounts_with_only_old_push": sum(row["old_alerts"] and not row["routes"] for row in active),
        "accounts_with_both_push": sum(row["old_alerts"] and row["routes"] > 0 for row in active),
        "saved_message_rows": sum(row["saved"] for row in active),
        "group_jobs": sum(row["group_jobs"] for row in active),
        "unexpired_bot_events": sum(row["bot_jobs"] for row in active),
        "unexpired_push_jobs": sum(row["alert_jobs"] for row in active),
        "pending_incoming": incoming, "pending_outgoing": outgoing,
    }))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
