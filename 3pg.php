<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Blood Results & Prediction</title>
<style>
body { font-family:Arial, sans-serif; background:#f9fafc; text-align:center; padding:40px; color:#222; }
.container { background:white; border-radius:16px; padding:30px; display:inline-block; box-shadow:0 0 10px rgba(0,0,0,0.1); max-width:600px; }
input, select { margin:8px; padding:10px; width:240px; border-radius:6px; border:1px solid #ccc; }
button { padding:10px 20px; background:#007bff; border:none; color:white; border-radius:8px; cursor:pointer; }
button:hover { background:#0056b3; }
.result-box { margin-top:25px; padding:20px; border-radius:10px; }
</style>
</head>
<body>
<div class="container">
<h2>Step 3: Blood & Body Details</h2>

<?php
if ($_SERVER['REQUEST_METHOD'] === 'POST' && !isset($_POST['predict'])) {

    // Store stress & physical activity answers
    $q1 = $_POST['q1'] ?? 'No';
    $q2 = $_POST['q2'] ?? 'No';
    $q3 = $_POST['q3'] ?? 'No';
    $p1 = $_POST['p1'] ?? 'No';
    $p2 = $_POST['p2'] ?? 'No';
    $p3 = $_POST['p3'] ?? 'No';

    echo "<form method='post'>";
    // carry forward previous fields
    foreach ($_POST as $k => $v) {
        $safe_k = htmlspecialchars($k, ENT_QUOTES);
        $safe_v = htmlspecialchars($v, ENT_QUOTES);
        echo "<input type='hidden' name='{$safe_k}' value='{$safe_v}'>";
    }

?>

<style>
.form-grid {
    display: grid;
    grid-template-columns: 180px 1fr;
    gap: 12px 18px;
    max-width: 480px;
    margin: auto;
    font-size: 16px;
}

.form-grid label {
    display: flex;
    align-items: center;
    font-weight: 500;
}

.form-grid input,
.form-grid select {
    width: 100%;
    padding: 10px;
    border-radius: 6px;
    border: 1px solid #ccc;
    font-size: 15px;
}

.btn {
    background: #007bff;
    padding: 12px 18px;
    color: white;
    border: none;
    border-radius: 6px;
    font-size: 16px;
    cursor: pointer;
    width: 100%;
    margin-top: 20px;
}

.btn:hover {
    background: #006ae0;
}
</style>

<div class="form-grid">

    <label>Height (cm)</label>
    <input type="number" step="0.1" name="height" value="170">

    <label>Weight (kg)</label>
    <input type="number" step="0.1" name="weight" value="65">

    <label>Average Glucose Level</label>
    <input type="number" step="0.1" name="avg_glucose_level" value="95">

    <label>Systolic BP</label>
    <input type="number" step="0.1" name="Systolic_BP" value="120">

    <label>Diastolic BP</label>
    <input type="number" step="0.1" name="Diastolic_BP" value="80">

    <label>HDL (Good Cholesterol)</label>
    <input type="number" step="0.1" name="HDL" value="55">

    <label>LDL (Bad Cholesterol)</label>
    <input type="number" step="0.1" name="LDL" value="90">

    <label>Triglycerides</label>
    <input type="number" step="0.1" name="Triglycerides" value="110">

    <label>Heart Disease</label>
    <select name="alcohol">
        <option>No</option>
        <option>Yes</option>
    </select>

    <label>Family History</label>
    <select name="family_history">
        <option>Yes</option>
        <option>No</option>
    </select>


  <button type="submit" name="predict">Predict Stroke Risk →</button>
</form>
</div>

<?php
} elseif (isset($_POST['predict'])) {

    // Build payload for Python
    $payload = [];
      $fields = [
        'age','gender','work_type','Residence_type','hypertension','heart_disease','avg_glucose_level',
        'Systolic_BP','Diastolic_BP','height','weight','smoking_status','family_history',
        'HDL','LDL','Triglycerides',
        'q1','q2','q3','p1','p2','p3'];

    foreach ($fields as $f) {
        if (isset($_POST[$f])) $payload[$f] = $_POST[$f];
    }

    $json = json_encode($payload);
    $b64 = base64_encode($json);

    // Run Python script
    $python = 'python3'; // or 'python3' if needed
    $script = 'predict.py';
    $cmd = escapeshellcmd($python) . ' ' . escapeshellarg($script) . ' ' . escapeshellarg($b64);
    $output = shell_exec($cmd . ' 2>&1');

    // Parse Python output
    $result = json_decode($output, true);

    if (!$result) {
        echo "<div style='color:red;'>Error: Unable to process results.</div>";
        echo "<pre>$output</pre>";
        exit;
    }

    // Style by risk
    $isHigh = stripos($result['prediction'], 'High') !== false;
    $color = $isHigh ? "#f8d7da" : "#d4edda";
    $textColor = $isHigh ? "#721c24" : "#155724";

    echo "<div class='result-box' style='background:$color;color:$textColor'>";
    echo "<h3>Prediction: " . htmlspecialchars($result['prediction']) . "</h3>";
    echo "<p><strong>Probability:</strong> " . htmlspecialchars($result['probability']) . "%</p>";

    if (!empty($result['top_features'])) {
        echo "<p><strong>Top Modifiable Factors:</strong> " . htmlspecialchars(implode(", ", $result['top_features'])) . "</p>";
    }

    if (!empty($result['recommendations'])) {
        echo "<h4>Recommendations:</h4><ul style='text-align:left; display:inline-block;'>";
        foreach ($result['recommendations'] as $rec) {
            echo "<li>" . htmlspecialchars($rec) . "</li>";
        }
        echo "</ul>";
    }

    if (!empty($result['bar_graph']) && file_exists($result['bar_graph'])) {
        echo "<div style='margin-top:20px;'><img src='" . htmlspecialchars($result['bar_graph']) . "' width='500' alt='Feature Importance Bar Graph'></div>";
    }

    echo "</div>";
}
?>
</div>
</body>
</html>
