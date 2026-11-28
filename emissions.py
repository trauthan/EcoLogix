"""Module 4: Carbon Calculation Engine.

CO2 is calculated from the fuel actually burned and the vehicle's engine type,
using standard emission factors. The result is marked GREEN or RED by comparing
emissions per km travelled against the compliance limit.
"""
from dataclasses import dataclass

# Standard CO2 emission factors: kg CO2 per litre of fuel (per kg for CNG).
# Derived from IPCC 2006 Guidelines for National GHG Inventories, Vol. 2, Ch. 3 (Mobile Combustion)
# default CO2 factors and typical fuel densities / heating values. Biodiesel's tailpipe CO2 is counted in full.
EMISSION_FACTORS = {
    "Diesel": 2.68,
    "Petrol": 2.31,
    "Biodiesel": 2.50,
    "CNG": 2.69,
    "Electric": 0.0,  # no tailpipe emissions
}
ENGINE_TYPES = tuple(EMISSION_FACTORS)

# Compliance limit: grams of CO2 per km travelled. Trips above it are RED.
GREEN_LIMIT_G_PER_KM = 500.0


@dataclass(frozen=True)
class CarbonResult:
    co2_kg: float
    co2_per_km_g: float
    status: str  # "GREEN" or "RED"


def calculate_co2(engine_type, distance_km, fuel_used):
    if engine_type not in EMISSION_FACTORS:
        raise ValueError(f"Unknown engine type: {engine_type}")
    if distance_km <= 0:
        raise ValueError("Distance travelled must be greater than zero.")
    if fuel_used < 0:
        raise ValueError("Fuel used cannot be negative.")

    co2_kg = fuel_used * EMISSION_FACTORS[engine_type]
    co2_per_km_g = co2_kg * 1000.0 / distance_km
    status = "GREEN" if co2_per_km_g <= GREEN_LIMIT_G_PER_KM else "RED"
    return CarbonResult(round(co2_kg, 2), round(co2_per_km_g, 1), status)
