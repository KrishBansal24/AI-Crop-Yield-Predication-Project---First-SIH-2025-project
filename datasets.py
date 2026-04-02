import sqlite3
import pandas as pd
import os
from datetime import datetime
from config import DB_NAME, DATASETS_DIR

class CropDataset:
    def __init__(self, db_name: str = DB_NAME):
        self.db_name = db_name
        self.datasets_dir = DATASETS_DIR
        self._ensure_datasets_folder()
        self._create_table()

    def _ensure_datasets_folder(self):
        if not os.path.exists(self.datasets_dir):
            os.makedirs(self.datasets_dir)


    def _create_table(self):
        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            cur.execute("""
            CREATE TABLE IF NOT EXISTS crop_datasets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                crop_id INTEGER,
                District TEXT,
                Year INTEGER,
                Month INTEGER,
                Rainfall REAL,
                Fertilizer REAL,
                Temperature REAL,
                Area REAL,
                Production REAL,
                Yield REAL,
                SoilType TEXT,
                IrrigationMethod TEXT,
                FertilizerType TEXT,
                FOREIGN KEY(crop_id) REFERENCES crops(crop_id)
            )
            """)
            conn.commit()

    def scan_and_load_csv_files(self):
        csv_files = [f for f in os.listdir(self.datasets_dir) if f.endswith('.csv')]
        for csv_file in csv_files:
            file_path = os.path.join(self.datasets_dir, csv_file)
            try:
                self.load_from_csv(file_path)
            except Exception as e:
                print(f"Error loading {csv_file}: {e}")

    def load_all_csvs_into_db(self):
        """Force insert all CSVs in datasets folder into crop_datasets."""
        csv_files = [f for f in os.listdir(self.datasets_dir) if f.endswith('.csv')]
        if not csv_files:
            print("⚠️ No CSV files found in datasets folder.")
            return

        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            for csv_file in csv_files:
                file_path = os.path.join(self.datasets_dir, csv_file)
                df = pd.read_csv(file_path)

                mapping = {
                    'rainfall': 'Rainfall', 'temperature': 'Temperature', 'fertilizer': 'Fertilizer',
                    'area': 'Area', 'production': 'Production', 'yield': 'Yield',
                    'district': 'District', 'year': 'Year', 'month': 'Month',
                    'soil_type': 'SoilType', 'irrigation_method': 'IrrigationMethod', 'fertilizer_type': 'FertilizerType',
                    'crop': 'Crop'
                }
                df.columns = [mapping.get(c.lower(), c) for c in df.columns]

                # Compute Yield if missing
                if 'Yield' not in df.columns and 'Production' in df.columns and 'Area' in df.columns:
                    df['Yield'] = df['Production'] / df['Area'].replace(0, 1)

                if 'Crop' not in df.columns:
                    print(f"⚠️ {csv_file} missing 'Crop' column. Skipping.")
                    continue

                for crop_name in df['Crop'].unique():
                    # Ensure crop in crops table
                    cur.execute("SELECT crop_id FROM crops WHERE LOWER(name)=?", (crop_name.lower(),))
                    row = cur.fetchone()
                    if not row:
                        cur.execute("""INSERT INTO crops (name, type, duration, optimal_temp, water_requirement)
                                        VALUES (?, ?, ?, ?, ?)""", (crop_name, 'Unknown', 120, 25, 500))
                        crop_id = cur.lastrowid
                    else:
                        crop_id = row[0]

                    crop_df = df[df['Crop'].str.lower() == crop_name.lower()].copy()
                    crop_df['crop_id'] = crop_id

                    # Drop Crop col before insert
                    if 'Crop' in crop_df.columns:
                        crop_df = crop_df.drop(columns=['Crop'])

                    # Fill defaults
                    crop_df['District'] = crop_df.get('District', 'Unknown')
                    crop_df['Year'] = crop_df.get('Year', datetime.now().year)
                    crop_df['Month'] = crop_df.get('Month', 1)
                    crop_df['SoilType'] = crop_df.get('SoilType', 'Loam')
                    crop_df['IrrigationMethod'] = crop_df.get('IrrigationMethod', 'Manual')

                    # Insert
                    crop_df.to_sql("crop_datasets", conn, if_exists="append", index=False)
                    print(f"✅ Inserted data for {crop_name} from {csv_file}")

            conn.commit()


    def get_crop_data(self, crop_identifier):
        with sqlite3.connect(self.db_name) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            if isinstance(crop_identifier, int):
                cur.execute("SELECT * FROM crop_datasets WHERE crop_id = ?", (crop_identifier,))
            else:
                cur.execute("""
                    SELECT d.* FROM crop_datasets d
                    JOIN crops c ON d.crop_id = c.crop_id
                    WHERE LOWER(c.name) = ?
                """, (crop_identifier.lower(),))
            rows = cur.fetchall()
            if not rows:
                return pd.DataFrame()
            return pd.DataFrame([dict(r) for r in rows])

    def get_dataset(self, crop_name: str):
        """Wrapper for pipeline"""
        df = self.get_crop_data(crop_name)
        if df.empty:
            self.scan_and_load_csv_files()
            df = self.get_crop_data(crop_name)
        return df

    

