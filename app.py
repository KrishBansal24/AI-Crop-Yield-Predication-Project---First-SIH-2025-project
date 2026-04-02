import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from backend import DBMS
from pipeline import Pipeline
from api_service import run_api_service, APIService
from datetime import datetime
import sqlite3
from geopy.geocoders import Nominatim

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "supersecretkey")

# DB + services
db = DBMS()
api_service = APIService()
pipeline = Pipeline()

# Odisha major crops (simple list for templates)
ODISHA_CROPS = [
    "Rice", "Maize", "Green Gram", "Black Gram", "Arhar (Pigeon Pea)",
    "Groundnut", "Potato", "Banana", "Mango", "Vegetables",
    "Sugarcane", "Coconut"
]

# -----------------------------
# Template context processor
# -----------------------------
@app.context_processor
def inject_globals():
    return {
        'current_year': datetime.now().year,
        'app_name': 'CropYield AI'
    }

# -----------------------------
# Routes
# -----------------------------

DB_NAME = "prototype_app.db" 

@app.route("/")
def index():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # Count farmers
    cur.execute("SELECT COUNT(*) FROM farmers")
    farmers_count = cur.fetchone()[0]

    # Count predictions
    cur.execute("SELECT COUNT(*) FROM prediction_history")
    predictions_count = cur.fetchone()[0]

    crops_count = len(ODISHA_CROPS)

    # Count optimizations
    cur.execute("SELECT COUNT(*) FROM optimization_history")
    optimizations_count = cur.fetchone()[0]

    conn.close()

    stats = {
        "farmers": farmers_count,
        "predictions": predictions_count,
        "crops": crops_count,
        "optimizations": optimizations_count
    }

    return render_template("index.html", is_logged_in=("farmer_id" in session), stats=stats)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        farmer = db.login_farmer(username, password)
        if farmer:
            session["farmer_id"] = farmer["farmer_id"]
            session["farmer_name"] = farmer["name"]
            session["username"] = farmer["username"]
            flash("Login successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        lat = request.form.get("latitude")
        lon = request.form.get("longitude")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        geolocator = Nominatim(user_agent="my_farmer_app")

        location = geolocator.reverse((lat, lon), exactly_one=True)
        addr = location.raw['address']
        district = addr.get('district') or addr.get('county')

        if not district or district == "Unknown":
            district = "Odisha"

        try:
            farmer_id = db.register_farmer(name, phone, district, username, password, lat, lon)

        except Exception as e:
            flash("Registration error: " + str(e), "danger")
            return redirect(url_for("register"))

        # auto-login
        session["farmer_id"] = farmer_id
        session["farmer_name"] = name
        session["username"] = username
        flash("Registration successful – logged in.", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    if "farmer_id" not in session:
        return redirect(url_for("login"))
    farmer_id = session["farmer_id"]
    recent_predictions = db.get_prediction_history(farmer_id, limit=5)
    recent_optimizations = db.get_optimization_history(farmer_id, limit=5)
    return render_template("dashboard.html",
                           recent_predictions=recent_predictions,
                           recent_optimizations=recent_optimizations)

# Prediction route (GET shows form + API data; POST runs prediction)
@app.route("/predict", methods=["GET", "POST"])
def predict():
    if "farmer_id" not in session:
        return redirect(url_for("login"))
    farmer_id = session["farmer_id"]

    if request.method == "POST":
        # Read form data (names match templates)
        crop_name = request.form.get("crop", "").strip()
        try:
            sowing_day = int(request.form.get("sowing_day"))
        except Exception:
            flash("Invalid sowing day.", "danger")
            return redirect(url_for("predict"))

        fertilizer_type = request.form.get("fertilizer_type", "").strip()
        try:
            fertilizer_qty = float(request.form.get("fertilizer_qty"))
        except Exception:
            flash("Invalid fertilizer quantity.", "danger")
            return redirect(url_for("predict"))

        irrigation_method = request.form.get("irrigation_method", "").strip()
        try:
            water_qty = float(request.form.get("water_qty"))
        except Exception:
            flash("Invalid water quantity.", "danger")
            return redirect(url_for("predict"))

        soil_type = request.form.get("soil_type", "").strip()
        try:
            area = float(request.form.get("area", 1.0))
            if area <= 0:
                raise ValueError
        except Exception:
            flash("Invalid area value.", "danger")
            return redirect(url_for("predict"))

        # Basic validation (same ranges used in templates)
        if not (60 <= sowing_day <= 180):
            flash("Sowing day must be 60–180.", "danger")
            return redirect(url_for("predict"))
        if not (50 <= fertilizer_qty <= 200):
            flash("Fertilizer qty must be 50–200 kg/acre.", "danger")
            return redirect(url_for("predict"))
        if not (2000 <= water_qty <= 8000):
            flash("Water qty must be 2000–8000 litres.", "danger")
            return redirect(url_for("predict"))

        farmer_inputs = {
            "sowing_day": sowing_day,
            "fertilizer_type": fertilizer_type,
            "fertilizer_qty": fertilizer_qty,
            "irrigation_method": irrigation_method,
            "water_qty": water_qty,
            "soil_type": soil_type
        }

        latitude, longitude = db.get_farmer_coords(farmer_id)

        # Refresh API inputs (insert/update row) and fetch them
        api_inputs = run_api_service(farmer_id, lat= latitude, lon= longitude)

        # Run pipeline predict (assumes pipeline.predict returns keys below)
        try:
            out = pipeline.predict(crop_name, farmer_inputs, api_inputs, area_ha=area)
        except Exception as e:
            flash("Prediction failed: " + str(e), "danger")
            out = None

        # Save prediction (DB schema: save_prediction expects production_tonnes etc.)
        try:
            if out:
                db.save_prediction(
                    farmer_id,
                    db.add_crop(crop_name),
                    farmer_inputs,
                    api_inputs,
                    out.get("predicted_yield", 0.0),
                    out.get("production_tonnes", 0.0),
                    out.get("score", 0.0)
                )
        except Exception as e:
            print("Warning: could not save prediction:", e)

        return render_template("predict.html",
                               crops=ODISHA_CROPS, api_inputs=api_inputs, result=out)

    # GET: show form prefilled with latest API inputs
    api_inputs = api_service.get_api_inputs(farmer_id)
    return render_template("predict.html",
                           crops=ODISHA_CROPS, api_inputs=api_inputs)

# Optimization route (GET shows form + API data; POST runs optimization)
@app.route("/optimize", methods=["GET", "POST"])
def optimize():
    if "farmer_id" not in session:
        return redirect(url_for("login"))
    farmer_id = session["farmer_id"]

    if request.method == "POST":
        crop_name = request.form.get("crop", "").strip()
        try:
            sowing_day = int(request.form.get("sowing_day"))
        except Exception:
            flash("Invalid sowing day.", "danger")
            return redirect(url_for("optimize"))

        fertilizer_type = request.form.get("fertilizer_type", "").strip()
        try:
            fertilizer_qty = float(request.form.get("fertilizer_qty"))
        except Exception:
            flash("Invalid fertilizer quantity.", "danger")
            return redirect(url_for("optimize"))

        irrigation_method = request.form.get("irrigation_method", "").strip()
        try:
            water_qty = float(request.form.get("water_qty"))
        except Exception:
            flash("Invalid water quantity.", "danger")
            return redirect(url_for("optimize"))

        soil_type = request.form.get("soil_type", "").strip()
        try:
            area = float(request.form.get("area", 1.0))
            if area <= 0:
                raise ValueError
        except Exception:
            flash("Invalid area value.", "danger")
            return redirect(url_for("optimize"))

        # Validation
        if not (60 <= sowing_day <= 180):
            flash("Sowing day must be 60–180.", "danger")
            return redirect(url_for("optimize"))
        if not (50 <= fertilizer_qty <= 200):
            flash("Fertilizer qty must be 50–200 kg/acre.", "danger")
            return redirect(url_for("optimize"))
        if not (2000 <= water_qty <= 8000):
            flash("Water qty must be 2000–8000 litres.", "danger")
            return redirect(url_for("optimize"))

        farmer_inputs = {
            "sowing_day": sowing_day,
            "fertilizer_type": fertilizer_type,
            "fertilizer_qty": fertilizer_qty,
            "irrigation_method": irrigation_method,
            "water_qty": water_qty,
            "soil_type": soil_type
        }

        latitude, longitude = db.get_farmer_coords(farmer_id)
        
        # Refresh API inputs (insert/update row) and fetch them
        api_inputs = run_api_service(farmer_id, lat= latitude, lon= longitude)

        try:
            out = pipeline.optimize(crop_name, farmer_inputs, api_inputs, area_ha=area)
        except Exception as e:
            flash("Optimization failed: " + str(e), "danger")
            out = None

        # Save optimization to DB
        try:
            if out:
                db.save_optimization(
                    farmer_id,
                    db.add_crop(crop_name),
                    None,
                    farmer_inputs,
                    api_inputs,
                    out.get("current_yield", 0.0),
                    out.get("current_production", 0.0),
                    out.get("current_score", 0.0),
                    out.get("optimized_practices", {}),
                    out.get("optimized_yield", 0.0),
                    out.get("optimized_production", 0.0),
                    out.get("optimized_score", 0.0),
                    out.get("improvement_percent", 0.0)
                )
        except Exception as e:
            print("Warning: could not save optimization:", e)

        return render_template("optimize.html",
                               crops=ODISHA_CROPS, api_inputs=api_inputs, result=out)

    # GET
    api_inputs = api_service.get_api_inputs(farmer_id)
    return render_template("optimize.html",
                           crops=ODISHA_CROPS, api_inputs=api_inputs)

# -----------------------------
# History pages (separate)
# -----------------------------
@app.route("/prediction_history")
def prediction_history():
    if "farmer_id" not in session:
        return redirect(url_for("login"))
    farmer_id = session["farmer_id"]
    predictions = db.get_prediction_history(farmer_id, limit=200)
    return render_template("prediction_history.html", predictions=predictions)

@app.route("/optimization_history")
def optimization_history():
    if "farmer_id" not in session:
        return redirect(url_for("login"))
    farmer_id = session["farmer_id"]
    optimizations = db.get_optimization_history(farmer_id, limit=200)
    return render_template("optimization_history.html", optimizations=optimizations)

# -----------------------------
# Error handlers
# -----------------------------
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404

@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500

# -----------------------------
# Run
# -----------------------------
if __name__ == "__main__":
    app.run(debug=True)