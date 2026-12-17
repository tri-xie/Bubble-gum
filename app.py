from flask import Flask, render_template, redirect, url_for, request, flash, abort
from extensions import db
from models import Project, Engagement, ProjectMedia, Message, MessageAttachment 
import os
from datetime import datetime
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
    search_query = request.args.get("q", "").strip()

    messages = Message.query.filter(
        db.or_(
            Message.sender_id == current_user.id,
            Message.receiver_id == current_user.id
        )
    ).order_by(Message.created_at.desc()).all()

    conversations = {}

    for message in messages:
        if message.sender_id == current_user.id:
            other_user = message.receiver
        else:
            other_user = message.sender

        if other_user.id not in conversations:
            conversations[other_user.id] = {
                "user": other_user,
                "latest_message": message
            }

    search_results = []

    if search_query:
        search_results = User.query.filter(
            User.id != current_user.id,
            User.username.ilike(f"%{search_query}%")
        ).all()

    return render_template(
        "inbox.html",
        conversations=conversations.values(),
        search_query=search_query,
        search_results=search_results
    )


@app.route("/inbox/<int:user_id>", methods=["GET", "POST"])
@login_required
def conversation(user_id):

    other_user = db.session.get(User, user_id)

    if not other_user:
        abort(404)

    if other_user.id == current_user.id:
        flash("You cannot message yourself.", "error")
        return redirect(url_for("inbox"))

    # Handle sending messages
    if request.method == "POST":

        content = request.form.get("content", "").strip()
        uploaded_file = request.files.get("attachment")

        # Check whether a file was actually selected
        has_file = (
            uploaded_file is not None
            and uploaded_file.filename
        )

        # A message must contain text, an attachment, or both
        if not content and not has_file:
            flash("Please enter a message or select an attachment.", "error")
            return redirect(url_for("conversation", user_id=other_user.id))

        # Validate reply, if provided
        reply_to_id = request.form.get("reply_to_id", "").strip()
        reply_to_message = None

        if reply_to_id:

            try:
                reply_to_id = int(reply_to_id)
            except ValueError:
                flash("Invalid reply reference.", "error")
                return redirect(url_for("conversation", user_id=other_user.id))

            reply_to_message = Message.query.filter(
                Message.id == reply_to_id,
                db.or_(
                    db.and_(
                        Message.sender_id == current_user.id,
                        Message.receiver_id == other_user.id
                    ),
                    db.and_(
                        Message.sender_id == other_user.id,
                        Message.receiver_id == current_user.id
                    )
                )
            ).first()

            if not reply_to_message:
                flash("The message you are replying to could not be found.", "error")
                return redirect(url_for("conversation", user_id=other_user.id))

        # Supported messaging attachments and individual size limits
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

        prepared_attachment = None

        # Validate attachment before saving
        if has_file:

            original_name = secure_filename(uploaded_file.filename)

            if not original_name or "." not in original_name:
                flash("Invalid attachment filename.", "error")
                return redirect(url_for("conversation", user_id=other_user.id))

            extension = original_name.rsplit(".", 1)[-1].lower()

            if extension not in allowed_extensions:
                flash("This attachment format is not supported.", "error")
                return redirect(url_for("conversation", user_id=other_user.id))

            media_type, max_size = allowed_extensions[extension]

            uploaded_file.stream.seek(0, os.SEEK_END)
            file_size = uploaded_file.stream.tell()
            uploaded_file.stream.seek(0)

            if file_size == 0:
                flash("You cannot send an empty file.", "error")
                return redirect(url_for("conversation", user_id=other_user.id))

            if file_size > max_size:
                flash("The attachment exceeds the allowed file size.", "error")
                return redirect(url_for("conversation", user_id=other_user.id))

            prepared_attachment = {
                "file": uploaded_file,
                "original_name": original_name,
                "extension": extension,
                "media_type": media_type
            }

        saved_path = None

        try:

            # Create the message
            new_message = Message(
                sender_id=current_user.id,
                receiver_id=other_user.id,
                content=content if content else None,
                reply_to=reply_to_message
            )

            db.session.add(new_message)
            db.session.flush()

            # Save attachment, if provided
            if prepared_attachment:

                os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

                stored_filename = (
                    f"{uuid4().hex}.{prepared_attachment['extension']}"
                )

                saved_path = os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    stored_filename
                )

                prepared_attachment["file"].save(saved_path)

                attachment = MessageAttachment(
                    message_id=new_message.id,
                    filename=stored_filename,
                    original_filename=prepared_attachment["original_name"],
                    media_type=prepared_attachment["media_type"],
                    file_extension=prepared_attachment["extension"]
                )

                db.session.add(attachment)

            db.session.commit()

            flash("Message sent successfully.", "success")

        except Exception:

            db.session.rollback()

            if saved_path and os.path.exists(saved_path):
                os.remove(saved_path)

            app.logger.exception("Message sending failed.")

            flash("Unable to send your message. Please try again.", "error")

        return redirect(url_for("conversation", user_id=other_user.id))

    # Retrieve conversation history
    messages = Message.query.filter(
        db.or_(
            db.and_(
                Message.sender_id == current_user.id,
                Message.receiver_id == other_user.id
            ),
            db.and_(
                Message.sender_id == other_user.id,
                Message.receiver_id == current_user.id
            )
        )
    ).order_by(Message.created_at.asc()).all()

    context_message = request.args.get("context", "").strip()
    return render_template(
        "conversation.html",
        other_user=other_user,
        messages=messages,
        context_message=context_message
    )


@app.route("/message/<int:message_id>/edit", methods=["POST"])
@login_required
def edit_message(message_id):

    message = db.session.get(Message, message_id)

    if not message:
        abort(404)

    # Only the sender can edit the message
    if message.sender_id != current_user.id:
        abort(403)

    content = request.form.get("content", "").strip()

    # Prevent an empty message if it has no attachment
    if not content and not message.attachment:
        flash("A message cannot be empty.", "error")
        return redirect(url_for(
            "conversation",
            user_id=message.receiver_id
        ))

    try:
        message.content = content if content else None
        message.edited_at = datetime.utcnow()

        db.session.commit()

        flash("Message updated successfully.", "success")

    except Exception:
        db.session.rollback()

        app.logger.exception("Message editing failed.")
        flash("Unable to edit message.", "error")

    return redirect(url_for(
        "conversation",
        user_id=message.receiver_id
        if message.sender_id == current_user.id
        else message.sender_id
    ))

@app.route("/message/<int:message_id>/delete", methods=["POST"])
@login_required
def delete_message(message_id):

    message = db.session.get(Message, message_id)

    if not message:
        abort(404)

    # Only the sender can delete the message
    if message.sender_id != current_user.id:
        abort(403)

    # Identify the other participant before deleting
    other_user_id = (
        message.receiver_id
        if message.sender_id == current_user.id
        else message.sender_id
    )

    attachment_path = None

    if message.attachment:
        upload_folder = os.path.realpath(app.config["UPLOAD_FOLDER"])

        attachment_path = os.path.realpath(
            os.path.join(
                upload_folder,
                message.attachment.filename
            )
        )

        # Ensure the file is inside the upload folder
        if os.path.commonpath(
            [upload_folder, attachment_path]
        ) != upload_folder:
            abort(400)

    try:
        # Clear references from messages replying to this message
        for reply in message.replies:
            reply.reply_to_id = None

        db.session.delete(message)
        db.session.commit()

        # Delete the physical attachment after successful DB deletion
        if attachment_path and os.path.isfile(attachment_path):
            os.remove(attachment_path)

        flash("Message deleted successfully.", "success")

    except Exception:
        db.session.rollback()

        app.logger.exception("Message deletion failed.")
        flash("Unable to delete message.", "error")

    return redirect(url_for(
        "conversation",
        user_id=other_user_id
    ))

@app.route("/project/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
def edit_project(project_id):

    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    allowed_categories = {
        "Graphic Design": "design-image",
        "Photography": "photo-image",
        "Film & Video": "film-image",
        "Music": "music-image",
        "Writing & Literature": "writing-image",
        "Fashion": "fashion-image",
        "Animation": "animation-image"
    }

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()

        if not title or not category or not description:
            flash("Please complete all fields.", "error")

        elif category not in allowed_categories:
            flash("Please select a valid category.", "error")

        else:
            try:
                project.title = title
                project.category = category
                project.description = description
                project.image_class = allowed_categories[category]

                db.session.commit()

                flash("Your project has been updated successfully!", "success")

                return redirect(
                    url_for("project_details", project_id=project.id)
                )

            except Exception:
                db.session.rollback()
                app.logger.exception("Project editing failed.")

                flash(
                    "Something went wrong while updating your project.",
                    "error"
                )

    return render_template(
        "edit_project.html",
        project=project,
        categories=list(allowed_categories.keys())
    )


@app.route("/project/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id):

    # Only the owner can delete this project
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    # Keep the file paths before deleting the database records
    file_paths = [
        os.path.join(app.config["UPLOAD_FOLDER"], media.filename)
        for media in project.media_files
    ]

    try:
        db.session.delete(project)
        db.session.commit()

    except Exception:
        db.session.rollback()

        app.logger.exception("Project deletion failed.")

        flash(
            "Something went wrong while deleting your project.",
            "error"
        )

        return redirect(url_for("dashboard"))

    # Remove uploaded files only after the database deletion succeeds
    for file_path in file_paths:
        try:
            if os.path.isfile(file_path):
                os.remove(file_path)

        except OSError:
            app.logger.exception(
                "Could not remove uploaded file: %s",
                file_path
            )

    flash("Your project has been deleted successfully!", "success")

    return redirect(url_for("dashboard"))


@app.route("/dashboard")
@login_required
def dashboard():

    user_projects = Project.query.filter_by(
        user_id=current_user.id
    ).order_by(Project.id.desc()).all()

    return render_template(
        "dashboard.html",
        projects=user_projects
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

@app.route("/creatives")
@login_required
def creatives():

    creators = User.query.filter(
        User.id != current_user.id
    ).order_by(User.username.asc()).all()

    return render_template(
        "creatives.html",
        creators=creators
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