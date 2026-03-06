<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Health & Lifestyle Details</title>
<style>
body { font-family: Arial; background: #f9fafc; color: #222; text-align:center; padding:40px; }
.container { background:white; border-radius:16px; padding:30px; box-shadow:0 0 10px rgba(0,0,0,0.1); display:inline-block; }
input, select { margin:8px; padding:10px; width:260px; border-radius:6px; border:1px solid #ccc; }
button { padding:10px 20px; background:#007bff; color:white; border:none; border-radius:8px; cursor:pointer; }
button:hover { background:#0056b3; }
</style>
</head>
<body>
<div class="container">
<h2>Step 2: Lifestyle & Health Details</h2>
<form method="post" action="blood_results.php">

<!-- Non-modifiable features -->
<input type="number" name="age" placeholder="Age" required><br>
<select name="Marital Status" required>
  <option value="">Marital Status</option>
  <option value="Married">Married</option>
  <option value="Unmarried">Unmarried</option>
</select><br>

<select name="work_type" required>
  <option value="">Work Type</option>
  <option value="Private">Private</option>
  <option value="Self-employed">Self-employed</option>
  <option value="Govt_job">Govt Job</option>
  <option value="Never_worked">Never Worked</option>
</select><br>

<select name="smoking_status" required>
  <option value="">Smoking Status</option>
  <option value="never smoked">Never Smoked</option>
  <option value="formerly smoked">Formerly Smoked</option>
  <option value="smokes">Smokes</option>
</select><br>

<select name="Residence_type" required>
  <option value="">Residence type</option>
  <option value="Urban">Urban</option>
  <option value="Rural">Rural</option>
</select><br>


<!-- Stress Level Questions -->
<h3>Stress Level</h3>
<select name="q1" required>
  <option value="">Do you often feel anxious or restless?</option>
  <option value="Yes">Yes</option><option value="No">No</option>
</select><br>
<select name="q2" required>
  <option value="">Do you have trouble sleeping?</option>
  <option value="Yes">Yes</option><option value="No">No</option>
</select><br>
<select name="q3" required>
  <option value="">Do you feel pressure at work or home?</option>
  <option value="Yes">Yes</option><option value="No">No</option>
</select><br>

<!-- Physical Activity Questions -->
<h3>Physical Activity</h3>
<select name="p1" required>
  <option value="">Do you exercise at least 30 min/day?</option>
  <option value="Yes">Yes</option><option value="No">No</option>
</select><br>
<select name="p2" required>
  <option value="">Do you walk or cycle for transport?</option>
  <option value="Yes">Yes</option><option value="No">No</option>
</select><br>
<select name="p3" required>
  <option value="">Do you sit more than 8 hours/day?</option>
  <option value="Yes">Yes</option><option value="No">No</option>
</select><br>

<button type="submit">Next →</button>
</form>
</div>
</body>
</html>
