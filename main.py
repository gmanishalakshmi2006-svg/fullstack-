from flask import Flask, render_template, request, redirect, url_for
from controller.config import config
from controller.database import db
from controller.models import *

app = Flask(__name__)
app.config.from_object(config)
db.init_app(app)

# -------------------- DB Init & Seed Roles & Admin --------------------
with app.app_context():
    db.create_all()

    roles = ["admin", "teacher", "student"]
    for r in roles:
        if not Role.query.filter_by(name=r).first():
            db.session.add(Role(name=r))
    db.session.commit()

    # Hardcoded admin
    admin_email = "admin@gmail.com"
    admin_password = "admin123"

    admin_user = User.query.filter_by(email=admin_email).first()
    if not admin_user:
        admin_user = User(username="Admin",
                          email=admin_email,
                          password_hash=admin_password)
        db.session.add(admin_user)
        db.session.commit()

        admin_role = Role.query.filter_by(name="admin").first()
        if admin_role:
            db.session.add(UserRole(user_id=admin_user.id,
                                    role_id=admin_role.id))
            db.session.commit()

# =================================================
# -------------------- Routes ---------------------
# =================================================

@app.route("/")
def home():
    return render_template("home.html")


# -------------------- Login --------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email,
                                    password_hash=password).first()
        if user:
            # find role
            user_role = UserRole.query.filter_by(user_id=user.id).first()
            role = Role.query.get(user_role.role_id).name

            if role == "teacher":
                return redirect(url_for("teacher_home"))
            elif role == "student":
                return redirect(url_for("student_dashboard"))
            else:
                return redirect(url_for("dashboard"))
        else:
            return render_template("login.html",
                                   error="Invalid email or password")

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


# -------------------- Register --------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        print("FORM:", request.form)  # debug

        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        role_name = request.form.get("role")

        if not role_name:
            return render_template("register.html",
                                   error="Select role")

        if User.query.filter_by(email=email).first():
            return render_template("register.html",
                                   error="Email already exists")

        # Save in users
        new_user = User(username=username,
                        email=email,
                        password_hash=password)
        db.session.add(new_user)
        db.session.commit()

        # Map role
        role = Role.query.filter_by(name=role_name).first()
        if role:
            db.session.add(UserRole(user_id=new_user.id,
                                    role_id=role.id))

        mobile = request.form.get("mobile_number")

        # Teacher table
        if role_name == "teacher":
            experience = request.form.get("experience")
            teacher = Teacher(username=username,
                              email=email,
                              password_hash=password,
                              mobile_number=mobile,
                              experience=experience)
            db.session.add(teacher)

        # Student table
        elif role_name == "student":
            standard = request.form.get("standard")
            subjects = request.form.get("subjects")
            student = Student(username=username,
                              email=email,
                              password_hash=password,
                              mobile_number=mobile,
                              standard=standard,
                              subjects=subjects)
            db.session.add(student)

        db.session.commit()
        return redirect(url_for("login"))

    return render_template("register.html")

# =================================================
# 🧑‍🏫 Teacher Quiz Routes
# =================================================

@app.route("/teacher/home")
def teacher_home():
    quizzes = Quiz.query.all()
    return render_template("teacher_home.html", quizzes=quizzes)


@app.route("/teacher/add_quiz", methods=["POST"])
def add_quiz():
    subject = request.form.get("subject")
    chapter = request.form.get("chapter")
    num_questions = request.form.get("num_questions")

    quiz = Quiz(subject=subject,
                chapter=chapter,
                num_questions=num_questions)
    db.session.add(quiz)
    db.session.commit()

    return redirect(url_for("teacher_home"))


@app.route("/teacher/delete/<int:quiz_id>")
def delete_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    db.session.delete(quiz)
    db.session.commit()
    return redirect(url_for("teacher_home"))

# =================================================
# 🎓 Student Dashboard
# =================================================

@app.route("/student/dashboard")
def student_dashboard():
    quizzes = Quiz.query.all()
    return render_template("student_dashboard.html", quizzes=quizzes)

# -------------------- Run --------------------
if __name__ == "__main__":
    app.run(debug=True)
