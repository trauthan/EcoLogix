"""Prepare the EcoLogix database. run.bat runs this automatically; it is safe to run any time.

    python setup_db.py           Create EcoLogixDB from database/schema.sql if it does not exist yet.
                                 An existing database is never changed.
    python setup_db.py --reset   Delete EcoLogixDB and recreate it with demo data (asks first).
"""
import re
import sys
from pathlib import Path

import pyodbc

import db

ROOT = Path(__file__).resolve().parent
SCHEMA = ROOT / "database" / "schema.sql"
DB_NAME = "EcoLogixDB"
ODBC_URL = "https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server"
SQL_EXPRESS_URL = "https://www.microsoft.com/sql-server/sql-server-downloads"


def fail(message, error=None):
    print(f"\nPROBLEM: {message}")
    if error is not None:
        print(f"\nTechnical details: {error}")
    sys.exit(1)


def with_database(conn_str, name):
    if re.search(r"DATABASE=[^;]*", conn_str, re.IGNORECASE):
        return re.sub(r"DATABASE=[^;]*", lambda _: f"DATABASE={name}", conn_str, flags=re.IGNORECASE)
    return conn_str.rstrip(";") + f";DATABASE={name};"


def connect_master():
    if not db.CONN_STR:
        fail("The Microsoft ODBC driver for SQL Server is not installed.\n"
             f"Install 'ODBC Driver 18 for SQL Server' from {ODBC_URL}, then run again.")
    try:
        return pyodbc.connect(with_database(db.CONN_STR, "master"), autocommit=True, timeout=5)
    except pyodbc.Error as e:
        fail("Cannot connect to SQL Server.\n"
             f"- If SQL Server Express is not installed, install it from {SQL_EXPRESS_URL}\n"
             "- If it is installed, open Windows 'Services' and start 'SQL Server (SQLEXPRESS)'.\n"
             "- If your SQL Server has another name, see 'Different SQL Server' in README.md.", e)


def database_exists(cursor, name):
    return cursor.execute("SELECT DB_ID(?);", name).fetchone()[0] is not None


def drop_database(cursor, name):
    cursor.execute(f"""
        IF DB_ID('{name}') IS NOT NULL
        BEGIN
            ALTER DATABASE {name} SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
            DROP DATABASE {name};
        END""")


def create_database(cursor, name=DB_NAME):
    """Run database/schema.sql (split on GO lines), creating the database under the given name."""
    schema = SCHEMA.read_text(encoding="utf-8")
    if name != DB_NAME:
        schema = schema.replace(DB_NAME, name)
    for batch in re.split(r"^\s*GO\s*$", schema, flags=re.MULTILINE | re.IGNORECASE):
        if batch.strip():
            cursor.execute(batch)
    cursor.execute("USE master;")


def main():
    reset = "--reset" in sys.argv[1:]
    cursor = connect_master().cursor()
    exists = database_exists(cursor, DB_NAME)

    if exists and reset:
        answer = input("This DELETES all EcoLogix data and recreates the demo database. Type YES to continue: ")
        if answer.strip() != "YES":
            print("Cancelled. Nothing was changed.")
            return
        drop_database(cursor, DB_NAME)
        exists = False

    if not exists:
        try:
            create_database(cursor)
        except pyodbc.Error as e:
            fail("Could not create the database. Your Windows account may not have permission to create "
                 "databases. Run as the account that installed SQL Server Express.", e)
        print("Created database EcoLogixDB with demo data.")
        print("Demo logins:  driver1 / Driver@123    auditor1 / Auditor@123")
    elif cursor.execute(f"SELECT OBJECT_ID('{DB_NAME}.dbo.CARBON_AUDITS');").fetchone()[0] is None:
        fail("An older EcoLogixDB from the previous version of the project exists and does not match the new design.\n"
             "To replace it with the new database (this deletes the old data), run:\n"
             "    .venv\\Scripts\\python.exe setup_db.py --reset")
    else:
        print("Database EcoLogixDB is ready.")


if __name__ == "__main__":
    main()
