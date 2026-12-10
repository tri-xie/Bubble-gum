from extensions import db


class Project(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)

    category = db.Column(db.String(100), nullable=False)

    creator_name = db.Column(db.String(100), nullable=False)

    description = db.Column(db.Text)

    image_class = db.Column(db.String(100))

    # Connect project to its registered creator
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    user = db.relationship(
        "User",
        backref="projects"
    )

    engagements = db.relationship(
        "Engagement",
        backref="project",
        cascade="all, delete-orphan",
        order_by="Engagement.created_at.desc()"
    )

    # Connect project to its uploaded media files
    media_files = db.relationship(
        "ProjectMedia",
        backref="project",
        cascade="all, delete-orphan",
        order_by="ProjectMedia.created_at.desc()"
    )

    @property
    def creator(self):
        if self.user:
            if self.user.profile and self.user.profile.full_name:
                return self.user.profile.full_name

            return self.user.username

        return self.creator_name

    @property
    def likes(self):
        return sum(
            1 for engagement in self.engagements
            if engagement.engagement_type == "like"
        )

    @property
    def comments(self):
        return sum(
            1 for engagement in self.engagements
            if engagement.engagement_type == "comment"
        )
