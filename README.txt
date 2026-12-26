HOSPITAL PATIENT DATABASE MANAGEMENT SYSTEM

Requirements:
- Python 3
- Flask

Run:
1. Extract this ZIP file.
2. Open Command Prompt in the extracted hospital_patient_database folder.
3. Run: py -m pip install -r requirements.txt
4. Run: py app.py
5. Open Chrome and visit: http://127.0.0.1:5000

The database hospital.db is created automatically on the first run.

Modules:
- Dashboard: total, admitted and discharged patient counts
- Patient registration and automatically generated patient ID
- Patient records, search by ID/name, update and delete
- Appointments: add and update appointment status
- Medical history: diagnosis, treatment and notes
- Billing: total, paid and outstanding balance

Patient age is calculated from date of birth.
Use dummy data only for testing. This starter project is not production-ready
for real hospital records; add authentication, authorization, secure hosting,
backups, audit logging and privacy/security controls before real use.
