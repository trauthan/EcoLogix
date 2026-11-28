"""Module 5: Database Persistence (SQL Server via pyodbc, parameterized queries only)."""
import contextlib
import decimal
import os

import pandas as pd
import pyodbc

SUPPORTED_DRIVERS = ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")


class DatabaseUnavailable(Exception):
    """The app cannot reach SQL Server. The message is safe to show to users."""


def _default_conn_str():
    """Local SQL Server Express with Windows login, using whichever supported ODBC driver is installed."""
    driver = next((d for d in SUPPORTED_DRIVERS if d in pyodbc.drivers()), None)
    if driver is None:
        return None
    conn_str = f"DRIVER={{{driver}}};SERVER=localhost\\SQLEXPRESS;DATABASE=EcoLogixDB;Trusted_Connection=yes;"
    if driver == "ODBC Driver 18 for SQL Server":
        conn_str += "TrustServerCertificate=yes;"  # Driver 18 encrypts by default; local Express uses a self-signed cert
    return conn_str


# Set the ECOLOGIX_CONN_STR environment variable to use a different server or login.
CONN_STR = os.environ.get("ECOLOGIX_CONN_STR") or _default_conn_str()


def _connect():
    if not CONN_STR:
        raise DatabaseUnavailable("No SQL Server ODBC driver found. Install Microsoft 'ODBC Driver 18 for SQL Server' "
                                  "(or 17), or set ECOLOGIX_CONN_STR.")
    try:
        conn = pyodbc.connect(CONN_STR, timeout=5)
    except pyodbc.Error as e:
        raise DatabaseUnavailable("Check that SQL Server is running and that EcoLogixDB has been created "
                                  "from database/schema.sql.") from e
    # closing() releases the connection; pyodbc's own context manager only commits.
    return contextlib.closing(conn)


def fetch_df(query, params=()):
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params) if params else cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        df = pd.DataFrame.from_records(cursor.fetchall(), columns=columns)
    # SQL DECIMAL columns arrive as decimal.Decimal; convert so pandas can do math and charts.
    for col in df.columns:
        if df[col].map(lambda v: isinstance(v, decimal.Decimal)).any():
            df[col] = df[col].astype(float)
    return df


def execute(query, params=()):
    with _connect() as conn:
        conn.cursor().execute(query, params)
        conn.commit()


def get_user(username):
    df = fetch_df("SELECT UserID, Username, PasswordHash, Role FROM USERS WHERE Username = ?;", (username,))
    return None if df.empty else df.iloc[0].to_dict()


def save_trip(driver_id, vehicle_id, route_id, odometer_start, odometer_end, fuel_used, log_date, co2_kg, status):
    """Store the driver log and its carbon audit together; either both are saved or neither."""
    with _connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO DRIVER_LOGS (DriverID, VehicleID, RouteID, OdometerStart, OdometerEnd, FuelUsedLitres, LogDate)
            OUTPUT INSERTED.LogID
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (driver_id, vehicle_id, route_id, odometer_start, odometer_end, fuel_used, log_date),
        )
        log_id = int(cursor.fetchone()[0])
        cursor.execute(
            "INSERT INTO CARBON_AUDITS (LogID, CalculatedCO2KG, ComplianceStatus) VALUES (?, ?, ?);",
            (log_id, co2_kg, status),
        )
        conn.commit()
    return log_id
