
import os
import json
from functools import wraps
import math
import mysql.connector
from mysql.connector import Error

from dotenv import load_dotenv
from google import genai

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify
)
from pywebpush import webpush, WebPushException

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# ==================================================
# 1. APPLICATION CONFIGURATION
# ==================================================

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv(
    "SECRET_KEY",
    "change-this-secret-key-before-deployment"
)

app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

WORKOUT_CATEGORIES = [
    "Strength",
    "Cardio",
    "Yoga",
    "Flexibility",
    "Weight Loss",
    "Full Body"
]

WORKOUT_LEVELS = [
    "Beginner",
    "Intermediate",
    "Advanced"
]

# ==========================================
# PUSH NOTIFICATION CONFIGURATION
# ==========================================

app.config["VAPID_PUBLIC_KEY"] = os.getenv("VAPID_PUBLIC_KEY")
app.config["VAPID_PRIVATE_KEY"] = os.getenv("VAPID_PRIVATE_KEY")
app.config["VAPID_CLAIMS_EMAIL"] = os.getenv(
    "VAPID_CLAIMS_EMAIL",
    "mailto:admin@example.com"
)

# ==================================================
# 2. DATABASE CONNECTION
# ==================================================

def get_db():

    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "fitlife"),
        charset="utf8mb4",
        use_unicode=True
    )


def query(sql, params=(), fetch=False, commit=False):

    conn = None
    cur = None

    try:

        conn = get_db()
        cur = conn.cursor(dictionary=True)

        cur.execute(sql, params)

        if fetch:
            return cur.fetchall()

        result = cur.lastrowid

        if commit:
            conn.commit()

        return result

    except Exception:

        if conn is not None and conn.is_connected():
            conn.rollback()

        raise

    finally:

        if cur is not None:
            cur.close()

        if conn is not None and conn.is_connected():
            conn.close()


# ==================================================
# 3. AUTHENTICATION AND ROLE ACCESS
# ==================================================

def login_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):

            flash(
                "Please log in to continue.",
                "warning"
            )

            return redirect(url_for("login"))

        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):

            flash(
                "Please log in first.",
                "warning"
            )

            return redirect(url_for("login"))

        if session.get("role") != "admin":

            flash(
                "Admin access is required.",
                "danger"
            )

            return redirect(url_for("dashboard"))

        return fn(*args, **kwargs)

    return wrapper


def user_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):

            flash(
                "Please log in first.",
                "warning"
            )

            return redirect(url_for("login"))

        if session.get("role") != "user":

            flash(
                "This page is available only to users.",
                "danger"
            )

            return redirect(url_for("admin"))

        return fn(*args, **kwargs)

    return wrapper


# ==================================================
# 4. TEMPLATE VARIABLES
# ==================================================

@app.context_processor
def inject_user():

    return {
        "current_user": session.get("user_name"),
        "is_admin": session.get("role") == "admin",
        "is_user": session.get("role") == "user"
    }


# ==================================================
# 5. PUBLIC WEBSITE
# ==================================================

@app.route("/")
def home():

    return render_template(
        "public/home.html"
    )


# ==================================================
# 6. REGISTRATION
# ==================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if session.get("user_id"):

        if session.get("role") == "admin":
            return redirect(url_for("admin"))

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        if (
            not name
            or len(name) > 100
            or not email
            or len(email) > 190
            or len(password) < 8
        ):

            flash(
                "Enter a valid name and email, and a password "
                "with at least 8 characters.",
                "danger"
            )

            return render_template(
                "auth/auth.html",
                mode="register"
            )

        try:

            query(
                """
                INSERT INTO users
                (name, email, password_hash, role)
                VALUES (%s, %s, %s, 'user')
                """,
                (
                    name,
                    email,
                    generate_password_hash(password)
                ),
                commit=True
            )

            flash(
                "Account created successfully. Please log in.",
                "success"
            )

            return redirect(url_for("login"))

        except Error:

            app.logger.exception("Registration failed")

            flash(
                "That email may already be registered, "
                "or the database is unavailable.",
                "danger"
            )

    return render_template(
        "auth/auth.html",
        mode="register"
    )


# ==================================================
# 7. LOGIN
# ==================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if session.get("user_id"):

        if session.get("role") == "admin":
            return redirect(url_for("admin"))

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        try:

            users = query(
                """
                SELECT *
                FROM users
                WHERE email = %s
                AND is_active = 1
                LIMIT 1
                """,
                (email,),
                fetch=True
            )

            if users and check_password_hash(
                users[0]["password_hash"],
                password
            ):

                user = users[0]

                session.clear()

                session.update({
                    "user_id": user["id"],
                    "user_name": user["name"],
                    "role": user["role"]
                })

                flash(
                    f"Welcome, {user['name']}!",
                    "success"
                )

                if user["role"] == "admin":
                    return redirect(url_for("admin"))

                return redirect(url_for("dashboard"))

            flash(
                "Email or password is incorrect.",
                "danger"
            )

        except Error:

            app.logger.exception("Login database error")

            flash(
                "Database connection failed. "
                "Check your .env settings.",
                "danger"
            )

    return render_template(
        "auth/auth.html",
        mode="login"
    )


# ==================================================
# 8. LOGOUT
# ==================================================

@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash(
        "You have been signed out successfully.",
        "success"
    )

    return redirect(url_for("home"))


# ==================================================
# 9. USER DASHBOARD
# ==================================================

@app.route("/dashboard")
@user_required
def dashboard():

    try:

        profile = query(
            """
            SELECT *
            FROM profiles
            WHERE user_id = %s
            """,
            (session["user_id"],),
            fetch=True
        )

        workouts = query(
            """
            SELECT
                w.*,
                uw.completed_at
            FROM user_workouts uw
            JOIN workouts w
                ON w.id = uw.workout_id
            WHERE uw.user_id = %s
            ORDER BY uw.completed_at DESC
            LIMIT 5
            """,
            (session["user_id"],),
            fetch=True
        )

        stats = query(
            """
            SELECT COUNT(*) AS total
            FROM user_workouts
            WHERE user_id = %s
            """,
            (session["user_id"],),
            fetch=True
        )

        return render_template(
            "user/dashboard.html",
            profile=profile[0] if profile else None,
            workouts=workouts,
            total=stats[0]["total"] if stats else 0
        )

    except Error:

        app.logger.exception("Dashboard loading failed")

        flash(
            "Unable to load your dashboard.",
            "danger"
        )

        return render_template(
            "user/dashboard.html",
            profile=None,
            workouts=[],
            total=0
        )


# ==================================================
# 10. USER PROFILE UPDATE
# ==================================================

@app.route("/profile", methods=["POST"])
@user_required
def profile():

    try:

        height = float(
            request.form.get("height", 0)
        )

        weight = float(
            request.form.get("weight", 0)
        )

        age = int(
            request.form.get("age", 0)
        )

        if not (
            80 <= height <= 250
            and 20 <= weight <= 350
            and 10 <= age <= 110
        ):

            raise ValueError()

        query(
            """
            INSERT INTO profiles
            (user_id, height_cm, weight_kg, age)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                height_cm = VALUES(height_cm),
                weight_kg = VALUES(weight_kg),
                age = VALUES(age)
            """,
            (
                session["user_id"],
                height,
                weight,
                age
            ),
            commit=True
        )

        flash(
            "Your fitness profile was updated.",
            "success"
        )

    except (ValueError, TypeError):

        flash(
            "Please enter valid height, weight and age.",
            "danger"
        )

    except Error:

        app.logger.exception("Profile update failed")

        flash(
            "Unable to update your profile.",
            "danger"
        )

    return redirect(url_for("dashboard"))


# ==================================================
# 11. USER WORKOUT LIBRARY
# ==================================================

@app.route("/workouts")
@user_required
def workouts():

    try:

        items = query(
            """
            SELECT *
            FROM workouts
            ORDER BY category, title
            """,
            fetch=True
        )

        done = query(
            """
            SELECT workout_id
            FROM user_workouts
            WHERE user_id = %s
            """,
            (session["user_id"],),
            fetch=True
        )

        done_ids = {
            item["workout_id"]
            for item in done
        }

        return render_template(
            "user/workouts.html",
            workouts=items,
            done_ids=done_ids
        )

    except Error:

        app.logger.exception("Workout library failed")

        flash(
            "Unable to load workouts.",
            "danger"
        )

        return render_template(
            "user/workouts.html",
            workouts=[],
            done_ids=set()
        )


# ==================================================
# 12. COMPLETE WORKOUT
# ==================================================

@app.route(
    "/workouts/<int:workout_id>/complete",
    methods=["POST"]
)
@user_required
def complete_workout(workout_id):

    try:

        existing = query(
            """
            SELECT id, title
            FROM workouts
            WHERE id = %s
            """,
            (workout_id,),
            fetch=True
        )

        if not existing:

            flash(
                "Workout not found.",
                "warning"
            )

            return redirect(url_for("workouts"))

        query(
            """
            INSERT INTO user_workouts
            (user_id, workout_id)
            VALUES (%s, %s)
            """,
            (
                session["user_id"],
                workout_id
            ),
            commit=True
        )

        # Create automatic browser and in-app notification
        create_notification(
            session["user_id"],
            "Workout Completed",
            f"Congratulations! You completed {existing[0]['title']}. Keep up the great work!",
            "Workout"
        )

        flash(
            "Workout completed. Great work!",
            "success"
        )

    except Error:

        app.logger.exception("Workout completion failed")

        flash(
            "This workout may already be recorded.",
            "info"
        )

    return redirect(url_for("workouts"))


# ==================================================
# 13. USER FEEDBACK
# ==================================================

@app.route("/feedback", methods=["GET", "POST"])
@user_required
def user_feedback():

    if request.method == "POST":

        try:

            rating = int(
                request.form.get("rating", 0)
            )

        except (ValueError, TypeError):

            rating = 0

        message = request.form.get(
            "message", ""
        ).strip()

        if rating not in range(1, 6):

            flash(
                "Please select a rating from 1 to 5.",
                "danger"
            )

        elif not message:

            flash(
                "Please enter your feedback.",
                "danger"
            )

        elif len(message) > 2000:

            flash(
                "Feedback must be 2000 characters or fewer.",
                "danger"
            )

        else:

            try:

                query(
                    """
                    INSERT INTO feedback
                    (user_id, rating, message)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        session["user_id"],
                        rating,
                        message
                    ),
                    commit=True
                )

                flash(
                    "Thank you! Your feedback was submitted.",
                    "success"
                )

                return redirect(
                    url_for("user_feedback")
                )

            except Error:

                app.logger.exception("Feedback submission failed")

                flash(
                    "Could not submit feedback. Please try again.",
                    "danger"
                )

    return render_template(
        "user/feedback.html"
    )


# ==================================================
# 14. ADMIN DASHBOARD
# ==================================================

@app.route("/admin")
@admin_required
def admin():

    try:

        users = query(
            """
            SELECT
                id,
                name,
                email,
                role,
                is_active,
                created_at
            FROM users
            ORDER BY created_at DESC
            """,
            fetch=True
        )

        workouts = query(
            """
            SELECT *
            FROM workouts
            ORDER BY id DESC
            """,
            fetch=True
        )

        count = query(
            """
            SELECT COUNT(*) AS n
            FROM users
            """,
            fetch=True
        )

        return render_template(
            "admin/dashboard.html",
            users=users,
            workouts=workouts,
            user_count=count[0]["n"]
        )

    except Error:

        app.logger.exception("Admin dashboard failed")

        flash(
            "Unable to load admin dashboard.",
            "danger"
        )

        return redirect(url_for("home"))


# ==================================================
# 15. ADMIN MANAGE USERS
# ==================================================

@app.route("/admin/users")
@admin_required
def admin_users():

    try:

        users = query(
            """
            SELECT
                id,
                name,
                email,
                role,
                is_active,
                created_at
            FROM users
            ORDER BY created_at DESC
            """,
            fetch=True
        )

        return render_template(
            "admin/users.html",
            users=users
        )

    except Error:

        app.logger.exception("Manage users failed")

        flash(
            "Unable to load registered users. Check the database.",
            "danger"
        )

        return render_template(
            "admin/users.html",
            users=[]
        )


# ==================================================
# 16. ADMIN ENABLE / DISABLE USERS
# ==================================================

@app.route(
    "/admin/user/<int:user_id>/toggle",
    methods=["POST"]
)
@admin_required
def toggle_user(user_id):

    if user_id == session["user_id"]:

        flash(
            "You cannot deactivate your own admin account.",
            "warning"
        )

        return redirect(url_for("admin_users"))

    try:

        users = query(
            """
            SELECT id, is_active
            FROM users
            WHERE id = %s
            AND role = 'user'
            """,
            (user_id,),
            fetch=True
        )

        if not users:

            flash(
                "User not found or cannot be modified.",
                "warning"
            )

        else:

            new_status = 0 if users[0]["is_active"] else 1

            query(
                """
                UPDATE users
                SET is_active = %s
                WHERE id = %s
                AND role = 'user'
                """,
                (new_status, user_id),
                commit=True
            )

            flash(
                "User account enabled successfully."
                if new_status
                else "User account disabled successfully.",
                "success"
            )

    except Error:

        app.logger.exception("User status update failed")

        flash(
            "Could not update user status.",
            "danger"
        )

    return redirect(url_for("admin_users"))


# ==================================================
# 17. ADMIN MANAGE WORKOUTS
# ==================================================

@app.route("/admin/workouts")
@admin_required
def admin_workouts():

    try:

        workouts = query(
            """
            SELECT *
            FROM workouts
            ORDER BY id DESC
            """,
            fetch=True
        )

        return render_template(
            "admin/workouts.html",
            workouts=workouts,
            edit_workout=None
        )

    except Error:

        app.logger.exception("Manage workouts failed")

        flash(
            "Unable to load workouts. Check your database.",
            "danger"
        )

        return render_template(
            "admin/workouts.html",
            workouts=[],
            edit_workout=None
        )


# ==================================================
# 18. ADMIN ADD WORKOUT
# ==================================================

@app.route(
    "/admin/workout",
    methods=["POST"]
)
@admin_required
def add_workout():

    title = request.form.get(
        "title", ""
    ).strip()

    category = request.form.get(
        "category", ""
    ).strip()

    level = request.form.get(
        "level", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    try:

        duration = int(
            request.form.get("duration", 0)
        )

    except (ValueError, TypeError):

        duration = 0

    if (
        not title
        or len(title) > 150
        or not description
        or len(description) > 2000
        or category not in WORKOUT_CATEGORIES
        or level not in WORKOUT_LEVELS
        or not 5 <= duration <= 240
    ):

        flash(
            "Please enter valid workout details.",
            "danger"
        )

        return redirect(url_for("admin_workouts"))

    try:

        query(
            """
            INSERT INTO workouts
            (title, category, duration, level, description)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                title,
                category,
                duration,
                level,
                description
            ),
            commit=True
        )

        flash(
            "Workout added successfully!",
            "success"
        )

    except Error:

        app.logger.exception("Adding workout failed")

        flash(
            "Could not add workout. Please check the database.",
            "danger"
        )

    return redirect(url_for("admin_workouts"))


# ==================================================
# 18A. ADMIN EDIT WORKOUT
# ==================================================

@app.route(
    "/admin/workout/<int:workout_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_workout(workout_id):

    try:

        records = query(
            """
            SELECT *
            FROM workouts
            WHERE id = %s
            """,
            (workout_id,),
            fetch=True
        )

        if not records:

            flash(
                "Workout not found.",
                "warning"
            )

            return redirect(url_for("admin_workouts"))

        workout = records[0]

        if request.method == "POST":

            title = request.form.get(
                "title", ""
            ).strip()

            category = request.form.get(
                "category", ""
            ).strip()

            level = request.form.get(
                "level", ""
            ).strip()

            description = request.form.get(
                "description", ""
            ).strip()

            try:

                duration = int(
                    request.form.get("duration", 0)
                )

            except (ValueError, TypeError):

                duration = 0

            if (
                not title
                or len(title) > 150
                or not description
                or len(description) > 2000
                or category not in WORKOUT_CATEGORIES
                or level not in WORKOUT_LEVELS
                or not 5 <= duration <= 240
            ):

                flash(
                    "Please enter valid workout details.",
                    "danger"
                )

                workout.update({
                    "title": title,
                    "category": category,
                    "duration": duration,
                    "level": level,
                    "description": description
                })

            else:

                query(
                    """
                    UPDATE workouts
                    SET title = %s,
                        category = %s,
                        duration = %s,
                        level = %s,
                        description = %s
                    WHERE id = %s
                    """,
                    (
                        title,
                        category,
                        duration,
                        level,
                        description,
                        workout_id
                    ),
                    commit=True
                )

                flash(
                    "Workout updated successfully!",
                    "success"
                )

                return redirect(url_for("admin_workouts"))

        workouts = query(
            """
            SELECT *
            FROM workouts
            ORDER BY id DESC
            """,
            fetch=True
        )

        return render_template(
            "admin/workouts.html",
            workouts=workouts,
            edit_workout=workout
        )

    except Error:

        app.logger.exception("Editing workout failed")

        flash(
            "Could not edit workout.",
            "danger"
        )

        return redirect(url_for("admin_workouts"))


# ==================================================
# 18B. ADMIN DELETE WORKOUT
# ==================================================

@app.route(
    "/admin/workout/<int:workout_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_workout(workout_id):

    try:

        workout = query(
            """
            SELECT id
            FROM workouts
            WHERE id = %s
            """,
            (workout_id,),
            fetch=True
        )

        if not workout:

            flash(
                "Workout not found.",
                "warning"
            )

            return redirect(url_for("admin_workouts"))

        history = query(
            """
            SELECT COUNT(*) AS total
            FROM user_workouts
            WHERE workout_id = %s
            """,
            (workout_id,),
            fetch=True
        )

        if history[0]["total"] > 0:

            flash(
                "This workout has completion history and cannot be deleted.",
                "warning"
            )

        else:

            query(
                """
                DELETE FROM workouts
                WHERE id = %s
                """,
                (workout_id,),
                commit=True
            )

            flash(
                "Workout deleted successfully!",
                "success"
            )

    except Error:

        app.logger.exception("Deleting workout failed")

        flash(
            "Could not delete workout. Check its database relationships.",
            "danger"
        )

    return redirect(url_for("admin_workouts"))


# ==================================================
# 18C. USER WORKOUT PLANNER
# ==================================================

@app.route("/workout-planner")
@user_required
def workout_planner():

    try:
        plans = query(
            """
            SELECT *
            FROM workout_plans
            WHERE user_id = %s
            ORDER BY workout_date ASC, workout_time ASC
            """,
            (session["user_id"],),
            fetch=True
        )

        total = len(plans)
        completed = sum(
            1 for plan in plans
            if plan["status"] == "Completed"
        )
        pending = total - completed

        return render_template(
            "user/workout_planner.html",
            plans=plans,
            total=total,
            completed=completed,
            pending=pending
        )

    except Error:
        app.logger.exception("Workout planner loading failed")
        flash("Unable to load workout planner.", "danger")

        return render_template(
            "user/workout_planner.html",
            plans=[],
            total=0,
            completed=0,
            pending=0
        )


# ==================================================
# 18D. ADD WORKOUT PLAN
# ==================================================

@app.route("/workout-planner/add", methods=["POST"])
@user_required
def add_workout_plan():

    title = request.form.get("title", "").strip()
    category = request.form.get("category", "").strip()
    workout_date = request.form.get("workout_date", "").strip()
    workout_time = request.form.get("workout_time", "").strip()
    notes = request.form.get("notes", "").strip()

    try:
        duration = int(request.form.get("duration", 0))
    except (ValueError, TypeError):
        duration = 0

    allowed_categories = [
        "Strength", "Cardio", "Yoga",
        "Flexibility", "Weight Loss", "Full Body"
    ]

    from datetime import date, time

    try:
        selected_date = date.fromisoformat(workout_date)
        time.fromisoformat(workout_time)
        valid_date = selected_date >= date.today()
    except (ValueError, TypeError):
        valid_date = False

    if (
        not title
        or len(title) > 150
        or category not in allowed_categories
        or not valid_date
        or not 5 <= duration <= 240
        or len(notes) > 1000
    ):
        flash("Please enter valid workout plan details.", "danger")
        return redirect(url_for("workout_planner"))

    try:
        query(
            """
            INSERT INTO workout_plans
            (
                user_id,
                title,
                category,
                workout_date,
                workout_time,
                duration,
                notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["user_id"],
                title,
                category,
                workout_date,
                workout_time,
                duration,
                notes
            ),
            commit=True
        )

        flash("Workout plan added successfully!", "success")

    except Error:
        app.logger.exception("Adding workout plan failed")
        flash("Unable to save workout plan.", "danger")

    return redirect(url_for("workout_planner"))


# ==================================================
# 18E. COMPLETE WORKOUT PLAN
# ==================================================

@app.route(
    "/workout-planner/<int:plan_id>/complete",
    methods=["POST"]
)
@user_required
def complete_workout_plan(plan_id):

    try:
        result = query(
            """
            UPDATE workout_plans
            SET status = 'Completed'
            WHERE id = %s AND user_id = %s
            """,
            (plan_id, session["user_id"]),
            commit=True
        )

        flash("Workout marked as completed!", "success")

    except Error:
        app.logger.exception("Completing workout plan failed")
        flash("Unable to update workout plan.", "danger")

    return redirect(url_for("workout_planner"))


# ==================================================
# 18F. DELETE WORKOUT PLAN
# ==================================================

@app.route(
    "/workout-planner/<int:plan_id>/delete",
    methods=["POST"]
)
@user_required
def delete_workout_plan(plan_id):

    try:
        query(
            """
            DELETE FROM workout_plans
            WHERE id = %s AND user_id = %s
            """,
            (plan_id, session["user_id"]),
            commit=True
        )

        flash("Workout plan deleted successfully!", "success")

    except Error:
        app.logger.exception("Deleting workout plan failed")
        flash("Unable to delete workout plan.", "danger")

    return redirect(url_for("workout_planner"))



# ==================================================
# 18G. WEEKLY PLAN
# ==================================================

WEEK_DAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday"
]


@app.route("/weekly-plan")
@user_required
def weekly_plan():
    """Show the signed-in user's weekly workout schedule."""
    try:
        plans = query(
            """
            SELECT
                id, user_id, day_of_week, workout_title,
                category, workout_time, duration, notes,
                status, created_at
            FROM weekly_plans
            WHERE user_id = %s
            ORDER BY FIELD(
                day_of_week,
                'Monday', 'Tuesday', 'Wednesday', 'Thursday',
                'Friday', 'Saturday', 'Sunday'
            ), workout_time ASC, id ASC
            """,
            (session["user_id"],),
            fetch=True
        )

        total = len(plans)
        completed = sum(
            1 for plan in plans if plan["status"] == "Completed"
        )
        pending = total - completed

        plans_by_day = {day: [] for day in WEEK_DAYS}
        for plan in plans:
            plans_by_day[plan["day_of_week"]].append(plan)

        return render_template(
            "user/weekly_plan.html",
            plans=plans,
            plans_by_day=plans_by_day,
            week_days=WEEK_DAYS,
            categories=WORKOUT_CATEGORIES,
            total=total,
            completed=completed,
            pending=pending
        )

    except Error:
        app.logger.exception("Weekly plan loading failed")
        flash("Unable to load your weekly plan. Please check the database.", "danger")
        return render_template(
            "user/weekly_plan.html",
            plans=[],
            plans_by_day={day: [] for day in WEEK_DAYS},
            week_days=WEEK_DAYS,
            categories=WORKOUT_CATEGORIES,
            total=0,
            completed=0,
            pending=0
        )


# ==================================================
# 18H. ADD WEEKLY PLAN ITEM
# ==================================================

@app.route("/weekly-plan/add", methods=["POST"])
@user_required
def add_weekly_plan():

    day = request.form.get("day_of_week", "").strip()
    title = request.form.get("workout_title", "").strip()
    category = request.form.get("category", "").strip()
    workout_time = request.form.get("workout_time", "").strip()
    notes = request.form.get("notes", "").strip()

    try:
        duration = int(request.form.get("duration", 30))
    except (ValueError, TypeError):
        duration = 0

    try:
        from datetime import time as time_value
        time_value.fromisoformat(workout_time)
        valid_time = True
    except (ValueError, TypeError):
        valid_time = False

    if (
        day not in WEEK_DAYS
        or not title
        or len(title) > 150
        or category not in WORKOUT_CATEGORIES
        or not valid_time
        or not 5 <= duration <= 240
        or len(notes) > 1000
    ):
        flash("Please enter valid weekly workout details.", "danger")
        return redirect(url_for("weekly_plan"))

    try:
        query(
            """
            INSERT INTO weekly_plans
                (user_id, day_of_week, workout_title, category,
                 workout_time, duration, notes, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'Planned')
            """,
            (
                session["user_id"],
                day,
                title,
                category,
                workout_time,
                duration,
                notes
            ),
            commit=True
        )

        create_notification(
            session["user_id"],
            "Weekly Plan Updated",
            f"Your workout '{title}' has been added to your {day} weekly plan.",
            "Weekly Plan"
        )

        flash("Workout added to your weekly plan successfully!", "success")

    except Error:
        app.logger.exception("Adding weekly plan item failed")
        flash("Unable to save the weekly plan item. Please try again.", "danger")

    return redirect(url_for("weekly_plan"))


# ==================================================
# 18I. EDIT WEEKLY PLAN ITEM
# ==================================================

@app.route("/weekly-plan/<int:plan_id>/edit", methods=["POST"])
@user_required
def edit_weekly_plan(plan_id):

    day = request.form.get("day_of_week", "").strip()
    title = request.form.get("workout_title", "").strip()
    category = request.form.get("category", "").strip()
    workout_time = request.form.get("workout_time", "").strip()
    notes = request.form.get("notes", "").strip()

    try:
        duration = int(request.form.get("duration", 0))
    except (ValueError, TypeError):
        duration = 0

    try:
        from datetime import time as time_value
        time_value.fromisoformat(workout_time)
        valid_time = True
    except (ValueError, TypeError):
        valid_time = False

    if (
        day not in WEEK_DAYS
        or not title
        or len(title) > 150
        or category not in WORKOUT_CATEGORIES
        or not valid_time
        or not 5 <= duration <= 240
        or len(notes) > 1000
    ):
        flash("Please enter valid weekly workout details.", "danger")
        return redirect(url_for("weekly_plan"))

    try:
        existing = query(
            """
            SELECT id
            FROM weekly_plans
            WHERE id = %s AND user_id = %s
            """,
            (plan_id, session["user_id"]),
            fetch=True
        )

        if not existing:
            flash("Weekly plan item not found.", "warning")
            return redirect(url_for("weekly_plan"))

        query(
            """
            UPDATE weekly_plans
            SET day_of_week = %s,
                workout_title = %s,
                category = %s,
                workout_time = %s,
                duration = %s,
                notes = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                day,
                title,
                category,
                workout_time,
                duration,
                notes,
                plan_id,
                session["user_id"]
            ),
            commit=True
        )

        flash("Weekly plan updated successfully!", "success")

    except Error:
        app.logger.exception("Editing weekly plan item failed")
        flash("Unable to update the weekly plan item.", "danger")

    return redirect(url_for("weekly_plan"))


# ==================================================
# 18J. MARK WEEKLY PLAN ITEM AS COMPLETED
# ==================================================

@app.route("/weekly-plan/<int:plan_id>/complete", methods=["POST"])
@user_required
def complete_weekly_plan(plan_id):

    try:
        existing = query(
            """
            SELECT id
            FROM weekly_plans
            WHERE id = %s AND user_id = %s
            """,
            (plan_id, session["user_id"]),
            fetch=True
        )

        if not existing:
            flash("Weekly plan item not found.", "warning")
        else:
            query(
                """
                UPDATE weekly_plans
                SET status = 'Completed'
                WHERE id = %s AND user_id = %s
                """,
                (plan_id, session["user_id"]),
                commit=True
            )

            flash("Workout marked as completed. Great work!", "success")

    except Error:
        app.logger.exception("Completing weekly plan item failed")
        flash("Unable to update the weekly plan item.", "danger")

    return redirect(url_for("weekly_plan"))


# ==================================================
# 18K. DELETE WEEKLY PLAN ITEM
# ==================================================

@app.route("/weekly-plan/<int:plan_id>/delete", methods=["POST"])
@user_required
def delete_weekly_plan(plan_id):

    try:
        existing = query(
            """
            SELECT id
            FROM weekly_plans
            WHERE id = %s AND user_id = %s
            """,
            (plan_id, session["user_id"]),
            fetch=True
        )

        if not existing:
            flash("Weekly plan item not found.", "warning")
        else:
            query(
                """
                DELETE FROM weekly_plans
                WHERE id = %s AND user_id = %s
                """,
                (plan_id, session["user_id"]),
                commit=True
            )

            flash("Weekly plan item deleted successfully.", "success")

    except Error:
        app.logger.exception("Deleting weekly plan item failed")
        flash("Unable to delete the weekly plan item.", "danger")

    return redirect(url_for("weekly_plan"))


# ==================================================
# AI DIET PLANNER - GENERATE 7-DAY MEAL PLAN
# ==================================================

@app.route("/diet-planner/generate", methods=["POST"])
@user_required
def generate_diet_plan():

    user_id = session["user_id"]

    # ----------------------------------------------
    # 1. LOAD SAVED NUTRITION PROFILE
    # ----------------------------------------------

    try:
        profile_records = query(
            """
            SELECT age, height_cm, weight_kg
            FROM profiles
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        preference_records = query(
            """
            SELECT diet_preference, fitness_goal,
                   activity_level, allergies, additional_notes
            FROM diet_preferences
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        if not profile_records or not preference_records:
            flash(
                "Please save your nutrition profile first.",
                "warning"
            )
            return redirect(url_for("diet_planner"))

        profile = profile_records[0]
        preferences = preference_records[0]

    except Error:
        app.logger.exception("Loading diet profile for AI failed")
        flash("Unable to load your nutrition profile.", "danger")
        return redirect(url_for("diet_planner"))

    # ----------------------------------------------
    # 2. CHECK GEMINI API KEY
    # ----------------------------------------------

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        flash(
            "Gemini API key is missing. Please check your .env file.",
            "danger"
        )
        return redirect(url_for("diet_planner"))

    # ----------------------------------------------
    # 3. CREATE AI PROMPT
    # ----------------------------------------------

    prompt = f"""
You are FitLife AI, a responsible general wellness meal-planning assistant.

Create a practical 7-day meal plan using the following user details.

USER PROFILE:
Age: {profile['age']}
Height: {profile['height_cm']} cm
Weight: {profile['weight_kg']} kg

DIET PREFERENCES:
Diet: {preferences['diet_preference']}
Fitness Goal: {preferences['fitness_goal']}
Activity Level: {preferences['activity_level']}
Food Allergies: {preferences['allergies'] or 'None specified'}
Additional Preferences: {preferences['additional_notes'] or 'None'}

REQUIREMENTS:

1. Generate exactly 7 days, Monday through Sunday.
2. Each day must contain exactly four meals:
   Breakfast, Lunch, Snacks and Dinner.
3. Respect the selected diet preference.
4. Do not include any listed food allergens.
5. Use practical, affordable and commonly available foods.
6. Provide balanced meal suggestions.
7. Provide realistic approximate nutrition estimates.
8. Nutrition values must be non-negative numbers.
9. Do not prescribe extreme calorie restrictions.
10. Do not make medical claims.

Return ONLY valid JSON in this structure:

{{
  "plan_title": "Your Personalized 7-Day Meal Plan",
  "days": [
    {{
      "day_number": 1,
      "day_name": "Monday",
      "meals": [
        {{
          "meal_type": "Breakfast",
          "food_name": "Example meal",
          "calories": 350,
          "protein": 15,
          "carbohydrates": 45,
          "fats": 10
        }},
        {{
          "meal_type": "Lunch",
          "food_name": "Example meal",
          "calories": 450,
          "protein": 20,
          "carbohydrates": 55,
          "fats": 12
        }},
        {{
          "meal_type": "Snacks",
          "food_name": "Example snack",
          "calories": 150,
          "protein": 8,
          "carbohydrates": 18,
          "fats": 5
        }},
        {{
          "meal_type": "Dinner",
          "food_name": "Example dinner",
          "calories": 400,
          "protein": 20,
          "carbohydrates": 40,
          "fats": 12
        }}
      ]
    }}
  ]
}}
"""

    try:

        # ------------------------------------------
        # 4. GENERATE MEAL PLAN USING GEMINI
        # ------------------------------------------

        client = genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        response_text = response.text

        if not response_text:
            raise ValueError("Gemini returned an empty response.")

        response_text = response_text.strip()

        # Remove Markdown JSON fences
        if response_text.startswith("```"):
            response_text = response_text.split("\n", 1)[-1]
            response_text = response_text.rsplit("```", 1)[0].strip()

        meal_plan = json.loads(response_text)

        if not isinstance(meal_plan, dict):
            raise ValueError("AI returned an invalid meal plan.")

        plan_title = str(
            meal_plan.get(
                "plan_title",
                "Personalized Meal Plan"
            )
        ).strip()[:150]

        days = meal_plan.get("days")

        expected_days = [
            "Monday", "Tuesday", "Wednesday",
            "Thursday", "Friday", "Saturday", "Sunday"
        ]

        expected_meals = [
            "Breakfast", "Lunch", "Snacks", "Dinner"
        ]

        if not plan_title or not isinstance(days, list) or len(days) != 7:
            raise ValueError("AI did not generate a valid 7-day plan.")

        validated_meals = []

        # ------------------------------------------
        # 5. VALIDATE ALL GENERATED MEALS
        # ------------------------------------------

        for index, day in enumerate(days):

            if not isinstance(day, dict):
                raise ValueError("Invalid day information generated.")

            if day.get("day_number") != index + 1:
                raise ValueError("Generated day sequence is invalid.")

            if day.get("day_name") != expected_days[index]:
                raise ValueError("Generated day names are invalid.")

            meals = day.get("meals")

            if not isinstance(meals, list) or len(meals) != 4:
                raise ValueError("Each day must contain four meals.")

            meal_types_found = []

            for meal in meals:

                if not isinstance(meal, dict):
                    raise ValueError("Invalid meal information generated.")

                meal_type = meal.get("meal_type")
                food_name = str(
                    meal.get("food_name", "")
                ).strip()

                if meal_type not in expected_meals:
                    raise ValueError("Invalid meal type generated.")

                if meal_type in meal_types_found:
                    raise ValueError("Duplicate meal type generated.")

                if not food_name or len(food_name) > 255:
                    raise ValueError("Invalid food name generated.")

                meal_types_found.append(meal_type)

                nutrition = {}

                for field in [
                    "calories",
                    "protein",
                    "carbohydrates",
                    "fats"
                ]:

                    try:
                        value = float(meal.get(field, 0))
                    except (ValueError, TypeError):
                        raise ValueError(
                            f"Invalid {field} value generated."
                        )

                    if not math.isfinite(value) or value < 0 or value > 10000:
                        raise ValueError(
                            "Invalid nutrition values generated."
                        )

                    nutrition[field] = value

                validated_meals.append((
                    index + 1,
                    expected_days[index],
                    meal_type,
                    food_name,
                    int(round(nutrition["calories"])),
                    nutrition["protein"],
                    nutrition["carbohydrates"],
                    nutrition["fats"]
                ))

            if set(meal_types_found) != set(expected_meals):
                raise ValueError("Required meals are missing.")

        # ------------------------------------------
        # 6. SAVE COMPLETE PLAN IN MYSQL
        # ------------------------------------------

        conn = None
        cursor = None

        try:

            conn = get_db()
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT INTO diet_plans
                (
                    user_id,
                    diet_preference,
                    fitness_goal,
                    activity_level,
                    allergies,
                    additional_notes,
                    plan_title
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    preferences["diet_preference"],
                    preferences["fitness_goal"],
                    preferences["activity_level"],
                    preferences["allergies"],
                    preferences["additional_notes"],
                    plan_title
                )
            )

            diet_plan_id = cursor.lastrowid

            meal_sql = """
                INSERT INTO diet_plan_meals
                (
                    diet_plan_id,
                    day_number,
                    day_name,
                    meal_type,
                    food_name,
                    calories,
                    protein,
                    carbohydrates,
                    fats
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            for meal in validated_meals:

                cursor.execute(
                    meal_sql,
                    (diet_plan_id, *meal)
                )

            conn.commit()

        except Exception:

            if conn and conn.is_connected():
                conn.rollback()

            raise

        finally:

            if cursor:
                cursor.close()

            if conn and conn.is_connected():
                conn.close()

        # ------------------------------------------
        # 7. OPEN THE NEWLY GENERATED PLAN
        # ------------------------------------------

        flash(
            "Your personalized 7-day AI meal plan was generated and saved successfully!",
            "success"
        )

        return redirect(
            url_for(
                "diet_plan_detail",
                plan_id=diet_plan_id
            )
        )

    except (ValueError, TypeError, json.JSONDecodeError) as error:

        app.logger.exception("AI diet plan validation failed")

        flash(
            f"Could not generate a valid meal plan: {error}",
            "danger"
        )

    except Error:

        app.logger.exception("Saving AI diet plan to MySQL failed")

        flash(
            "Unable to save your AI meal plan. Please check your database.",
            "danger"
        )

    except Exception:

        app.logger.exception("Gemini AI diet plan generation failed")

        flash(
            "FitLife AI is temporarily unavailable. Please try again.",
            "danger"
        )

    return redirect(url_for("diet_planner"))


# ==================================================
# AI DIET PLANNER - NUTRITION PROFILE
# ==================================================

@app.route("/diet-planner", methods=["GET", "POST"])
@user_required
def diet_planner():

    user_id = session["user_id"]

    if request.method == "POST":

        try:
            age = int(request.form.get("age", 0))
            height = float(request.form.get("height", 0))
            weight = float(request.form.get("weight", 0))

            diet_preference = request.form.get(
                "diet_preference", ""
            ).strip()

            fitness_goal = request.form.get(
                "fitness_goal", ""
            ).strip()

            activity_level = request.form.get(
                "activity_level", ""
            ).strip()

            allergies = request.form.get(
                "allergies", ""
            ).strip()

            additional_notes = request.form.get(
                "additional_notes", ""
            ).strip()

            allowed_diets = [
                "Vegetarian",
                "Vegan",
                "Non-Vegetarian"
            ]

            allowed_goals = [
                "Weight Loss",
                "Weight Gain",
                "Muscle Gain",
                "Healthy Lifestyle"
            ]

            allowed_activity = [
                "Sedentary",
                "Lightly Active",
                "Moderately Active",
                "Very Active"
            ]

            if not 18 <= age <= 100:
                raise ValueError("Please enter a valid age.")

            if not math.isfinite(height) or not 100 <= height <= 250:
                raise ValueError("Please enter a valid height.")

            if not math.isfinite(weight) or not 25 <= weight <= 300:
                raise ValueError("Please enter a valid weight.")

            if diet_preference not in allowed_diets:
                raise ValueError("Please select a valid diet preference.")

            if fitness_goal not in allowed_goals:
                raise ValueError("Please select a valid fitness goal.")

            if activity_level not in allowed_activity:
                raise ValueError("Please select a valid activity level.")

            if len(allergies) > 1000 or len(additional_notes) > 1000:
                raise ValueError("Your additional information is too long.")

            # Save personal information
            query(
                """
                INSERT INTO profiles
                    (user_id, age, height_cm, weight_kg)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    age = VALUES(age),
                    height_cm = VALUES(height_cm),
                    weight_kg = VALUES(weight_kg)
                """,
                (user_id, age, height, weight),
                commit=True
            )

            # Save diet preferences
            query(
                """
                INSERT INTO diet_preferences
                (
                    user_id,
                    diet_preference,
                    fitness_goal,
                    activity_level,
                    allergies,
                    additional_notes
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    diet_preference = VALUES(diet_preference),
                    fitness_goal = VALUES(fitness_goal),
                    activity_level = VALUES(activity_level),
                    allergies = VALUES(allergies),
                    additional_notes = VALUES(additional_notes)
                """,
                (
                    user_id,
                    diet_preference,
                    fitness_goal,
                    activity_level,
                    allergies,
                    additional_notes
                ),
                commit=True
            )

            flash("Nutrition profile saved successfully!", "success")

            return redirect(url_for("diet_planner"))

        except (ValueError, TypeError) as error:
            flash(str(error), "danger")

        except Error:
            app.logger.exception("Saving nutrition profile failed")
            flash(
                "Unable to save your nutrition profile. Please try again.",
                "danger"
            )

    # Load saved nutrition profile
    try:
        profile_records = query(
            """
            SELECT age, height_cm, weight_kg
            FROM profiles
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        preference_records = query(
            """
            SELECT diet_preference,
                   fitness_goal,
                   activity_level,
                   allergies,
                   additional_notes
            FROM diet_preferences
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        # Load previous AI meal plans
        diet_plans = query(
            """
            SELECT id,
                   plan_title,
                   fitness_goal,
                   diet_preference,
                   created_at
            FROM diet_plans
            WHERE user_id = %s
            ORDER BY created_at DESC
            """,
            (user_id,),
            fetch=True
        )

        profile = profile_records[0] if profile_records else None

        preferences = (
            preference_records[0]
            if preference_records else None
        )

        return render_template(
            "user/diet_planner.html",
            profile=profile,
            preferences=preferences,
            diet_plans=diet_plans,
            selected_plan=None,
            plan_meals=None
        )

    except Error:
        app.logger.exception("Loading nutrition profile failed")

        flash(
            "Unable to load your nutrition profile.",
            "danger"
        )

        return redirect(url_for("nutrition"))


# ==================================================
# AI DIET PLANNER - VIEW SAVED MEAL PLAN
# ==================================================

@app.route("/diet-planner/<int:plan_id>")
@user_required
def diet_plan_detail(plan_id):

    user_id = session["user_id"]

    try:

        # Check plan ownership
        plan_records = query(
            """
            SELECT *
            FROM diet_plans
            WHERE id = %s AND user_id = %s
            """,
            (plan_id, user_id),
            fetch=True
        )

        if not plan_records:
            flash("Meal plan not found.", "danger")
            return redirect(url_for("diet_planner"))

        selected_plan = plan_records[0]

        # Get all meals belonging to this plan
        meals = query(
            """
            SELECT day_number,
                   day_name,
                   meal_type,
                   food_name,
                   calories,
                   protein,
                   carbohydrates,
                   fats
            FROM diet_plan_meals
            WHERE diet_plan_id = %s
            ORDER BY day_number,
            FIELD(
                meal_type,
                'Breakfast',
                'Lunch',
                'Snacks',
                'Dinner'
            )
            """,
            (plan_id,),
            fetch=True
        )

        # Organize meals day-wise
        plan_meals = []

        for day_number in range(1, 8):

            day_rows = [
                meal for meal in meals
                if meal["day_number"] == day_number
            ]

            if day_rows:
                plan_meals.append({
                    "day_name": day_rows[0]["day_name"],
                    "meals": day_rows
                })

        # Load profile and preferences
        profile_records = query(
            """
            SELECT age, height_cm, weight_kg
            FROM profiles
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        preference_records = query(
            """
            SELECT *
            FROM diet_preferences
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        # Load history
        diet_plans = query(
            """
            SELECT id,
                   plan_title,
                   fitness_goal,
                   diet_preference,
                   created_at
            FROM diet_plans
            WHERE user_id = %s
            ORDER BY created_at DESC
            """,
            (user_id,),
            fetch=True
        )

        return render_template(
            "user/diet_planner.html",
            profile=profile_records[0] if profile_records else None,
            preferences=preference_records[0] if preference_records else None,
            diet_plans=diet_plans,
            selected_plan=selected_plan,
            plan_meals=plan_meals
        )

    except Error:
        app.logger.exception("Loading saved meal plan failed")

        flash(
            "Unable to load this meal plan. Please try again.",
            "danger"
        )

        return redirect(url_for("diet_planner"))


# ==================================================
# 18L. NUTRITION MODULE
# ==================================================

@app.route("/nutrition")
@user_required
def nutrition():

    from datetime import date

    today = date.today().isoformat()
    selected_date = request.args.get("date", today)

    try:
        date.fromisoformat(selected_date)

        if selected_date > today:
            selected_date = today

    except (ValueError, TypeError):
        selected_date = today

    try:
        meals = query(
            """
            SELECT *
            FROM nutrition_logs
            WHERE user_id = %s
            AND meal_date = %s
            ORDER BY FIELD(
                meal_type,
                'Breakfast',
                'Lunch',
                'Dinner',
                'Snacks'
            ), created_at DESC
            """,
            (session["user_id"], selected_date),
            fetch=True
        )

        totals = query(
            """
            SELECT
                COALESCE(SUM(calories), 0) AS calories,
                COALESCE(SUM(protein), 0) AS protein,
                COALESCE(SUM(carbohydrates), 0) AS carbohydrates,
                COALESCE(SUM(fats), 0) AS fats
            FROM nutrition_logs
            WHERE user_id = %s
            AND meal_date = %s
            """,
            (session["user_id"], selected_date),
            fetch=True
        )

        return render_template(
            "user/nutrition.html",
            meals=meals,
            totals=totals[0],
            selected_date=selected_date
        )

    except Error:
        app.logger.exception("Nutrition page loading failed")

        flash("Unable to load nutrition records.", "danger")

        return render_template(
            "user/nutrition.html",
            meals=[],
            totals={
                "calories": 0,
                "protein": 0,
                "carbohydrates": 0,
                "fats": 0
            },
            selected_date=selected_date
        )


# ==================================================
# 18M. ADD NUTRITION / MEAL RECORD
# ==================================================

@app.route("/nutrition/add", methods=["POST"])
@user_required
def add_nutrition():

    from datetime import date

    meal_type = request.form.get("meal_type", "").strip()
    food_name = request.form.get("food_name", "").strip()
    meal_date = request.form.get("meal_date", "").strip()
    notes = request.form.get("notes", "").strip()

    allowed_meals = [
        "Breakfast",
        "Lunch",
        "Dinner",
        "Snacks"
    ]

    try:
        calories = int(request.form.get("calories", 0))
        protein = float(request.form.get("protein", 0))
        carbohydrates = float(request.form.get("carbohydrates", 0))
        fats = float(request.form.get("fats", 0))

    except (ValueError, TypeError):
        flash("Please enter valid nutrition values.", "danger")
        return redirect(url_for("nutrition"))

    try:
        date.fromisoformat(meal_date)
        valid_date = meal_date <= date.today().isoformat()

    except (ValueError, TypeError):
        valid_date = False

    valid_numbers = (
        math.isfinite(protein)
        and math.isfinite(carbohydrates)
        and math.isfinite(fats)
    )

    if (
        meal_type not in allowed_meals
        or not food_name
        or len(food_name) > 150
        or not valid_date
        or not valid_numbers
        or not 0 <= calories <= 10000
        or not 0 <= protein <= 1000
        or not 0 <= carbohydrates <= 1000
        or not 0 <= fats <= 1000
        or len(notes) > 1000
    ):

        flash(
            "Please enter valid meal details. Future dates and negative values are not allowed.",
            "danger"
        )

        return redirect(url_for("nutrition"))

    try:

        query(
            """
            INSERT INTO nutrition_logs
            (
                user_id,
                meal_type,
                food_name,
                calories,
                protein,
                carbohydrates,
                fats,
                meal_date,
                notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["user_id"],
                meal_type,
                food_name,
                calories,
                protein,
                carbohydrates,
                fats,
                meal_date,
                notes
            ),
            commit=True
        )

        flash("Meal added successfully!", "success")

    except Error:

        app.logger.exception("Adding nutrition record failed")

        flash(
            "Unable to save your meal. Please try again.",
            "danger"
        )

    return redirect(
        url_for("nutrition", date=meal_date)
    )


# ==================================================
# 18N. DELETE NUTRITION RECORD
# ==================================================

@app.route("/nutrition/<int:meal_id>/delete", methods=["POST"])
@user_required
def delete_nutrition(meal_id):

    try:

        existing = query(
            """
            SELECT id, meal_date
            FROM nutrition_logs
            WHERE id = %s
            AND user_id = %s
            """,
            (
                meal_id,
                session["user_id"]
            ),
            fetch=True
        )

        if not existing:

            flash(
                "Nutrition record not found.",
                "warning"
            )

            return redirect(url_for("nutrition"))

        meal_date = existing[0]["meal_date"].isoformat()

        query(
            """
            DELETE FROM nutrition_logs
            WHERE id = %s
            AND user_id = %s
            """,
            (
                meal_id,
                session["user_id"]
            ),
            commit=True
        )

        flash(
            "Meal record deleted successfully!",
            "success"
        )

        return redirect(
            url_for("nutrition", date=meal_date)
        )

    except Error:

        app.logger.exception("Deleting nutrition record failed")

        flash(
            "Unable to delete nutrition record.",
            "danger"
        )

        return redirect(url_for("nutrition"))


# ==================================================
# 18O. BMI CALCULATOR
# ==================================================

@app.route("/bmi-calculator", methods=["GET"])
@user_required
def bmi_calculator():

    try:

        records = query(
            """
            SELECT
                id,
                height_cm,
                weight_kg,
                bmi,
                category,
                recorded_at
            FROM bmi_records
            WHERE user_id = %s
            ORDER BY recorded_at DESC
            LIMIT 20
            """,
            (session["user_id"],),
            fetch=True
        )

        latest = records[0] if records else None

        return render_template(
            "user/bmi_calculator.html",
            records=records,
            latest=latest
        )

    except Error:

        app.logger.exception("BMI records loading failed")

        flash(
            "Unable to load BMI records. Please check the database.",
            "danger"
        )

        return render_template(
            "user/bmi_calculator.html",
            records=[],
            latest=None
        )


# ==================================================
# 18P. CALCULATE AND SAVE BMI
# ==================================================

@app.route("/bmi-calculator/calculate", methods=["POST"])
@user_required
def calculate_bmi():

    try:

        height = float(request.form.get("height", 0))
        weight = float(request.form.get("weight", 0))

        if (
            not math.isfinite(height)
            or not math.isfinite(weight)
            or not (80 <= height <= 250)
            or not (20 <= weight <= 350)
        ):
            raise ValueError("Invalid height or weight.")

        height_m = height / 100
        bmi = round(weight / (height_m ** 2), 2)

        if bmi < 18.5:
            category = "Underweight"

        elif bmi < 25:
            category = "Normal"

        elif bmi < 30:
            category = "Overweight"

        else:
            category = "Obese"

        query(
            """
            INSERT INTO bmi_records
                (user_id, height_cm, weight_kg, bmi, category)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                session["user_id"],
                height,
                weight,
                bmi,
                category
            ),
            commit=True
        )

        flash(
            f"Your BMI is {bmi}. Category: {category}.",
            "success"
        )

    except (ValueError, TypeError):

        flash(
            "Please enter valid height and weight.",
            "danger"
        )

    except Error:

        app.logger.exception("BMI calculation saving failed")

        flash(
            "Unable to save your BMI record.",
            "danger"
        )

    return redirect(url_for("bmi_calculator"))


# ==================================================
# 18Q. PROGRESS ANALYTICS
# ==================================================

@app.route("/progress-analytics")
@user_required
def progress_analytics():

    user_id = session["user_id"]

    try:

        # Total completed workouts
        workout_result = query(
            """
            SELECT COUNT(*) AS total
            FROM user_workouts
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        total_workouts = (
            workout_result[0]["total"]
            if workout_result else 0
        )

        # Completed weekly plans
        plan_result = query(
            """
            SELECT COUNT(*) AS total
            FROM weekly_plans
            WHERE user_id = %s
            AND status = 'Completed'
            """,
            (user_id,),
            fetch=True
        )

        completed_plans = (
            plan_result[0]["total"]
            if plan_result else 0
        )

        # Total calories consumed in the last 7 days
        calorie_result = query(
            """
            SELECT COALESCE(SUM(calories), 0) AS total
            FROM nutrition_logs
            WHERE user_id = %s
            AND meal_date >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
            AND meal_date <= CURDATE()
            """,
            (user_id,),
            fetch=True
        )

        weekly_calories = (
            calorie_result[0]["total"]
            if calorie_result else 0
        )

        # Latest BMI record
        bmi_result = query(
            """
            SELECT bmi, category, recorded_at
            FROM bmi_records
            WHERE user_id = %s
            ORDER BY recorded_at DESC
            LIMIT 1
            """,
            (user_id,),
            fetch=True
        )

        latest_bmi = bmi_result[0] if bmi_result else None

        # Workout activity for the last 7 days
        activity_result = query(
            """
            SELECT
                DATE(completed_at) AS workout_date,
                COUNT(*) AS total
            FROM user_workouts
            WHERE user_id = %s
            AND completed_at >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
            AND completed_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY)
            GROUP BY DATE(completed_at)
            ORDER BY workout_date
            """,
            (user_id,),
            fetch=True
        )

        activity_labels = [
            row["workout_date"].strftime("%d %b")
            for row in activity_result
            if row["workout_date"] is not None
        ]

        activity_values = [
            row["total"]
            for row in activity_result
            if row["workout_date"] is not None
        ]

        return render_template(
            "user/progress_analytics.html",
            total_workouts=total_workouts,
            completed_plans=completed_plans,
            weekly_calories=weekly_calories,
            latest_bmi=latest_bmi,
            activity_labels=activity_labels,
            activity_values=activity_values
        )

    except Error:

        app.logger.exception("Progress analytics loading failed")

        flash(
            "Unable to load progress analytics.",
            "danger"
        )

        return render_template(
            "user/progress_analytics.html",
            total_workouts=0,
            completed_plans=0,
            weekly_calories=0,
            latest_bmi=None,
            activity_labels=[],
            activity_values=[]
        )


# ==================================================
# 18R. MY PROFILE
# ==================================================

@app.route("/my-profile", methods=["GET"])
@user_required
def my_profile():

    user_id = session["user_id"]

    try:

        profile_data = query(
            """
            SELECT
                u.id,
                u.name,
                u.email,
                u.created_at,
                p.age,
                p.height_cm,
                p.weight_kg,
                p.updated_at
            FROM users u
            LEFT JOIN profiles p
                ON u.id = p.user_id
            WHERE u.id = %s
            """,
            (user_id,),
            fetch=True
        )

        if not profile_data:

            flash("User profile not found.", "danger")

            return redirect(url_for("dashboard"))

        profile = profile_data[0]

        return render_template(
            "user/my_profile.html",
            profile=profile
        )

    except Error:

        app.logger.exception("Profile loading failed")

        flash(
            "Unable to load your profile.",
            "danger"
        )

        return redirect(url_for("dashboard"))


# ==================================================
# 18S. UPDATE MY PROFILE
# ==================================================

@app.route("/my-profile/update", methods=["POST"])
@user_required
def update_my_profile():

    user_id = session["user_id"]

    name = request.form.get("name", "").strip()
    age_input = request.form.get("age", "").strip()
    height_input = request.form.get("height_cm", "").strip()
    weight_input = request.form.get("weight_kg", "").strip()

    try:

        if not name or len(name) > 100:
            raise ValueError("Please enter a valid name.")

        age = int(age_input) if age_input else None
        height = float(height_input) if height_input else None
        weight = float(weight_input) if weight_input else None

        if age is not None and not 13 <= age <= 120:
            raise ValueError("Invalid age.")

        if height is not None and (
            not math.isfinite(height) or not 80 <= height <= 250
        ):
            raise ValueError("Invalid height.")

        if weight is not None and (
            not math.isfinite(weight) or not 20 <= weight <= 350
        ):
            raise ValueError("Invalid weight.")

        # Update user's name
        query(
            """
            UPDATE users
            SET name = %s
            WHERE id = %s
            """,
            (name, user_id),
            commit=True
        )

        # Insert or update profile details
        query(
            """
            INSERT INTO profiles
                (user_id, age, height_cm, weight_kg)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                age = VALUES(age),
                height_cm = VALUES(height_cm),
                weight_kg = VALUES(weight_kg)
            """,
            (user_id, age, height, weight),
            commit=True
        )

        session["user_name"] = name

        flash(
            "Your profile has been updated successfully.",
            "success"
        )

    except (ValueError, TypeError):

        flash(
            "Please enter valid profile details.",
            "danger"
        )

    except Error:

        app.logger.exception("Profile update failed")

        flash(
            "Unable to update your profile. Please try again.",
            "danger"
        )

    return redirect(url_for("my_profile"))


# ==================================================
# 18T. NOTIFICATIONS
# ==================================================

@app.route("/notifications", methods=["GET"])
@user_required
def notifications():

    user_id = session["user_id"]

    try:

        notification_records = query(
            """
            SELECT
                id,
                title,
                message,
                notification_type,
                is_read,
                created_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            """,
            (user_id,),
            fetch=True
        )

        unread_result = query(
            """
            SELECT COUNT(*) AS total
            FROM notifications
            WHERE user_id = %s
            AND is_read = 0
            """,
            (user_id,),
            fetch=True
        )

        unread_count = (
            unread_result[0]["total"]
            if unread_result else 0
        )

        return render_template(
            "user/notifications.html",
            notifications=notification_records,
            unread_count=unread_count
        )

    except Error:

        app.logger.exception("Notifications loading failed")

        flash(
            "Unable to load notifications.",
            "danger"
        )

        return render_template(
            "user/notifications.html",
            notifications=[],
            unread_count=0
        )


# ==================================================
# 18U. MARK NOTIFICATION AS READ
# ==================================================

@app.route("/notifications/<int:notification_id>/read", methods=["POST"])
@user_required
def mark_notification_read(notification_id):

    try:

        query(
            """
            UPDATE notifications
            SET is_read = 1
            WHERE id = %s
            AND user_id = %s
            """,
            (notification_id, session["user_id"]),
            commit=True
        )

        flash(
            "Notification marked as read.",
            "success"
        )

    except Error:

        app.logger.exception("Mark notification as read failed")

        flash(
            "Unable to update notification.",
            "danger"
        )

    return redirect(url_for("notifications"))


# ==================================================
# 18V. MARK ALL NOTIFICATIONS AS READ
# ==================================================

@app.route("/notifications/read-all", methods=["POST"])
@user_required
def mark_all_notifications_read():

    try:

        query(
            """
            UPDATE notifications
            SET is_read = 1
            WHERE user_id = %s
            AND is_read = 0
            """,
            (session["user_id"],),
            commit=True
        )

        flash(
            "All notifications marked as read.",
            "success"
        )

    except Error:

        app.logger.exception("Mark all notifications as read failed")

        flash(
            "Unable to update notifications.",
            "danger"
        )

    return redirect(url_for("notifications"))


# ==================================================
# 18W. DELETE NOTIFICATION
# ==================================================

@app.route("/notifications/<int:notification_id>/delete", methods=["POST"])
@user_required
def delete_notification(notification_id):

    try:

        query(
            """
            DELETE FROM notifications
            WHERE id = %s
            AND user_id = %s
            """,
            (notification_id, session["user_id"]),
            commit=True
        )

        flash(
            "Notification deleted successfully.",
            "success"
        )

    except Error:

        app.logger.exception("Delete notification failed")

        flash(
            "Unable to delete notification.",
            "danger"
        )

    return redirect(url_for("notifications"))


# ==================================================
# NOTIFICATION HELPER FUNCTION
# ==================================================

def create_notification(
    user_id,
    title,
    message,
    notification_type="General"
):

    try:

        # 1. Save notification in MySQL database
        query(
            """
            INSERT INTO notifications
                (user_id, title, message, notification_type)
            VALUES (%s, %s, %s, %s)
            """,
            (
                user_id,
                title,
                message,
                notification_type
            ),
            commit=True
        )

        # 2. Send browser push notification
        try:

            send_push_to_user(
                user_id,
                title,
                message,
                notification_type
            )

        except Exception:

            app.logger.exception(
                "Browser push notification sending failed"
            )

        return True

    except Error:

        app.logger.exception(
            "Automatic notification creation failed"
        )

        return False


# ==================================================
# WEB PUSH NOTIFICATION HELPER
# ==================================================

def send_push_to_user(
    user_id,
    title,
    message,
    notification_type="General"
):

    public_key = app.config.get("VAPID_PUBLIC_KEY")
    private_key = app.config.get("VAPID_PRIVATE_KEY")
    claims_email = app.config.get("VAPID_CLAIMS_EMAIL")

    if not public_key or not private_key or not claims_email:

        app.logger.error("VAPID keys are not configured.")

        return 0

    try:

        subscriptions = query(
            """
            SELECT
                id,
                endpoint,
                p256dh_key,
                auth_key
            FROM push_subscriptions
            WHERE user_id = %s
            """,
            (user_id,),
            fetch=True
        )

        sent_count = 0

        for subscription in subscriptions:

            subscription_info = {
                "endpoint": subscription["endpoint"],
                "keys": {
                    "p256dh": subscription["p256dh_key"],
                    "auth": subscription["auth_key"]
                }
            }

            payload = {
                "title": title,
                "body": message,
                "type": notification_type,
                "url": "/notifications"
            }

            try:

                webpush(
                    subscription_info=subscription_info,
                    data=json.dumps(payload),
                    vapid_private_key=private_key,
                    vapid_claims={
                        "sub": claims_email
                    },
                    ttl=60
                )

                sent_count += 1

            except WebPushException as error:

                status_code = getattr(
                    getattr(error, "response", None),
                    "status_code",
                    None
                )

                app.logger.warning(
                    "Push delivery failed: %s",
                    error
                )

                # Remove expired subscriptions
                if status_code in (404, 410):

                    query(
                        """
                        DELETE FROM push_subscriptions
                        WHERE id = %s
                        AND user_id = %s
                        """,
                        (
                            subscription["id"],
                            user_id
                        ),
                        commit=True
                    )

            except Exception:

                app.logger.exception("Push delivery error")

        return sent_count

    except Error:

        app.logger.exception(
            "Loading push subscriptions failed"
        )

        return 0


# ==================================================
# WEB PUSH SUBSCRIPTION ROUTES
# ==================================================

@app.route("/push/public-key", methods=["GET"])
@user_required
def push_public_key():

    public_key = app.config.get("VAPID_PUBLIC_KEY")

    if not public_key:

        return jsonify({
            "success": False,
            "message": "Push notifications are not configured."
        }), 500

    return jsonify({
        "success": True,
        "publicKey": public_key
    })


@app.route("/push/subscribe", methods=["POST"])
@user_required
def push_subscribe():

    if not request.is_json:

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    data = request.get_json(silent=True) or {}

    endpoint = data.get("endpoint")
    keys = data.get("keys") or {}

    p256dh = keys.get("p256dh")
    auth = keys.get("auth")

    if not all([
        isinstance(endpoint, str),
        isinstance(p256dh, str),
        isinstance(auth, str)
    ]):

        return jsonify({
            "success": False,
            "message": "Incomplete subscription details."
        }), 400

    # HTTPS is required except for local development
    if not endpoint.startswith((
        "https://",
        "http://localhost",
        "http://127.0.0.1"
    )):

        return jsonify({
            "success": False,
            "message": "Invalid subscription endpoint."
        }), 400

    try:

        existing = query(
            """
            SELECT id
            FROM push_subscriptions
            WHERE endpoint = %s
            AND user_id = %s
            """,
            (endpoint, session["user_id"]),
            fetch=True
        )

        if existing:

            query(
                """
                UPDATE push_subscriptions
                SET p256dh_key = %s,
                    auth_key = %s
                WHERE id = %s
                AND user_id = %s
                """,
                (
                    p256dh,
                    auth,
                    existing[0]["id"],
                    session["user_id"]
                ),
                commit=True
            )

        else:

            query(
                """
                INSERT INTO push_subscriptions
                    (user_id, endpoint, p256dh_key, auth_key)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    session["user_id"],
                    endpoint,
                    p256dh,
                    auth
                ),
                commit=True
            )

        return jsonify({
            "success": True,
            "message": "Notifications enabled successfully."
        })

    except Error:

        app.logger.exception("Saving push subscription failed")

        return jsonify({
            "success": False,
            "message": "Unable to save notification subscription."
        }), 500


@app.route("/push/test", methods=["POST"])
@user_required
def test_push_notification():

    sent = send_push_to_user(
        session["user_id"],
        "FitLife Test Notification",
        "Your browser push notifications are working!",
        "General"
    )

    if sent:

        return jsonify({
            "success": True,
            "message": "Test notification sent."
        })

    return jsonify({
        "success": False,
        "message": "No notification was delivered. Check your subscription and server logs."
    }), 400


# ==================================================
# 19. ADMIN WORKOUT HISTORY
# ==================================================

@app.route("/admin/history")
@admin_required
def admin_history():

    try:

        history = query(
            """
            SELECT
                uw.id,
                u.name,
                u.email,
                w.title AS workout_title,
                w.category,
                w.duration,
                w.level,
                uw.completed_at
            FROM user_workouts uw
            JOIN users u
                ON u.id = uw.user_id
            JOIN workouts w
                ON w.id = uw.workout_id
            ORDER BY uw.completed_at DESC
            """,
            fetch=True
        )

        return render_template(
            "admin/history.html",
            history=history,
            total_records=len(history)
        )

    except Error:

        app.logger.exception("Admin history failed")

        flash(
            "Unable to load workout history.",
            "danger"
        )

        return render_template(
            "admin/history.html",
            history=[],
            total_records=0
        )


# ==================================================
# 20. ADMIN FEEDBACK RECORDS
# ==================================================

@app.route("/admin/feedback")
@admin_required
def admin_feedback():

    feedback_records = []
    feedback_error = None

    try:

        feedback_records = query(
            """
            SELECT
                f.id,
                u.name AS user_name,
                u.email AS user_email,
                f.rating,
                f.message,
                f.created_at
            FROM feedback AS f
            INNER JOIN users AS u
                ON u.id = f.user_id
            ORDER BY f.created_at DESC
            """,
            fetch=True
        )

    except Error:

        app.logger.exception("Admin feedback failed")

        feedback_error = (
            "Feedback could not be loaded. "
            "Please check the feedback table."
        )

    return render_template(
        "admin/feedback.html",
        feedback_records=feedback_records,
        feedback_error=feedback_error
    )


# ==================================================
# 21. FILE UPLOAD ERROR
# ==================================================

@app.errorhandler(413)
def too_large(error):

    flash(
        "The uploaded file is too large.",
        "danger"
    )

    if session.get("role") == "admin":
        return redirect(url_for("admin"))

    if session.get("role") == "user":
        return redirect(url_for("dashboard"))

    return redirect(url_for("home"))


# ==================================================
# 20A. FITLIFE AI CHATBOT
# ==================================================

@app.route("/chatbot")
@user_required
def chatbot():

    return render_template("user/chatbot.html")


# ==================================================
# 20B. FITLIFE AI CHATBOT API
# ==================================================

@app.route("/chatbot/send", methods=["POST"])
@user_required
def chatbot_send():

    data = request.get_json(silent=True) or {}

    message = data.get("message", "")

    if not isinstance(message, str):

        return jsonify({
            "success": False,
            "reply": "Invalid message."
        }), 400

    message = message.strip()

    if not message:

        return jsonify({
            "success": False,
            "reply": "Please enter a message."
        }), 400

    if len(message) > 2000:

        return jsonify({
            "success": False,
            "reply": "Your message is too long. Please keep it under 2000 characters."
        }), 400

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:

        return jsonify({
            "success": False,
            "reply": "Gemini API key is missing. Please check your .env file."
        }), 500

    try:

        client = genai.Client(api_key=api_key)

        prompt = f"""
You are FitLife AI, a friendly and supportive fitness assistant
inside the FitLife Personal Fitness Training Web Application.

Your responsibilities:
1. Answer questions about workouts and exercise.
2. Provide beginner-friendly fitness guidance.
3. Suggest healthy meal and nutrition ideas.
4. Explain BMI and general fitness concepts.
5. Motivate users to maintain healthy habits.
6. Give clear, practical and easy-to-understand answers.

Important rules:
- Be friendly, polite and encouraging.
- Keep answers organized and easy to understand.
- Never diagnose diseases or prescribe medicines.
- Do not recommend extreme diets or unsafe exercises.
- Encourage users with medical concerns or injuries to consult
  a qualified healthcare professional.
- Do not pretend to be a doctor or certified dietitian.
- Stay focused on fitness, exercise, nutrition and wellness.

User question:
{message}
"""

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        reply = response.text

        if not reply:
            reply = (
                "Sorry, I couldn't generate a response. "
                "Please try again."
            )

        return jsonify({
            "success": True,
            "reply": reply
        })

    except Exception:

        app.logger.exception("FitLife AI chatbot error")

        return jsonify({
            "success": False,
            "reply": "Sorry! FitLife AI is temporarily unavailable. Please try again."
        }), 500


# ==================================================
# 22. PAGE NOT FOUND
# ==================================================

@app.errorhandler(404)
def page_not_found(error):

    return render_template(
        "public/404.html"
    ), 404


# ==================================================
# 23. INTERNAL SERVER ERROR
# ==================================================

@app.errorhandler(500)
def internal_server_error(error):

    app.logger.exception("Internal server error")

    return (
        "Something went wrong. Please try again later.",
        500
    )


# ==================================================
# 25. TEMPORARY AUTOMATIC PUSH NOTIFICATION TEST
# ==================================================

@app.route("/test-auto-notification")
@user_required
def test_auto_notification():

    user_id = session.get("user_id")

    result = create_notification(
        user_id,
        "FitLife Test",
        "Your automatic browser notifications are working!",
        "Test"
    )

    if result:

        return (
            "Test notification created successfully! "
            "Check your browser and FitLife Notifications page."
        )

    return (
        "Notification creation failed. "
        "Check your Flask terminal."
    ), 500


# ==================================================
# 26. RUN APPLICATION
# ==================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
