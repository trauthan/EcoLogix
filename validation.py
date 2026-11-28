"""Module 2: Validation & Processing.

Checks a driver's trip entry before it is saved. Returns a list of error
messages; an empty list means the entry is valid.
"""


def validate_trip(odometer_start, odometer_end, fuel_used, engine_type, log_date, today):
    errors = []
    if odometer_start < 0 or odometer_end < 0:
        errors.append("Odometer readings cannot be negative.")
    if odometer_end <= odometer_start:
        errors.append("Ending odometer reading must be greater than the starting reading.")
    if fuel_used < 0:
        errors.append("Fuel used cannot be negative.")
    elif engine_type == "Electric":
        if fuel_used > 0:
            errors.append("Electric vehicles do not use fuel. Enter 0 for fuel used.")
    elif fuel_used == 0:
        errors.append("Fuel used must be greater than zero for a fuel-powered vehicle.")
    if log_date > today:
        errors.append("Shift date cannot be in the future.")
    return errors


def fuel_capacity_warning(fuel_used, fuel_capacity):
    """Fuel above tank capacity is allowed (the driver may have refuelled) but flagged for a double-check."""
    if fuel_capacity is not None and fuel_used > fuel_capacity:
        return (f"Fuel used ({fuel_used:g}) is more than this truck's tank capacity ({fuel_capacity:g}). "
                "The trip was saved; please double-check the figure if you did not refuel on the way.")
    return None
