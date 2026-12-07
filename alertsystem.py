import os
import sys
import requests
import csv
from pathlib import Path
from flask import jsonify

import sqlite3
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

load_dotenv()

GIS_ALERTS_URL = os.environ.get("GIS_ALERTS_URL", "https://example.com/gis/alerts")

def fetch_gis_alert_data():
    """
    Helper used by tests. Calls requests.get so tests can patch requests.get.
    Returns (data, status_code).

    Behavior expected by tests:
      - requests.exceptions.ConnectionError -> (None, 503)
      - requests.exceptions.Timeout         -> (None, 504)
      - On success: (response.json() or response.text, response.status_code)
      - On other exceptions: (None, 500)
    """
    try:
        resp = requests.get(GIS_ALERTS_URL, timeout=10)
        resp.raise_for_status()
        try:
            data = resp.json()
        except ValueError:
            data = resp.text
        return data, resp.status_code

    except requests.exceptions.ConnectionError:
        return None, 503

    except requests.exceptions.Timeout:
        return None, 504

    except Exception:
        return None, 500
    
from flask import (
    Flask,
    jsonify,
    request,
    send_from_directory
)

from flask_cors import CORS

# =========================================================
# APP CONFIG
# =========================================================

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
# =========================================================
# DISASTER DASHBOARD DATABASE
# =========================================================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATABASE_PATH = os.path.join(BASE_DIR, "disaster_data.db")

def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_db_connection()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            disaster_type TEXT NOT NULL,
            location TEXT NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            resource_name TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            location TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS response_teams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_name TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Available'
        );
    """)

    conn.commit()
    conn.close()


initialize_database()
def add_sample_data():
    conn = get_db_connection()

    try:
        incident_count = conn.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0]

        if incident_count == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            conn.executemany("""
                INSERT INTO incidents
                (disaster_type, location, severity, status, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, [
                ("Flood", "Delhi", "High", "Active", now),
                ("Heatwave", "Noida", "Medium", "Active", now),
                ("Cyclone", "Chennai", "High", "Resolved", now)
            ])

        resource_count = conn.execute(
            "SELECT COUNT(*) FROM resources"
        ).fetchone()[0]

        if resource_count == 0:
            conn.executemany("""
                INSERT INTO resources (resource_name, quantity, location)
                VALUES (?, ?, ?)
            """, [
                ("First Aid Kits", 100, "Delhi"),
                ("Food Packets", 500, "Noida"),
                ("Rescue Boats", 5, "Chennai")
            ])

        team_count = conn.execute(
            "SELECT COUNT(*) FROM response_teams"
        ).fetchone()[0]

        if team_count == 0:
            conn.executemany("""
                INSERT INTO response_teams (team_name, location, status)
                VALUES (?, ?, ?)
            """, [
                ("Delhi Rescue Team", "Delhi", "Available"),
                ("Noida Medical Team", "Noida", "Available"),
                ("Chennai Relief Team", "Chennai", "Busy")
            ])

        conn.commit()

    finally:
        conn.close()


add_sample_data()

@app.route("/api/dashboard", methods=["GET"])
def dashboard_data():
    conn = get_db_connection()

    try:
        active_incidents = conn.execute("""
            SELECT COUNT(*) FROM incidents
            WHERE LOWER(status) = 'active'
        """).fetchone()[0]

        available_resources = conn.execute("""
            SELECT COALESCE(SUM(quantity), 0)
            FROM resources
            WHERE quantity > 0
        """).fetchone()[0]

        available_teams = conn.execute("""
            SELECT COUNT(*) FROM response_teams
            WHERE LOWER(status) = 'available'
        """).fetchone()[0]

        affected_locations = conn.execute("""
            SELECT COUNT(DISTINCT location) FROM incidents
            WHERE LOWER(status) = 'active'
        """).fetchone()[0]

        recent_incidents = conn.execute("""
            SELECT disaster_type, location, severity, status, created_at
            FROM incidents
            ORDER BY id DESC
            LIMIT 5
        """).fetchall()

        return jsonify({
            "success": True,
            "active_incidents": active_incidents,
            "available_resources": available_resources,
            "available_teams": available_teams,
            "affected_locations": affected_locations,
            "recent_incidents": [dict(row) for row in recent_incidents]
        })

    finally:
        conn.close()

@app.route("/api/incidents", methods=["POST"])
def create_incident():
    data = request.get_json(silent=True) or {}

    disaster_type = str(data.get("disaster_type", "")).strip()
    location = str(data.get("location", "")).strip()
    severity = str(data.get("severity", "")).strip()

    if not disaster_type or not location or not severity:
        return jsonify({
            "success": False,
            "message": "Disaster type, location, and severity are required."
        }), 400

    try:
        conn = get_db_connection()
        cursor = conn.execute("""
            INSERT INTO incidents
                (disaster_type, location, severity, status, created_at)
            VALUES (?, ?, ?, 'Active', ?)
        """, (
            disaster_type,
            location,
            severity,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        incident_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Incident saved successfully.",
            "incident_id": incident_id
        }), 201

    except Exception as error:
        print("Save incident error:", error)
        return jsonify({
            "success": False,
            "message": "Could not save the incident."
        }), 500
BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

FRONTEND_DIR = os.path.join(
    BASE_DIR,
    "Frontend"
)
@app.route("/api/resources", methods=["GET"])
def get_resources():
    conn = get_db_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM resources ORDER BY rowid DESC"
        ).fetchall()

        resources = [dict(row) for row in rows]

        return jsonify({
            "success": True,
            "resources": resources
        })
    finally:
        conn.close()

@app.route("/api/resources", methods=["POST"])
def create_resource():
    data = request.get_json(silent=True) or {}

    resource_name = str(data.get("resource_name", "")).strip()
    location = str(data.get("location", "")).strip()

    try:
        quantity = int(data.get("quantity", -1))
    except (ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Quantity must be a whole number."
        }), 400

    if not resource_name or not location or quantity < 0:
        return jsonify({
            "success": False,
            "message": "Enter a resource name, valid quantity, and location."
        }), 400

    conn = get_db_connection()
    try:
        conn.execute(
            """INSERT INTO resources (resource_name, quantity, location)
               VALUES (?, ?, ?)""",
            (resource_name, quantity, location)
        )
        conn.commit()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Resource saved successfully."
    }), 201

@app.route("/api/incidents/<int:incident_id>/status", methods=["PUT"])
def update_incident_status(incident_id):
    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).strip()

    if status not in ["Active", "Resolved"]:
        return jsonify({
            "success": False,
            "message": "Status must be Active or Resolved."
        }), 400

    conn = get_db_connection()
    try:
        cursor = conn.execute(
            "UPDATE incidents SET status = ? WHERE id = ?",
            (status, incident_id)
        )
        conn.commit()

        if cursor.rowcount == 0:
            return jsonify({
                "success": False,
                "message": "Incident not found."
            }), 404
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Incident status updated successfully."
    })
@app.route("/api/historical-temperature", methods=["GET"])
def historical_temperature():
    csv_path = Path(__file__).resolve().parent / "open_meteo_temperature_clean.csv"

    try:
        records = []

        with open(csv_path, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)

            for row in reader:
                if row.get("time") and row.get("temperature_c"):
                    try:
                        records.append({
                            "time": row["time"],
                            "temperature_c": float(row["temperature_c"])
                        })
                    except ValueError:
                        continue

        return jsonify({
            "success": True,
            "location": "Berlin, Germany",
            "records": records
        })

    except FileNotFoundError:
        return jsonify({
            "success": False,
            "message": "Historical temperature dataset not found."
        }), 404
CHATBOT_DIR = os.path.join(BASE_DIR, "AI-chatbot")
if CHATBOT_DIR not in sys.path:
    sys.path.insert(0, CHATBOT_DIR)

from chatbot import handle_chatbot_request

# =========================================================
# FRONTEND ROUTES
# =========================================================

@app.route("/")
def home():
    return send_from_directory(
        FRONTEND_DIR,
        "index.html"
    )


@app.route("/Analysis/<path:filename>")
def analysis_files(filename):
    return send_from_directory(
        os.path.join(FRONTEND_DIR, "Analysis"),
        filename
    )


@app.route("/<path:filename>")
def frontend_files(filename):
    return send_from_directory(
        FRONTEND_DIR,
        filename
    )

# =========================================================
# THRESHOLDS
# =========================================================

FLOOD_RISK_THRESHOLD     = 0.65
HEAT_RISK_THRESHOLD      = 0.75
WILDFIRE_RISK_THRESHOLD  = 0.65
CYCLONE_RISK_THRESHOLD   = 0.60
DROUGHT_RISK_THRESHOLD   = 0.70

# =========================================================
# GET LOCATION COORDINATES (Nominatim / OpenStreetMap)
# =========================================================

def get_coordinates(city, state, country):

    url = "https://nominatim.openstreetmap.org/search"
    headers = {"User-Agent": "ClimateWeatherApp/1.0"}

    # Helper function to make the request
    def fetch_coords(params):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            data = resp.json()
            if data and len(data) > 0:
                location = data[0]
                return {
                    "latitude":  float(location["lat"]),
                    "longitude": float(location["lon"]),
                    "city":      location.get("display_name", city).split(",")[0].strip(),
                    "state":     state,
                    "country":   country
                }
        except Exception as e:
            print(f"Geocoding request failed: {e}")
        return None

    # Attempt 1: Free text search (most robust for Nominatim)
    query_parts = [city]
    if state: query_parts.append(state)
    if country: query_parts.append(country)
    query = ", ".join(query_parts)
    
    print(f"Geocoding attempt 1: q='{query}'")
    loc_data = fetch_coords({"q": query, "format": "json", "limit": 1})
    if loc_data:
        print(f"Successfully geocoded: {loc_data['city']} -> ({loc_data['latitude']}, {loc_data['longitude']})")
        return loc_data

    # Attempt 2: Structured search (city)
    if state:
        print("Attempt 1 failed. Retrying with structured 'city' search...")
        loc_data = fetch_coords({"city": city, "state": state, "country": country, "format": "json", "limit": 1})
        if loc_data:
            return loc_data

    # Attempt 3: Structured search (town)
    if state:
        print("Attempt 2 failed. Retrying with structured 'town' search...")
        loc_data = fetch_coords({"town": city, "state": state, "country": country, "format": "json", "limit": 1})
        if loc_data:
            return loc_data

    # Attempt 4: Fallback (if no state, or if all above failed and we want to try ignoring state)
    if not state:
        fallback_query = f"{city}, {country}"
        print(f"Retrying with fallback query: {fallback_query}")
        loc_data = fetch_coords({"q": fallback_query, "format": "json", "limit": 1})
        if loc_data:
            return loc_data

    print("All geocoding attempts failed. Location not found.")
    return None

# =========================================================
# GIS ALERT DATA (Issue #83: Exception Handling)
# =========================================================

def fetch_gis_alert_data():
    """
    Fetches external GIS climate data streams.
    Implements try-except blocks to prevent backend crashes.
    """
    GIS_API_URL = "https://external-gis-source.com"

    try:
        response = requests.get(GIS_API_URL, timeout=5)
        response.raise_for_status()
        return response.json(), 200

    except requests.exceptions.Timeout:
        return {"error": "External GIS service timed out. Please try again."}, 504

    except (requests.exceptions.RequestException, ValueError):
        return {"error": "External GIS service is unavailable or returned an invalid response."}, 503

# =========================================================
# WEATHER API
# =========================================================

@app.route("/weather", methods=["POST"])
def get_weather_insights():

    try:

        payload = request.get_json() or {}

        city = payload.get("city", "").strip()
        state = payload.get("state", "").strip()
        country = payload.get("country", "").strip()

        if not city or not state or not country:

            return jsonify({
                "success": False,
                "message": "Please fill all fields."
            }), 400

        api_key = os.environ.get("OPENWEATHER_API_KEY")

        if not api_key:
            print("OPENWEATHER_API_KEY missing")

            return jsonify({
                "success": False,
                "message": "Weather service configuration error."
            }), 500

# ----------------------------------------------------
# STEP 1: Convert city → coordinates
# ----------------------------------------------------

        geo_response = requests.get(
            "https://api.openweathermap.org/geo/1.0/direct",
            params={
                "q": f"{city},{state},{country}",
                "limit": 1,
                "appid": api_key
            },
            timeout=15
        )

        geo_response.raise_for_status()

        geo_data = geo_response.json()

        if not geo_data:
            return jsonify({
                "success": False,
                "message": "Location not found."
            }), 404

        lat = geo_data[0]["lat"]
        lon = geo_data[0]["lon"]

        # ----------------------------------------------------
        # STEP 2: Current weather
        # ----------------------------------------------------

        weather_response = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "lat": lat,
                "lon": lon,
                "units": "metric",
                "appid": api_key
            },
            timeout=15
        )

        weather_response.raise_for_status()

        weather_data = weather_response.json()

        temp_val = weather_data["main"]["temp"]
        humid_val = weather_data["main"]["humidity"]

        wind_val = round(
            weather_data["wind"]["speed"] * 3.6,
            1
        )

        rain_val = (
            weather_data.get("rain", {}).get("1h")
            or weather_data.get("rain", {}).get("3h")
            or 0
        )

        # ----------------------------------------------------
        # STEP 3: Forecast
        # ----------------------------------------------------

        forecast_response = requests.get(
            "https://api.openweathermap.org/data/2.5/forecast",
            params={
                "lat": lat,
                "lon": lon,
                "units": "metric",
                "appid": api_key
            },
            timeout=15
        )

        forecast_response.raise_for_status()

        forecast_data = forecast_response.json()

        # ----------------------------------------------------
        # RISK CALCULATIONS
        # ----------------------------------------------------

        flood_risk_metric = round(
            min(
                1.0,
                (
                    rain_val * 0.6 +
                    humid_val * 0.3 +
                    wind_val * 0.1
                ) / 100
            ),
            3
        )

        heat_risk_metric = round(
            min(
                1.0,
                (
                    max(temp_val - 25, 0) * 2 +
                    humid_val * 0.3
                ) / 100
            ),
            3
        )

        wildfire_risk_metric = round(
            min(
                1.0,
                (
                    max(temp_val - 32, 0) * 1.5 +
                    (100 - humid_val) * 0.5 +
                    wind_val * 0.2
                ) / 100
            ),
            3
        )

        cyclone_risk_metric = round(
            min(
                1.0,
                (
                    wind_val * 1.5 +
                    rain_val * 0.5
                ) / 100
            ),
            3
        )

        drought_risk_metric = round(
            min(
                1.0,
                (
                    max(temp_val - 28, 0) +
                    (100 - humid_val)
                ) / 100
            ),
            3
        )

        # ----------------------------------------------------
        # ALERTS
        # ----------------------------------------------------

        calculated_alerts = []

        if flood_risk_metric >= 0.6:
            calculated_alerts.append(
                "⚠ High Flood Risk Detected"
            )

        if heat_risk_metric >= 0.6:
            calculated_alerts.append(
                "🔥 Heatwave Conditions Possible"
            )

        if wildfire_risk_metric >= 0.6:
            calculated_alerts.append(
                "🌲 Elevated Wildfire Risk"
            )

        if cyclone_risk_metric >= 0.6:
            calculated_alerts.append(
                "🌀 Cyclone Risk Detected"
            )

        if drought_risk_metric >= 0.6:
            calculated_alerts.append(
                "☀ Drought Conditions Possible"
            )

        if not calculated_alerts:
            calculated_alerts.append(
                "✅ No major climate threats detected."
            )

        # ----------------------------------------------------
        # FORECAST GENERATION
        # ----------------------------------------------------

        forecast = []

        forecast_items = forecast_data.get("list", [])

        for item in forecast_items[::8][:5]:

            day_temp = item["main"]["temp"]
            day_humidity = item["main"]["humidity"]

            day_rain = (
                item.get("rain", {})
                .get("3h", 0)
            )

            day_wind = round(
                item["wind"]["speed"] * 3.6,
                1
            )

            forecast.append({
                "date": item["dt_txt"],
                "temperature": round(day_temp, 1),
                "humidity": day_humidity,
                "rainfall": round(day_rain, 1),
                "wind_speed": day_wind,
                "risks": {
                    "flood_risk": round(
                        min(
                            1.0,
                            (
                                day_rain * 0.6 +
                                day_humidity * 0.3 +
                                day_wind * 0.1
                            ) / 100
                        ),
                        3
                    ),
                    "heat_risk": round(
                        min(
                            1.0,
                            (
                                max(day_temp - 25, 0) * 2 +
                                day_humidity * 0.3
                            ) / 100
                        ),
                        3
                    ),
                    "wildfire_risk": round(
                        min(
                            1.0,
                            (
                                max(day_temp - 32, 0) * 1.5 +
                                (100 - day_humidity) * 0.5 +
                                day_wind * 0.2
                            ) / 100
                        ),
                        3
                    ),
                    "cyclone_risk": round(
                        min(
                            1.0,
                            (
                                day_wind * 1.5 +
                                day_rain * 0.5
                            ) / 100
                        ),
                        3
                    ),
                    "drought_risk": round(
                        min(
                            1.0,
                            (
                                max(day_temp - 28, 0) +
                                (100 - day_humidity)
                            ) / 100
                        ),
                        3
                    )
                }
            })

        return jsonify({

            "success": True,

            "location": {
                "city": geo_data[0].get("name", city),
                "state": geo_data[0].get("state", state),
                "country": geo_data[0].get("country", country),
                "latitude": lat,
                "longitude": lon
            },

            "weather": {
                "temperature": temp_val,
                "humidity": humid_val,
                "rainfall": rain_val,
                "wind_speed": wind_val
            },

            "risks": {
    "flood_risk": round(flood_risk_metric, 3),
    "flood_risk_confidence": round(flood_risk_metric * 100, 1),
    "flood_risk_level": "HIGH" if flood_risk_metric >= 0.6 else "MEDIUM" if flood_risk_metric >= 0.3 else "LOW",
    "heat_risk": round(heat_risk_metric, 3),
    "heat_risk_confidence": round(heat_risk_metric * 100, 1),
    "heat_risk_level": "HIGH" if heat_risk_metric >= 0.6 else "MEDIUM" if heat_risk_metric >= 0.3 else "LOW",
    "wildfire_risk": round(wildfire_risk_metric, 3),
    "wildfire_risk_confidence": round(wildfire_risk_metric * 100, 1),
    "wildfire_risk_level": "HIGH" if wildfire_risk_metric >= 0.6 else "MEDIUM" if wildfire_risk_metric >= 0.3 else "LOW",
    "cyclone_risk": round(cyclone_risk_metric, 3),
    "cyclone_risk_confidence": round(cyclone_risk_metric * 100, 1),
    "cyclone_risk_level": "HIGH" if cyclone_risk_metric >= 0.6 else "MEDIUM" if cyclone_risk_metric >= 0.3 else "LOW",
    "drought_risk": round(drought_risk_metric, 3),
    "drought_risk_confidence": round(drought_risk_metric * 100, 1),
"drought_risk_level": "HIGH" if drought_risk_metric >= 0.6 else "MEDIUM" if drought_risk_metric >= 0.3 else "LOW",
            },

            "forecast": forecast,

            "alerts": calculated_alerts,
        })

    except Exception as general_err:
        print("Weather Route Error:")
        print(str(general_err))
        return jsonify({"success": False, "message": "Internal server error."}), 500

@app.route("/reverse-geocode", methods=["POST"])
def reverse_geocode():

    try:

        data = request.get_json()

        latitude = data.get("latitude")
        longitude = data.get("longitude")

        if latitude is None or longitude is None:

            return jsonify({
                "success": False,
                "message":
                "Latitude and longitude are required."
            })

        api_key = os.environ.get(
            "OPENWEATHER_API_KEY"
        )

        response = requests.get(
            "https://api.openweathermap.org/geo/1.0/reverse",
            params={
                "lat": latitude,
                "lon": longitude,
                "limit": 1,
                "appid": api_key
            },
            timeout=20
        )

        if response.status_code != 200:

            return jsonify({
                "success": False,
                "message":
                "Reverse geocoding failed."
            })

        result = response.json()

        if not result:

            return jsonify({
                "success": False,
                "message":
                "Location not found."
            })

        location = result[0]

        return jsonify({

            "success": True,

            "city":
            location.get("name", ""),

            "state":
            location.get("state", ""),

            "country":
            location.get("country", "")

        })

    except Exception:

        return jsonify({
            "success": False,
            "message":
            "Reverse geocoding failed."
        })

@app.route("/city-suggestions", methods=["GET"])
def city_suggestions():

    query = request.args.get("q", "").strip()

    if len(query) < 2:
        return jsonify([])

    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": query,
                "format": "json",
                "addressdetails": 1,
                "limit": 5,
                "countrycodes": "in"
            },
            headers={
                "User-Agent": "ClimateShield/1.0"
            },
            timeout=10
        )

        data = response.json()

        suggestions = []

        for item in data:
            address = item.get("address", {})

            if not (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
            ):
                continue

            city_name = (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
            )

            suggestions.append({
                "city": city_name,
                "state": address.get("state", ""),
                "country": address.get("country", "")
            })

        suggestions.sort(
            key=lambda x: (
                not x["city"].lower().startswith(query.lower()),
                x["city"].lower()
            )
        )

        print("Query:", query)
        print("Suggestions:", suggestions)

        return jsonify(suggestions)

    except Exception as e:
        print("City Suggestions Error:", e)
        return jsonify([])
    
# =========================================================
# CHATBOT API
# =========================================================

@app.route("/chatbot", methods=["POST"])
def chatbot():

    try:
        data = request.get_json(silent=True) or {}
        payload, status = handle_chatbot_request(data)
        return jsonify(payload), status

    except Exception:

        return jsonify({
            "success": False,
            "message":
            "Chatbot unavailable."
        })

# =========================================================
# LOCAL RUN
# =========================================================

if __name__ == "__main__":

    port = int(
        os.environ.get(
            "PORT",
            5001
        )
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=True

    )
