from fastmcp import FastMCP
import requests

mcp = FastMCP("Weather")

# ---------------------------------------------------------------------------
# WMO Weather Code → human-readable description
# ---------------------------------------------------------------------------
WEATHER_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "foggy",
    48: "icy fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "slight snow",
    73: "moderate snow",
    75: "heavy snow",
    77: "snow grains",
    80: "light rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    85: "light snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with hail",
    99: "thunderstorm with heavy hail",
}


def _weather_desc(code: int) -> str:
    return WEATHER_CODES.get(code, f"unknown conditions (code {code})")


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _geocode(location: str) -> dict:
    """Resolve a city name to lat/lon using Open-Meteo's free geocoding API.
    Returns a dict with keys: name, country, latitude, longitude.
    Raises ValueError with a clear message if the city is not found.
    """
    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1, "language": "en", "format": "json"},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.ConnectionError:
        raise ConnectionError("Could not reach the geocoding API. Check your internet connection.")
    except requests.exceptions.Timeout:
        raise TimeoutError("The geocoding API timed out. Try again in a moment.")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Geocoding API error: {e}")

    results = data.get("results")
    if not results:
        raise ValueError(f"City not found: '{location}'. Try a different spelling or a nearby major city.")

    r = results[0]
    return {
        "name": r.get("name", location),
        "country": r.get("country", ""),
        "latitude": r["latitude"],
        "longitude": r["longitude"],
    }


def _is_bad_weather(code: int) -> bool:
    """Return True for precipitation or severe conditions."""
    return code in {
        51, 53, 55,
        61, 63, 65,
        71, 73, 75, 77,
        80, 81, 82,
        85, 86,
        95, 96, 99,
    }


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def get_current_weather(location: str) -> str:
    """Get current weather conditions for a city.

    Returns temperature, wind speed, humidity, and a plain-English description
    of conditions. Use this when someone asks what the weather is like right now.

    Args:
        location: City name (e.g. "New York", "London", "Tokyo")
    """
    try:
        geo = _geocode(location)
    except (ValueError, ConnectionError, TimeoutError, RuntimeError) as e:
        return str(e)

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": geo["latitude"],
                "longitude": geo["longitude"],
                "current": "temperature_2m,windspeed_10m,relativehumidity_2m,weathercode",
                "temperature_unit": "fahrenheit",
                "windspeed_unit": "mph",
                "timezone": "auto",
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.ConnectionError:
        return "Could not reach the weather API. Check your internet connection."
    except requests.exceptions.Timeout:
        return "The weather API timed out. Try again in a moment."
    except requests.exceptions.RequestException as e:
        return f"Weather API error: {e}"

    c = data.get("current", {})
    temp = c.get("temperature_2m", "N/A")
    wind = c.get("windspeed_10m", "N/A")
    humidity = c.get("relativehumidity_2m", "N/A")
    code = c.get("weathercode", -1)
    desc = _weather_desc(code)
    city_label = f"{geo['name']}, {geo['country']}" if geo["country"] else geo["name"]

    return (
        f"Current weather in {city_label}:\n"
        f"  Conditions:  {desc.capitalize()}\n"
        f"  Temperature: {temp}°F\n"
        f"  Wind speed:  {wind} mph\n"
        f"  Humidity:    {humidity}%"
    )


@mcp.tool()
def get_forecast(location: str, days: int = 7) -> str:
    """Get a daily weather forecast for a city.

    Returns a day-by-day breakdown of high/low temps, precipitation, wind,
    and conditions for up to 7 days. Use this when someone asks about the
    weather over the next few days or wants to plan ahead.

    Args:
        location: City name (e.g. "Miami", "Paris", "Sydney")
        days: Number of days to forecast (1–7, default 7)
    """
    days = max(1, min(days, 7))

    try:
        geo = _geocode(location)
    except (ValueError, ConnectionError, TimeoutError, RuntimeError) as e:
        return str(e)

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": geo["latitude"],
                "longitude": geo["longitude"],
                "daily": "temperature_2m_max,temperature_2m_min,weathercode,precipitation_sum,windspeed_10m_max",
                "temperature_unit": "fahrenheit",
                "windspeed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "auto",
                "forecast_days": days,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.ConnectionError:
        return "Could not reach the weather API. Check your internet connection."
    except requests.exceptions.Timeout:
        return "The weather API timed out. Try again in a moment."
    except requests.exceptions.RequestException as e:
        return f"Weather API error: {e}"

    daily = data.get("daily", {})
    dates = daily.get("time", [])
    highs = daily.get("temperature_2m_max", [])
    lows = daily.get("temperature_2m_min", [])
    codes = daily.get("weathercode", [])
    precip = daily.get("precipitation_sum", [])
    winds = daily.get("windspeed_10m_max", [])

    city_label = f"{geo['name']}, {geo['country']}" if geo["country"] else geo["name"]
    lines = [f"{days}-day forecast for {city_label}:\n"]

    for i, d in enumerate(dates):
        desc = _weather_desc(codes[i] if i < len(codes) else -1)
        high = highs[i] if i < len(highs) else "N/A"
        low = lows[i] if i < len(lows) else "N/A"
        rain = precip[i] if i < len(precip) else 0
        wind = winds[i] if i < len(winds) else "N/A"
        rain_str = f", {rain:.2f}\" precip" if rain and rain > 0 else ""
        lines.append(
            f"  {d}  |  {desc.capitalize():<22}  |  "
            f"High {high}°F / Low {low}°F  |  Wind {wind} mph{rain_str}"
        )

    return "\n".join(lines)


@mcp.tool()
def check_activity_suitability(location: str, activity: str) -> str:
    """Check whether weather conditions are suitable for an outdoor activity.

    Looks at the next 3 days of forecast and gives a natural-language
    recommendation. Use this when someone asks if it's a good day/week for
    hiking, running, cycling, swimming, or any other outdoor activity.

    Args:
        location: City name (e.g. "Denver", "Seattle")
        activity: Outdoor activity (e.g. "hiking", "running", "cycling",
                  "swimming", "golf", "picnic", "camping")
    """
    try:
        geo = _geocode(location)
    except (ValueError, ConnectionError, TimeoutError, RuntimeError) as e:
        return str(e)

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": geo["latitude"],
                "longitude": geo["longitude"],
                "daily": "temperature_2m_max,temperature_2m_min,weathercode,precipitation_sum,windspeed_10m_max",
                "temperature_unit": "fahrenheit",
                "windspeed_unit": "mph",
                "precipitation_unit": "inch",
                "timezone": "auto",
                "forecast_days": 3,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.ConnectionError:
        return "Could not reach the weather API. Check your internet connection."
    except requests.exceptions.Timeout:
        return "The weather API timed out. Try again in a moment."
    except requests.exceptions.RequestException as e:
        return f"Weather API error: {e}"

    daily = data.get("daily", {})
    dates = daily.get("time", [])
    highs = daily.get("temperature_2m_max", [])
    lows = daily.get("temperature_2m_min", [])
    codes = daily.get("weathercode", [])
    precip = daily.get("precipitation_sum", [])
    winds = daily.get("windspeed_10m_max", [])

    act = activity.lower().strip()
    city_label = f"{geo['name']}, {geo['country']}" if geo["country"] else geo["name"]

    # Activity thresholds
    THRESHOLDS = {
        "hiking":   {"min_temp": 35, "max_temp": 90, "max_wind": 35, "no_bad_weather": True},
        "running":  {"min_temp": 25, "max_temp": 85, "max_wind": 25, "no_bad_weather": True},
        "cycling":  {"min_temp": 40, "max_temp": 95, "max_wind": 20, "no_bad_weather": True},
        "swimming": {"min_temp": 70, "max_temp": 110, "max_wind": 30, "no_bad_weather": True},
        "golf":     {"min_temp": 50, "max_temp": 95, "max_wind": 20, "no_bad_weather": True},
        "picnic":   {"min_temp": 55, "max_temp": 90, "max_wind": 20, "no_bad_weather": True},
        "camping":  {"min_temp": 40, "max_temp": 95, "max_wind": 35, "no_bad_weather": True},
    }

    # Fall back to generic outdoor thresholds for unknown activities
    thresholds = THRESHOLDS.get(act, {"min_temp": 40, "max_temp": 95, "max_wind": 30, "no_bad_weather": True})

    lines = [f"Activity check: {activity.capitalize()} in {city_label}\n"]
    good_days = 0

    for i, d in enumerate(dates):
        code = codes[i] if i < len(codes) else 0
        high = highs[i] if i < len(highs) else 70
        low = lows[i] if i < len(lows) else 50
        wind = winds[i] if i < len(winds) else 0
        rain = precip[i] if i < len(precip) else 0
        desc = _weather_desc(code)

        issues = []
        if thresholds["no_bad_weather"] and _is_bad_weather(code):
            issues.append(f"{desc}")
        if high > thresholds["max_temp"]:
            issues.append(f"too hot ({high}°F)")
        if low < thresholds["min_temp"]:
            issues.append(f"too cold ({low}°F)")
        if wind > thresholds["max_wind"]:
            issues.append(f"too windy ({wind} mph)")

        if issues:
            verdict = f"[NO]  Not ideal — {', '.join(issues)}"
        else:
            verdict = f"[YES] Good conditions ({desc}, {high}°F high, {wind} mph wind)"
            good_days += 1

        lines.append(f"  {d}: {verdict}")

    lines.append("")
    if good_days == 3:
        lines.append(f"Recommendation: Great week for {activity} in {city_label}! All 3 days look good.")
    elif good_days >= 1:
        lines.append(f"Recommendation: Mixed conditions — pick the ✅ day(s) above for {activity}.")
    else:
        lines.append(f"Recommendation: Not a great week for {activity} in {city_label}. Check back later.")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
