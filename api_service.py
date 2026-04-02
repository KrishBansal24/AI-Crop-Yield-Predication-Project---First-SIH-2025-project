# api_service.py
import sqlite3
import random
import requests
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any
from config import OPENWEATHER_API_KEY, SENTINEL_CLIENT_ID, SENTINEL_CLIENT_SECRET

# =========================
# Weather API (OpenWeatherMap)
# =========================
def get_weather_data(lat: float, lon: float, api_key: str) -> Dict[str, Optional[float]]:
    """
    Fetch current temperature and rainfall from OpenWeatherMap One Call API 3.0.
    Returns dict: {"temperature": float|None, "rainfall_daily": float|None}
    """
    try:
        url = "https://api.openweathermap.org/data/3.0/onecall"
        params = {
            "lat": lat,
            "lon": lon,
            "units": "metric",
            "exclude": "minutely,alerts",
            "appid": api_key
        }
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        return {
            "temperature": data.get("current", {}).get("temp"),
            "rainfall_daily": data.get("daily", [{}])[0].get("rain", 0.0)
        }
    except Exception as e:
        print(f"[get_weather_data] warning: {e}")
        return {"temperature": None, "rainfall_daily": None}


# =========================
# Sentinel Hub API (NDVI)
# =========================
def get_access_token(client_id: str, client_secret: str) -> Optional[str]:
    """Get Sentinel Hub OAuth token. Returns token string or None on failure."""
    try:
        url = "https://services.sentinel-hub.com/oauth/token"
        data = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret
        }
        r = requests.post(url, data=data, timeout=15)
        r.raise_for_status()
        return r.json().get("access_token")
    except Exception as e:
        print(f"[get_access_token] warning: {e}")
        return None


def fetch_ndvi(lat: float, lon: float, access_token: str, start_date: str, end_date: str) -> Optional[float]:
    """
    Fetch NDVI numeric value from Sentinel Hub Process API for given date range.
    Returns a single NDVI float or None.
    """
    if not access_token:
        return None
    try:
        url = "https://services.sentinel-hub.com/api/v1/process"
        payload = {
            "input": {
                "bounds": {
                    "geometry": {
                        "type": "Point",
                        "coordinates": [lon, lat]
                    }
                },
                "data": [{
                    "type": "sentinel-2-l2a",
                    "dataFilter": {
                        "timeRange": {
                            "from": f"{start_date}T00:00:00Z",
                            "to": f"{end_date}T23:59:59Z"
                        },
                        "maxCloudCoverage": 20
                    }
                }]
            },
            "output": {
                "width": 1,
                "height": 1,
                "responses": [{
                    "identifier": "default",
                    "format": {"type": "application/json"}
                }]
            },
            "evalscript": """
                //VERSION=3
                function setup() {
                  return {
                    input: ["B04", "B08"],
                    output: { bands: 1 }
                  };
                }
                function evaluatePixel(sample) {
                  let ndvi = (sample.B08 - sample.B04) / (sample.B08 + sample.B04);
                  return [ndvi];
                }
            """
        }
        headers = {"Authorization": f"Bearer {access_token}"}
        r = requests.post(url, json=payload, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()
        # data may have {"default": [ { "bands":[value], "stats":{...} } ] }
        if "default" in data and data["default"]:
            value = data["default"][0].get("bands")
            if isinstance(value, list) and len(value) > 0:
                return float(value[0])
        return None
    except Exception as e:
        print(f"[fetch_ndvi] warning: {e}")
        return None


def get_ndvi_with_fallback(lat: float, lon: float, access_token: str, fallback_days: int = 7) -> Optional[float]:
    """
    Try today's NDVI; if unavailable, fallback to the most recent NDVI in last N days.
    Returns NDVI float or None.
    """
    try:
        today = date.today().isoformat()
        # try today
        ndvi = fetch_ndvi(lat, lon, access_token, today, today)
        if ndvi is not None:
            return ndvi
        # fallback window
        start_date = (date.today() - timedelta(days=fallback_days)).isoformat()
        return fetch_ndvi(lat, lon, access_token, start_date, today)
    except Exception as e:
        print(f"[get_ndvi_with_fallback] warning: {e}")
        return None


# =========================
# Soil Data API (OpenLandMap)
# =========================
def get_soil_data(lat: float, lon: float) -> Optional[float]:
    """
    Fetch soil organic carbon raster from OpenLandMap (returns binary TIFF).
    Currently returns a placeholder soil index (float) and prints a warning if raw fetch fails.
    TODO: parse GeoTIFF with rasterio to extract exact value per coordinate if needed.
    """
    try:
        url = (
            f"https://maps.isric.org/mapserv?map=/map/ocs.map"
            f"&SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage&COVERAGEID=ocd"
            f"&format=image/tiff&subset=lat({lat})&subset=lon({lon})"
        )
        r = requests.get(url, timeout=20)
        if r.status_code == 200 and r.content:
            # Placeholder: return a reasonable default until GeoTIFF parsing is added
            return 0.7
        else:
            print(f"[get_soil_data] warning: status={r.status_code}")
            return None
    except Exception as e:
        print(f"[get_soil_data] warning: {e}")
        return None


# =========================
# API Service (SQLite storage)
# =========================
class APIService:
    def __init__(self, db_name: str = "prototype_app.db"):
        self.db_name = db_name
        self._create_table()

    def _create_table(self) -> None:
        conn = sqlite3.connect(self.db_name)
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS api_inputs (
            farmer_id INTEGER PRIMARY KEY,
            rainfall REAL,
            temperature REAL,
            soil_index REAL,
            ndvi REAL,
            updated_at TEXT
        )
        """)
        conn.commit()
        conn.close()
    
    def update_api_inputs(self, farmer_id: int, lat: Optional[float] = None, lon: Optional[float] = None,
                          ow_api_key: Optional[str] = None, sh_token: Optional[str] = None) -> Dict[str, Any]:
        """
        Update api_inputs for farmer_id.
        If lat/lon and API keys are provided, real API calls are used.
        If not provided or an API call fails, random/sample fallbacks are used so method remains callable
        with the older simple signature: update_api_inputs(farmer_id).
        """
        # Weather
        rainfall = None
        temperature = None
        if lat is not None and lon is not None and ow_api_key:
            weather = get_weather_data(lat, lon, ow_api_key)
            temperature = weather.get("temperature")
            rainfall = weather.get("rainfall_daily")
        else:
            # fallback random (keeps backward compatibility)
            rainfall = round(random.uniform(100, 250), 2)
            temperature = round(random.uniform(22, 32), 2)

        # NDVI
        ndvi = None
        if lat is not None and lon is not None and sh_token:
            ndvi = get_ndvi_with_fallback(lat, lon, sh_token)
        if ndvi is None:
            ndvi = round(random.uniform(0.3, 0.8), 2)

        # Soil index
        soil_index = None
        if lat is not None and lon is not None:
            soil_index = get_soil_data(lat, lon)
        if soil_index is None:
            soil_index = round(random.uniform(0.4, 0.9), 2)

        now = datetime.now().isoformat()

        conn = sqlite3.connect(self.db_name)
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO api_inputs (farmer_id, rainfall, temperature, soil_index, ndvi, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(farmer_id) DO UPDATE SET
            rainfall=excluded.rainfall,
            temperature=excluded.temperature,
            soil_index=excluded.soil_index,
            ndvi=excluded.ndvi,
            updated_at=excluded.updated_at
        """, (
            farmer_id,
            rainfall,
            temperature,
            soil_index,
            ndvi,
            now
        ))
        conn.commit()
        conn.close()

        return {
            "rainfall": rainfall,
            "temperature": temperature,
            "soil_index": soil_index,
            "ndvi": ndvi,
            "updated_at": now
        }

    def get_api_inputs(self, farmer_id: int) -> Dict[str, Any]:
        """
        Return stored API inputs for farmer_id.
        If not present, create new entries via update_api_inputs(farmer_id) using fallback/random values
        to preserve previous behavior.
        """
        conn = sqlite3.connect(self.db_name)
        cur = conn.cursor()
        cur.execute("SELECT rainfall, temperature, soil_index, ndvi, updated_at FROM api_inputs WHERE farmer_id=?", (farmer_id,))
        row = cur.fetchone()
        conn.close()
        if row:
            return {
                "rainfall": row[0],
                "temperature": row[1],
                "soil_index": row[2],
                "ndvi": row[3],
                "updated_at": row[4]
            }
        else:
            # preserve original behaviour: if missing, auto-generate (uses random fallbacks)
            return self.update_api_inputs(farmer_id)

    def generate_sample_api_inputs(self, farmer_id: int = 1) -> Dict[str, Any]:
        sample = {
            "rainfall": 180.0,
            "temperature": 28.0,
            "soil_index": 0.7,
            "ndvi": 0.6,
            "updated_at": datetime.now().isoformat()
        }
        conn = sqlite3.connect(self.db_name)
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO api_inputs (farmer_id, rainfall, temperature, soil_index, ndvi, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(farmer_id) DO UPDATE SET
            rainfall=excluded.rainfall,
            temperature=excluded.temperature,
            soil_index=excluded.soil_index,
            ndvi=excluded.ndvi,
            updated_at=excluded.updated_at
        """, (
            farmer_id,
            sample["rainfall"],
            sample["temperature"],
            sample["soil_index"],
            sample["ndvi"],
            sample["updated_at"]
        ))
        conn.commit()
        conn.close()
        print(f"✅ Sample API inputs generated for farmer_id={farmer_id}")
        return sample


def run_api_service(farmer_id: int,
                    lat: Optional[float] = None,
                    lon: Optional[float] = None,
                    ow_api_key: Optional[str] = OPENWEATHER_API_KEY,
                    sh_client_id: Optional[str] = SENTINEL_CLIENT_ID,
                    sh_client_secret: Optional[str] = SENTINEL_CLIENT_SECRET) -> Dict[str, Any]:
    """
    Main entry function for fetching & storing weather, soil, and NDVI data.
    - If lat, lon, and API keys are provided, fetch real API data.
    - If all three (lat, lon, API keys) are None/missing, fall back to sample data.
    Returns a dictionary with rainfall, temperature, soil_index, and ndvi.
    """
    svc = APIService()

    # If nothing useful provided → generate sample data
    if not lat and not lon and not ow_api_key and not sh_client_id and not sh_client_secret:
        return svc.generate_sample_api_inputs(farmer_id)

    # Otherwise → proceed with normal API flow
    sh_token = None
    if sh_client_id and sh_client_secret:
        sh_token = get_access_token(sh_client_id, sh_client_secret)

    result = svc.update_api_inputs(
        farmer_id,
        lat=lat,
        lon=lon,
        ow_api_key=ow_api_key,
        sh_token=sh_token
    )

    return {
        "rainfall": result.get("rainfall"),
        "temperature": result.get("temperature"),
        "soil_index": result.get("soil_index"),
        "ndvi": result.get("ndvi")
    }

