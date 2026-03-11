from flask import Flask, render_template, request, redirect, session, jsonify
import secrets
import string
import os
import random
import datetime

import joblib
import pandas as pd
import numpy as np
import shap
import matplotlib.pyplot as plt
from flask import send_file

# Supabase
from supabase import create_client, Client
from dotenv import load_dotenv

# ─── Load environment variables ───────────────────────────────────────────────
load_dotenv()

SUPABASE_URL: str = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY: str = os.environ.get("SUPABASE_KEY", "")  # use the service-role key
FLASK_SECRET: str = os.environ.get("FLASK_SECRET_KEY", "change-me-in-production")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError(
        "Missing SUPABASE_URL or SUPABASE_KEY. "
        "Copy .env.example to .env and fill in your Supabase credentials."
    )

# ─── Supabase client ──────────────────────────────────────────────────────────
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ─── Load ML model ────────────────────────────────────────────────────────────
model = joblib.load("strokepred_model.pkl")
preprocessor = joblib.load("stroke_preprocessor.pkl")

app = Flask(__name__)
app.secret_key = FLASK_SECRET


# ─── Home Route ───────────────────────────────────────────────────────────────
@app.route('/')
def home():
    return send_file('homeOrg.html')

@app.route('/about.html')
def about_page():
    return send_file('about.html')

@app.route('/about_style.css')
def about_style():
    return send_file('about_style.css')

@app.route('/images/<path:filename>')
def serve_images(filename):
    return send_file(f'images/{filename}')


# ─── Helpers ──────────────────────────────────────────────────────────────────
def generate_password(length: int = 8) -> str:
    characters = string.ascii_letters + string.digits
    return ''.join(secrets.choice(characters) for _ in range(length))


def generate_booking_ref() -> str:
    """Generate a unique 8-character alphanumeric booking reference."""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))


def get_doctors():
    """Return all doctors as a list of dicts."""
    response = supabase.table("doctors").select("*").execute()
    return response.data or []


def get_available_slots(doctor_id: int, day_of_week: str, appointment_date: str) -> list:
    """
    Compute available time slots for a doctor on a given day.
    Returns a list of time strings (e.g. ["16:00", "16:20", "16:40"]).
    """
    # Get doctor availability for that day
    avail_resp = (
        supabase.table("doctor_availability")
        .select("*")
        .eq("doctor_id", doctor_id)
        .eq("day_of_week", day_of_week)
        .execute()
    )
    if not avail_resp.data:
        return []

    avail = avail_resp.data[0]
    start = datetime.datetime.strptime(avail["start_time"], "%H:%M:%S")
    end   = datetime.datetime.strptime(avail["end_time"], "%H:%M:%S")
    slot_mins = int(avail["slot_duration_mins"])

    # Generate all possible slots
    all_slots = []
    current = start
    while current < end:
        all_slots.append(current.strftime("%H:%M"))
        current += datetime.timedelta(minutes=slot_mins)

    # Get already-booked slots for that date
    booked_resp = (
        supabase.table("appointments")
        .select("time_slot")
        .eq("doctor_id", doctor_id)
        .eq("appointment_date", appointment_date)
        .neq("status", "Cancelled")
        .execute()
    )
    booked_times = set()
    for b in (booked_resp.data or []):
        # time_slot comes as "HH:MM:SS" from Supabase
        booked_times.add(b["time_slot"][:5])

    available = [s for s in all_slots if s not in booked_times]
    return available


# ─────────────────────────────────────────────────────────────────────────────
#  ADMIN AUTH
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/admin-login', methods=['GET'])
def admin_login():
    return render_template('admin-login.html')


@app.route('/admin-login', methods=['POST'])
def admin_login_post():
    email = request.form['email']
    password = request.form['password']

    response = (
        supabase.table("admin_users")
        .select("*")
        .eq("email", email)
        .eq("password", password)
        .eq("status", "active")
        .execute()
    )

    if response.data:
        session['admin'] = email
        session['admin_id'] = response.data[0]['id']
        session['admin_name'] = response.data[0]['username']
        return redirect('/admin-dashboard')
    else:
        return render_template("admin-login.html", message="Invalid Credentials!")


# ─────────────────────────────────────────────────────────────────────────────
#  ADMIN DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/admin-dashboard')
def admin_dashboard():
    if 'admin' not in session:
        return redirect('/admin-login')

    doctors_resp = supabase.table("doctors").select("id", count="exact").execute()
    total_doctors = doctors_resp.count if doctors_resp.count is not None else len(doctors_resp.data or [])

    patients_resp = supabase.table("patients").select("id", count="exact").execute()
    total_patients = patients_resp.count if patients_resp.count is not None else len(patients_resp.data or [])

    predictions_resp = supabase.table("predictions").select("id", count="exact").execute()
    total_predictions = predictions_resp.count if predictions_resp.count is not None else len(predictions_resp.data or [])

    # High risk cases count
    high_risk_resp = (
        supabase.table("predictions")
        .select("id", count="exact")
        .eq("risk_level", "High Risk")
        .execute()
    )
    high_risk_count = high_risk_resp.count if high_risk_resp.count is not None else len(high_risk_resp.data or [])

    return render_template(
        "admin-dashboard.html",
        total_doctors=total_doctors,
        total_patients=total_patients,
        total_predictions=total_predictions,
        high_risk_count=high_risk_count,
        admin_name=session.get('admin_name', 'Admin')
    )


@app.route('/admin-patients')
def admin_patients():
    if 'admin' not in session:
        return redirect('/admin-login')

    # Fetch patients
    response = supabase.table("patients").select("id, name, email, phone, created_at").execute()
    patients = response.data if response.data else []

    # Enrich with latest prediction
    for p in patients:
        pred_resp = (
            supabase.table("predictions")
            .select("risk_level, created_at")
            .eq("patient_id", p['id'])
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        if pred_resp.data:
            p['last_risk_level'] = pred_resp.data[0]['risk_level']
            p['last_prediction_date'] = pred_resp.data[0]['created_at'][:10]
        else:
            p['last_risk_level'] = None
            p['last_prediction_date'] = None

    return render_template("admin-patients.html", patients=patients)


# ─────────────────────────────────────────────────────────────────────────────
#  SEND RECOMMENDATIONS (Admin)
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/send-recommendations', methods=['GET', 'POST'])
def send_recommendations():
    if 'admin' not in session:
        return redirect('/admin-login')

    message = None

    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        doctor_id  = request.form.get('doctor_id')
        rec_message = request.form.get('message', '')

        try:
            supabase.table("admin_recommendations").insert({
                "admin_id":   session['admin_id'],
                "patient_id": int(patient_id),
                "doctor_id":  int(doctor_id),
                "message":    rec_message
            }).execute()
            message = "Recommendation sent successfully!"
        except Exception as e:
            message = f"Error: {e}"

    # Get all patients with latest prediction
    patients_resp = supabase.table("patients").select("id, name, email").execute()
    patients = patients_resp.data or []

    for p in patients:
        pred_resp = (
            supabase.table("predictions")
            .select("risk_level, probability")
            .eq("patient_id", p['id'])
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        if pred_resp.data:
            p['risk_level'] = pred_resp.data[0]['risk_level']
            p['probability'] = round(pred_resp.data[0]['probability'] * 100, 1)
        else:
            p['risk_level'] = None
            p['probability'] = None

    # Get active doctors
    doctors_resp = supabase.table("doctors").select("id, username, specialization").eq("status", "active").execute()
    doctors = doctors_resp.data or []

    # Existing recommendations
    recs_resp = (
        supabase.table("admin_recommendations")
        .select("*, patients(name), doctors(username)")
        .order("created_at", desc=True)
        .execute()
    )
    recommendations = recs_resp.data or []

    return render_template(
        "send-recommendations.html",
        patients=patients,
        doctors=doctors,
        recommendations=recommendations,
        message=message
    )


# ─────────────────────────────────────────────────────────────────────────────
#  MANAGE ADMINS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/manage-admins', methods=['GET', 'POST'])
def manage_admins():
    if 'admin' not in session:
        return redirect('/admin-login')

    message = None

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'add':
            username = request.form['username']
            email    = request.form['email']
            password = request.form['password']

            # Check duplicate
            existing = supabase.table("admin_users").select("id").eq("email", email).execute()
            if existing.data:
                message = "An admin with this email already exists."
            else:
                # Deactivate current admin
                supabase.table("admin_users").update({"status": "inactive"}).eq("id", session['admin_id']).execute()

                # Insert new admin
                supabase.table("admin_users").insert({
                    "username": username,
                    "email":    email,
                    "password": password,
                    "status":   "active"
                }).execute()

                # Log out current admin
                session.pop('admin', None)
                session.pop('admin_id', None)
                session.pop('admin_name', None)
                return redirect('/admin-login')

        elif action == 'toggle':
            admin_id = int(request.form['admin_id'])
            # Don't deactivate yourself
            if admin_id == session['admin_id']:
                message = "You cannot deactivate your own account."
            else:
                status_resp = supabase.table("admin_users").select("status").eq("id", admin_id).single().execute()
                current_status = status_resp.data['status'] if status_resp.data else 'inactive'
                new_status = "inactive" if current_status == "active" else "active"
                supabase.table("admin_users").update({"status": new_status}).eq("id", admin_id).execute()

    admins_resp = supabase.table("admin_users").select("*").order("created_at").execute()
    admins = admins_resp.data or []

    return render_template("manage-admins.html", admins=admins, message=message, current_admin_id=session['admin_id'])


# ─────────────────────────────────────────────────────────────────────────────
#  DOCTORS MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/doctors')
def doctors():
    if 'admin' not in session:
        return redirect('/admin-login')

    doctors_list = get_doctors()
    return render_template("doctors.html", doctors=doctors_list)


@app.route('/add-doctor', methods=['POST'])
def add_doctor():
    if 'admin' not in session:
        return redirect('/admin-login')

    username       = request.form['username']
    specialization = request.form['specialization'].lower()
    email          = request.form['email']
    phone          = request.form['phone']

    if specialization not in ['cardiology', 'neurology']:
        return render_template(
            "doctors.html",
            doctors=get_doctors(),
            message="Only Cardiology & Neurology Allowed"
        )

    password = generate_password()

    supabase.table("doctors").insert({
        "username":       username,
        "specialization": specialization,
        "email":          email,
        "phone":          phone,
        "password":       password,
        "status":         "active"
    }).execute()

    return render_template(
        "doctors.html",
        doctors=get_doctors(),
        generated_password=password,
        generated_user=username
    )


@app.route('/toggle-doctor/<int:id>')
def toggle_doctor(id):
    if 'admin' not in session:
        return redirect('/admin-login')

    response = (
        supabase.table("doctors")
        .select("status")
        .eq("id", id)
        .single()
        .execute()
    )
    doctor = response.data

    if not doctor:
        return redirect('/doctors')

    new_status = "inactive" if doctor['status'] == "active" else "active"
    supabase.table("doctors").update({"status": new_status}).eq("id", id).execute()

    return redirect('/doctors')


# ─────────────────────────────────────────────────────────────────────────────
#  DOCTOR LOGIN
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/doctor-login', methods=['GET'])
def doctor_login():
    return render_template("doctor-login.html")


@app.route('/doctor-login', methods=['POST'])
def doctor_login_post():
    email          = request.form['email']
    password       = request.form['password']
    specialization = request.form['specialization'].lower()

    if specialization not in ['cardiology', 'neurology']:
        return render_template(
            "doctor-login.html",
            message="Access Denied – Unauthorized Department"
        )

    response = (
        supabase.table("doctors")
        .select("*")
        .eq("email", email)
        .eq("password", password)
        .eq("status", "active")
        .eq("specialization", specialization)
        .execute()
    )

    if response.data:
        doctor = response.data[0]
        session['doctor']         = doctor['email']
        session['doctor_name']    = doctor['username']
        session['doctor_id']      = doctor['id']
        session['doctor_spec']    = doctor['specialization']
        return redirect('/doctor-dashboard')
    else:
        return render_template(
            "doctor-login.html",
            message="Invalid Email or Password"
        )


# ─────────────────────────────────────────────────────────────────────────────
#  DOCTOR DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/doctor-dashboard')
def doctor_dashboard():
    if 'doctor' not in session:
        return redirect('/doctor-login')

    doctor_id   = session.get('doctor_id')
    doctor_name = session.get('doctor_name', '')
    doctor_spec = session.get('doctor_spec', '')

    # Fetch this doctor's availability
    avail_resp = (
        supabase.table("doctor_availability")
        .select("*")
        .eq("doctor_id", doctor_id)
        .execute()
    )
    availability = avail_resp.data or []
    # Convert to a dict keyed by day for easy template access
    avail_dict = {a['day_of_week']: a for a in availability}

    # Fetch patients via appointments
    apt_resp = (
        supabase.table("appointments")
        .select("patient_id")
        .eq("doctor_id", doctor_id)
        .neq("status", "Cancelled")
        .execute()
    )
    patient_ids = list({a['patient_id'] for a in (apt_resp.data or [])})

    my_patients = []
    high_risk_count = 0

    for pid in patient_ids:
        pt_resp = supabase.table("patients").select("id, name, email, phone").eq("id", pid).single().execute()
        pt = pt_resp.data
        if not pt:
            continue

        pred_resp = (
            supabase.table("predictions")
            .select("risk_level, probability, created_at")
            .eq("patient_id", pid)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        latest_pred = pred_resp.data[0] if pred_resp.data else None
        risk_level  = latest_pred['risk_level'] if latest_pred else 'No Prediction'
        probability = round(latest_pred['probability'] * 100, 1) if latest_pred else None

        if risk_level == 'High Risk':
            high_risk_count += 1

        my_patients.append({
            'id':          pt['id'],
            'name':        pt['name'],
            'email':       pt['email'],
            'phone':       pt.get('phone') or '-',
            'risk_level':  risk_level,
            'probability': probability
        })

    return render_template(
        "doctor-dashboard.html",
        doctor_name=doctor_name,
        doctor_id=doctor_id,
        doctor_spec=doctor_spec.capitalize(),
        patients=my_patients,
        patient_count=len(my_patients),
        high_risk_count=high_risk_count,
        avail_dict=avail_dict,
        days_of_week=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    )


@app.route('/set-availability', methods=['POST'])
def set_availability():
    if 'doctor' not in session:
        return redirect('/doctor-login')

    doctor_id      = session['doctor_id']
    days_selected  = request.form.getlist('days')
    start_time     = request.form.get('start_time')
    end_time       = request.form.get('end_time')
    slot_duration  = int(request.form.get('slot_duration', 20))

    # Delete existing availability for this doctor
    supabase.table("doctor_availability").delete().eq("doctor_id", doctor_id).execute()

    # Insert new availability rows
    for day in days_selected:
        supabase.table("doctor_availability").insert({
            "doctor_id":           doctor_id,
            "day_of_week":         day,
            "start_time":          start_time,
            "end_time":            end_time,
            "slot_duration_mins":  slot_duration
        }).execute()

    return redirect('/doctor-dashboard')


# ─────────────────────────────────────────────────────────────────────────────
#  DOCTOR — PATIENT REPORT & PRESCRIPTIONS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/patient-report/<int:patient_id>')
def patient_report(patient_id):
    if 'doctor' not in session:
        return redirect('/doctor-login')

    # Get patient info
    pt_resp = supabase.table("patients").select("id, name, email, phone").eq("id", patient_id).single().execute()
    patient = pt_resp.data
    if not patient:
        return redirect('/doctor-dashboard')

    # Get latest prediction (full details)
    pred_resp = (
        supabase.table("predictions")
        .select("*")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    prediction = pred_resp.data[0] if pred_resp.data else None

    if prediction and prediction.get('probability') is not None:
        prediction['probability_pct'] = round(prediction['probability'] * 100, 1)

    # All predictions (history)
    all_preds_resp = (
        supabase.table("predictions")
        .select("risk_level, probability, created_at")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .execute()
    )
    prediction_history = []
    for p in (all_preds_resp.data or []):
        prediction_history.append({
            'risk_level':   p['risk_level'],
            'probability':  round(p['probability'] * 100, 1),
            'date':         p['created_at'][:10]
        })

    # Prescriptions
    rx_resp = (
        supabase.table("prescriptions")
        .select("*")
        .eq("patient_id", patient_id)
        .eq("doctor_id", session['doctor_id'])
        .order("created_at", desc=True)
        .execute()
    )
    prescriptions = rx_resp.data or []

    return render_template(
        "patient-report.html",
        patient=patient,
        prediction=prediction,
        prediction_history=prediction_history,
        prescriptions=prescriptions
    )


@app.route('/add-prescription', methods=['POST'])
def add_prescription():
    if 'doctor' not in session:
        return redirect('/doctor-login')

    patient_id = int(request.form['patient_id'])
    notes      = request.form['notes']

    supabase.table("prescriptions").insert({
        "doctor_id":  session['doctor_id'],
        "patient_id": patient_id,
        "notes":      notes
    }).execute()

    return redirect(f'/patient-report/{patient_id}')


# ─────────────────────────────────────────────────────────────────────────────
#  PATIENT AUTHENTICATION
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/patient-register', methods=['GET', 'POST'])
def patient_register():
    if request.method == 'POST':
        name     = request.form.get('name')
        email    = request.form.get('email')
        phone    = request.form.get('phone')
        password = request.form.get('password')

        try:
            existing = supabase.table("patients").select("id").eq("email", email).execute()
            if existing.data:
                return render_template("patient-register.html", message="Email already registered. Please login.")

            response = supabase.table("patients").insert({
                "name":     name,
                "email":    email,
                "phone":    phone,
                "password": password
            }).execute()

            if response.data:
                session['patient_id']   = response.data[0]['id']
                session['patient_name'] = name
                return redirect('/patient-dashboard')
            else:
                return render_template("patient-register.html", message="Registration failed. Try again.")
        except Exception as e:
            print(f"Registration error: {e}")
            return render_template("patient-register.html", message=f"Database error: {e}")

    return render_template('patient-register.html')


@app.route('/patient-login', methods=['GET', 'POST'])
def patient_login():
    if request.method == 'POST':
        email    = request.form.get('email')
        password = request.form.get('password')

        try:
            response = (
                supabase.table("patients")
                .select("*")
                .eq("email", email)
                .eq("password", password)
                .execute()
            )

            if response.data:
                session['patient_id']   = response.data[0]['id']
                session['patient_name'] = response.data[0]['name']
                return redirect('/patient-dashboard')
            else:
                return render_template("patient-login.html", message="Invalid Email or Password. Register first if you don't have an account.")
        except Exception as e:
            print(f"Login error: {e}")
            return render_template("patient-login.html", message=f"Database error: {e}")

    return render_template("patient-login.html")


# ─────────────────────────────────────────────────────────────────────────────
#  PATIENT DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/patient-dashboard')
def patient_dashboard():
    if 'patient_id' not in session:
        return redirect('/patient-login')

    patient_id = session['patient_id']

    # Get latest prediction
    pred_resp = (
        supabase.table("predictions")
        .select("risk_level, probability, created_at, age, hypertension, heart_disease, smoking_status, bmi, hba1c, ldl, systolic_bp, family_history, stress_level, physical_activity")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    latest_prediction = pred_resp.data[0] if pred_resp.data else None

    # Build top risk factors if prediction exists
    top_risk_factors = []
    if latest_prediction:
        p = latest_prediction
        prob_pct = round(p['probability'] * 100, 1)

        if p.get('hypertension') == 1:
            top_risk_factors.append("Hypertension")
        if p.get('heart_disease') == 1:
            top_risk_factors.append("Heart Disease")
        if p.get('hba1c') and p['hba1c'] > 6.5:
            top_risk_factors.append("High HbA1c")
        if p.get('ldl') and p['ldl'] > 130:
            top_risk_factors.append("High LDL Cholesterol")
        if p.get('smoking_status') == 'smokes':
            top_risk_factors.append("Active Smoker")
        if p.get('bmi') and p['bmi'] > 30:
            top_risk_factors.append("Obesity")
        if p.get('systolic_bp') and p['systolic_bp'] > 140:
            top_risk_factors.append("High Blood Pressure")
        if p.get('family_history'):
            top_risk_factors.append("Family History of Stroke")
        if p.get('stress_level') == 'High':
            top_risk_factors.append("High Stress Level")
        if p.get('physical_activity') == 'Low':
            top_risk_factors.append("Low Physical Activity")

        top_risk_factors = top_risk_factors[:3]
        latest_prediction['probability_pct'] = prob_pct
        latest_prediction['date'] = p['created_at'][:10]

    # Admin recommendations for this patient
    rec_resp = (
        supabase.table("admin_recommendations")
        .select("*, doctors(id, username, specialization)")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .execute()
    )
    recommendations = rec_resp.data or []

    # Upcoming appointments
    today = datetime.date.today().isoformat()
    upcoming_resp = (
        supabase.table("appointments")
        .select("*, doctors(username, specialization)")
        .eq("patient_id", patient_id)
        .eq("status", "Confirmed")
        .gte("appointment_date", today)
        .order("appointment_date")
        .execute()
    )
    upcoming_appointments = upcoming_resp.data or []

    # Past appointments
    past_resp = (
        supabase.table("appointments")
        .select("*, doctors(username, specialization)")
        .eq("patient_id", patient_id)
        .lt("appointment_date", today)
        .order("appointment_date", desc=True)
        .execute()
    )
    past_appointments = past_resp.data or []

    return render_template(
        "patient-dashboard.html",
        patient_name=session.get('patient_name', 'Patient'),
        latest_prediction=latest_prediction,
        top_risk_factors=top_risk_factors,
        recommendations=recommendations,
        upcoming_appointments=upcoming_appointments,
        past_appointments=past_appointments
    )


# ─────────────────────────────────────────────────────────────────────────────
#  DOCTOR BOOKING
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/book-doctor')
def book_doctor():
    if 'patient_id' not in session:
        return redirect('/patient-login')

    patient_id = session['patient_id']

    # Check prediction exists
    pred_resp = (
        supabase.table("predictions")
        .select("id")
        .eq("patient_id", patient_id)
        .limit(1)
        .execute()
    )
    if not pred_resp.data:
        return redirect('/patient-dashboard')

    # Get all active doctors
    doc_resp = supabase.table("doctors").select("*").eq("status", "active").execute()
    doctors_list = doc_resp.data or []

    # Get availability for each doctor
    for doc in doctors_list:
        avail_resp = (
            supabase.table("doctor_availability")
            .select("day_of_week, start_time, end_time, slot_duration_mins")
            .eq("doctor_id", doc['id'])
            .execute()
        )
        doc['availability'] = avail_resp.data or []
        doc['available_days'] = [a['day_of_week'] for a in doc['availability']]

    # Get admin recommendations for this patient
    rec_resp = (
        supabase.table("admin_recommendations")
        .select("doctor_id")
        .eq("patient_id", patient_id)
        .execute()
    )
    recommended_doctor_ids = {r['doctor_id'] for r in (rec_resp.data or [])}

    # Tag recommended doctors
    for doc in doctors_list:
        doc['is_recommended'] = doc['id'] in recommended_doctor_ids

    # Sort: recommended first
    doctors_list.sort(key=lambda d: (not d['is_recommended']))

    return render_template(
        "book-doctor.html",
        doctors=doctors_list,
        patient_name=session.get('patient_name', 'Patient')
    )


@app.route('/get-slots')
def get_slots():
    """AJAX endpoint to fetch available slots for a doctor on a given date."""
    if 'patient_id' not in session:
        return jsonify({'slots': [], 'error': 'Not logged in'})

    doctor_id = request.args.get('doctor_id', type=int)
    date_str  = request.args.get('date', '')

    if not doctor_id or not date_str:
        return jsonify({'slots': []})

    try:
        date_obj    = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
        day_of_week = date_obj.strftime("%A")  # e.g. "Monday"
        slots       = get_available_slots(doctor_id, day_of_week, date_str)
        return jsonify({'slots': slots, 'day': day_of_week})
    except Exception as e:
        return jsonify({'slots': [], 'error': str(e)})


@app.route('/book-appointment', methods=['POST'])
def book_appointment():
    if 'patient_id' not in session:
        return redirect('/patient-login')

    doctor_id   = int(request.form['doctor_id'])
    date_str    = request.form['date']
    time_slot   = request.form['time_slot']

    # Verify slot is still available
    date_obj    = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
    day_of_week = date_obj.strftime("%A")
    available   = get_available_slots(doctor_id, day_of_week, date_str)

    if time_slot not in available:
        return redirect('/book-doctor')

    # Generate unique booking reference
    while True:
        ref = generate_booking_ref()
        check = supabase.table("appointments").select("id").eq("booking_ref", ref).execute()
        if not check.data:
            break

    supabase.table("appointments").insert({
        "patient_id":       session['patient_id'],
        "doctor_id":        doctor_id,
        "appointment_date": date_str,
        "time_slot":        time_slot,
        "status":           "Confirmed",
        "booking_ref":      ref
    }).execute()

    return redirect(f'/appointment-confirm/{ref}')


@app.route('/appointment-confirm/<ref>')
def appointment_confirm(ref):
    if 'patient_id' not in session:
        return redirect('/patient-login')

    apt_resp = (
        supabase.table("appointments")
        .select("*, doctors(username, specialization)")
        .eq("booking_ref", ref)
        .single()
        .execute()
    )
    if not apt_resp.data:
        return redirect('/patient-dashboard')

    apt = apt_resp.data
    # Format time nicely
    time_raw = apt.get('time_slot', '')
    try:
        time_fmt = datetime.datetime.strptime(time_raw[:5], "%H:%M").strftime("%I:%M %p")
    except:
        time_fmt = time_raw

    return render_template(
        "appointment-confirm.html",
        appointment=apt,
        time_fmt=time_fmt,
        patient_name=session.get('patient_name', 'Patient')
    )


# ─────────────────────────────────────────────────────────────────────────────
#  MY APPOINTMENTS (Patient)
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/my-appointments')
def my_appointments():
    if 'patient_id' not in session:
        return redirect('/patient-login')

    patient_id = session['patient_id']
    today      = datetime.date.today().isoformat()

    all_resp = (
        supabase.table("appointments")
        .select("*, doctors(username, specialization)")
        .eq("patient_id", patient_id)
        .order("appointment_date", desc=True)
        .execute()
    )
    all_apts = all_resp.data or []

    upcoming = []
    past     = []
    for a in all_apts:
        raw_time = a.get('time_slot', '')
        try:
            a['time_fmt'] = datetime.datetime.strptime(raw_time[:5], "%H:%M").strftime("%I:%M %p")
        except:
            a['time_fmt'] = raw_time

        if a['appointment_date'] >= today and a['status'] != 'Cancelled':
            upcoming.append(a)
        else:
            past.append(a)

    return render_template(
        "my-appointments.html",
        upcoming=upcoming,
        past=past,
        patient_name=session.get('patient_name', 'Patient')
    )


@app.route('/cancel-appointment/<int:apt_id>', methods=['POST'])
def cancel_appointment(apt_id):
    if 'patient_id' not in session:
        return redirect('/patient-login')

    # Verify this appointment belongs to this patient
    check = (
        supabase.table("appointments")
        .select("id, patient_id")
        .eq("id", apt_id)
        .eq("patient_id", session['patient_id'])
        .execute()
    )
    if check.data:
        supabase.table("appointments").update({"status": "Cancelled"}).eq("id", apt_id).execute()

    return redirect('/my-appointments')


# ─────────────────────────────────────────────────────────────────────────────
#  STROKE PREDICTION
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/predict-stroke', methods=['GET', 'POST'])
def predict_stroke():
    if 'patient_id' not in session:
        return redirect('/patient-login')

    if request.method == 'POST':
        try:
            # ---------- BASIC ----------
            age            = int(request.form['age'])
            gender         = request.form['gender']
            ever_married   = request.form['ever_married']
            residence      = request.form['Residence_type']
            work_type      = request.form['work_type']
            smoking_status = request.form['smoking_status']

            # ---------- MEDICAL ----------
            hypertension  = int(request.form['hypertension'])
            heart_disease = int(request.form['heart_disease'])
            family_history = int(request.form['family_history'])

            # ---------- BODY ----------
            height = float(request.form['height'])
            weight = float(request.form['weight'])
            bmi    = round(weight / ((height / 100) ** 2), 1)

            # ---------- BLOOD PRESSURE ----------
            systolic  = float(request.form['Systolic_BP'])
            diastolic = float(request.form['Diastolic_BP'])

            # ---------- BLOOD SUGAR ----------
            avg_glucose     = float(request.form['avg_glucose_level'])
            fasting_glucose = float(request.form['Fasting_Blood_Glucose'])
            hba1c           = float(request.form['HbA1c'])

            # ---------- LIPID PROFILE ----------
            ldl             = float(request.form['LDL'])
            hdl             = float(request.form['HDL'])
            triglycerides   = float(request.form['Triglycerides'])
            total_cholesterol = ldl + hdl + (triglycerides / 5)

            # ---------- STRESS DERIVATION ----------
            stress_score = 0
            if request.form['stress_q1'] == "yes": stress_score += 1
            if request.form['stress_q2'] == "yes": stress_score += 1
            if request.form['stress_q3'] == "yes": stress_score += 1

            if stress_score == 0:
                stress_level = "Low"
            elif stress_score == 1:
                stress_level = "Moderate"
            else:
                stress_level = "High"

            # ---------- PHYSICAL ACTIVITY DERIVATION ----------
            activity_score = 0
            if request.form['pa_q1'] == "yes": activity_score += 1
            if request.form['pa_q2'] == "yes": activity_score += 1
            if request.form['pa_q3'] == "no":  activity_score += 1
            if request.form['pa_q4'] == "yes": activity_score += 1

            if activity_score >= 3:
                physical_activity = "High"
            elif activity_score == 2:
                physical_activity = "Moderate"
            else:
                physical_activity = "Low"

            # ── Build DataFrame ──────────────────────────────────────────────────
            input_data = pd.DataFrame([{
                "gender":            gender,
                "age":               age,
                "hypertension":      hypertension,
                "heart_disease":     heart_disease,
                "ever_married":      ever_married,
                "work_type":         work_type,
                "Residence_type":    residence,
                "avg_glucose_level": avg_glucose,
                "bmi":               bmi,
                "smoking_status":    smoking_status,
                "Systolic_BP":       systolic,
                "Diastolic_BP":      diastolic,
                "Fasting_Blood_Glucose": fasting_glucose,
                "HbA1c":             hba1c,
                "LDL":               ldl,
                "HDL":               hdl,
                "Triglycerides":     triglycerides,
                "family_history":    family_history,
                "stress_level":      stress_level,
                "physical_activity": physical_activity,
                "Total_Cholestrol":  total_cholesterol
            }])

            # ── Preprocess & Predict ─────────────────────────────────────────────
            processed_input    = preprocessor.transform(input_data)
            prediction         = model.predict(processed_input)[0]
            probability        = model.predict_proba(processed_input)[0][1]
            probability_percent = round(probability * 100, 2)
            risk_label         = "High Risk" if probability >= 0.5 else "Low Risk"

            # ── Determine risk factors ──────────────────────────────────────────
            risk_factors = []
            if age > 55:
                risk_factors.append({"factor": f"Age ({age} years)", "impact": "High"})
            elif age > 45:
                risk_factors.append({"factor": f"Age ({age} years)", "impact": "Medium"})
            if hypertension == 1:
                risk_factors.append({"factor": "Hypertension", "impact": "High"})
            if heart_disease == 1:
                risk_factors.append({"factor": "Heart Disease", "impact": "High"})
            if hba1c > 6.5:
                risk_factors.append({"factor": f"High HbA1c ({hba1c})", "impact": "High"})
            elif hba1c > 5.7:
                risk_factors.append({"factor": f"Elevated HbA1c ({hba1c})", "impact": "Medium"})
            if ldl > 130:
                risk_factors.append({"factor": f"High LDL Cholesterol ({ldl})", "impact": "High"})
            if hdl < 40:
                risk_factors.append({"factor": f"Low HDL Cholesterol ({hdl})", "impact": "Medium"})
            if smoking_status == "smokes":
                risk_factors.append({"factor": "Active Smoker", "impact": "High"})
            elif smoking_status == "former":
                risk_factors.append({"factor": "Former Smoker", "impact": "Medium"})
            if bmi > 30:
                risk_factors.append({"factor": f"Obesity (BMI {bmi})", "impact": "High"})
            elif bmi > 25:
                risk_factors.append({"factor": f"Overweight (BMI {bmi})", "impact": "Medium"})
            if stress_level == "High":
                risk_factors.append({"factor": "High Stress Level", "impact": "Medium"})
            if physical_activity == "Low":
                risk_factors.append({"factor": "Low Physical Activity", "impact": "Medium"})
            if family_history == 1:
                risk_factors.append({"factor": "Family History of Stroke", "impact": "High"})
            if systolic > 140:
                risk_factors.append({"factor": f"High Systolic BP ({systolic})", "impact": "High"})
            if avg_glucose > 200:
                risk_factors.append({"factor": f"High Glucose ({avg_glucose})", "impact": "High"})

            # ── Generate recommendations ───────────────────────────────────────
            if risk_label == "High Risk":
                recommendations = [
                    "Consult a neurologist or cardiologist immediately.",
                    "Monitor blood pressure daily and maintain a log.",
                    "Strictly control blood glucose levels.",
                    "Reduce salt and sugar intake in your diet.",
                    "Exercise for at least 30 minutes daily.",
                    "If smoking, seek professional help to quit.",
                    "Take prescribed medications regularly.",
                    "Schedule a follow-up within 2 weeks."
                ]
            else:
                recommendations = [
                    "Continue maintaining a healthy lifestyle.",
                    "Exercise regularly (aim for 150 min/week).",
                    "Attend periodic health checkups every 6 months.",
                    "Maintain a balanced diet rich in fruits and vegetables.",
                    "Stay hydrated and manage stress levels.",
                    "Monitor blood pressure periodically."
                ]

            # ── Save Prediction to Supabase ──────────────────────────────────────
            try:
                supabase.table("predictions").insert({
                    "patient_id":        session['patient_id'],
                    "age":               age,
                    "gender":            gender,
                    "hypertension":      hypertension,
                    "heart_disease":     heart_disease,
                    "ever_married":      ever_married,
                    "work_type":         work_type,
                    "residence_type":    residence,
                    "smoking_status":    smoking_status,
                    "height":            height,
                    "weight":            weight,
                    "bmi":               bmi,
                    "systolic_bp":       systolic,
                    "diastolic_bp":      diastolic,
                    "fasting_glucose":   fasting_glucose,
                    "hba1c":             hba1c,
                    "ldl":               ldl,
                    "hdl":               hdl,
                    "triglycerides":     triglycerides,
                    "total_cholesterol": float(total_cholesterol),
                    "family_history":    True if family_history == 1 else False,
                    "stress_level":      stress_level,
                    "physical_activity": physical_activity,
                    "probability":       float(probability),
                    "risk_level":        risk_label
                }).execute()
            except Exception as db_err:
                print(f"Warning: Could not save prediction to DB: {db_err}")

            prediction_date = datetime.datetime.now().strftime("%d %B %Y")

            return render_template(
                "prediction-result.html",
                patient_name=session.get('patient_name', 'Patient'),
                patient_id=session.get('patient_id'),
                age=age,
                gender=gender,
                prediction_date=prediction_date,
                prediction=int(prediction),
                probability=probability_percent,
                risk_label=risk_label,
                risk_factors=risk_factors,
                bmi=bmi,
                systolic=systolic,
                diastolic=diastolic,
                hba1c=hba1c,
                ldl=ldl,
                hdl=hdl,
                triglycerides=triglycerides,
                avg_glucose=avg_glucose,
                fasting_glucose=fasting_glucose,
                total_cholesterol=round(total_cholesterol, 1),
                stress_level=stress_level,
                physical_activity=physical_activity,
                recommendations=recommendations
            )

        except Exception as e:
            import traceback
            traceback.print_exc()
            return render_template(
                "predict-stroke.html",
                patient_name=session.get('patient_name'),
                error_message=f"Prediction failed: {e}"
            )

    return render_template("predict-stroke.html", patient_name=session.get('patient_name'))


# ─────────────────────────────────────────────────────────────────────────────
#  LOGOUT ROUTES
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/doctor-logout')
def doctor_logout():
    session.pop('doctor', None)
    session.pop('doctor_name', None)
    session.pop('doctor_id', None)
    session.pop('doctor_spec', None)
    return redirect('/doctor-login')


@app.route('/patient-logout')
def patient_logout():
    session.pop('patient_id', None)
    session.pop('patient_name', None)
    return redirect('/')


@app.route('/logout')
def logout():
    session.pop('admin', None)
    session.pop('admin_id', None)
    session.pop('admin_name', None)
    return redirect('/admin-login')


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True)