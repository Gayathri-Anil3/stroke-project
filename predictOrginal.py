import sys, json, base64, pandas as pd, joblib
import shap
import matplotlib.pyplot as plt
import numpy as np

# Load saved models
model = joblib.load("stroke_model.pkl")
preprocessor = joblib.load("preprocessor.pkl")
selected_features = joblib.load("selected_features.pkl")

if len(sys.argv) < 2:
    print(json.dumps({"error": "No input received"}))
    sys.exit(1)

# Decode base64 input
try:
    data_str = base64.b64decode(sys.argv[1]).decode("utf-8")
    input_data = json.loads(data_str)
except Exception as e:
    print(json.dumps({"error": f"Invalid input format: {e}"}))
    sys.exit(1)

# --- DataFrame ---
df = pd.DataFrame([input_data])

# Ensure all required features exist
missing = [f for f in selected_features if f not in df.columns]
for f in missing:
    df[f] = 0  # or np.nan depending on your preprocessing

# --- Preprocess ---
X_proc = preprocessor.transform(df[selected_features])

# --- Predict ---
prediction = model.predict(X_proc)[0]
probability = model.predict_proba(X_proc)[0][1]
risk_label = "High Risk" if prediction == 1 else "Low Risk"


import warnings
warnings.filterwarnings("ignore", message="X has feature names")
warnings.filterwarnings("ignore", message="The NumPy global RNG")

# --- SHAP Explanation (robust) ---
import numpy as np

# 1) Build feature names that match X_proc columns
try:
    # sklearn >=1.0 and ColumnTransformer supports get_feature_names_out
    # If your preprocessor is a ColumnTransformer, pass the original input names
    # If selected_features are the input columns used in the column transformer, use them
    feature_names = preprocessor.get_feature_names_out(selected_features)
except Exception:
    # fallback: try no-arg get_feature_names_out
    try:
        feature_names = preprocessor.get_feature_names_out()
    except Exception:
        # final fallback: assume model expects selected_features as-is
        # (works only if no encoding expanded features)
        feature_names = selected_features

# Ensure feature_names is a list of strings
feature_names = [str(f) for f in feature_names]

# 2) Create DataFrame from X_proc using those names
# X_proc may be numpy array (1 x n_features) or sparse; convert to dense if needed
if hasattr(X_proc, "toarray"):
    X_arr = X_proc.toarray()
else:
    X_arr = np.array(X_proc)

X_shap = pd.DataFrame(X_arr, columns=feature_names)

# 3) Create SHAP explainer using a callable (predict_proba)
# For classifiers it's safer to use predict_proba and explain the positive class
explainer = shap.Explainer(model.predict_proba, X_shap)

# 4) Compute shap values
shap_values = explainer(X_shap)

# 5) For binary classification shap_values.values shape can be (n_samples, n_features, n_classes)
#    We want the SHAP values for the positive class (index 1). Use ... to be robust.
#    Then plot against X_shap (which has matching columns).
try:
    vals_pos = shap_values.values[..., 1]   # positive class
except Exception:
    # fallback when shap_values.values already shaped (n_samples, n_features)
    vals_pos = shap_values.values

# 6) Plot and save
plt.figure(figsize=(8, 5))
# use DataFrame so labels show nicely
shap.summary_plot(vals_pos, X_shap, show=False)
plt.tight_layout()
plt.savefig("shap_plot.png", bbox_inches="tight")
plt.close()

# 7) Prepare top feature list (absolute mean impact)
mean_abs = np.abs(vals_pos).mean(axis=0)  # mean absolute shap per feature
fi = pd.DataFrame({"feature": feature_names, "impact": mean_abs}).sort_values("impact", ascending=False)
top_features = fi.head(3)["feature"].tolist()
reason_text = "Top factors: " + ", ".join(top_features)


# --- Suggestion logic ---
recommendations = []
if "avg_glucose_level" in top_features:
    recommendations.append("<br>Maintain stable glucose levels through balanced diet and medication.") 
if "hypertension" in top_features:
    recommendations.append("<br>Monitor and manage your blood pressure regularly.")
if "heart_disease" in top_features:
    recommendations.append("<br>Follow cardiac check-ups and limit saturated fats.")
if "bmi" in top_features:
    recommendations.append("<br>Maintain a healthy BMI through regular exercise.")
if "smoking_status" in top_features:
    recommendations.append("<br>Quit smoking to reduce stroke risk.")
if not recommendations:
    recommendations.append("<br>Maintain a healthy lifestyle with regular exercise and stress management.")

# --- Final Output ---
result = {
    "Prediction": risk_label,
    "probability": round(float(probability), 3),"<br>"
    "reason_text": reason_text,"<br>"
   "<br>" "Recommendations": recommendations
}

print(json.dumps(result))
