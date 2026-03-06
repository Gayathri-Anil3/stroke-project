import sys
import json
import base64
import pandas as pd
import joblib
import shap
import matplotlib.pyplot as plt

# --------------------------
# Load saved model and tools
# --------------------------
try:
    model = joblib.load("stroke_model.pkl")
    preprocessor = joblib.load("preprocessor.pkl")
    selected_features = joblib.load("selected_features.pkl")
except Exception as e:
    print(json.dumps({"error": f"Model or preprocessor load failed: {e}"}))
    sys.exit(1)

# --------------------------
# Check if input is provided
# --------------------------
if len(sys.argv) < 2:
    print(json.dumps({"error": "No input received"}))
    sys.exit(1)

# --------------------------
# Decode and parse input JSON
# --------------------------
try:
    data_str = base64.b64decode(sys.argv[1]).decode("utf-8").strip()
    if not data_str:
        raise ValueError("Decoded data is empty")
    input_data = json.loads(data_str)
except Exception as e:
    print(json.dumps({"error": f"Invalid input format: {e}"}))
    sys.exit(1)

# --------------------------
# Compute BMI (if needed)
# --------------------------
# Assumes input JSON includes "height" in cm and "weight" in kg
try:
    if "bmi" not in input_data:
        height_cm = float(input_data.get("height", 0))
        weight_kg = float(input_data.get("weight", 0))
        if height_cm > 0:
            bmi = weight_kg / ((height_cm / 100) ** 2)
            input_data["bmi"] = round(bmi, 2)
        else:
            input_data["bmi"] = None
except Exception as e:
    print(json.dumps({"error": f"BMI calculation failed: {e}"}))
    sys.exit(1)

# --------------------------
# Validate and transform data
# --------------------------
try:
    df = pd.DataFrame([input_data])
    missing_cols = [col for col in selected_features if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing columns: {missing_cols}")

    X_proc = preprocessor.transform(df[selected_features])
except Exception as e:
    print(json.dumps({"error": f"Data processing failed: {e}"}))
    sys.exit(1)

# --------------------------
# Make prediction
# --------------------------
try:
    prediction = model.predict(X_proc)[0]
    probability = model.predict_proba(X_proc)[0][1]
    result = {
        "prediction": int(prediction),
        "probability": float(probability)
    }
    print(json.dumps(result))
except Exception as e:
    print(json.dumps({"error": f"Prediction failed: {e}"}))
    sys.exit(1)

