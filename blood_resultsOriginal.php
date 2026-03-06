<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Blood Results & Prediction</title>
<style>
body { font-family:Arial; background:#f9fafc; text-align:center; padding:40px; color:#222; }
.container { background:white; border-radius:16px; padding:30px; display:inline-block; box-shadow:0 0 10px rgba(0,0,0,0.1); }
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
    // Determine stress level
    $yesCount = ($_POST['q1']=='Yes') + ($_POST['q2']=='Yes') + ($_POST['q3']=='Yes');
    if ($yesCount == 0) $stress = 'Low';
    elseif ($yesCount == 1 || $yesCount == 2) $stress = 'Moderate';
    else $stress = 'High';

    // Determine physical activity
    $activityYes = ($_POST['p1']=='Yes') + ($_POST['p2']=='Yes');
    $sitYes = ($_POST['p3']=='Yes');
    if ($sitYes && $activityYes <= 1) $activity = 'Low';
    elseif ($activityYes == 1) $activity = 'Moderate';
    else $activity = 'High';

    echo "<form method='post'>";
    foreach ($_POST as $k => $v) echo "<input type='hidden' name='$k' value='$v'>";
    echo "<input type='hidden' name='stress_level' value='$stress'>";
    echo "<input type='hidden' name='physical_activity' value='$activity'>";
?>

  <input type="number" step="0.1" name="height" placeholder="Height (cm)" required><br>
  <input type="number" step="0.1" name="weight" placeholder="Weight (kg)" required><br>
  <input type="number" step="0.1" name="avg_glucose_level" placeholder="Avg Glucose Level" required><br>
  <input type="number" step="0.1" name="HbA1c" placeholder="HbA1c (%)" required><br>
  <input type="number" step="0.1" name="Fasting_Blood_Glucose" placeholder="Fasting Blood Glucose" required><br>
  <input type="number" step="0.1" name="Systolic_BP" placeholder="Systolic BP" required><br>
  <input type="number" step="0.1" name="Diastolic_BP" placeholder="Diastolic BP" required><br>
  <select name="hypertension" required>
    <option value="">Hypertension</option><option value="1">Yes</option><option value="0">No</option>
  </select><br>
  <select name="heart_disease" required>
    <option value="">Heart Disease</option><option value="1">Yes</option><option value="0">No</option>
  </select><br>
  <select name="family_history" required>
    <option value="">Family History of Stroke</option><option value="1">Yes</option><option value="0">No</option>
  </select><br>
  <button type="submit" name="predict">Predict Stroke Risk →</button>
</form>

<?php
} elseif (isset($_POST['predict'])) {
    $data = json_encode($_POST);
    file_put_contents("debug_post.json", $data);
    $encoded = base64_encode($data);
   // $cmd = "python predict.py " . base64_encode($data);
   $cmd = "python3 predict.py " . escapeshellarg($encoded);

  $output = shell_exec($cmd . " 2>&1");
  echo "<pre>$output</pre>";
  die();

    $result = json_decode($output, true);
  
    if ($result) {
        $color = ($result['prediction'] == "High Risk") ? "#f8d7da" : "#d4edda";
        $textColor = ($result['prediction'] == "High Risk") ? "#721c24" : "#155724";
        echo "<div class='result-box' style='background:$color;color:$textColor'>";
        echo "<h3>Prediction: {$result['prediction']}</h3>";
        echo "<p><strong>Probability:</strong> " . round($result['probability']*100,2) . "%</p>";
        echo "<p><strong>Top Factors:</strong><br>" . nl2br($result['reason_text']) . "</p>";
        if (file_exists('shap_plot.png')) echo "<img src='shap_plot.png' width='500'>";
        if ($result['prediction'] == "High Risk") {
            echo "<h4>How to Reduce Risk:</h4>
            <ul style='text-align:left; display:inline-block;'>
              <li>Control blood pressure and glucose levels.</li>
              <li>Engage in daily physical activity.</li>
              <li>Quit smoking and reduce stress.</li>
              <li>Eat balanced diet & monitor weight.</li>
            </ul>";
        }
        echo "</div>";
    } else {
        echo "<p>⚠️ Prediction failed. Check Python setup.</p>";
    }
}
?>
</div>
</body>
</html>
