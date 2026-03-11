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
<form method="post" action="medical.php">
vhghghgfhffffjfhfh
<style>
.form-grid-2 {
    display: grid;
    grid-template-columns: 200px 1fr;
    gap: 14px 18px;
    max-width: 600px;
    margin: auto;
    font-size: 16px;
}
.form-grid-2 label {
    display: flex;
    align-items: center;
    font-weight: 500;
}
.form-grid-2 select,
.form-grid-2 input {
    width: 100%;
    padding: 10px;
    border-radius: 6px;
    border: 1px solid #bbb;
    font-size: 15px;
}
.section-title {
    grid-column: span 2;
    margin-top: 20px;
    font-size: 20px;
    font-weight: bold;
}
</style>

<div class="form-grid-2">

    <!-- Basic Info -->
    <span class="section-title">Basic Information</span>

    <label>Age</label>
    <input type="number" name="age" placeholder="Age" required>

    <label>Gender</label>
    <select name="gender" required>
        <option value="">Select Gender</option>
        <option value="Male">Male</option>
        <option value="Female">Female</option>
        <option value="Other">Other</option>
    </select>

    <label>Marital Status</label>
    <select name="ever_married" required>
        <option value="">Select</option>
        <option value="Yes">Married</option>
        <option value="No">Unmarried</option>
    </select>

    <label>Work Type</label>
    <select name="work_type" required>
        <option value="">Select</option>
        <option value="Private">Private</option>
        <option value="Self-employed">Self-employed</option>
        <option value="Govt_job">Govt Job</option>
        <option value="Never_worked">Never Worked</option>
    </select>

    <label>Residence Type</label>
    <select name="Residence_type" required>
        <option value="">Select</option>
        <option value="Urban">Urban</option>
        <option value="Rural">Rural</option>
    </select>

    <label>Smoking Status</label>
    <select name="smoking_status" required>
        <option value="">Select</option>
        <option value="never smoked">Never Smoked</option>
        <option value="occasional">Occasional</option>
        <option value="daily">Daily</option>
        <option value="formerly smoked">Former Smoker</option>
        <option value="unknown">Unknown</option>
    </select>

    <label>Alcohol Consumption</label>
    <select name="alcohol" required>
        <option value="">Select</option>
        <option value="Never">Never</option>
        <option value="Occasional">Occasional</option>
        <option value="Weekly">Weekly</option>
        <option value="Daily">Daily</option>
        <option value="Unknown">Unknown</option>
    </select>

    <!-- Stress Section -->
    <span class="section-title">Stress Assessment</span>

    <label>Feel anxious/restless?</label>
    <select name="q1" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>

    <label>Trouble sleeping?</label>
    <select name="q2" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>

    <label>Pressure at work/home?</label>
    <select name="q3" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>

    <!-- Physical Activity -->
    <span class="section-title">Physical Activity</span>

    <label>Exercise 30 minutes/day?</label>
    <select name="p1" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>

    <label>Walk/cycle for transport?</label>
    <select name="p2" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>

    <label>Sit more than 8 hours/day?</label>
    <select name="p3" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>

    <label>Do you meditate?</label>
    <select name="meditation" required>
        <option value="">Select</option>
        <option value="Yes">Yes</option>
        <option value="No">No</option>
    </select>


<button type="submit">Next →</button>
</form>
</div>
</body>
</html>
