from flask import Flask, render_template, request, redirect, session
import secrets
import string
import os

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

# ─── Helper ───────────────────────────────────────────────────────────────────
def generate_password(length: int = 8) -> str:
    characters = string.ascii_letters + string.digits
    return ''.join(secrets.choice(characters) for _ in range(length))


def get_doctors():
    """Return all doctors as a list of dicts."""
    response = supabase.table("doctors").select("*").execute()
    return response.data or []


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

    # Fetch counts for statistics
    doctors_resp = supabase.table("doctors").select("id", count="exact").execute()
    total_doctors = doctors_resp.count if doctors_resp.count is not None else len(doctors_resp.data or [])

    patients_resp = supabase.table("patients").select("id", count="exact").execute()
    total_patients = patients_resp.count if patients_resp.count is not None else len(patients_resp.data or [])

    predictions_resp = supabase.table("predictions").select("id", count="exact").execute()
    total_predictions = predictions_resp.count if predictions_resp.count is not None else len(predictions_resp.data or [])

    return render_template(
        "admin-dashboard.html",
        total_doctors=total_doctors,
        total_patients=total_patients,
        total_predictions=total_predictions
    )

@app.route('/admin-patients')
def admin_patients():
    if 'admin' not in session:
        return redirect('/admin-login')

    # Fetch patients and their assigned doctors
    response = supabase.table("patients").select("*, doctors(username)").execute()
    patients = response.data if response.data else []

    return render_template("admin-patients.html", patients=patients)


@app.route('/assign-patients', methods=['GET', 'POST'])
def assign_patients():
    if 'admin' not in session:
        return redirect('/admin-login')

    message = None

    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        doctor_id = request.form.get('doctor_id')

        try:
            supabase.table("patients").update(
                {"assigned_doctor_id": int(doctor_id)}
            ).eq("id", int(patient_id)).execute()
            message = "Patient assigned successfully!"
        except Exception as e:
            message = f"Error assigning patient: {e}"

    # Fetch patients and doctors for the dropdowns
    patients_resp = supabase.table("patients").select("id, name, email, assigned_doctor_id, doctors(username)").execute()
    patients = patients_resp.data if patients_resp.data else []

    doctors_resp = supabase.table("doctors").select("id, username, specialization").eq("status", "active").execute()
    doctors = doctors_resp.data if doctors_resp.data else []

    return render_template("assign-patients.html", patients=patients, doctors=doctors, message=message)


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

    username = request.form['username']
    specialization = request.form['specialization'].lower()
    email = request.form['email']
    phone = request.form['phone']

    # Access Control – Only Cardio & Neuro
    if specialization not in ['cardiology', 'neurology']:
        return render_template(
            "doctors.html",
            doctors=get_doctors(),
            message="Only Cardiology & Neurology Allowed"
        )

    password = generate_password()

    supabase.table("doctors").insert({
        "username": username,
        "specialization": specialization,
        "email": email,
        "phone": phone,
        "password": password,
        "status": "active"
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

    # Fetch current status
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
    email = request.form['email']
    password = request.form['password']
    specialization = request.form['specialization'].lower()

    # Restrict Departments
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
        session['doctor'] = doctor['email']
        session['doctor_name'] = doctor['username']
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

    # Get doctor info
    doc_resp = (
        supabase.table("doctors")
        .select("id, username")
        .eq("email", session['doctor'])
        .single()
        .execute()
    )
    doctor = doc_resp.data
    doctor_id = doctor['id'] if doctor else None
    doctor_name = doctor['username'] if doctor else session.get('doctor_name', '')

    # Get assigned patients
    assigned_patients = []
    high_risk_count = 0

    if doctor_id:
        patients_resp = supabase.table("patients").select("id, name, email, phone").eq("assigned_doctor_id", doctor_id).execute()
        raw_patients = patients_resp.data if patients_resp.data else []

        for p in raw_patients:
            # Get latest prediction for this patient
            pred_resp = (
                supabase.table("predictions")
                .select("risk_level, probability, created_at")
                .eq("patient_id", p['id'])
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            latest_pred = pred_resp.data[0] if pred_resp.data else None
            risk_level = latest_pred['risk_level'] if latest_pred else 'No Prediction'
            probability = round(latest_pred['probability'] * 100, 1) if latest_pred else None

            if risk_level == 'High Risk':
                high_risk_count += 1

            assigned_patients.append({
                'id': p['id'],
                'name': p['name'],
                'email': p['email'],
                'phone': p['phone'] or '-',
                'risk_level': risk_level,
                'probability': probability
            })

    return render_template(
        "doctor-dashboard.html",
        doctor_name=doctor_name,
        patients=assigned_patients,
        patient_count=len(assigned_patients),
        high_risk_count=high_risk_count
    )


# ─────────────────────────────────────────────────────────────────────────────
#  PATIENT AUTHENTICATION
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/patient-register', methods=['GET', 'POST'])
def patient_register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')

        try:
            # Check if email exists
            existing = supabase.table("patients").select("id").eq("email", email).execute()
            if existing.data:
                return render_template("patient-register.html", message="Email already registered. Please login.")

            # Insert new patient
            response = supabase.table("patients").insert({
                "name": name,
                "email": email,
                "phone": phone,
                "password": password
            }).execute()

            if response.data:
                session['patient_id'] = response.data[0]['id']
                session['patient_name'] = name
                return redirect('/predict-stroke')
            else:
                return render_template("patient-register.html", message="Registration failed. Try again.")
        except Exception as e:
            print(f"Registration error: {e}")
            return render_template("patient-register.html", message=f"Database error: {e}. Have you run supabase_schema_v2.sql?")

    return render_template('patient-register.html')


@app.route('/patient-login', methods=['GET', 'POST'])
def patient_login():
    if request.method == 'POST':
        email = request.form.get('email')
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
                session['patient_id'] = response.data[0]['id']
                session['patient_name'] = response.data[0]['name']
                return redirect('/predict-stroke')
            else:
                return render_template("patient-login.html", message="Invalid Email or Password. Register first if you don't have an account.")
        except Exception as e:
            print(f"Login error: {e}")
            return render_template("patient-login.html", message=f"Database error: {e}. Have you run supabase_schema_v2.sql?")

    return render_template("patient-login.html")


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
            age = int(request.form['age'])
            gender = request.form['gender']
            ever_married = request.form['ever_married']
            residence = request.form['Residence_type']
            work_type = request.form['work_type']
            smoking_status = request.form['smoking_status']

            # ---------- MEDICAL ----------
            hypertension = int(request.form['hypertension'])
            heart_disease = int(request.form['heart_disease'])
            family_history = int(request.form['family_history'])

            # ---------- BODY ----------
            height = float(request.form['height'])
            weight = float(request.form['weight'])
            bmi = round(weight / ((height / 100) ** 2), 1)

            # ---------- BLOOD PRESSURE ----------
            systolic = float(request.form['Systolic_BP'])
            diastolic = float(request.form['Diastolic_BP'])

            # ---------- BLOOD SUGAR ----------
            avg_glucose = float(request.form['avg_glucose_level'])
            fasting_glucose = float(request.form['Fasting_Blood_Glucose'])
            hba1c = float(request.form['HbA1c'])

            # ---------- LIPID PROFILE ----------
            ldl = float(request.form['LDL'])
            hdl = float(request.form['HDL'])
            triglycerides = float(request.form['Triglycerides'])
            total_cholesterol = ldl + hdl + (triglycerides / 5)

            # ---------- STRESS DERIVATION ----------
            stress_score = 0
            if request.form['stress_q1'] == "yes":
                stress_score += 1
            if request.form['stress_q2'] == "yes":
                stress_score += 1
            if request.form['stress_q3'] == "yes":
                stress_score += 1

            if stress_score == 0:
                stress_level = "Low"
            elif stress_score == 1:
                stress_level = "Moderate"
            else:
                stress_level = "High"

            # ---------- PHYSICAL ACTIVITY DERIVATION ----------
            activity_score = 0
            if request.form['pa_q1'] == "yes":
                activity_score += 1
            if request.form['pa_q2'] == "yes":
                activity_score += 1
            if request.form['pa_q3'] == "no":
                activity_score += 1
            if request.form['pa_q4'] == "yes":
                activity_score += 1

            if activity_score >= 3:
                physical_activity = "High"
            elif activity_score == 2:
                physical_activity = "Moderate"
            else:
                physical_activity = "Low"

            # ── Build DataFrame ──────────────────────────────────────────────────
            input_data = pd.DataFrame([{
                "gender": gender,
                "age": age,
                "hypertension": hypertension,
                "heart_disease": heart_disease,
                "ever_married": ever_married,
                "work_type": work_type,
                "Residence_type": residence,
                "avg_glucose_level": avg_glucose,
                "bmi": bmi,
                "smoking_status": smoking_status,
                "Systolic_BP": systolic,
                "Diastolic_BP": diastolic,
                "Fasting_Blood_Glucose": fasting_glucose,
                "HbA1c": hba1c,
                "LDL": ldl,
                "HDL": hdl,
                "Triglycerides": triglycerides,
                "family_history": family_history,
                "stress_level": stress_level,
                "physical_activity": physical_activity,
                "Total_Cholestrol": total_cholesterol
            }])

            # ── Preprocess & Predict ─────────────────────────────────────────────
            processed_input = preprocessor.transform(input_data)
            prediction = model.predict(processed_input)[0]
            probability = model.predict_proba(processed_input)[0][1]
            probability_percent = round(probability * 100, 2)
            risk_label = "High Risk" if probability >= 0.5 else "Low Risk"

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
            recommendations = []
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
                    "patient_id": session['patient_id'],
                    "age": age,
                    "gender": gender,
                    "hypertension": hypertension,
                    "heart_disease": heart_disease,
                    "ever_married": ever_married,
                    "work_type": work_type,
                    "residence_type": residence,
                    "smoking_status": smoking_status,
                    "height": height,
                    "weight": weight,
                    "bmi": bmi,
                    "systolic_bp": systolic,
                    "diastolic_bp": diastolic,
                    "fasting_glucose": fasting_glucose,
                    "hba1c": hba1c,
                    "ldl": ldl,
                    "hdl": hdl,
                    "triglycerides": triglycerides,
                    "total_cholesterol": float(total_cholesterol),
                    "family_history": True if family_history == 1 else False,
                    "stress_level": stress_level,
                    "physical_activity": physical_activity,
                    "probability": float(probability),
                    "risk_level": risk_label
                }).execute()
            except Exception as db_err:
                print(f"Warning: Could not save prediction to DB: {db_err}")

            from datetime import datetime
            prediction_date = datetime.now().strftime("%d %B %Y")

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
    return redirect('/admin-login')


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True)