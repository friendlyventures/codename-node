import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


def fixture(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "node.sqlite")
    db.executescript("""
        PRAGMA user_version=5;
        CREATE TABLE account(singleton INTEGER, name TEXT);
        INSERT INTO account VALUES(1,'PRIVATE-NAME');
        CREATE TABLE retirement(singleton INTEGER);
        CREATE TABLE passkey(singleton INTEGER, credential BLOB);
        INSERT INTO passkey VALUES(1,X'AA');
        CREATE TABLE pepper_passkey(singleton INTEGER, credential BLOB, signed_in INTEGER);
        INSERT INTO pepper_passkey VALUES(1,X'BB',1);
        CREATE TABLE devices(id TEXT, digest BLOB);
        INSERT INTO devices VALUES('old',X'11'),('new',X'22');
        CREATE TABLE pepper_devices(device BLOB);
        INSERT INTO pepper_devices VALUES(X'22');
        CREATE TABLE push_routes(device TEXT);
        INSERT INTO push_routes VALUES('old');
        CREATE TABLE peers(id TEXT);
        CREATE TABLE contact_requests(peer TEXT,expires INTEGER);
        CREATE TABLE contact_invites(peer TEXT,expires INTEGER);
    """)
    return db


class Enrollment(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.owner = fixture(self.root)
        self.addCleanup(self.owner.close)
        self.guest = fixture(self.root / "people" / ("f" * 64))
        self.addCleanup(self.guest.close)

    def check(self, code, expected=2):
        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        result = subprocess.run([sys.executable, Path(__file__).with_name("pepper-status.py"),
                                 self.root, str(expected)], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(before, snapshot())
        for sensitive in (str(self.root), "PRIVATE-NAME", "f" * 64):
            self.assertNotIn(sensitive, result.stdout + result.stderr)
        if code == 2:
            self.assertEqual(result.stdout, "")
        else:
            return json.loads(result.stdout)

    def test_each_person_needs_both_confirmation_and_a_current_device(self):
        self.assertEqual(self.check(0)["optional_push_routes"], 0)
        self.check(1, expected=3)
        self.owner.executescript("INSERT INTO devices VALUES('second',X'33');"
                                 "INSERT INTO pepper_devices VALUES(X'33');"
                                 "INSERT INTO push_routes VALUES('new');")
        self.guest.executescript("UPDATE pepper_passkey SET signed_in=0;")
        self.assertEqual(self.check(1)["confirmed"], 1)
        self.guest.executescript("UPDATE pepper_passkey SET signed_in=1; DELETE FROM devices;")
        self.assertEqual(self.check(1)["accounts_with_pepper_device"], 1)
        self.guest.executescript("INSERT INTO retirement VALUES(1);")
        self.assertEqual(self.check(0, expected=1)["optional_push_routes"], 1)

    def test_pending_requests_exclude_old_contacts_expired_and_unclaimed_links(self):
        self.guest.executescript("""
            INSERT INTO peers VALUES ('known');
            INSERT INTO contact_invites VALUES(NULL,9999999999999),('known',9999999999999);
            INSERT INTO contact_requests VALUES('expired',1);
        """)
        self.check(0)
        self.guest.executescript("INSERT INTO contact_requests VALUES('out',9999999999999);")
        self.assertEqual(self.check(1)["pending_outgoing"], 1)
        self.guest.executescript("DELETE FROM contact_requests;"
                                 "INSERT INTO contact_invites VALUES('in',9999999999999);")
        self.assertEqual(self.check(1)["pending_incoming"], 1)

    def test_refuse_missing_or_converted_archive(self):
        self.guest.executescript("PRAGMA application_id=123;")
        self.check(2)
        self.guest.close()
        (self.root / "people" / ("f" * 64) / "node.sqlite").unlink()
        self.check(2)


if __name__ == "__main__":
    unittest.main()
