from flask import Flask, render_template, redirect, url_for, request, flash
from extensions import db
from models import Project, Engagement
from flask_login import (
    LoginManager, UserMixin,
    login_user, login_required,
    logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)


def seed_sample_projects():

    if Project.query.count() == 0:

        projects = [
            Project(
                title="Visual Identity Design",
                category="Graphic Design",
                creator_name="Creative Studio",
                description="A modern branding concept exploring colour and typography.",
                image_class="design-image"
            ),
            Project(
                title="The World Through My Lens",
                category="Photography",
                creator_name="Lens Artist",
                description="A collection of portraits and everyday moments.",
                image_class="photo-image"
            ),
            Project(
                title="Beyond The Frame",
                category="Film & Video",
                creator_name="Motion Works",
                description="An experimental short film about human connection.",
                image_class="film-image"
            ),
            Project(
                title="Sounds of Tomorrow",
                category="Music",
                creator_name="Audio Lab",
                description="An original music production project.",
                image_class="music-image"
            )
        ]

        db.session.add_all(projects)
        db.session.commit()

@app.route("/explore")
@login_required
def explore():

    projects = Project.query.all()

    return render_template(
        "explore.html",
        projects=projects
    )

@app.route("/project/<int:project_id>")
@login_required
def project_details(project_id):

    project = db.session.get(Project, project_id)

    if project is None:
        return "Project not found", 404

    return render_template(
        "project_details.html",
        project=project
    )

# Application configuration
app.config["SECRET_KEY"] = "change-this-to-a-random-secret"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///collab.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize database
db.init_app(app)


# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# User database model
class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(80), unique=True, nullable=False)

    email = db.Column(db.String(120), unique=True, nullable=False)

    password = db.Column(db.String(255), nullable=False)

 
# One user has one profile
    profile = db.relationship(
        "Profile",
        backref="user",
        uselist=False,
        cascade="all, delete-orphan"
    )


class Profile(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    # Connect profile to user
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        unique=True,
        nullable=False
    )

    full_name = db.Column(db.String(100))

    bio = db.Column(db.Text)

    location = db.Column(db.String(100))

    skills = db.Column(db.Text)

    interests = db.Column(db.Text)

# Load user from database
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Landing page
@app.route("/")
def landing():
    return render_template("landing.html")


# Registration page
@app.route("/signup", methods=["GET", "POST"])
def signup():

    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Check empty fields
        if not username or not email or not password or not confirm_password:
            flash("Please complete all fields.", "error")
            return render_template("signup.html")

        # Check password length
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("signup.html")

        # Check password confirmation
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("signup.html")

        # Check existing username or email
        existing_user = User.query.filter(
            (User.username == username) |
            (User.email == email)
        ).first()

        if existing_user:
            flash("Username or email already exists.", "error")
            return render_template("signup.html")

        # Hash password
        hashed_password = generate_password_hash(password)

        # Create new user
        new_user = User(
            username=username,
            email=email,
            password=hashed_password
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Account created successfully. Please log in.", "success")

        return redirect(url_for("login"))

    return render_template("signup.html")


# Login page
@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):

            login_user(user)

            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


# Protected home page
@app.route("/home")
@login_required
def home():
    return render_template("home.html",
        profile=current_user.profile,
        recommended_projects=[]
      )

@app.route("/publish")
@login_required
def publish():
    return render_template(
        "coming_soon.html",
        page_title="Publish"
    )


@app.route("/inbox")
@login_required
def inbox():
    return render_template(
        "coming_soon.html",
        page_title="Inbox"
    )


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template(
        "coming_soon.html",
        page_title="Dashboard"
    )


# View user profile
@app.route("/profile")
@login_required
def profile():

    user_profile = Profile.query.filter_by(
        user_id=current_user.id
    ).first()

    if not user_profile:
        return redirect(url_for("edit_profile"))

    return render_template(
        "profile.html",
        profile=user_profile
    )


# Edit user profile
@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():

    user_profile = Profile.query.filter_by(
        user_id=current_user.id
    ).first()

    # Create a profile if one does not exist
    if not user_profile:
        user_profile = Profile(user_id=current_user.id)

        db.session.add(user_profile)
        db.session.commit()

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        bio = request.form.get("bio", "").strip()
        location = request.form.get("location", "").strip()
        skills = request.form.get("skills", "").strip()
        interests = request.form.get("interests", "").strip()

        if not full_name:
            flash("Full name is required.", "error")

            return render_template(
                "edit_profile.html",
                profile=user_profile
            )

        user_profile.full_name = full_name
        user_profile.bio = bio
        user_profile.location = location
        user_profile.skills = skills
        user_profile.interests = interests

        db.session.commit()

        flash("Profile updated successfully!", "success")

        return redirect(url_for("profile"))

    return render_template(
        "edit_profile.html",
        profile=user_profile
    )





# Logout
@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash("You have logged out successfully.", "success")

    return redirect(url_for("landing"))


if __name__ == "__main__":

    with app.app_context():
        db.create_all()
        seed_sample_projects()

    app.run(debug=True)