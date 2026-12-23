from decimal import Decimal, ROUND_HALF_UP, localcontext


LENGTH = {
    "mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
    "mile": 1609.344, "miles": 1609.344, "mi": 1609.344,
    "ft": 0.3048, "foot": 0.3048, "feet": 0.3048,
    "in": 0.0254, "inch": 0.0254, "inches": 0.0254,
    "yd": 0.9144, "yard": 0.9144, "yards": 0.9144,
}
MASS = {
    "mg": 1e-6, "g": 0.001, "kg": 1.0, "t": 1000.0, "ton": 1000.0, "tonne": 1000.0, "tonnes": 1000.0,
    "lb": 0.45359237, "lbs": 0.45359237, "pound": 0.45359237, "pounds": 0.45359237,
    "oz": 0.028349523125, "ounce": 0.028349523125, "ounces": 0.028349523125,
}
TIME = {
    "s": 1.0, "sec": 1.0, "min": 60.0, "h": 3600.0, "hr": 3600.0,
    "hour": 3600.0, "hours": 3600.0, "day": 86400.0, "days": 86400.0,
}
TEMP = {"c": "c", "celsius": "c", "f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k",
        "°c": "c", "°f": "f"}


def convert(value, src, dst):
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError("некорректное число")
    with localcontext() as context:
        context.prec = max(28, len(value.as_tuple().digits) + 20)
        return _convert_decimal(value, src.lower(), dst.lower())


def _convert_decimal(value, s, d):
    for units in (LENGTH, MASS, TIME):
        if s in units and d in units:
            return value * Decimal(str(units[s])) / Decimal(str(units[d]))
    if s in TEMP and d in TEMP:
        if TEMP[s] == "k" and value < 0:
            raise ValueError("отрицательная температура в кельвинах")
        if TEMP[s] == "c" and value < Decimal("-273.15"):
            raise ValueError("температура ниже абсолютного нуля")
        if TEMP[s] == "f" and value < Decimal("-459.67"):
            raise ValueError("температура ниже абсолютного нуля")
        if TEMP[s] == TEMP[d]:
            return value
        c = value
        if TEMP[s] == "f":
            c = (value - 32) * 5 / 9
        elif TEMP[s] == "k":
            c = value - Decimal("273.15")
        if TEMP[d] == "c":
            return c
        if TEMP[d] == "f":
            return c * 9 / 5 + 32
        if TEMP[d] == "k":
            return c + Decimal("273.15")
    raise ValueError("несовместимые единицы")


def format_conversion(value):
    if not value:
        return "0"
    exponent = value.adjusted()
    rounded = value.quantize(Decimal(f"1e{exponent - 5}"), rounding=ROUND_HALF_UP)
    if exponent >= 15 or exponent < -6:
        return format(rounded.normalize(), "e")
    result = format(rounded, "f")
    return result.rstrip("0").rstrip(".") if "." in result else result
