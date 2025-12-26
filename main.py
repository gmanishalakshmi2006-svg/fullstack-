from flask import Flask, render_template, request, redirect, session, url_for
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
        admin_user = User(
            username="Admin",
            email=admin_email,
            password_hash=admin_password
        )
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
            user_role = UserRole.query.filter_by(user_id=user.id).first()
            if not user_role:
                return render_template("login.html",
                                       error="Role not assigned!")

            # SQLAlchemy safe get
            role_obj = db.session.get(Role, user_role.role_id)
            role = role_obj.name if role_obj else None

            # ✅ store in session
            session["user_id"] = user.id
            session["role"] = role

            # ✅ Redirect based on role (teacher / student / admin)
            if role == "teacher":
                return redirect(url_for("teacher_home"))
            elif role == "student":
                return redirect(url_for("student_dashboard"))
            elif role == "admin":
                return redirect(url_for("admin_dashboard"))
            else:
                return redirect(url_for("dashboard"))
        else:
            return render_template("login.html",
                                   error="Invalid email or password")

    return render_template("login.html")



# -------------------- Register --------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        role = request.form.get("role")
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")

        # Debug
        print("FORM:", request.form)

        # Check duplicate email
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return render_template("register.html",
                                   error="Email already registered! Please login.")

        user = User(username=username,
                    email=email,
                    password_hash=password)
        db.session.add(user)
        db.session.commit()

        role_obj = Role.query.filter_by(name=role).first()
        if role_obj:
            db.session.add(UserRole(user_id=user.id,
                                    role_id=role_obj.id))
            db.session.commit()

        print("✅ Registration successful")
        return redirect(url_for("login"))

    return render_template("register.html")



# =================================================
# 🧑‍🏫 Teacher Quiz Routes
# =================================================

@app.route("/teacher/home")
def teacher_home():
    quizzes = Quiz.query.all()
    return render_template("teacher_home.html", quizzes=quizzes)


@app.route("/teacher/add_quiz", methods=["GET", "POST"])
def add_quiz():
    if request.method == "POST":
        subject = request.form.get("subject")
        chapter = request.form.get("chapter")
        num_questions = request.form.get("num_questions")

        quiz = Quiz(subject=subject,
                    chapter=chapter,
                    num_questions=num_questions)
        db.session.add(quiz)
        db.session.commit()

        return redirect(url_for("teacher_home"))

    return render_template("add_quiz.html")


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
    user = User.query.get(session.get("user_id"))
    return render_template("student_dashboard.html", quizzes=quizzes, user=user)


# =================================================
# Add Question
# =================================================

@app.route("/teacher/quiz/<int:quiz_id>/add_question", methods=["GET", "POST"])
def add_question(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)

    if request.method == "POST":
        question_text = request.form.get("question")

        question = Question(quiz_id=quiz.id,
                            question_text=question_text)
        db.session.add(question)
        db.session.commit()

        options = [
            request.form.get("option1"),
            request.form.get("option2"),
            request.form.get("option3"),
            request.form.get("option4"),
        ]
        correct = request.form.get("correct")

        for idx, opt in enumerate(options, start=1):
            db.session.add(
                Option(
                    question_id=question.id,
                    option_text=opt,
                    is_correct=(str(idx) == correct)
                )
            )

        db.session.commit()
        return redirect(url_for("teacher_home"))

    return render_template("add_question.html", quiz=quiz)


# =================================================
# Start Quiz
# =================================================
@app.route("/start_quiz/<int:quiz_id>", methods=["GET", "POST"])
def start_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    questions = Question.query.filter_by(quiz_id=quiz.id).all()

    if request.method == "POST":
        score = 0
        total = len(questions)

        # ⚠️ TEMP: using logged-in student id from session
        # Make sure you store session['user_id'] at login
        student_id = session.get("user_id")

        if not student_id:
            return redirect(url_for("login"))

        # ✅ Create attempt
        attempt = StudentAttempt(
            student_id=student_id,
            quiz_id=quiz.id,
            score=0
        )
        db.session.add(attempt)
        db.session.commit()   # to get attempt.id

        for q in questions:
            selected_opt_id = request.form.get(f"q{q.id}")

            if selected_opt_id:
                opt = Option.query.get(int(selected_opt_id))
                if opt and opt.is_correct:
                    score += 1

                # ✅ Save each answer
                ans = StudentAnswer(
                    attempt_id=attempt.id,
                    question_id=q.id,
                    selected_option_id=int(selected_opt_id)
                )
                db.session.add(ans)

        # ✅ Update final score
        attempt.score = score
        db.session.commit()

        return render_template(
            "quiz_result.html",
            quiz=quiz,
            score=score,
            total=total
        )

    return render_template("start_quiz.html",
                           quiz=quiz,
                           questions=questions)


#===========================
#edit quiz
#===========================
@app.route("/teacher/edit/<int:quiz_id>")
def edit_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    return render_template("edit_quiz.html", quiz=quiz)
# =================================================
# 🛡️ Admin Dashboard
# =================================================
@app.route("/admin/dashboard")
def admin_dashboard():
    users = db.session.query(User, Role.name).join(
        UserRole, User.id == UserRole.user_id
    ).join(
        Role, Role.id == UserRole.role_id
    ).all()

    return render_template("admin_dashboard.html", users=users)
#===================================
#delete route
#===================================
@app.route("/admin/delete/<int:user_id>")
def delete_user(user_id):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    user = User.query.get_or_404(user_id)

    # remove role mapping first
    UserRole.query.filter_by(user_id=user.id).delete()

    db.session.delete(user)
    db.session.commit()

    return redirect(url_for("admin_dashboard"))
#=================================================
# edit route
#=================================================
@app.route("/admin/edit/<int:user_id>", methods=["GET", "POST"])
def edit_user(user_id):
    if session.get("role") != "admin":
        return redirect(url_for("login"))

    user = User.query.get_or_404(user_id)
    user_role = UserRole.query.filter_by(user_id=user.id).first()
    roles = Role.query.all()

    if request.method == "POST":
        user.username = request.form.get("username")
        user.email = request.form.get("email")
        new_role_id = int(request.form.get("role_id"))

        if user_role:
            user_role.role_id = new_role_id
        else:
            db.session.add(UserRole(user_id=user.id, role_id=new_role_id))

        db.session.commit()
        return redirect(url_for("admin_dashboard"))

    return render_template("edit_user.html",
                           user=user,
                           user_role=user_role,
                           roles=roles)
#============================
#logout
#==============================

@app.route("/logout")
def logout():
    session.clear()   # remove user_id and role
    return redirect(url_for("login"))


# -------------------- Run --------------------
if __name__ == "__main__":
    app.run(debug=True)
