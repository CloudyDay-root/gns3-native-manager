#!/gns3/venv/bin/python
import sys
import subprocess

def recovery_audit(result):
    try:
        subprocess.run(
            ["/gns3/scripts/activity-logger.py",
             "recovery", "native-password-recovery", result],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=True
        )
    except (OSError, subprocess.SubprocessError):
        print("WARNING: Recovery activity logging failed.",
              file=sys.stderr)

def main():

    import os
    import fcntl
    import stat
    import sys
    import sqlite3
    import bcrypt
    import getpass
    import subprocess
    from pathlib import Path
    from datetime import datetime

    os.umask(0o077)

    DB = Path("/gns3/config/gns3_controller.db")
    BACKUP = Path("/gns3/backup/password-recovery")

    def fail(message):
        sys.exit("ERROR: " + message)

    def check_integrity(db):
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            fail("Database integrity check failed.")

    if not os.path.ismount("/gns3"):
        fail("GNS3 storage is not mounted.")

    LOCK = "/var/lib/gns3-manager/operation.lock"

    try:
        lock_fd = os.open(
            LOCK,
            os.O_RDWR | os.O_NOFOLLOW
        )

        info = os.fstat(lock_fd)

        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0:
            fail("Invalid shared operation lock.")

        fcntl.flock(
            lock_fd,
            fcntl.LOCK_EX | fcntl.LOCK_NB
        )

    except BlockingIOError:
        print("Another management operation is running.")
        sys.exit(75)

    except OSError:
        fail("Shared operation lock unavailable.")

    print("[PASS] Shared operation lock acquired")

    if not DB.is_file():
        fail("Controller database not found.")

    verify = sys.argv[1:] == ["--verify"]

    if sys.argv[1:] not in ([], ["--verify"]):
        fail("Usage: gns3-reset-admin-password [--verify]")

    with sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True) as db:
        check_integrity(db)

        users = db.execute(
            """SELECT user_id FROM users
               WHERE username = ?
               AND is_superadmin = 1
               AND is_active = 1""",
            ("admin",)
        ).fetchall()

        if len(users) != 1:
            fail("Expected exactly one active admin account.")

        user_id = users[0][0]

    print("[PASS] Storage mounted")
    print("[PASS] Database integrity")
    print("[PASS] Active administrator identified")
    print("[PASS] Bcrypt available")

    if verify:
        print("Verification complete. No changes made.")
        sys.exit(0)

    def check_stopped():
        if subprocess.run(["/gns3/scripts/reset-preflight.py", "--require-stopped"]).returncode:
            fail("Cannot verify stopped GNS3 services and empty slice.")
        for service in ("gns3-server.service", "gns3-gui.service"):
            result = subprocess.run(
                ["systemctl", "--user", "show", service,
                 "-p", "ActiveState", "--value"],
                capture_output=True, text=True
            )
            if result.returncode or result.stdout.strip() != "inactive":
                fail("Stop " + service + " through the dashboard first.")

        for name in ("gns3server", "gns3"):
            result = subprocess.run(
                ["pgrep", "-u", str(os.getuid()), "-x", name],
                capture_output=True
            )
            if result.returncode != 1:
                fail("Process check failed or GNS3 is still running.")

    check_stopped()

    password = getpass.getpass("New GNS3 admin password: ")
    confirm = getpass.getpass("Confirm new password: ")

    if password != confirm:
        fail("Passwords do not match.")

    if len(password) < 12:
        fail("Use at least 12 characters.")

    if len(password.encode("utf-8")) > 72:
        fail("Password exceeds bcrypt's 72-byte limit.")

    hashed = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    if input("Type RESET to continue: ") != "RESET":
        fail("Recovery cancelled.")

    check_stopped()

    BACKUP.mkdir(mode=0o700, parents=True, exist_ok=True)
    BACKUP.chmod(0o700)

    backup_file = BACKUP / (
        datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".db"
    )

    db = sqlite3.connect(DB.as_uri() + "?mode=rw", uri=True)

    try:
        check_integrity(db)

        backup = sqlite3.connect(backup_file)
        try:
            db.backup(backup)
            check_integrity(backup)
        finally:
            backup.close()

        backup_file.chmod(0o600)
        print("[PASS] Database backup created:", backup_file)

        check_stopped()

        db.execute("BEGIN IMMEDIATE")

        result = db.execute(
            """UPDATE users SET hashed_password = ?
               WHERE user_id = ?
               AND username = 'admin'
               AND is_superadmin = 1
               AND is_active = 1""",
            (hashed, user_id)
        )

        if result.rowcount != 1:
            raise RuntimeError("Administrator update failed.")

        saved = db.execute(
            "SELECT hashed_password FROM users WHERE user_id = ?",
            (user_id,)
        ).fetchone()[0]

        if not bcrypt.checkpw(password.encode(), saved.encode()):
            raise RuntimeError("Password verification failed.")

        check_integrity(db)
        db.commit()

    except BaseException:
        db.rollback()
        raise

    finally:
        db.close()

    print("[PASS] Administrator password reset")
    print("[PASS] Database integrity verified")
    print("Start GNS3 through the management dashboard.")
    print("Log in using your new administrator password.")


if __name__ == "__main__":
    audit = sys.argv[1:] == []
    result = "failure"

    try:
        main()
        result = "success"
    except SystemExit as error:
        if error.code == 75:
            result = "conflict"
        elif error.code == 0:
            result = "success"
        raise
    finally:
        if audit:
            recovery_audit(result)
