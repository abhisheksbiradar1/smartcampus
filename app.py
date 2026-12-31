import os
import uuid
from collections import Counter
from datetime import timedelta
from functools import wraps
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from sqlalchemy import event, or_
from sqlalchemy.engine import Engine
from werkzeug.utils import secure_filename

from ai.predictor import find_similar_complaints, predict_complaint
from models import (
    Assignment,
    Attachment,
    Complaint,
    ComplaintUpdate,
    Department,
    Feedback,
    Notification,
    User,
    db,
    utcnow,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key-change-later")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///smartcampus.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB

CATEGORIES = [
    "Electrical",
    "Internet/Wi-Fi",
    "Classroom",
    "Laboratory",
    "Water supply",
    "Washroom",
    "Cleaning",
    "Other",
]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
STATUSES = [
    "Submitted",
    "Under Review",
    "Assigned",
    "In Progress",
    "Resolved",
    "Closed",
    "Reopened",
]
PRIORITY_SLA_HOURS = {"Critical": 6, "High": 24, "Medium": 48, "Low": 72}
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"


@event.listens_for(Engine, "connect")
def _enable_sqlite_fk(dbapi_connection, _connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.role not in roles:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def save_uploaded_photo(file_storage, complaint_id, user_id, attachment_type="issue"):
    if not file_storage or not file_storage.filename:
        return None
    orig = secure_filename(file_storage.filename)
    ext = orig.rsplit(".", 1)[-1].lower() if "." in orig else ""
    if ext not in ALLOWED_EXT:
        flash("Only PNG, JPG, JPEG, or WEBP images are allowed.", "warning")
        return None
    filename = f"{uuid.uuid4().hex}.{ext}"
    file_storage.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    att = Attachment(
        complaint_id=complaint_id,
        uploaded_by=user_id,
        attachment_type=attachment_type,
        file_path=f"uploads/{filename}",
        original_filename=orig,
    )
    db.session.add(att)
    return att


def generate_ticket_code():
    year = utcnow().year
    last = Complaint.query.order_by(Complaint.complaint_id.desc()).first()
    next_num = (last.complaint_id + 1) if last else 1
    return f"SC-{year}-{next_num:04d}"


def can_view_complaint(complaint):
    if current_user.role == "admin":
        return True
    if current_user.role == "student":
        return complaint.user_id == current_user.user_id
    if current_user.role == "staff":
        return Assignment.query.filter_by(
            complaint_id=complaint.complaint_id, staff_id=current_user.user_id
        ).first() is not None
    return False


def apply_complaint_filters(query):
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    priority = request.args.get("priority", "").strip()
    status = request.args.get("status", "").strip()

    if q:
        pattern = f"%{q}%"
        query = query.filter(or_(
            Complaint.ticket_code.ilike(pattern),
            Complaint.title.ilike(pattern),
            Complaint.building.ilike(pattern),
            Complaint.location_detail.ilike(pattern),
        ))
    if category in CATEGORIES:
        query = query.filter(Complaint.category == category)
    if priority in PRIORITIES:
        query = query.filter(Complaint.priority == priority)
    if status in STATUSES:
        query = query.filter(Complaint.status == status)

    filters = {"q": q, "category": category, "priority": priority, "status": status}
    return query.order_by(Complaint.created_at.desc()).all(), filters


# ---------------- Public & Auth Routes ----------------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not name or not email or not password:
            flash("All fields are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "warning")
        else:
            user = User(name=name, email=email, role="student")
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif not user.is_active:
            flash("This account is disabled. Contact the administrator.", "danger")
        else:
            login_user(user)
            flash(f"Welcome back, {user.name}!", "success")
            return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


# ---------------- Dashboards ----------------

@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return redirect(url_for("admin_dashboard"))
    if current_user.role == "staff":
        return redirect(url_for("staff_dashboard"))
    return redirect(url_for("student_dashboard"))


@app.route("/student")
@role_required("student")
def student_dashboard():
    all_mine = Complaint.query.filter_by(user_id=current_user.user_id).all()
    stats = [
        ("My Complaints", len(all_mine)),
        ("Open", sum(1 for c in all_mine if c.status not in ("Resolved", "Closed"))),
        ("Resolved", sum(1 for c in all_mine if c.status == "Resolved")),
        ("Closed", sum(1 for c in all_mine if c.status == "Closed")),
    ]
    complaints, filters = apply_complaint_filters(
        Complaint.query.filter_by(user_id=current_user.user_id)
    )
    return render_template(
        "dashboard.html",
        title="Student Portal",
        table_title="My Submitted Complaints",
        stats=stats,
        complaints=complaints,
        filters=filters,
        categories=CATEGORIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
    )


@app.route("/staff")
@role_required("staff")
def staff_dashboard():
    assignments = Assignment.query.filter_by(staff_id=current_user.user_id).all()
    stats = [
        ("Assigned to Me", len(assignments)),
        ("Pending", sum(1 for a in assignments if a.status == "Pending")),
        ("Accepted", sum(1 for a in assignments if a.status == "Accepted")),
        ("Completed", sum(1 for a in assignments if a.status == "Completed")),
    ]
    c_ids = [a.complaint_id for a in assignments]
    if c_ids:
        complaints, filters = apply_complaint_filters(
            Complaint.query.filter(Complaint.complaint_id.in_(c_ids))
        )
    else:
        complaints = []
        filters = {
            "q": request.args.get("q", "").strip(),
            "category": request.args.get("category", "").strip(),
            "priority": request.args.get("priority", "").strip(),
            "status": request.args.get("status", "").strip(),
        }
    return render_template(
        "dashboard.html",
        title="Staff Portal",
        table_title="Assigned Complaints",
        stats=stats,
        complaints=complaints,
        filters=filters,
        categories=CATEGORIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
    )


@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    all_complaints = Complaint.query.all()
    stats = [
        ("Total Complaints", len(all_complaints)),
        ("Overdue", sum(1 for c in all_complaints if c.is_overdue)),
        ("Departments", Department.query.count()),
        ("Users", User.query.count()),
    ]
    complaints, filters = apply_complaint_filters(Complaint.query)
    return render_template(
        "dashboard.html",
        title="Admin Portal",
        table_title="All Campus Complaints",
        stats=stats,
        complaints=complaints,
        filters=filters,
        categories=CATEGORIES,
        priorities=PRIORITIES,
        statuses=STATUSES,
    )


# ---------------- Phase 4: Admin Analytics ----------------

@app.route("/admin/analytics")
@role_required("admin")
def admin_analytics():
    complaints = Complaint.query.all()
    departments = Department.query.order_by(Department.department_name.asc()).all()
    feedbacks = Feedback.query.all()

    total = len(complaints)
    done_count = sum(1 for c in complaints if c.status in ("Resolved", "Closed"))
    overdue_count = sum(1 for c in complaints if c.is_overdue)
    resolution_rate = round((done_count / total) * 100, 1) if total else 0
    avg_rating = round(sum(f.rating for f in feedbacks) / len(feedbacks), 1) if feedbacks else 0

    status_counts = Counter(c.status for c in complaints)
    category_counts = Counter(c.category for c in complaints)
    priority_counts = Counter(c.priority for c in complaints)

    dept_rows = []
    dept_labels = []
    dept_values = []
    for d in departments:
        dc = [c for c in complaints if c.department_id == d.department_id]
        d_done = sum(1 for c in dc if c.status in ("Resolved", "Closed"))
        d_open = len(dc) - d_done
        dept_rows.append({"name": d.department_name, "total": len(dc), "open": d_open, "done": d_done})
        dept_labels.append(d.department_name)
        dept_values.append(len(dc))

    unassigned = sum(1 for c in complaints if c.department_id is None)
    if unassigned:
        dept_rows.append({"name": "Unassigned", "total": unassigned, "open": unassigned, "done": 0})
        dept_labels.append("Unassigned")
        dept_values.append(unassigned)

    return render_template(
        "analytics.html",
        total_complaints=total,
        resolution_rate=resolution_rate,
        overdue_count=overdue_count,
        avg_rating=avg_rating,
        feedback_count=len(feedbacks),
        status_labels=STATUSES,
        status_values=[status_counts.get(s, 0) for s in STATUSES],
        category_labels=CATEGORIES,
        category_values=[category_counts.get(cat, 0) for cat in CATEGORIES],
        priority_labels=PRIORITIES,
        priority_values=[priority_counts.get(p, 0) for p in PRIORITIES],
        dept_labels=dept_labels,
        dept_values=dept_values,
        dept_rows=dept_rows,
    )


# ---------------- Phase 5: AI Prediction API ----------------

@app.route("/api/predict", methods=["POST"])
@login_required
def api_predict():
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()

    cat_pred, pri_pred, confidence = predict_complaint(title, description)
    if not cat_pred:
        return jsonify({"error": "AI model not trained yet. Run: python ai\\train_model.py"}), 503

    existing = Complaint.query.filter(Complaint.status != "Closed").all()
    dups = find_similar_complaints(title, description, existing, threshold=0.35)
    return jsonify({
        "category": cat_pred,
        "priority": pri_pred,
        "confidence": confidence,
        "duplicates": [
            {"ticket_code": c.ticket_code, "title": c.title, "similarity": score}
            for c, score in dups
        ],
    })


# ---------------- Phase 3: Complaint Workflow ----------------

@app.route("/complaint/new", methods=["GET", "POST"])
@role_required("student")
def new_complaint():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "Other")
        priority = request.form.get("priority", "Medium")
        building = request.form.get("building", "").strip()
        floor = request.form.get("floor", "").strip()
        location_detail = request.form.get("location_detail", "").strip()

        if not all([title, description, building, floor, location_detail]):
            flash("Please fill in all required fields.", "danger")
        else:
            # Run AI prediction & duplicate check
            ai_cat, ai_pri, ai_conf = predict_complaint(title, description)
            existing = Complaint.query.filter(Complaint.status != "Closed").all()
            dups = find_similar_complaints(title, description, existing, threshold=0.35)
            dup_parent = dups[0][0] if dups else None

            sla = PRIORITY_SLA_HOURS.get(priority, 48)
            complaint = Complaint(
                ticket_code=generate_ticket_code(),
                user_id=current_user.user_id,
                title=title,
                description=description,
                category=category if category in CATEGORIES else "Other",
                priority=priority if priority in PRIORITIES else "Medium",
                status="Submitted",
                building=building,
                floor=floor,
                location_detail=location_detail,
                ai_predicted_category=ai_cat,
                ai_predicted_priority=ai_pri,
                ai_confidence=ai_conf,
                is_duplicate_of=dup_parent.complaint_id if dup_parent else None,
                due_at=utcnow() + timedelta(hours=sla),
            )
            db.session.add(complaint)
            db.session.flush()

            save_uploaded_photo(
                request.files.get("photo"), complaint.complaint_id, current_user.user_id, "issue"
            )
            db.session.add(ComplaintUpdate(
                complaint_id=complaint.complaint_id,
                updated_by=current_user.user_id,
                old_status=None,
                new_status="Submitted",
                remarks="Complaint submitted via SmartCampus portal.",
            ))
            db.session.commit()
            if dup_parent:
                flash(
                    f"Complaint {complaint.ticket_code} submitted! Note: Possible duplicate of {dup_parent.ticket_code}.",
                    "warning",
                )
            else:
                flash(f"Complaint {complaint.ticket_code} submitted!", "success")
            return redirect(url_for("complaint_detail", complaint_id=complaint.complaint_id))

    return render_template("submit_complaint.html", categories=CATEGORIES, priorities=PRIORITIES)


@app.route("/complaint/<int:complaint_id>")
@login_required
def complaint_detail(complaint_id):
    complaint = db.get_or_404(Complaint, complaint_id)
    if not can_view_complaint(complaint):
        flash("You do not have permission to view this complaint.", "danger")
        return redirect(url_for("dashboard"))

    updates = (
        ComplaintUpdate.query.filter_by(complaint_id=complaint_id)
        .order_by(ComplaintUpdate.created_at.desc())
        .all()
    )
    issue_photos = [a for a in complaint.attachments if a.attachment_type == "issue"]
    resolution_photos = [a for a in complaint.attachments if a.attachment_type == "resolution"]
    duplicate_ticket = (
        db.session.get(Complaint, complaint.is_duplicate_of)
        if complaint.is_duplicate_of
        else None
    )
    my_assignment = None
    if current_user.role == "staff":
        my_assignment = (
            Assignment.query.filter_by(complaint_id=complaint_id, staff_id=current_user.user_id)
            .order_by(Assignment.assigned_at.desc())
            .first()
        )

    return render_template(
        "complaint_detail.html",
        complaint=complaint,
        updates=updates,
        issue_photos=issue_photos,
        resolution_photos=resolution_photos,
        duplicate_ticket=duplicate_ticket,
        my_assignment=my_assignment,
        departments=Department.query.order_by(Department.department_name.asc()).all(),
        staff_list=User.query.filter_by(role="staff", is_active=True).order_by(User.name.asc()).all(),
        categories=CATEGORIES,
        priorities=PRIORITIES,
    )


@app.route("/complaint/<int:complaint_id>/assign", methods=["POST"])
@role_required("admin")
def assign_complaint(complaint_id):
    complaint = db.get_or_404(Complaint, complaint_id)
    dept_id = request.form.get("department_id", type=int)
    staff_id = request.form.get("staff_id", type=int)
    category = request.form.get("category", complaint.category)
    priority = request.form.get("priority", complaint.priority)
    remarks = request.form.get("remarks", "").strip()

    staff_user = db.session.get(User, staff_id) if staff_id else None
    dept = db.session.get(Department, dept_id) if dept_id else None
    if not staff_user or not dept:
        flash("Please choose a valid department and staff member.", "danger")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))

    old_status = complaint.status
    complaint.department_id = dept.department_id
    complaint.category = category if category in CATEGORIES else complaint.category
    complaint.priority = priority if priority in PRIORITIES else complaint.priority
    complaint.status = "Assigned"

    db.session.add(Assignment(
        complaint_id=complaint.complaint_id,
        department_id=dept.department_id,
        staff_id=staff_user.user_id,
        assigned_by=current_user.user_id,
        status="Pending",
    ))
    db.session.add(ComplaintUpdate(
        complaint_id=complaint.complaint_id,
        updated_by=current_user.user_id,
        old_status=old_status,
        new_status="Assigned",
        remarks=remarks or f"Assigned to {staff_user.name} ({dept.department_name}).",
    ))
    db.session.add(Notification(
        user_id=staff_user.user_id,
        complaint_id=complaint.complaint_id,
        message=f"New complaint {complaint.ticket_code} assigned to you.",
    ))
    db.session.commit()
    flash(f"Assigned {complaint.ticket_code} to {staff_user.name}.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.route("/complaint/<int:complaint_id>/staff-action", methods=["POST"])
@role_required("staff")
def staff_action(complaint_id):
    complaint = db.get_or_404(Complaint, complaint_id)
    assignment = (
        Assignment.query.filter_by(complaint_id=complaint_id, staff_id=current_user.user_id)
        .order_by(Assignment.assigned_at.desc())
        .first()
    )
    if not assignment:
        flash("This complaint is not assigned to you.", "danger")
        return redirect(url_for("staff_dashboard"))

    action = request.form.get("action")
    remarks = request.form.get("remarks", "").strip()
    old_status = complaint.status

    if action == "accept":
        assignment.status = "Accepted"
        assignment.responded_at = utcnow()
        complaint.status = "In Progress"
        note = "Assignment accepted. Work started."
    elif action == "reject":
        if not remarks:
            flash("Please enter a reason for rejecting.", "danger")
            return redirect(url_for("complaint_detail", complaint_id=complaint_id))
        assignment.status = "Rejected"
        assignment.rejection_reason = remarks
        assignment.responded_at = utcnow()
        complaint.status = "Under Review"
        note = f"Rejected by staff: {remarks}"
    elif action == "progress":
        complaint.status = "In Progress"
        note = remarks or "Work is in progress."
    elif action == "resolve":
        assignment.status = "Completed"
        complaint.status = "Resolved"
        complaint.resolved_at = utcnow()
        save_uploaded_photo(
            request.files.get("photo"), complaint.complaint_id, current_user.user_id, "resolution"
        )
        note = remarks or "Marked as resolved."
        db.session.add(Notification(
            user_id=complaint.user_id,
            complaint_id=complaint.complaint_id,
            message=f"Your complaint {complaint.ticket_code} has been marked Resolved.",
        ))
    else:
        flash("Invalid action.", "danger")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))

    db.session.add(ComplaintUpdate(
        complaint_id=complaint.complaint_id,
        updated_by=current_user.user_id,
        old_status=old_status,
        new_status=complaint.status,
        remarks=note,
    ))
    db.session.commit()
    flash(f"Updated {complaint.ticket_code} to {complaint.status}.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.route("/complaint/<int:complaint_id>/student-action", methods=["POST"])
@role_required("student")
def student_action(complaint_id):
    complaint = db.get_or_404(Complaint, complaint_id)
    if complaint.user_id != current_user.user_id:
        flash("You can only update your own complaints.", "danger")
        return redirect(url_for("student_dashboard"))

    action = request.form.get("action")
    remarks = request.form.get("remarks", "").strip()
    old_status = complaint.status

    if action == "close" and complaint.status == "Resolved":
        complaint.status = "Closed"
        complaint.closed_at = utcnow()
        note = "Student confirmed the issue is resolved and closed the ticket."
    elif action == "reopen" and complaint.status == "Resolved":
        if not remarks:
            flash("Please explain why you are reopening this complaint.", "danger")
            return redirect(url_for("complaint_detail", complaint_id=complaint_id))
        complaint.status = "Reopened"
        complaint.resolved_at = None
        note = f"Reopened by student: {remarks}"
    else:
        flash("Action not allowed for current status.", "warning")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))

    db.session.add(ComplaintUpdate(
        complaint_id=complaint.complaint_id,
        updated_by=current_user.user_id,
        old_status=old_status,
        new_status=complaint.status,
        remarks=note,
    ))
    db.session.commit()
    flash(f"Complaint {complaint.ticket_code} marked {complaint.status}.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.route("/complaint/<int:complaint_id>/feedback", methods=["POST"])
@role_required("student")
def submit_feedback(complaint_id):
    complaint = db.get_or_404(Complaint, complaint_id)
    if complaint.user_id != current_user.user_id:
        flash("Not allowed.", "danger")
        return redirect(url_for("student_dashboard"))
    if complaint.feedback:
        flash("Feedback already submitted for this complaint.", "info")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))

    rating = request.form.get("rating", type=int)
    comments = request.form.get("comments", "").strip()
    if not rating or not (1 <= rating <= 5):
        flash("Please choose a rating between 1 and 5.", "danger")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))

    db.session.add(Feedback(
        complaint_id=complaint.complaint_id,
        user_id=current_user.user_id,
        rating=rating,
        comments=comments,
    ))
    db.session.commit()
    flash("Thank you for your feedback!", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "departments": Department.query.count(),
        "users": User.query.count(),
        "complaints": Complaint.query.count(),
        "assignments": Assignment.query.count(),
        "updates": ComplaintUpdate.query.count(),
        "attachments": Attachment.query.count(),
        "feedback": Feedback.query.count(),
        "notifications": Notification.query.count(),
    })


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)