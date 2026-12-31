from datetime import timedelta
from app import app
from models import (
    Assignment,
    Complaint,
    ComplaintUpdate,
    Department,
    Feedback,
    User,
    db,
    utcnow,
)

DEPARTMENTS = [
    ("Electrical", "Lights, fans, sockets, switches, lab wiring"),
    ("IT / Wi-Fi", "Campus Wi-Fi, LAN, routers, projectors, PCs"),
    ("Civil & Classroom", "Benches, desks, doors, windows, whiteboards"),
    ("Lab Maintenance", "Lab hardware, instruments, safety fixtures"),
    ("Plumbing & Water", "Water coolers, taps, leaks, pipelines"),
    ("Housekeeping & Washroom", "Cleanliness, waste, washroom hygiene"),
    ("General Maintenance", "Other campus infrastructure issues"),
]

DEMO_USERS = [
    ("Campus Admin", "admin@smartcampus.edu", "admin123", "admin", None),
    ("Ramesh Kumar", "electrical@smartcampus.edu", "staff123", "staff", "Electrical"),
    ("Priya Nair", "it@smartcampus.edu", "staff123", "staff", "IT / Wi-Fi"),
    ("Ananya Sharma", "ananya@smartcampus.edu", "student123", "student", None),
]

with app.app_context():
    db.create_all()

    dept_map = {}
    for name, desc in DEPARTMENTS:
        dept = Department.query.filter_by(department_name=name).first()
        if not dept:
            dept = Department(department_name=name, description=desc)
            db.session.add(dept)
        dept_map[name] = dept
    db.session.flush()

    user_map = {}
    for name, email, pw, role, dept_name in DEMO_USERS:
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(
                name=name,
                email=email,
                role=role,
                department_id=dept_map[dept_name].department_id if dept_name else None,
            )
            user.set_password(pw)
            db.session.add(user)
        user_map[email] = user
    db.session.flush()

    if Complaint.query.count() == 0:
        now = utcnow()
        admin = user_map["admin@smartcampus.edu"]
        student = user_map["ananya@smartcampus.edu"]
        it_staff = user_map["it@smartcampus.edu"]

        c1 = Complaint(
            ticket_code="SC-2026-0001",
            user_id=student.user_id,
            department_id=dept_map["IT / Wi-Fi"].department_id,
            title="Wi-Fi not working in CSE Seminar Hall",
            description="Router light is red; no students can connect.",
            category="Internet/Wi-Fi",
            priority="High",
            status="In Progress",
            building="Block A",
            floor="2nd Floor",
            location_detail="CSE Seminar Hall",
            due_at=now + timedelta(hours=6),
        )
        c2 = Complaint(
            ticket_code="SC-2026-0002",
            user_id=student.user_id,
            title="Broken bench in Room 204",
            description="Front row desk leg is loose.",
            category="Classroom",
            priority="Low",
            status="Submitted",
            building="Block B",
            floor="2nd Floor",
            location_detail="Room 204",
            due_at=now + timedelta(days=2),
        )
        db.session.add_all([c1, c2])
        db.session.flush()

        db.session.add(Assignment(
            complaint_id=c1.complaint_id,
            department_id=dept_map["IT / Wi-Fi"].department_id,
            staff_id=it_staff.user_id,
            assigned_by=admin.user_id,
            status="Accepted",
        ))
        db.session.add(ComplaintUpdate(
            complaint_id=c1.complaint_id,
            updated_by=student.user_id,
            old_status=None,
            new_status="Submitted",
            remarks="Complaint submitted.",
        ))
        db.session.add(ComplaintUpdate(
            complaint_id=c2.complaint_id,
            updated_by=student.user_id,
            old_status=None,
            new_status="Submitted",
            remarks="Complaint submitted.",
        ))

    db.session.commit()
    print("Seed done! Departments:", Department.query.count(),
          "| Users:", User.query.count(),
          "| Complaints:", Complaint.query.count())