<?php
// Collect input data
$input_data = array(
    "age" => $_POST["age"],
    "hypertension" => $_POST["hypertension"],
    "heart_disease" => $_POST["heart_disease"],
    "avg_glucose_level" => $_POST["avg_glucose_level"],
    "bmi" => $_POST["bmi"]
);

// Create a temporary JSON file
$temp_json_path = sys_get_temp_dir() . DIRECTORY_SEPARATOR . "input_data.json";
file_put_contents($temp_json_path, json_encode($input_data));

// Define paths
$python = "C:\\Users\\lenovo\\anaconda3\\python.exe";
$script = "C:\\Users\\lenovo\\Documents\\php xamp\\htdocs\\stroke_ui\\predict.py";

// Run Python script, pass the JSON file path
$command = "\"$python\" \"$script\" \"$temp_json_path\"";
$output = shell_exec($command);

// Decode Python output
$result = json_decode($output, true);

// Display result or error
if (isset($result['error'])) {
    echo "<p style='color:red;'>⚠️ Prediction Error: " . htmlspecialchars($result['error']) . "</p>";
} else {
    $risk = $result['prediction'] == 1 ? "High Risk" : "Low Risk";
    echo "<h3>🩸 Stroke Prediction Result</h3>";
    echo "<p><b>Risk Level:</b> " . $risk . "</p>";
    echo "<p><b>Probability:</b> " . round($result['probability'] * 100, 2) . "%</p>";
}

// Optional: delete temp file
@unlink($temp_json_path);
?>
