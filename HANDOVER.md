# EcoLogix: Handover Notes

This note explains what was changed in your project, why, and what is still for you to do.
To run the project: install Python, SQL Server Express and ODBC Driver 18, then double-click **`run.bat`**.
It sets everything up the first time, including the database. Details are in [README.md](README.md).

## 1. Why things changed

Every change was made to match your synopsis or to fix a bug in the original `app.py`.
No features were added beyond what the synopsis describes.

### Bugs in the original version

| Problem in the original | What happens now |
|---|---|
| CO₂ was `route distance × vehicle factor`. It ignored the fuel the driver entered, so two drivers on the same route always got the same result. | CO₂ = fuel used × standard factor for the engine type (synopsis §8, Module 4). |
| The factors were labelled "g CO₂ per km" but were really the per-litre values (2.68 kg/L diesel became "268 g/km"). | Factors are per litre (per kg for CNG), with the source noted in `emissions.py`. |
| The manager picked the log, route and vehicle separately, so a calculation could use a different truck than the one actually driven. | The truck and route are recorded with the trip, and the calculation uses them. |
| Each click of "calculate" added another emission row, so totals were counted twice. | Exactly one CARBON_AUDITS row per log, enforced by the database (§7: "Enforces 1:1"). |
| The limit was a fixed 150 kg per trip, so long routes always failed and short wasteful trips always passed. | GREEN/RED is judged per km driven (limit 500 g CO₂/km). |
| The app crashed when a table was empty, the map disappeared when clicked, and map errors were silently hidden. | All three fixed. |
| The Power BI frame used a fake link and showed an error. | It shows a setup note until you add your real report link. |

### Changes to match the synopsis

| Synopsis | What was built |
|---|---|
| §7: five tables (TRUCKS, ROUTES, USERS, DRIVER_LOGS, CARBON_AUDITS) with the listed columns | `database/schema.sql`. `DistanceTraveledKM` is calculated by the database. |
| §12: login, SHA-256 password hashes, Driver vs Fleet Manager access | Sign-in page. Each role sees only its own pages. |
| Module 1 and §6.3: driver enters trip details, views trip history | "Enter Trip Details" and "My Trip History" pages. |
| Module 2: validation | `validation.py`: odometer, fuel, date checks. |
| §3: "the moment a driver submits a trip, Python computes the CO₂" | The calculation runs automatically on submit. No separate button. |
| Module 3: Geopy + Folium map in green or red | Shown after submitting, and for any trip on the manager page. |
| Module 5: secure database storage, parameterized queries | `db.py`. The trip and its CO₂ record are saved together or not at all. |
| §11: five reports | One SQL view per report, shown on "Emission Reports" with CSV download. Power BI can use the same views. |
| §10: unit testing | `tests/test_core.py` (12 tests) plus a full end-to-end test. |

**Database note:** if you still have the old `EcoLogixDB` from the original version, it will not work with
the new code because the table names changed. `run.bat` detects this and tells you to run
`.venv\Scripts\python.exe setup_db.py --reset`, which replaces it with the new database (the old data is deleted).

## 2. Where each synopsis module lives

| File | Synopsis |
|---|---|
| `app.py` | Module 1 (driver pages), Module 3 (maps), manager pages, login (§12) |
| `validation.py` | Module 2: Validation & Processing |
| `emissions.py` | Module 4: Carbon Calculation Engine |
| `db.py` | Module 5: Database Persistence |
| `auth.py` | §12.1: Password security (SHA-256) |
| `database/schema.sql` | §7: Table Architecture, and §11 report views |
| `create_user.py` | Adds users or resets passwords |
| `tests/` | §10: Testing |

## 3. Decisions for you to confirm

These were chosen on your behalf. Change them if you prefer something else.

| Decision | Current choice | Where to change it |
|---|---|---|
| GREEN/RED limit | 500 g CO₂ per km travelled (efficient trucks pass, inefficient ones fail) | `GREEN_LIMIT_G_PER_KM` in `emissions.py` |
| Emission factors | Diesel 2.68, Petrol 2.31, Biodiesel 2.50 kg/L; CNG 2.69 kg/kg; Electric 0 (IPCC 2006 Guidelines, Vol. 2, Ch. 3) | `EMISSION_FACTORS` in `emissions.py` |
| Fuel above tank capacity | Allowed with a warning, because drivers refuel on long trips | `fuel_capacity_warning` in `validation.py` |

## 4. Where the synopsis and the code disagree

For each row, either update the synopsis text or ask for the code to change.

| Synopsis says | Code does |
|---|---|
| The ERD shows LastServiceDate, RouteName, ContactNo | §7 does not list them, so they are not in the database |
| "Fleet Manager" in §6.3 and §12 | The USERS table (§7) allows only `Driver` / `Auditor`. The app shows "Fleet Manager / Auditor" |
| EngineType examples: Diesel, Biodiesel, Electric, CNG | Petrol is also allowed (the original project had a petrol vehicle) |
| `FuelUsedLitres` for every vehicle | CNG is entered in kg, because CNG is sold by weight |
| §12: drivers "enter and manage" their trips | Drivers can add and view trips, not edit or delete them |
| §11: Route Efficiency is "a mapping report" | It is a table |

### Suggested additions to §13 Limitations
- Passwords are hashed with SHA-256 without a salt, which is weaker than bcrypt or argon2.
- There is no lockout after repeated failed logins.
- The demo passwords are written in `schema.sql` and must be changed for real use.
- The 500 g/km limit is set by the project, not taken from a regulation.
- Power BI shows a snapshot of the data unless a gateway is set up to refresh it.

### Small fixes in the synopsis document
- §5: the sub-heading "3.2 Software Requirements" should be "5.3".
- The table of contents page numbers are off by one from section 7 onwards.
- Write "CO₂" consistently (the text also uses "Co2").
- Add the IPCC 2006 Guidelines to §15 Bibliography (source of the emission factors).
- §5.3 says SQL Server Express. Also list Microsoft ODBC Driver 18 (or 17) for SQL Server, which the app needs to connect.

## 5. What is left for you

1. **Build the Power BI dashboard (Module 6).** The data is ready in five views. The README explains how to
   connect Power BI Desktop. Save the `.pbix` file in the project, publish the report, and set
   `POWERBI_EMBED_URL` in `app.py`.
2. **Test it by hand in the browser** (User Acceptance Testing, §10). Sign in as both demo users and try every page.
3. **Change the demo passwords** before any real use: `.venv\Scripts\python.exe create_user.py <username> <Driver|Auditor>`.

## 6. Testing that was done

- 12 unit tests: the CO₂ calculation, the validation rules and password hashing. Run with `.venv\Scripts\python.exe -m unittest discover -s tests`.
- A 42-check end-to-end test that runs the real app against SQL Server: sign-in, valid and invalid trips,
  the saved database rows, trip history, manager metrics, all five reports, and the "database down"
  message. Run with `.venv\Scripts\python.exe tests\run_e2e.py`. It uses a temporary database and never touches your data.
- These tests were run against SQL Server 2022 with ODBC Driver 18 on a Linux test machine.
  Not yet tested: a Windows SQL Server Express install, and looking at the pages in a browser.
  Running the end-to-end test once on your machine covers the first.
