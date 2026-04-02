# backend.py
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "prototype_app.db")

class DBMS:
    def __init__(self, db_name: str = DB_NAME):
        self.db_name = db_name
        self._create_tables()

    def _connect(self):
        return sqlite3.connect(self.db_name)

    def _create_tables(self):
        with self._connect() as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            cur = conn.cursor()

            # Farmers
            cur.execute("""
            CREATE TABLE IF NOT EXISTS farmers (
                farmer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT,
                region TEXT,
                username TEXT UNIQUE,
                password_hash TEXT,
                location_latitude REAL,
                location_longitude REAL
            )
            """)

            # Crops
            cur.execute("""
            CREATE TABLE IF NOT EXISTS crops (
                crop_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                type TEXT,
                duration INTEGER,
                optimal_temp REAL,
                water_requirement REAL,
                optimal_sowing_day INTEGER DEFAULT 120,
                min_fertilizer REAL DEFAULT 50,
                max_fertilizer REAL DEFAULT 200
            )
            """)

            # predictions table (keeps last prediction per run)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER,
                crop_id INTEGER,
                sowing_day INTEGER,
                fertilizer_type TEXT,
                fertilizer_qty REAL,
                irrigation_method TEXT,
                water_qty REAL,
                soil_type TEXT,
                rainfall REAL,
                temperature REAL,
                soil_index REAL,
                ndvi REAL,
                predicted_yield REAL,
                score REAL,
                recommendation TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(farmer_id) REFERENCES farmers(farmer_id),
                FOREIGN KEY(crop_id) REFERENCES crops(crop_id)
            )
            """)

            # optimizations table (links to predictions.id)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS optimizations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prediction_id INTEGER,
                sowing_day_op INTEGER,
                fertilizer_type_op TEXT,
                fertilizer_qty_op REAL,
                irrigation_method_op TEXT,
                water_qty_op REAL,
                optimized_yield REAL,
                score_optimized REAL,
                percentage_improvement REAL,
                recommendation TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(prediction_id) REFERENCES predictions(id)
            )
            """)

            # Prediction history (detailed)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS prediction_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER,
                crop_id INTEGER,
                sowing_day INTEGER,
                fertilizer_type TEXT,
                fertilizer_qty REAL,
                irrigation_method TEXT,
                water_qty REAL,
                soil_type TEXT,
                rainfall REAL,
                temperature REAL,
                soil_index REAL,
                ndvi REAL,
                predicted_yield REAL,
                production_tonnes REAL,
                score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(farmer_id) REFERENCES farmers(farmer_id),
                FOREIGN KEY(crop_id) REFERENCES crops(crop_id)
            )
            """)

            # Optimization history (detailed)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS optimization_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER,
                crop_id INTEGER,
                prediction_history_id INTEGER,
                current_sowing_day INTEGER,
                current_fertilizer_type TEXT,
                current_fertilizer_qty REAL,
                current_irrigation_method TEXT,
                current_water_qty REAL,
                current_soil_type TEXT,
                current_predicted_yield REAL,
                current_production_tonnes REAL,
                current_score REAL,
                optimized_sowing_day INTEGER,
                optimized_fertilizer_type TEXT,
                optimized_fertilizer_qty REAL,
                optimized_irrigation_method TEXT,
                optimized_water_qty REAL,
                optimized_predicted_yield REAL,
                optimized_production_tonnes REAL,
                optimized_score REAL,
                improvement_percentage REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(farmer_id) REFERENCES farmers(farmer_id),
                FOREIGN KEY(crop_id) REFERENCES crops(crop_id)
            )
            """)

            conn.commit()

    # -----------------------------
    # Farmer Authentication
    # -----------------------------
    def register_farmer(self, name, phone, region, username, password,
                       location_latitude=None, location_longitude=None):
        password_hash = generate_password_hash(password)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO farmers (name, phone, region, username, password_hash,
                                     location_latitude, location_longitude)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (name, phone, region, username, password_hash,
                  location_latitude, location_longitude))
            conn.commit()
            return cur.lastrowid

    def verify_farmer(self, username, password):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT farmer_id, password_hash FROM farmers WHERE username = ?", (username,))
            row = cur.fetchone()
            if row and row[1] and check_password_hash(row[1], password):
                return row[0]
        return None

    def login_farmer(self, username, password):
        farmer_id = self.verify_farmer(username, password)
        if farmer_id:
            with self._connect() as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()
                cur.execute("""
                    SELECT farmer_id, name, phone, region, username
                    FROM farmers WHERE farmer_id = ?
                """, (farmer_id,))
                row = cur.fetchone()
                if row:
                    return dict(row)
        return None

    def update_location_info(self, farmer_id, location_latitude, location_longitude, region):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("""
                UPDATE farmers
                SET location_latitude = ?, location_longitude = ?, region = ?
                WHERE farmer_id = ?
            """, (location_latitude, location_longitude, region, farmer_id))
            conn.commit()
            return True

    def get_farmer(self, farmer_id):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM farmers WHERE farmer_id = ?", (farmer_id,))
            return cur.fetchone()

    # -----------------------------
    # Crops Helpers
    # -----------------------------
    def add_crop(self, name, type=None, duration=None, optimal_temp=None,
                 water_requirement=None, optimal_sowing_day=120,
                 min_fertilizer=50, max_fertilizer=200):
        with self._connect() as conn:
            cur = conn.cursor()
            # First check if crop already exists
            cur.execute("SELECT crop_id FROM crops WHERE name = ?", (name,))
            existing = cur.fetchone()
            if existing:
                return existing[0]
            
            # Insert new crop
            cur.execute("""INSERT INTO crops
                           (name, type, duration, optimal_temp, water_requirement,
                            optimal_sowing_day, min_fertilizer, max_fertilizer)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (name, type, duration, optimal_temp, water_requirement,
                         optimal_sowing_day, min_fertilizer, max_fertilizer))
            conn.commit()
            return cur.lastrowid

    def get_crop(self, crop_id):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM crops WHERE crop_id = ?", (crop_id,))
            return cur.fetchone()

    # -----------------------------
    # Save / Get Predictions & Optimizations
    # -----------------------------
    def save_prediction(self, farmer_id, crop_id, farmer_inputs, api_inputs, predicted_yield, production_tonnes, score):
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO prediction_history
                (farmer_id, crop_id, sowing_day, fertilizer_type, fertilizer_qty,
                 irrigation_method, water_qty, soil_type, rainfall, temperature,
                 soil_index, ndvi, predicted_yield, production_tonnes, score, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            """, (
                farmer_id, crop_id,
                farmer_inputs.get("sowing_day"),
                farmer_inputs.get("fertilizer_type"),
                farmer_inputs.get("fertilizer_qty"),
                farmer_inputs.get("irrigation_method"),
                farmer_inputs.get("water_qty"),
                farmer_inputs.get("soil_type"),
                api_inputs.get("rainfall"),
                api_inputs.get("temperature"),
                api_inputs.get("soil_index"),
                api_inputs.get("ndvi"),
                predicted_yield,
                production_tonnes,
                score
            ))
            conn.commit()
            return cur.lastrowid

    def save_optimization(self, farmer_id, crop_id, prediction_history_id,
                          current_inputs, api_inputs,
                          current_yield, current_production, current_score,
                          optimized_inputs, optimized_yield, optimized_production, optimized_score,
                          improvement_percent):
        with self._connect() as conn:
            cur = conn.cursor()
            
            # Convert optimized_inputs to proper format if it's a dict
            if isinstance(optimized_inputs, dict):
                opt_sowing_day = optimized_inputs.get("sowing_day", optimized_inputs.get("SowingDay"))
                opt_fertilizer_type = optimized_inputs.get("fertilizer_type", optimized_inputs.get("FertilizerType"))
                opt_fertilizer_qty = optimized_inputs.get("fertilizer_qty", optimized_inputs.get("Fertilizer"))
                opt_irrigation_method = optimized_inputs.get("irrigation_method", optimized_inputs.get("IrrigationMethod"))
                opt_water_qty = optimized_inputs.get("water_qty", optimized_inputs.get("WaterQty"))
            else:
                opt_sowing_day = None
                opt_fertilizer_type = None
                opt_fertilizer_qty = None
                opt_irrigation_method = None
                opt_water_qty = None
            
            cur.execute("""
                INSERT INTO optimization_history
                (farmer_id, crop_id, prediction_history_id,
                 current_sowing_day, current_fertilizer_type, current_fertilizer_qty,
                 current_irrigation_method, current_water_qty, current_soil_type,
                 current_predicted_yield, current_production_tonnes, current_score,
                 optimized_sowing_day, optimized_fertilizer_type, optimized_fertilizer_qty,
                 optimized_irrigation_method, optimized_water_qty,
                 optimized_predicted_yield, optimized_production_tonnes, optimized_score,
                 improvement_percentage, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            """, (
                farmer_id, crop_id, prediction_history_id,
                current_inputs.get("sowing_day"), current_inputs.get("fertilizer_type"), current_inputs.get("fertilizer_qty"),
                current_inputs.get("irrigation_method"), current_inputs.get("water_qty"), current_inputs.get("soil_type"),
                current_yield, current_production, current_score,
                opt_sowing_day, opt_fertilizer_type, opt_fertilizer_qty,
                opt_irrigation_method, opt_water_qty,
                optimized_yield, optimized_production, optimized_score,
                improvement_percent
            ))
            conn.commit()
            return cur.lastrowid

    def get_prediction_history(self, farmer_id, limit=50):
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT ph.*, c.name as crop_name
                FROM prediction_history ph
                JOIN crops c ON ph.crop_id = c.crop_id
                WHERE ph.farmer_id = ?
                ORDER BY ph.created_at DESC
                LIMIT ?
            """, (farmer_id, limit))
            return [dict(row) for row in cur.fetchall()]

    def get_optimization_history(self, farmer_id, limit=50):
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT oh.*, c.name as crop_name
                FROM optimization_history oh
                JOIN crops c ON oh.crop_id = c.crop_id
                WHERE oh.farmer_id = ?
                ORDER BY oh.created_at DESC
                LIMIT ?
            """, (farmer_id, limit))
            return [dict(row) for row in cur.fetchall()]
        
    def get_farmer_coords(self, farmer_id: int):
        """
        Fetch latitude and longitude for a given farmer_id.
        Returns (lat, lon) tuple, or (None, None) if not set.
        """
        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            cur.execute("SELECT location_latitude, location_longitude FROM farmers WHERE farmer_id=?", (farmer_id,))
            row = cur.fetchone()
            if row and row[0] is not None and row[1] is not None:
                return row[0], row[1]
            return None, None