
from extensions import db


class Project(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)

    category = db.Column(db.String(100), nullable=False)

    creator_name = db.Column(db.String(100), nullable=False)

    description = db.Column(db.Text)

    image_class = db.Column(db.String(100))

    engagements = db.relationship(
        "Engagement",
        backref="project",
        cascade="all, delete-orphan",
        order_by="Engagement.created_at.desc()"
    )
