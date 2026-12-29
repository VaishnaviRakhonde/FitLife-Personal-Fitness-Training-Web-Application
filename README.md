# FitLife — Personal Fitness Training Web Application

A responsive Flask + MySQL fitness application with registration/login, user dashboard, BMI calculator, workout library, completion tracking and an admin panel.

## 1. Requirements
- Python 3.10+
- MySQL Server (MySQL Workbench is optional)
- A web browser

## 2. Setup
```bash
# Windows PowerShell, from this folder
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Create the database and sample workout data by running `schema.sql` in MySQL Workbench or:
```bash
mysql -u root -p < schema.sql
```
Copy `.env.example` to `.env`, then enter your MySQL password and a strong `SECRET_KEY`.

## 3. Run
```bash
python app.py
```
Open http://127.0.0.1:5000

Register a normal account. To make it an administrator, run this SQL in MySQL:
```sql
USE fitlife;
UPDATE users SET role='admin' WHERE email='your-email@example.com';
```
Sign out and sign in again. Admin users are sent to `/admin`.

## Features
- Modern responsive black / white / electric-yellow / violet interface
- Home page with fitness hero, workout categories and feature sections
- Secure password hashing, login, registration and logout
- User dashboard with BMI calculation and profile storage
- Workout library and completed-workout tracking
- Admin user management and workout creation
- MySQL database schema and sample workouts

## Notes
- BMI is a general screening measure, not a medical diagnosis.
- Replace the demo image URLs in `static/css/style.css` with licensed images of your choice before production.
- Set `debug=False`, use HTTPS, and use a strong secret key before deployment.
