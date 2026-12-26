
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import os
from datetime import date

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hospital.db")


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# CREATE AND UPDATE DATABASE
def init_db():
    conn = get_db()

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        dob TEXT NOT NULL,
        gender TEXT NOT NULL,
        phone TEXT NOT NULL,
        address TEXT,
        blood_group TEXT,
        disease TEXT,
        doctor TEXT,
        admission_date TEXT,
        discharge_date TEXT,
        room_number TEXT
    );

    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        appointment_date TEXT NOT NULL,
        appointment_time TEXT,
        doctor TEXT NOT NULL,
        reason TEXT,
        status TEXT DEFAULT 'Scheduled',
        FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS medical_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        visit_date TEXT NOT NULL,
        diagnosis TEXT NOT NULL,
        treatment TEXT,
        notes TEXT,
        FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS bills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        bill_date TEXT NOT NULL,
        description TEXT NOT NULL,
        amount REAL NOT NULL,
        paid REAL DEFAULT 0,
        FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS prescriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        history_id INTEGER NOT NULL,
        medicine_name TEXT NOT NULL,
        dosage TEXT,
        frequency TEXT,
        duration TEXT,
        instructions TEXT,
        FOREIGN KEY(history_id)
            REFERENCES medical_history(id) ON DELETE CASCADE
    );
    """)

    # Add new columns to existing medical_history table
    existing_columns = [
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(medical_history)"
        ).fetchall()
    ]

    new_columns = {
        "symptoms": "TEXT",
        "blood_pressure": "TEXT",
        "heart_rate": "TEXT",
        "temperature": "TEXT",
        "spo2": "TEXT",
        "weight": "TEXT",
        "height": "TEXT",
        "blood_sugar": "TEXT",
        "doctor": "TEXT"
    }

    for column, data_type in new_columns.items():
        if column not in existing_columns:
            conn.execute(
                f"ALTER TABLE medical_history ADD COLUMN {column} {data_type}"
            )

    conn.commit()
    conn.close()


# CALCULATE PATIENT AGE
def calculate_age(dob):
    if not dob:
        return ""

    try:
        born = date.fromisoformat(dob)
        today = date.today()
        return today.year - born.year - (
            (today.month, today.day) < (born.month, born.day)
        )
    except ValueError:
        return ""


# DASHBOARD
@app.route("/")
def dashboard():
    conn = get_db()

    total = conn.execute(
        "SELECT COUNT(*) FROM patients"
    ).fetchone()[0]

    admitted = conn.execute("""
        SELECT COUNT(*) FROM patients
        WHERE admission_date IS NOT NULL
        AND admission_date != ''
        AND (discharge_date IS NULL OR discharge_date = '')
    """).fetchone()[0]

    discharged = conn.execute("""
        SELECT COUNT(*) FROM patients
        WHERE discharge_date IS NOT NULL
        AND discharge_date != ''
    """).fetchone()[0]

    recent = conn.execute(
        "SELECT * FROM patients ORDER BY id DESC LIMIT 8"
    ).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total=total,
        admitted=admitted,
        discharged=discharged,
        recent=recent
    )


# VIEW PATIENTS
@app.route("/patients")
def patients():
    q = request.args.get("q", "").strip()
    conn = get_db()

    if q:
        rows = conn.execute("""
            SELECT * FROM patients
            WHERE CAST(id AS TEXT) LIKE ? OR name LIKE ?
            ORDER BY id DESC
        """, (f"%{q}%", f"%{q}%")).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM patients ORDER BY id DESC"
        ).fetchall()

    conn.close()

    return render_template(
        "patients.html",
        patients=rows,
        q=q,
        age=calculate_age
    )


# REGISTER PATIENT
@app.route("/patients/add", methods=["GET", "POST"])
def add_patient():
    if request.method == "POST":
        data = request.form

        required = ["name", "dob", "gender", "phone"]

        if any(not data.get(field, "").strip() for field in required):
            flash("Please fill in all required fields.", "error")
            return render_template(
                "patient_form.html",
                patient=data,
                page_title="Register Patient"
            )

        conn = get_db()

        conn.execute("""
            INSERT INTO patients
            (name, dob, gender, phone, address, blood_group, disease,
             doctor, admission_date, discharge_date, room_number)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["name"].strip(),
            data["dob"],
            data["gender"],
            data["phone"].strip(),
            data.get("address", ""),
            data.get("blood_group", ""),
            data.get("disease", ""),
            data.get("doctor", ""),
            data.get("admission_date", ""),
            data.get("discharge_date", ""),
            data.get("room_number", "")
        ))

        conn.commit()
        conn.close()

        flash("Patient registered successfully.", "success")
        return redirect(url_for("patients"))

    return render_template(
        "patient_form.html",
        patient={},
        page_title="Register Patient"
    )


# EDIT PATIENT
@app.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
def edit_patient(patient_id):
    conn = get_db()

    patient = conn.execute(
        "SELECT * FROM patients WHERE id=?",
        (patient_id,)
    ).fetchone()

    if not patient:
        conn.close()
        flash("Patient not found.", "error")
        return redirect(url_for("patients"))

    if request.method == "POST":
        data = request.form

        conn.execute("""
            UPDATE patients SET
            name=?, dob=?, gender=?, phone=?, address=?,
            blood_group=?, disease=?, doctor=?, admission_date=?,
            discharge_date=?, room_number=?
            WHERE id=?
        """, (
            data["name"].strip(),
            data["dob"],
            data["gender"],
            data["phone"].strip(),
            data.get("address", ""),
            data.get("blood_group", ""),
            data.get("disease", ""),
            data.get("doctor", ""),
            data.get("admission_date", ""),
            data.get("discharge_date", ""),
            data.get("room_number", ""),
            patient_id
        ))

        conn.commit()
        conn.close()

        flash("Patient details updated.", "success")
        return redirect(url_for("patients"))

    conn.close()

    return render_template(
        "patient_form.html",
        patient=patient,
        page_title="Update Patient"
    )


# DELETE PATIENT
@app.route("/patients/<int:patient_id>/delete", methods=["POST"])
def delete_patient(patient_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM patients WHERE id=?",
        (patient_id,)
    )

    conn.commit()
    conn.close()

    flash("Patient and related records deleted.", "success")
    return redirect(url_for("patients"))


# APPOINTMENTS
@app.route("/appointments", methods=["GET", "POST"])
def appointments():
    conn = get_db()

    if request.method == "POST":
        data = request.form

        conn.execute("""
            INSERT INTO appointments
            (patient_id, appointment_date, appointment_time,
             doctor, reason, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data["patient_id"],
            data["appointment_date"],
            data.get("appointment_time", ""),
            data["doctor"],
            data.get("reason", ""),
            data.get("status", "Scheduled")
        ))

        conn.commit()
        conn.close()

        flash("Appointment saved.", "success")
        return redirect(url_for("appointments"))

    rows = conn.execute("""
        SELECT a.*, p.name AS patient_name
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        ORDER BY a.appointment_date DESC, a.id DESC
    """).fetchall()

    patient_rows = conn.execute(
        "SELECT id, name FROM patients ORDER BY name"
    ).fetchall()

    conn.close()

    return render_template(
        "appointments.html",
        appointments=rows,
        patients=patient_rows
    )


# UPDATE APPOINTMENT STATUS
@app.route("/appointments/<int:item_id>/status", methods=["POST"])
def appointment_status(item_id):
    status = request.form.get("status", "Scheduled")

    if status not in ["Scheduled", "Completed", "Cancelled"]:
        status = "Scheduled"

    conn = get_db()

    conn.execute(
        "UPDATE appointments SET status=? WHERE id=?",
        (status, item_id)
    )

    conn.commit()
    conn.close()

    flash("Appointment status updated.", "success")
    return redirect(url_for("appointments"))


# ADD MEDICAL HISTORY AND PRESCRIPTIONS
@app.route("/history", methods=["GET", "POST"])
def history():
    conn = get_db()

    if request.method == "POST":
        data = request.form

        patient_id = data.get("patient_id")
        visit_date = data.get("visit_date")
        diagnosis = data.get("diagnosis")

        if not patient_id or not visit_date or not diagnosis:
            conn.close()
            flash("Patient, visit date and diagnosis are required.", "error")
            return redirect(url_for("history"))

        cursor = conn.execute("""
            INSERT INTO medical_history (
                patient_id, visit_date, diagnosis, treatment, notes,
                symptoms, blood_pressure, heart_rate, temperature,
                spo2, weight, height, blood_sugar, doctor
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            patient_id,
            visit_date,
            diagnosis,
            data.get("treatment", ""),
            data.get("notes", ""),
            data.get("symptoms", ""),
            data.get("blood_pressure", ""),
            data.get("heart_rate", ""),
            data.get("temperature", ""),
            data.get("spo2", ""),
            data.get("weight", ""),
            data.get("height", ""),
            data.get("blood_sugar", ""),
            data.get("doctor", "")
        ))

        history_id = cursor.lastrowid

        medicine_names = data.getlist("medicine_name[]")
        dosages = data.getlist("dosage[]")
        frequencies = data.getlist("frequency[]")
        durations = data.getlist("duration[]")
        instructions = data.getlist("instructions[]")

        for i, medicine in enumerate(medicine_names):
            medicine = medicine.strip()

            if medicine:
                conn.execute("""
                    INSERT INTO prescriptions (
                        history_id, medicine_name, dosage,
                        frequency, duration, instructions
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    history_id,
                    medicine,
                    dosages[i] if i < len(dosages) else "",
                    frequencies[i] if i < len(frequencies) else "",
                    durations[i] if i < len(durations) else "",
                    instructions[i] if i < len(instructions) else ""
                ))

        conn.commit()
        conn.close()

        flash("Visit and prescription history saved successfully.", "success")

        return redirect(
            url_for("patient_record", patient_id=patient_id)
        )

    rows = conn.execute("""
        SELECT h.*, p.name AS patient_name
        FROM medical_history h
        JOIN patients p ON p.id = h.patient_id
        ORDER BY h.visit_date DESC, h.id DESC
    """).fetchall()

    patient_rows = conn.execute(
        "SELECT id, name FROM patients ORDER BY name"
    ).fetchall()

    conn.close()

    return render_template(
        "history.html",
        histories=rows,
        patients=patient_rows
    )


# INDIVIDUAL PATIENT MEDICAL RECORD
@app.route("/patients/<int:patient_id>/record")
def patient_record(patient_id):
    conn = get_db()

    patient = conn.execute(
        "SELECT * FROM patients WHERE id=?",
        (patient_id,)
    ).fetchone()

    if not patient:
        conn.close()
        flash("Patient not found.", "error")
        return redirect(url_for("patients"))

    visits = conn.execute("""
        SELECT * FROM medical_history
        WHERE patient_id=?
        ORDER BY visit_date DESC, id DESC
    """, (patient_id,)).fetchall()

    prescriptions = {}

    for visit in visits:
        medicines = conn.execute("""
            SELECT * FROM prescriptions
            WHERE history_id=?
            ORDER BY id
        """, (visit["id"],)).fetchall()

        prescriptions[visit["id"]] = medicines

    conn.close()

    return render_template(
        "patient_record.html",
        patient=patient,
        visits=visits,
        prescriptions=prescriptions
    )


# BILLING
@app.route("/billing", methods=["GET", "POST"])
def billing():
    conn = get_db()

    if request.method == "POST":
        data = request.form

        try:
            amount = float(data["amount"])
            paid = float(data.get("paid", 0) or 0)
        except (ValueError, TypeError, KeyError):
            conn.close()
            flash("Enter valid billing amounts.", "error")
            return redirect(url_for("billing"))

        if amount < 0 or paid < 0 or paid > amount:
            conn.close()
            flash(
                "Paid amount cannot exceed total amount.",
                "error"
            )
            return redirect(url_for("billing"))

        conn.execute("""
            INSERT INTO bills
            (patient_id, bill_date, description, amount, paid)
            VALUES (?, ?, ?, ?, ?)
        """, (
            data["patient_id"],
            data["bill_date"],
            data["description"],
            amount,
            paid
        ))

        conn.commit()
        conn.close()

        flash("Bill saved.", "success")
        return redirect(url_for("billing"))

    rows = conn.execute("""
        SELECT b.*, p.name AS patient_name,
        (b.amount-b.paid) AS balance
        FROM bills b
        JOIN patients p ON p.id = b.patient_id
        ORDER BY b.bill_date DESC, b.id DESC
    """).fetchall()

    patient_rows = conn.execute(
        "SELECT id, name FROM patients ORDER BY name"
    ).fetchall()

    conn.close()

    return render_template(
        "billing.html",
        bills=rows,
        patients=patient_rows
    )


# INITIALIZE DATABASE
init_db()


# RUN APPLICATION
if __name__ == "__main__":
    app.run(debug=True)
