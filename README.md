# EcoLogix: Green Logistics & Carbon Footprint Tracking Portal

A web portal where drivers log trips and fleet managers monitor CO₂ emissions.
Built with Streamlit, Microsoft SQL Server, Geopy/Folium maps and Power BI.

## Quick start (Windows)

**Install once** (skip anything already installed):
1. [Python 3.10 or newer](https://www.python.org/downloads/). During setup, tick **"Add python.exe to PATH"**.
2. [SQL Server Express](https://www.microsoft.com/sql-server/sql-server-downloads). Choose the **Basic** installation.
3. [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server).

**Run:** double-click **`run.bat`**.

The first run takes a few minutes: it installs the Python packages and creates the database with demo
data. After that it starts in seconds. The app opens in your browser at http://localhost:8501.
Keep the black window open while using the app; close it to stop EcoLogix.

If something is missing, `run.bat` says what to install and where to get it.
The route map needs an internet connection; everything else works offline.

### Older EcoLogix database

If you used the previous version of this project, `run.bat` will report that the old `EcoLogixDB`
does not match the new design. To replace it (this deletes the old data), run in the project folder:

```
.venv\Scripts\python.exe setup_db.py --reset
```

### Different SQL Server

The app connects to `localhost\SQLEXPRESS` with your Windows login. If your SQL Server has another
name or uses a SQL login, set `ECOLOGIX_CONN_STR` in a terminal and start `run.bat` from that same terminal:

```
set ECOLOGIX_CONN_STR=DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost\MYINSTANCE;DATABASE=EcoLogixDB;Trusted_Connection=yes;TrustServerCertificate=yes;
run.bat
```

### Manual start (without run.bat)

```
pip install -r requirements.txt
python setup_db.py
streamlit run app.py
```

To look at the data, SQL Server Management Studio (SSMS) can connect to `localhost\SQLEXPRESS`.

## Demo logins

| Role | Username | Password | Pages |
|---|---|---|---|
| Driver | `driver1` | `Driver@123` | Enter Trip Details, My Trip History |
| Fleet Manager / Auditor | `auditor1` | `Auditor@123` | Fleet Emissions & Route Map, Emission Reports, Dashboard Analytics |

Change these before any real use. To add a user or reset a password, run in the project folder:

```
.venv\Scripts\python.exe create_user.py <username> <Driver|Auditor>
```

## Power BI dashboard

In Power BI Desktop: **Get Data → SQL Server**, server `localhost\SQLEXPRESS`, database `EcoLogixDB`,
Windows authentication, **Import** mode. Build the report from these views:
`vw_DailyFleetLogSummary`, `vw_CarbonComplianceReport`, `vw_FuelConsumptionAnalysis`,
`vw_RouteEfficiencyReport`, `vw_VehiclePerformanceReport`.

Publish the report, then set `POWERBI_EMBED_URL` in `app.py` to show it on the Dashboard Analytics page.

## Tests

| Test | Command (from the project folder, after running `run.bat` once) |
|---|---|
| Unit tests: calculation, validation, passwords | `.venv\Scripts\python.exe -m unittest discover -s tests` |
| End-to-end: the whole app against SQL Server | `.venv\Scripts\python.exe tests\run_e2e.py` |

The end-to-end test creates a temporary `EcoLogixDB_Test` database, runs the app against it, and deletes it
afterwards. Your real `EcoLogixDB` is never touched.

## How emissions are calculated

`CO₂ (kg) = fuel used × emission factor` for the truck's engine type, using standard factors
(IPCC 2006 Guidelines, Vol. 2, Ch. 3): Diesel 2.68, Petrol 2.31, Biodiesel 2.50 kg/L, CNG 2.69 kg/kg,
Electric 0. A trip is **GREEN** when its emissions are at or below **500 g CO₂ per km** travelled,
otherwise **RED**. Both values are in `emissions.py`.

## Project structure

| Path | Synopsis module |
|---|---|
| `app.py` | Module 1 Driver interface, Module 3 maps, manager pages, login |
| `validation.py` | Module 2 Validation & Processing |
| `emissions.py` | Module 4 Carbon Calculation Engine |
| `db.py` | Module 5 Database Persistence |
| `auth.py` | Password hashing (SHA-256) |
| `database/schema.sql` | Tables (section 7) and report views (section 11) |
| `run.bat` | One-click setup and start |
| `setup_db.py` | Creates the database from `schema.sql` if missing |
| `create_user.py` | Add users / reset passwords |
| `tests/` | Unit and end-to-end tests |
