#!/usr/bin/env python3
import sys
import json
import base64
import joblib
import warnings
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

# ---------- Config ----------
PLOT_PATH = os.path.join("static", "feature_bar.png")
os.makedirs("static", exist_ok=True)

# ---------- Load model artifacts ----------
# update filenames if you used different names
MODEL_PKL = "_stroke_model.pkl"
PREPROC_PKL = "_preprocessor.pkl"
FEATURES_PKL = "_selected_features.pkl"

try:
    model = joblib.load(MODEL_PKL)
    preprocessor = joblib.load(PREPROC_PKL)
    selected_features = joblib.load(FEATURES_PKL)
except Exception as e:
    print(json.dumps({"error": f"Failed loading model artifacts: {e}"}))
    sys.exit(1)

# ---------- Input handling ----------
if len(sys.argv) < 2:
    print(json.dumps({"error": "No input received"}))
    sys.exit(1)

try:
    raw = base64.b64decode(sys.argv[1]).decode("utf-8")
    input_data = json.loads(raw)
except Exception as e:
    print(json.dumps({"error": f"Invalid input: {e}"}))
    sys.exit(1)

# ---------- Helpers ----------
def safe_cast(x, dtype=float, default=np.nan):
    try:
        if x is None:
            return default
        return dtype(x)
    except Exception:
        return default

def derive_stress_level(answers, work_type=None, hypertension_flag=False):
    # answers: list of booleans
    score = sum(1 for a in answers if a)
    if work_type in ["Self-employed", "Govt_job"]:
        score += 1
    if hypertension_flag:
        score += 1
    if score >= 3:
        return "High"
    elif score >= 1:
        return "Moderate"
    return "Low"

def derive_physical_activity(answers, bmi=np.nan, smoking="", residence=""):
    exercise, commute, sedentary = answers
    score = 0
    if exercise: score += 2
    if commute: score += 1
    if sedentary: score -= 1
    try:
        if not np.isnan(float(bmi)) and float(bmi) > 30:
            score -= 1
    except Exception:
        pass
    if str(smoking).strip().lower() in ["daily", "occasional", "formerly smoked", "smokes"]:
        score -= 1
    if residence == "Rural":
        score += 0.5
    if score >= 2:
        return "High"
    elif score >= 0:
        return "Moderate"
    return "Low"

# ---------- Normalize + derive features ----------
data = dict(input_data)  # copy

# Ensure keys exist (use safe_cast for numeric inputs)
data["height"] = safe_cast(data.get("height"), float, np.nan)
data["weight"] = safe_cast(data.get("weight"), float, np.nan)

# BMI
try:
    if not np.isnan(data["height"]) and data["height"] > 0:
        data["bmi"] = data["weight"] / ((data["height"]/100.0) ** 2)
    else:
        data["bmi"] = np.nan
except Exception:
    data["bmi"] = np.nan

# Read Systolic/Diastolic and cast to floats safely
data["Systolic_BP"] = safe_cast(data.get("Systolic_BP"), float, np.nan)
data["Diastolic_BP"] = safe_cast(data.get("Diastolic_BP"), float, np.nan)

# Determine hypertension from BP using Option B thresholds: Systolic >= 140 or Diastolic >= 90
data["hypertension_calc"] = False
try:
    if (not np.isnan(data["Systolic_BP"]) and data["Systolic_BP"] >= 140) or \
       (not np.isnan(data["Diastolic_BP"]) and data["Diastolic_BP"] >= 90):
        data["hypertension_calc"] = True
except Exception:
    data["hypertension_calc"] = False

# Stress Qs (q1,q2,q3)
q1 = data.pop("q1", None)
q2 = data.pop("q2", None)
q3 = data.pop("q3", None)
if q1 is not None:
    answers = [
        str(q1).strip().lower() in ["y","yes","1","true"],
        str(q2).strip().lower() in ["y","yes","1","true"],
        str(q3).strip().lower() in ["y","yes","1","true"]
    ]
    data["stress_answers"] = answers
    data["stress_level"] = derive_stress_level(answers, data.get("work_type"), data["hypertension_calc"])

# Physical activity (p1,p2,p3)
p1 = data.pop("p1", None)
p2 = data.pop("p2", None)
p3 = data.pop("p3", None)
if p1 is not None:
    a_answers = [
        str(p1).strip().lower() in ["y","yes","1","true"],
        str(p2).strip().lower() in ["y","yes","1","true"],
        str(p3).strip().lower() in ["y","yes","1","true"]
    ]
    data["activity_answers"] = a_answers
    data["physical_activity"] = derive_physical_activity(
        a_answers, data.get("bmi", np.nan),
        data.get("smoking_status", ""), data.get("Residence_type", "")
    )

# Family history boolean
data["family_history"] = str(data.get("family_history", "")).lower() in ["1","yes","true","y"]

# Cholesterol panel safe-cast
data["HDL"] = safe_cast(data.get("HDL"), float, np.nan)
data["LDL"] = safe_cast(data.get("LDL"), float, np.nan)
data["Triglycerides"] = safe_cast(data.get("Triglycerides"), float, np.nan)

# Avg glucose
data["avg_glucose_level"] = safe_cast(data.get("avg_glucose_level"), float, np.nan)

# Smoking normalization (lowercase)
data["smoking_status"] = str(data.get("smoking_status", "")).strip().lower()

# Gender normalization (lowercase)
data["gender"] = str(data.get("gender", "")).strip().lower()

# Alcohol normalization (optional)
data["alcohol"] = str(data.get("alcohol", "")).strip()

# ---------- Build DataFrame expected by preprocessor ----------
df = pd.DataFrame([data])
# Ensure all selected features exist as columns (fill missing as NaN)
for f in selected_features:
    if f not in df.columns:
        df[f] = np.nan

# ---------- Predict ----------
try:
    X_proc = preprocessor.transform(df[selected_features])
    probability_raw = model.predict_proba(X_proc)[0, 1]
    probability = float(probability_raw)
    risk_label = "High Risk" if probability >= 0.5 else "Low Risk"
except Exception as e:
    print(json.dumps({"error": f"Prediction failed: {e}"}))
    sys.exit(1)

# ---------- Top modifiable factors & recommendations ----------
top_factors = []
recommendations = []

if risk_label == "High Risk":
    # Re-check numeric safety
    syst = data.get("Systolic_BP", np.nan)
    dias = data.get("Diastolic_BP", np.nan)
    bmi_val = safe_cast(data.get("bmi"), float, np.nan)
    agl = safe_cast(data.get("avg_glucose_level"), float, np.nan)
    hdl_val = safe_cast(data.get("HDL"), float, np.nan)
    ldl_val = safe_cast(data.get("LDL"), float, np.nan)
    tg_val = safe_cast(data.get("Triglycerides"), float, np.nan)
    smoke = data.get("smoking_status", "").lower()
    stress = data.get("stress_level", "")
    pa = data.get("physical_activity", "")
    fam = data.get("family_history", False)
    gender = data.get("gender", "").lower()

    # Hypertension (BP thresholds: Systolic >=140 OR Diastolic >=90)
    if (not np.isnan(syst) and syst >= 140) or (not np.isnan(dias) and dias >= 90):
        top_factors.append("High Blood Pressure")
        recommendations.append("Maintain BP below 130/80 via low-salt diet, regular monitoring and medication as advised.")

    # BMI
    if not np.isnan(bmi_val) and bmi_val > 30:
        top_factors.append("High BMI")
        recommendations.append("Reduce weight via calorie control, strength + cardio exercise and professional guidance.")

    # High glucose
    if not np.isnan(agl) and agl > 140:
        top_factors.append("High Blood Sugar")
        recommendations.append("Improve glycemic control: diet, exercise, and follow-up with physician/diabetes care.")

    # HDL threshold by gender
    low_hdl = False
    if not np.isnan(hdl_val):
        if gender == "male" and hdl_val < 40:
            low_hdl = True
        elif gender == "female" and hdl_val < 50:
            low_hdl = True
        elif gender not in ["male", "female"] and hdl_val < 45:
            low_hdl = True
    if low_hdl:
        top_factors.append("Low HDL")
        recommendations.append("Increase HDL with regular exercise, healthy fats (olive oil, nuts), and reducing refined carbs.")

    # LDL
    if not np.isnan(ldl_val) and ldl_val > 160:
        top_factors.append("High LDL")
        recommendations.append("Lower LDL with reduced saturated fats, increased fiber and medical advice if needed.")

    # Triglycerides
    if not np.isnan(tg_val) and tg_val > 200:
        top_factors.append("High Triglycerides")
        recommendations.append("Reduce sugars & alcohol, increase activity and lose weight to lower triglycerides.")

    # Smoking
    if smoke in ["daily", "occasional", "formerly smoked", "smokes"]:
        top_factors.append("Smoking")
        recommendations.append("Quit smoking — it's a major modifiable stroke risk factor. Seek support to quit.")

    # Physical activity
    if pa in ["Low", "Moderate"]:
        top_factors.append("Low Physical Activity")
        recommendations.append("Aim for at least 30 minutes of moderate daily activity like brisk walking or cycling.")

    # Stress
    if stress in ["Moderate", "High"]:
        top_factors.append("High Stress Level")
        recommendations.append("Use stress reduction: meditation, proper sleep, counseling, and time management.")

    # Family history note (non-modifiable) — add vigilance sentence
    if fam:
        recommendations.append("Family history present — be extra vigilant with lifestyle and routine medical check-ups.")

    # Deduplicate top_factors preserving order
    seen = set()
    uniq_top = []
    for t in top_factors:
        if t not in seen:
            uniq_top.append(t)
            seen.add(t)
    top_factors = uniq_top

    # ---------- Bar Graph (only for High Risk) ----------
    if top_factors:
        impacts = np.linspace(0.9, 0.1, len(top_factors))
        # color gradient (red->orange->yellow)
        from matplotlib.colors import LinearSegmentedColormap
        cmap = LinearSegmentedColormap.from_list("risk_colors", ["#ff0000", "#ff8000", "#ffff00"], N=len(impacts))
        colors = [cmap(i / max(1, (len(impacts)-1))) for i in range(len(impacts))]

        plt.figure(figsize=(7, 4))
        bars = plt.barh(top_factors, impacts, color=colors, edgecolor="black")
        plt.gca().invert_yaxis()
        plt.title("Top Modifiable Factors (Personalized)")
        plt.xlabel("Relative Impact")
        for bar, val in zip(bars, impacts):
            plt.text(val + 0.02, bar.get_y() + bar.get_height() / 2, f"{val:.2f}", va="center")
        plt.tight_layout()
        plt.savefig(PLOT_PATH, dpi=150, bbox_inches="tight")
        plt.close()
else:
    top_factors = ["No major modifiable risk factors detected."]
    recommendations = ["Maintain healthy lifestyle, routine check-ups and continue good habits."]
    if os.path.exists(PLOT_PATH):
        try:
            os.remove(PLOT_PATH)
        except Exception:
            pass

# ---------- Final JSON output ----------
result = {
    "prediction": risk_label,
    "probability": round(probability * 100, 2),
    "top_features": top_factors,
    "recommendations": recommendations,
    "bar_graph": PLOT_PATH if os.path.exists(PLOT_PATH) else None
}

print(json.dumps(result))
