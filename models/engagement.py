
from datetime import datetime
from extensions import db


class Engagement(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    engagement_type = db.Column(
        db.String(20),
        nullable=False
    )

    content = db.Column(db.Text, nullable=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    project_id = db.Column(
        db.Integer,
        db.ForeignKey("project.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="engagements"
    )
