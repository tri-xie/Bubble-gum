from datetime import datetime
from extensions import db


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    receiver_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    content = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    is_read = db.Column(db.Boolean, default=False, nullable=False)

    edited_at = db.Column(db.DateTime, nullable=True)

    reply_to_id = db.Column(
        db.Integer,
        db.ForeignKey("message.id"),
        nullable=True
    )

    sender = db.relationship(
        "User",
        foreign_keys=[sender_id],
        backref="sent_messages"
    )

    receiver = db.relationship(
        "User",
        foreign_keys=[receiver_id],
        backref="received_messages"
    )

    reply_to = db.relationship(
        "Message",
        remote_side=[id],
        foreign_keys=[reply_to_id],
        backref="replies"
    )


class MessageAttachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    message_id = db.Column(
        db.Integer,
        db.ForeignKey("message.id"),
        nullable=False,
        unique=True
    )

    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    media_type = db.Column(db.String(20), nullable=False)
    file_extension = db.Column(db.String(10), nullable=False)

    message = db.relationship(
        "Message",
        backref=db.backref(
            "attachment",
            uselist=False,
            cascade="all, delete-orphan"
        )
    )
