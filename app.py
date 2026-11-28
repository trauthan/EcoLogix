"""EcoLogix: Green Logistics & Carbon Footprint Tracking Portal (Streamlit web portal).""" 
import datetime as dt

import folium
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from geopy.exc import GeopyError
from geopy.geocoders import Nominatim
from streamlit_folium import st_folium

import db
from auth import verify_password
from emissions import GREEN_LIMIT_G_PER_KM, calculate_co2
from validation import fuel_capacity_warning, validate_trip

# Set to your published Power BI report URL to embed the dashboard .
POWERBI_EMBED_URL = None

REPORTS = {
    "Daily Fleet Log Summary":
        "SELECT * FROM vw_DailyFleetLogSummary ORDER BY LogDate DESC, LogID DESC;",
    "Carbon Compliance Report":
        "SELECT * FROM vw_CarbonComplianceReport "
        "ORDER BY CASE WHEN ComplianceStatus = 'RED' THEN 0 ELSE 1 END, LogDate DESC, LogID DESC;",
    "Fuel Consumption Analysis":
        "SELECT * FROM vw_FuelConsumptionAnalysis ORDER BY TotalCO2KG DESC;",
    "Route Efficiency Report":
        "SELECT * FROM vw_RouteEfficiencyReport ORDER BY CO2PerKmG DESC;",
    "Vehicle Performance Report":
        "SELECT * FROM vw_VehiclePerformanceReport ORDER BY CO2PerKmG DESC;",
}

st.set_page_config(page_title="EcoLogix Portal", layout="wide", initial_sidebar_state="expanded")


# ==========================================
# MODULE 3: GEOSPATIAL TRACKING (Geopy + Folium)
# ==========================================
@st.cache_data(show_spinner=False)
def geocode_city(city):
    # Cached: the free Nominatim service allows about one request per second.
    location = Nominatim(user_agent="ecologix_portal", timeout=10).geocode(f"{city}, India")
    return (location.latitude, location.longitude) if location else None


def show_route_map(source_city, destination_city, status):
    try:
        src, dst = geocode_city(source_city), geocode_city(destination_city)
    except GeopyError as e:
        st.warning(f"Map unavailable: the geocoding service could not be reached ({e}).")
        return
    if not (src and dst):
        st.warning(f"Map unavailable: could not find coordinates for {source_city} or {destination_city}.")
        return

    m = folium.Map(location=[(src[0] + dst[0]) / 2, (src[1] + dst[1]) / 2], zoom_start=6)
    folium.Marker(src, popup=f"Source: {source_city}", icon=folium.Icon(color="blue")).add_to(m)
    folium.Marker(dst, popup=f"Destination: {destination_city}", icon=folium.Icon(color="black")).add_to(m)
    folium.PolyLine([src, dst], color="green" if status == "GREEN" else "red", weight=5, opacity=0.8).add_to(m)
    st_folium(m, width=800, height=450)


def show_compliance_badge(co2_kg, co2_per_km_g, status):
    summary = f"{co2_kg:.2f} kg CO2 · {co2_per_km_g:.0f} g CO2/km (limit {GREEN_LIMIT_G_PER_KM:.0f} g/km)"
    if status == "GREEN":
        st.success(f"🍃 GREEN: within the emission limit. {summary}")
    else:
        st.error(f"⚠️ RED: over the emission limit. {summary}")


# ==========================================
# LOGIN (Role-Based Access Control)
# ==========================================
def login_page():
    st.header("🔐 Sign in")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted:
        user = db.get_user(username.strip()) if username.strip() else None
        if user and verify_password(password, user["PasswordHash"]):
            st.session_state["user"] = {"id": int(user["UserID"]), "username": user["Username"], "role": user["Role"]}
            st.rerun()
        st.error("Invalid username or password.")


# ==========================================
# MODULE 1: DRIVER INTERFACE
# ==========================================
def driver_trip_entry(user):
    st.header("📝 Enter Trip Details")
    st.info("Complete this form at the end of your shift. CO₂ emissions are calculated automatically when you submit.")

    trucks = db.fetch_df("SELECT VehicleID, LicensePlate, EngineType, FuelCapacityLitres FROM TRUCKS ORDER BY LicensePlate;")
    routes = db.fetch_df("SELECT RouteID, SourceCity, DestinationCity, StandardDistanceKM FROM ROUTES "
                         "ORDER BY SourceCity, DestinationCity;")
    if trucks.empty or routes.empty:
        st.warning("No trucks or routes are set up yet. Ask your fleet manager to add them.")
        return
    trucks, routes = trucks.set_index("VehicleID"), routes.set_index("RouteID")
    today = dt.date.today()

    with st.form("trip_form"):
        vehicle_id = st.selectbox("Truck", options=trucks.index.tolist(),
                                  format_func=lambda v: f"{trucks.at[v, 'LicensePlate']} ({trucks.at[v, 'EngineType']})")
        route_id = st.selectbox("Route (source → destination)", options=routes.index.tolist(),
                                format_func=lambda r: f"{routes.at[r, 'SourceCity']} → {routes.at[r, 'DestinationCity']} "
                                                      f"({routes.at[r, 'StandardDistanceKM']:.0f} km)")
        c1, c2 = st.columns(2)
        odometer_start = c1.number_input("Starting odometer (km)", min_value=0, step=1)
        odometer_end = c2.number_input("Ending odometer (km)", min_value=0, step=1)
        fuel_used = st.number_input("Fuel used (litres; kg for CNG; 0 for Electric)", min_value=0.0, step=0.1, format="%.2f")
        log_date = st.date_input("Shift date", value=today, max_value=today)
        submitted = st.form_submit_button("Submit trip")

    if submitted:
        truck = trucks.loc[vehicle_id]
        capacity = None if pd.isna(truck["FuelCapacityLitres"]) else float(truck["FuelCapacityLitres"])
        errors = validate_trip(odometer_start, odometer_end, fuel_used, truck["EngineType"], log_date, today)
        if errors:
            for error in errors:
                st.error(error)
        else:
            result = calculate_co2(truck["EngineType"], odometer_end - odometer_start, fuel_used)
            log_id = db.save_trip(user["id"], int(vehicle_id), int(route_id), int(odometer_start), int(odometer_end),
                                  fuel_used, log_date, result.co2_kg, result.status)
            # Kept in session state so the result and map survive reruns caused by map interaction.
            st.session_state["last_trip"] = {
                "log_id": log_id, "result": result, "warning": fuel_capacity_warning(fuel_used, capacity),
                "source": routes.at[route_id, "SourceCity"], "destination": routes.at[route_id, "DestinationCity"],
            }

    last = st.session_state.get("last_trip")
    if last:
        st.subheader(f"Trip #{last['log_id']} saved")
        if last["warning"]:
            st.warning(last["warning"])
        show_compliance_badge(last["result"].co2_kg, last["result"].co2_per_km_g, last["result"].status)
        show_route_map(last["source"], last["destination"], last["result"].status)


def driver_trip_history(user):
    st.header("📜 My Trip History")
    history = db.fetch_df(
        """
        SELECT d.LogID, d.LogDate, t.LicensePlate, t.EngineType,
               r.SourceCity + ' to ' + r.DestinationCity AS Route,
               d.DistanceTraveledKM, d.FuelUsedLitres, c.CalculatedCO2KG, c.ComplianceStatus
        FROM DRIVER_LOGS d
        JOIN TRUCKS t ON t.VehicleID = d.VehicleID
        JOIN ROUTES r ON r.RouteID = d.RouteID
        LEFT JOIN CARBON_AUDITS c ON c.LogID = d.LogID
        WHERE d.DriverID = ?
        ORDER BY d.LogDate DESC, d.LogID DESC;
        """,
        (user["id"],),
    )
    if history.empty:
        st.info("You have not submitted any trips yet.")
    else:
        st.dataframe(history, width="stretch", hide_index=True)


# ==========================================
# FLEET MANAGER / AUDITOR VIEWS
# ==========================================
def fleet_emissions_and_map():
    st.header("🗺️ Fleet Emissions & Route Map")
    trips = db.fetch_df("SELECT * FROM vw_CarbonComplianceReport ORDER BY LogDate DESC, LogID DESC;")
    if trips.empty:
        st.info("No trips have been recorded yet.")
        return

    red = int((trips["ComplianceStatus"] == "RED").sum())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trips recorded", len(trips))
    c2.metric("Total CO₂ (kg)", f"{trips['CalculatedCO2KG'].sum():,.2f}")
    c3.metric("GREEN trips", len(trips) - red)
    c4.metric("RED trips", red)

    st.subheader("Monitor compliance")
    status_filter = st.radio("Show", ["All", "RED only", "GREEN only"], horizontal=True)
    shown = trips if status_filter == "All" else trips[trips["ComplianceStatus"] == status_filter.split()[0]]
    st.dataframe(shown, width="stretch", hide_index=True)

    st.subheader("Route map")
    by_id = trips.set_index("LogID")
    log_id = st.selectbox("Trip", options=by_id.index.tolist(),
                          format_func=lambda i: f"#{i} · {by_id.at[i, 'LogDate']} · {by_id.at[i, 'Driver']} · "
                                                f"{by_id.at[i, 'SourceCity']} → {by_id.at[i, 'DestinationCity']} · "
                                                f"{by_id.at[i, 'ComplianceStatus']}")
    trip = by_id.loc[log_id]
    show_compliance_badge(trip["CalculatedCO2KG"], trip["CO2PerKmG"], trip["ComplianceStatus"])
    show_route_map(trip["SourceCity"], trip["DestinationCity"], trip["ComplianceStatus"])


def emission_reports():
    st.header("📄 Emission Reports")
    name = st.selectbox("Report", list(REPORTS))
    report = db.fetch_df(REPORTS[name])
    if report.empty:
        st.info("No data for this report yet.")
        return
    if name == "Fuel Consumption Analysis":
        st.bar_chart(report, x="EngineType", y="TotalCO2KG")
    st.dataframe(report, width="stretch", hide_index=True)
    st.download_button("Download CSV", report.to_csv(index=False).encode("utf-8"),
                       file_name=f"{name.lower().replace(' ', '_')}.csv", mime="text/csv")


def dashboard_analytics():
    st.header("📊 Dashboard Analytics (Power BI)")
    if POWERBI_EMBED_URL:
        components.html(
            f'<iframe title="EcoLogix Fleet Carbon Dashboard" width="100%" height="540" '
            f'src="{POWERBI_EMBED_URL}" frameborder="0" allowFullScreen="true"></iframe>',
            height=550,
        )
    else:
        st.info("The Power BI dashboard is not configured yet. Build it in Power BI Desktop from the EcoLogixDB views "
                "(vw_DailyFleetLogSummary, vw_CarbonComplianceReport, vw_FuelConsumptionAnalysis, "
                "vw_RouteEfficiencyReport, vw_VehiclePerformanceReport), publish it, and set POWERBI_EMBED_URL in app.py.")


# ==========================================
# APP SHELL
# ==========================================
PAGES = {
    "Driver": {"Enter Trip Details": driver_trip_entry, "My Trip History": driver_trip_history},
    "Auditor": {"Fleet Emissions & Route Map": lambda user: fleet_emissions_and_map(),
                "Emission Reports": lambda user: emission_reports(),
                "Dashboard Analytics": lambda user: dashboard_analytics()},
}
ROLE_LABELS = {"Driver": "Driver", "Auditor": "Fleet Manager / Auditor"}

st.title("🌱 EcoLogix: Green Logistics & Carbon Footprint Tracking Portal")
st.markdown("---")

current_user = st.session_state.get("user")
try:
    if not current_user:
        login_page()
    else:
        st.sidebar.write(f"Signed in as **{current_user['username']}** ({ROLE_LABELS[current_user['role']]})")
        if st.sidebar.button("Sign out"):
            st.session_state.clear()
            st.rerun()
        pages = PAGES[current_user["role"]]
        page = st.sidebar.radio("Menu", list(pages))
        pages[page](current_user)
except db.DatabaseUnavailable as e:
    st.error(f"🔌 Cannot connect to the EcoLogix database. {e}")
    if e.__cause__ is not None:
        with st.expander("Technical details"):
            st.code(str(e.__cause__))
