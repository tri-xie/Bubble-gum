from flask import Flask, render_template, redirect, url_for, request, flash, abort
from extensions import db
from models import Project, Engagement, ProjectMedia 
import os
from flask_login import (
    LoginManager, UserMixin,
    login_user, login_required,
    logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from uuid import uuid4

app = Flask(__name__)

# Application configuration
app.config["SECRET_KEY"] = "change-this-to-a-random-secret"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///collab.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Media upload configuration
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "static", "uploads"
)

app.config["MAX_CONTENT_LENGTH"] = 250 * 1024 * 1024

# Initialize database
db.init_app(app)


def seed_projects():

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

    projects = Project.query.order_by(Project.id.asc()).all()

    return render_template(
        "explore.html",
        projects=projects
    )


@app.route("/project/<int:project_id>")
@login_required
def project_details(project_id):

    project = Project.query.get_or_404(project_id)

    user_liked = Engagement.query.filter_by(
        user_id=current_user.id,
        project_id=project.id,
        engagement_type="like"
    ).first() is not None

    comments = Engagement.query.filter_by(
        project_id=project.id,
        engagement_type="comment"
    ).order_by(Engagement.created_at.desc()).all()

    return render_template(
        "project_details.html",
        project=project,
        user_liked=user_liked,
        comments=comments
    )


@app.route("/project/<int:project_id>/like", methods=["POST"])
@login_required
def toggle_like(project_id):

    project = Project.query.get_or_404(project_id)

    existing_like = Engagement.query.filter_by(
        user_id=current_user.id,
        project_id=project.id,
        engagement_type="like"
    ).first()

    if existing_like:
        db.session.delete(existing_like)
        flash("You unliked this project.", "success")

    else:
        new_like = Engagement(
            engagement_type="like",
            user_id=current_user.id,
            project_id=project.id
        )

        db.session.add(new_like)
        flash("You liked this project!", "success")

    db.session.commit()

    return redirect(
        url_for("project_details", project_id=project.id)
    )

@app.route("/project/<int:project_id>/comment", methods=["POST"])
@login_required
def add_comment(project_id):

    project = Project.query.get_or_404(project_id)

    content = request.form.get("content", "").strip()

    if not content:
        flash("Comment cannot be empty.", "error")

        return redirect(
            url_for("project_details", project_id=project.id)
        )

    new_comment = Engagement(
        engagement_type="comment",
        content=content,
        user_id=current_user.id,
        project_id=project.id
    )

    db.session.add(new_comment)
    db.session.commit()

    flash("Comment added successfully!", "success")

    return redirect(
        url_for("project_details", project_id=project.id)
    )

@app.route(
    "/project/<int:project_id>/comment/<int:comment_id>/delete",
    methods=["POST"]
)
@login_required
def delete_comment(project_id, comment_id):

    comment = Engagement.query.filter_by(
        id=comment_id,
        project_id=project_id,
        engagement_type="comment"
    ).first_or_404()

    # Only the author can delete their comment
    if comment.user_id != current_user.id:
        abort(403)

    db.session.delete(comment)
    db.session.commit()

    flash("Comment deleted successfully.", "success")

    return redirect(
        url_for("project_details", project_id=project_id)
    )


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


@app.route("/publish", methods=["GET", "POST"])
@login_required
def publish():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()

        # Validate required fields
        if not title or not category or not description:
            flash("Please complete all fields.", "error")
            return render_template("publish.html")

        # Only allow supported categories
        allowed_categories = {
            "Graphic Design": "design-image",
            "Photography": "photo-image",
            "Film & Video": "film-image",
            "Music": "music-image",
            "Writing & Literature": "writing-image",
            "Fashion": "fashion-image",
            "Animation": "animation-image"
        }

        if category not in allowed_categories:
            flash("Please select a valid category.", "error")
            return render_template("publish.html")

        # Supported media formats and individual file size limits
        allowed_extensions = {
            "jpg": ("image", 10 * 1024 * 1024),
            "jpeg": ("image", 10 * 1024 * 1024),
            "png": ("image", 10 * 1024 * 1024),
            "webp": ("image", 10 * 1024 * 1024),
            "gif": ("image", 10 * 1024 * 1024),

            "mp4": ("video", 200 * 1024 * 1024),
            "webm": ("video", 200 * 1024 * 1024),
            "mov": ("video", 200 * 1024 * 1024),

            "mp3": ("audio", 100 * 1024 * 1024),
            "wav": ("audio", 100 * 1024 * 1024),
            "m4a": ("audio", 100 * 1024 * 1024),
            "ogg": ("audio", 100 * 1024 * 1024),

            "pdf": ("document", 25 * 1024 * 1024)
        }

        uploaded_files = request.files.getlist("media_files")

        # Ignore empty file inputs
        uploaded_files = [
            file for file in uploaded_files
            if file and file.filename
        ]

        if len(uploaded_files) > 10:
            flash("You can upload a maximum of 10 files per project.", "error")
            return render_template("publish.html")

        # Validate all files before saving any of them
        prepared_files = []

        for file in uploaded_files:

            original_name = secure_filename(file.filename)

            if not original_name:
                flash("One of your files has an invalid filename.", "error")
                return render_template("publish.html")

            extension = original_name.rsplit(".", 1)[-1].lower()

            if "." not in original_name or extension not in allowed_extensions:
                flash(
                    f"{original_name} has an unsupported file format.",
                    "error"
                )
                return render_template("publish.html")

            media_type, max_size = allowed_extensions[extension]

            # Check the actual file size
            file.stream.seek(0, os.SEEK_END)
            file_size = file.stream.tell()
            file.stream.seek(0)

            if file_size == 0:
                flash(f"{original_name} is empty.", "error")
                return render_template("publish.html")

            if file_size > max_size:
                flash(
                    f"{original_name} exceeds the size limit for its file type.",
                    "error"
                )
                return render_template("publish.html")

            prepared_files.append({
                "file": file,
                "original_name": original_name,
                "extension": extension,
                "media_type": media_type
            })

        # Create the project and save its media
        saved_paths = []

        try:
            new_project = Project(
                title=title,
                category=category,
                creator_name=current_user.username,
                description=description,
                image_class=allowed_categories[category],
                user_id=current_user.id
            )

            db.session.add(new_project)
            db.session.flush()

            os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

            for item in prepared_files:

                stored_filename = f"{uuid4().hex}.{item['extension']}"

                file_path = os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    stored_filename
                )

                item["file"].save(file_path)
                saved_paths.append(file_path)

                media = ProjectMedia(
                    filename=stored_filename,
                    original_filename=item["original_name"],
                    media_type=item["media_type"],
                    file_extension=item["extension"],
                    project_id=new_project.id
                )

                db.session.add(media)

            db.session.commit()

        except Exception:
            db.session.rollback()

            # Remove files if the database operation fails
            for path in saved_paths:
                if os.path.exists(path):
                    os.remove(path)

            app.logger.exception("Project publishing failed.")
            flash(
                "Something went wrong while publishing your project. Please try again.",
                "error"
            )
            return render_template("publish.html")

        flash("Your project has been published successfully!", "success")

        return redirect(
            url_for("project_details", project_id=new_project.id)
        )

    return render_template("publish.html")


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

@app.route("/creator/<int:user_id>")
@login_required
def creator_profile(user_id):

    creator = User.query.get_or_404(user_id)

    creator_profile = creator.profile

    projects = Project.query.filter_by(
        user_id=creator.id
    ).order_by(Project.id.desc()).all()

    return render_template(
        "creator_profile.html",
        creator=creator,
        profile=creator_profile,
        projects=projects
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
        seed_projects()

    app.run(debug=True)