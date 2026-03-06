#!/usr/bin/env python3
import sys, json, base64, joblib, warnings, os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

# --- Config ---
PLOT_PATH = os.path.join("static", "feature_bar.png")
os.makedirs("static", exist_ok=True)

# --- Load model artifacts ---
model = joblib.load("stroke_model.pkl")
preprocessor = joblib.load("preprocessor.pkl")
selected_features = joblib.load("selected_features.pkl")

# --- Input handling ---
if len(sys.argv) < 2:
    print(json.dumps({"error": "No input received"}))
    sys.exit(1)

try:
    raw = base64.b64decode(sys.argv[1]).decode("utf-8")
    input_data = json.loads(raw)
except Exception as e:
    print(json.dumps({"error": f"Invalid input: {e}"}))
    sys.exit(1)

# --- Helper functions ---
def safe_cast(x, dtype, default=np.nan):
    try:
        return dtype(x)
    except Exception:
        return default

def derive_stress_level_simple(answers, work_type=None, hypertension=0):
    score = int(np.sum([1 if a else 0 for a in answers]))
    if work_type in ['Self-employed', 'Govt_job']:
        score += 1
    if int(hypertension) == 1:
        score += 1
    if score >= 3: return 'High'
    elif score >= 1: return 'Moderate'
    return 'Low'

def derive_physical_activity_simple(answers, bmi=np.nan, smoking_status='', residence_type=''):
    exercise, commute, sedentary = [bool(a) for a in answers]
    score = 0
    if exercise: score += 2
    if commute: score += 1
    if sedentary: score -= 1
    try:
        if not np.isnan(float(bmi)) and float(bmi) > 30:
            score -= 1
    except Exception:
        pass
    if str(smoking_status).strip().lower() in ['smokes','formerly smoked','smoker','yes','current']:
        score -= 1
    if residence_type == 'Rural': score += 0.5
    if score >= 2: return 'High'
    elif score >= 0: return 'Moderate'
    return 'Low'

# --- Normalize and derive features ---
data = dict(input_data)
if 'height' in data: data['height_cm'] = safe_cast(data['height'], float)
if 'weight' in data: data['weight_kg'] = safe_cast(data['weight'], float)

# BMI calculation
try:
    h_cm = float(data.get('height_cm', np.nan))
    w_kg = float(data.get('weight_kg', np.nan))
    if h_cm and h_cm > 0:
        data['bmi'] = w_kg / ((h_cm / 100) ** 2)
except Exception:
    data['bmi'] = np.nan

# Stress and activity
q1, q2, q3 = data.pop('q1', None), data.pop('q2', None), data.pop('q3', None)
if any(v is not None for v in [q1, q2, q3]):
    data['stress_answers'] = [
        str(q1).lower() in ['y','yes','1','true'],
        str(q2).lower() in ['y','yes','1','true'],
        str(q3).lower() in ['y','yes','1','true']
    ]

p1, p2, p3 = data.pop('p1', None), data.pop('p2', None), data.pop('p3', None)
if any(v is not None for v in [p1, p2, p3]):
    data['activity_answers'] = [
        str(p1).lower() in ['y','yes','1','true'],
        str(p2).lower() in ['y','yes','1','true'],
        str(p3).lower() in ['y','yes','1','true']
    ]

if 'stress_level' not in data and 'stress_answers' in data:
    data['stress_level'] = derive_stress_level_simple(data['stress_answers'], data.get('work_type'), data.get('hypertension', 0))

if 'physical_activity' not in data and 'activity_answers' in data:
    data['physical_activity'] = derive_physical_activity_simple(
        data['activity_answers'], data.get('bmi', np.nan),
        data.get('smoking_status',''), data.get('Residence_type','')
    )

# Family history normalization
if 'family_history' in data:
    data['family_history'] = str(data['family_history']).lower() in ['1','yes','true','y']

# --- Build DataFrame ---
df = pd.DataFrame([data])
for f in selected_features:
    if f not in df.columns:
        df[f] = np.nan

# --- Predict ---
try:
    X_proc = preprocessor.transform(df[selected_features])
    probability = float(model.predict_proba(X_proc)[0, 1])
    prediction = int(probability >= 0.5)
    risk_label = "High Risk" if prediction == 1 else "Low Risk"
except Exception as e:
    print(json.dumps({"error": str(e)}))
    sys.exit(1)

# --- Personalized Top Modifiable Factors ---
# --- Personalized Top Modifiable Factors ---
top_factors = []
recommendations = []

if risk_label == "High Risk":  # Only compute when stroke risk is high

    # Hypertension
    if str(data.get("hypertension", 0)) == "1":
        top_factors.append("Hypertension")
        recommendations.append("Manage blood pressure through regular check-ups, reduced salt intake.")

    # BMI
    try:
        if float(data.get("bmi", 0)) > 25:
            top_factors.append("High BMI")
            recommendations.append("Maintain a healthy BMI through balanced diet and exercise.")
    except Exception:
        pass

    # Physical activity
    if str(data.get("physical_activity", "")).capitalize() in ["Low", "Moderate"]:
        top_factors.append("Low Physical Activity")
        recommendations.append("Increase physical activity—aim for at least 30 minutes of daily movement.")

    # Smoking
    smoke = str(data.get("smoking_status", "")).lower()
    if smoke in ["smokes", "formerly smoked", "smoker", "yes", "current"]:
        top_factors.append("Smoking")
        recommendations.append("Quit smoking to reduce stroke risk and improve overall health.")

    # Stress
    if str(data.get("stress_level", "")).capitalize() in ["Moderate", "High"]:
        top_factors.append("High Stress Level")
        recommendations.append("Manage stress through relaxation, meditation, and adequate rest.")

    # Glucose level
    try:
        if float(data.get("avg_glucose_level", 0)) > 140:
            top_factors.append("High Glucose Level")
            recommendations.append("Control blood sugar through diet and regular glucose monitoring.")
    except Exception:
        pass

    # Family history awareness
    if data.get("family_history", False):
        recommendations.append("Family history present — be extra vigilant with lifestyle and medical check-ups.")

    # --- Dynamic Bar Graph ---
    if top_factors:
        impacts = np.linspace(0.9, 0.1, len(top_factors))

        # Create color gradient (red → orange → yellow)
        from matplotlib.colors import LinearSegmentedColormap
        cmap = LinearSegmentedColormap.from_list("risk_colors", ["#ff0000", "#ff8000", "#ffff00"], N=len(impacts))
        colors = [cmap(i / len(impacts)) for i in range(len(impacts))]

        plt.figure(figsize=(6.5, 3.5))
        bars = plt.barh(top_factors, impacts, color=colors, edgecolor="black")

        plt.xlabel("Relative Impact (Personalized)", fontsize=10)
        plt.title("Top Modifiable Factors for You", fontsize=12, fontweight="bold")
        plt.gca().invert_yaxis()

        # Add numeric value labels to bars
        for bar, val in zip(bars, impacts):
            plt.text(val + 0.03, bar.get_y() + bar.get_height()/2,
                     f"{val:.2f}", va='center', ha='left', fontsize=9, color="#222")

        plt.tight_layout()
        plt.savefig(PLOT_PATH, dpi=150, bbox_inches='tight')
        plt.close()

else:
    # For low risk — no factors or plot
    top_factors = ["No major modifiable risk factors detected."]
    recommendations = ["Keep up your healthy lifestyle, regular check-ups, and balanced habits."]
    if os.path.exists(PLOT_PATH):
        os.remove(PLOT_PATH)

# --- Final Output ---
result = {
    "prediction": risk_label,
    "probability": round(probability, 4),
    "top_features": top_factors,
    "recommendations": recommendations,
    "bar_plot_path": PLOT_PATH if os.path.exists(PLOT_PATH) else None
}

print(json.dumps(result))
