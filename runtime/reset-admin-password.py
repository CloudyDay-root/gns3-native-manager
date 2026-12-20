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
        print("[WARNING] Recovery activity logging failed.",
              file=sys.stderr)

def prompt_native_password():
    import getpass
    import warnings
    print("[RUNNING] Validate native administrator password",flush=True)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        while True:
            password = getpass.getpass("New GNS3 admin password: ")
            confirm = getpass.getpass("Confirm new password: ")
            if password != confirm:
                print("[WARNING] Passwords do not match. Try again or press Ctrl+C.",flush=True)
                continue
            if len(password) < 12:
                print("[WARNING] Use at least 12 characters. Try again or press Ctrl+C.",flush=True)
                continue
            if len(password.encode("utf-8")) > 72:
                print("[WARNING] Password exceeds bcrypt's 72-byte limit. Try again or press Ctrl+C.",flush=True)
                continue
            break
    print("[PASS] Password input validated",flush=True)
    return password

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
        print("[STOP] Inspect recovery state before retrying.",file=sys.stderr,flush=True)
        sys.exit("[FAIL] " + message)

    def check_integrity(db):
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            fail("Database integrity check failed.")

    print("[RUNNING] Check storage and acquire operation lock",flush=True)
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
        print("[FAIL] Another management operation is running.")
        print("[STOP] Retry after the active operation finishes.")
        sys.exit(75)

    except OSError:
        fail("Shared operation lock unavailable.")

    print("[PASS] Shared operation lock acquired")

    if not DB.is_file():
        fail("Controller database not found.")

    verify = sys.argv[1:] == ["--verify"]

    if sys.argv[1:] not in ([], ["--verify"]):
        fail("Usage: gns3-reset-admin-password [--verify]")

    print("[RUNNING] Verify controller database and administrator account",flush=True)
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
        print("[SKIP] Password change (verification only)")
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

    print("[RUNNING] Verify stopped GNS3 services and processes",flush=True)
    check_stopped()
    print("[PASS] Services and processes stopped",flush=True)
    try:
        password = prompt_native_password()
    except (EOFError,KeyboardInterrupt,getpass.GetPassWarning):
        fail("Password input cancelled or secure terminal unavailable.")

    hashed = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    print("[WARNING] This changes the native GNS3 administrator password, not the manager login.",flush=True)
    if input("Type RESET to continue: ") != "RESET":
        fail("Recovery cancelled.")

    check_stopped()

    print("[RUNNING] Prepare private database backup",flush=True)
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

        print("[RUNNING] Update native administrator credential in transaction",flush=True)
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

        print("[RUNNING] Verify updated credential and database integrity",flush=True)
        if not bcrypt.checkpw(password.encode(), saved.encode()):
            raise RuntimeError("Password verification failed.")

        check_integrity(db)
        db.commit()

    except BaseException:
        print("[RUNNING] Roll back interrupted transaction",flush=True)
        db.rollback()
        print("[PASS] Database rollback returned",flush=True)
        raise

    finally:
        db.close()

    print("[PASS] Administrator password reset")
    print("[PASS] Database integrity verified")
    print("[INFO] Start GNS3 through the management dashboard.")
    print("[INFO] Log in using your new administrator password.")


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
    except Exception:
        print("[FAIL] Native password recovery failed; inspect database and backup state.",file=sys.stderr)
        print("[STOP] Do not retry until recovery state is understood.",file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("[STOP] Recovery interrupted; verify credential and backup state.",file=sys.stderr)
        sys.exit(1)
    finally:
        if audit:
            recovery_audit(result)
