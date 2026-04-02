import os
import csv
import random
import sqlite3
from datetime import datetime
from config import DB_NAME, DATASETS_DIR, ODISHA_CROPS
from api_service import APIService
from datasets import CropDataset

# Ensure datasets directory exists
if not os.path.exists(DATASETS_DIR):
    os.makedirs(DATASETS_DIR)

def ensure_crops_table():
    """Insert Odisha crops into DB if not already there."""
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS crops (crop_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE)")
    for crop in ODISHA_CROPS:
        cur.execute("INSERT OR IGNORE INTO crops (name) VALUES (?)", (crop,))
    conn.commit()
    conn.close()
    print("✅ Crops table ready with Odisha crops.")

def generate_csv_for_crop(crop_name, num_rows=100):
    """Generate a synthetic CSV file for a crop if it does not exist."""
    file_path = os.path.join(DATASETS_DIR, f"{crop_name.replace(' ', '_').replace('(', '').replace(')', '').replace('/', '_')}.csv")
    if os.path.exists(file_path):
        print(f"ℹ️ Dataset already exists for {crop_name}")
        return

    with open(file_path, "w", newline="") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow([
            "Crop", "District", "Year", "Month", "Rainfall", "Fertilizer",
            "Temperature", "Area", "Production", "Yield",
            "SoilType", "IrrigationMethod", "FertilizerType"
        ])

        for _ in range(num_rows):
            year = random.randint(2010, 2023)
            month = random.randint(1, 12)
            rainfall = round(random.uniform(50, 300), 2)
            fertilizer = round(random.uniform(50, 200), 2)
            temperature = round(random.uniform(20, 35), 2)
            area = round(random.uniform(1, 10), 2)  # hectares
            yield_val = round(random.uniform(10, 60), 2)  # kg/ha
            production = round(area * yield_val, 2)
            soil_type = random.choice(["Loam", "Clay", "Sandy"])
            irrigation = random.choice(["Manual", "Drip", "Sprinkler", "Flood"])
            fertilizer_type = random.choice(["Urea", "DAP", "NPK", "Organic"])

            writer.writerow([
                crop_name, "SampleDistrict", year, month, rainfall, fertilizer,
                temperature, area, production, yield_val,
                soil_type, irrigation, fertilizer_type
            ])
    print(f"✅ Dataset generated for {crop_name}")

def ensure_default_farmer():
    """Insert a default demo farmer if not exists."""
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS farmers (
            farmer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, phone TEXT, region TEXT,
            username TEXT UNIQUE, password_hash TEXT,
            location_latitude REAL, location_longitude REAL
        )
    """)
    cur.execute("SELECT farmer_id FROM farmers WHERE username='demo'")
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO farmers (name, phone, region, username, password_hash, location_latitude, location_longitude)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, ("Demo Farmer", "9999999999", "DemoRegion", "demo", "demo123", 20.0, 85.0))
        print("✅ Default farmer created (username=demo, password=demo123)")
    conn.commit()
    conn.close()

def ensure_sample_api_inputs(farmer_id=1):
    """Insert/update sample API inputs for the demo farmer."""
    api_service = APIService(DB_NAME)
    api_service.update_api_inputs(farmer_id)
    print(f"✅ Sample API inputs generated for farmer_id={farmer_id}")

def main():
    # Step 1: Ensure crops exist
    ensure_crops_table()

    # Step 2: Generate CSVs
    for crop in ODISHA_CROPS:
        generate_csv_for_crop(crop)

    # Step 3: Ensure demo farmer
    ensure_default_farmer()

    # Step 4: Ensure sample API inputs
    ensure_sample_api_inputs(1)

    # Step 5: Insert CSVs into DB
    dataset = CropDataset()
    dataset.load_all_csvs_into_db()

    print("🎉 Sample data setup complete!")

if __name__ == "__main__":
    main()
