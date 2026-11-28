"""Create a portal user or reset an existing user's password.

Usage:  python create_user.py <username> <Driver|Auditor>
The password is asked for interactively and stored only as a SHA-256 hash.
"""
import getpass
import sys

import db
from auth import hash_password

ROLES = ("Driver", "Auditor")


def main():
    if len(sys.argv) != 3 or sys.argv[2] not in ROLES:
        sys.exit(f"Usage: python create_user.py <username> <{'|'.join(ROLES)}>")
    username, role = sys.argv[1].strip(), sys.argv[2]

    password = getpass.getpass("Password: ")
    if len(password) < 8:
        sys.exit("Password must be at least 8 characters.")
    if password != getpass.getpass("Confirm password: "):
        sys.exit("Passwords do not match.")

    db.execute(
        """
        SET NOCOUNT ON;
        UPDATE USERS SET PasswordHash = ?, Role = ? WHERE Username = ?;
        IF @@ROWCOUNT = 0
            INSERT INTO USERS (Username, PasswordHash, Role) VALUES (?, ?, ?);
        """,
        (hash_password(password), role, username, username, hash_password(password), role),
    )
    print(f"Saved user '{username}' with role {role}.")


if __name__ == "__main__":
    main()
