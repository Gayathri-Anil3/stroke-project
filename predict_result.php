<?php
if ($_SERVER["REQUEST_METHOD"] == "POST") {
    $data = $_POST;

    // Encode data to JSON and call Python model
    $input_json = json_encode($data);
    $command = escapeshellcmd("python3 predict.py " . escapeshellarg($input_json));
    $output = shell_exec($command);

    $result = json_decode($output, true);

    /*if (!$result) {
        echo "<h3>Error: Unable to process results.</h3><pre>$output</pre>";
        exit;
    }*/
    if (!$result) {
    echo "<h3 style='color:red'>❌ Error: Unable to process results.</h3>";
    echo "<pre>Python Output:\n$input_json</pre>";
    exit;
}
}
?>

<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>Stroke Risk Prediction Results</title>
<style>
body { font-family: Arial, sans-serif; background: #f2f8f5; color: #222; text-align:center; padding:40px; }
.container { background:white; border-radius:16px; padding:30px; box-shadow:0 0 10px rgba(0,0,0,0.1); display:inline-block; text-align:left; }
h2 { color: #007b55; text-align:center; }
img { width: 600px; display:block; margin:20px auto; }
ul { list-style: square; margin-left: 30px; }
</style>
</head>
<body>
<div class="container">
    <h2>Prediction: <?php echo htmlspecialchars($result["risk"]); ?></h2>
    <p><strong>Probability:</strong> <?php echo round($result["probability"] * 100, 2); ?>%</p>
    <p><strong>Top Modifiable Features:</strong> <?php echo implode(", ", $result["top_features"]); ?></p>
    <h3>Recommendations:</h3>
    <ul>
        <?php foreach ($result["recommendations"] as $rec) { echo "<li>$rec</li>"; } ?>
    </ul>
    <img src="<?php echo $result["plot_path"]; ?>" alt="SHAP Plot">
</div>
</body>
</html>
