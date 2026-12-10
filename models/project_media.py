from datetime import datetime
from extensions import db


class ProjectMedia(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    filename = db.Column(db.String(255), nullable=False)

    original_filename = db.Column(db.String(255), nullable=False)

    media_type = db.Column(db.String(20), nullable=False)

    file_extension = db.Column(db.String(10), nullable=False)

    project_id = db.Column(
        db.Integer,
        db.ForeignKey("project.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )
