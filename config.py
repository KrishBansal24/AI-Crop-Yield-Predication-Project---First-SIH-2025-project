# config.py
import os

# Project root is always this folder
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# Single consistent database file
DB_NAME = os.path.join(PROJECT_ROOT, "prototype_app.db")

# Datasets folder
DATASETS_DIR = os.path.join(PROJECT_ROOT, "datasets")

# Odisha major crops
ODISHA_CROPS = [
    "Rice", "Maize", "Green Gram", "Black Gram", "Arhar (Pigeon Pea)",
    "Groundnut", "Potato", "Banana", "Mango", "Vegetables",
    "Sugarcane", "Coconut"
]

OPENWEATHER_API_KEY = None               # "YOUR_OPENWEATHERMAP_API_KEY"
SENTINEL_CLIENT_ID = None                # "YOUR_CLIENT_ID"
SENTINEL_CLIENT_SECRET = None            # "YOUR_CLIENT_SECRET"

