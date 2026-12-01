"""Messages between a traveler and a guide.

    /messages                      inbox (traveler or guide)
    /messages/guide/<guide_id>     a traveler opens the chat with a guide (created on the first message)
    /messages/<id>                 one conversation: read it and reply
    /messages/<id>/new?after=<id>  JSON with the newer messages (chat.js asks every few seconds)

Rules (all checked here, on the server):
- only travelers START a conversation, and only with an APPROVED guide;
- a guide can only answer conversations that are about them;
- nobody can open a conversation they are not part of (404, so its existence is not revealed);
- admins don't use messages.
"""
from datetime import datetime

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, url_for

from extensions import db
from models import Conversation, GuideProfile, Message
from security import role_required
from validators import validate_message

messages_bp = Blueprint("messages", __name__, url_prefix="/messages")


def my_conversations(user):
    """The user's conversations, the most recent activity first."""
    if user.role == "traveler":
        query = db.select(Conversation).where(Conversation.traveler_id == user.id)
    else:
        query = db.select(Conversation).join(GuideProfile).where(GuideProfile.user_id == user.id)
    conversations = db.session.execute(query).scalars().all()
    return sorted(conversations, key=lambda c: c.last_message.created_at if c.last_message else c.created_at,
                  reverse=True)


def unread_count(user):
    """Number shown in the menu badge."""
    if user is None or user.role not in ("traveler", "guide"):
        return 0
    return sum(c.unread_for(user) for c in my_conversations(user))


def _open_conversation(conversation_id):
    conversation = db.session.get(Conversation, conversation_id)
    if conversation is None or not conversation.includes(g.user):
        abort(404)
    return conversation


def _mark_read(conversation):
    """Everything the OTHER person sent is now read."""
    changed = False
    for message in conversation.messages:
        if message.sender_id != g.user.id and message.read_at is None:
            message.read_at = datetime.now()
            changed = True
    if changed:
        db.session.commit()


@messages_bp.route("/")
@role_required("traveler", "guide")
def inbox():
    return render_template("messages/inbox.html", conversations=my_conversations(g.user))


@messages_bp.route("/guide/<int:guide_id>", methods=["GET", "POST"])
@role_required("traveler")
def with_guide(guide_id):
    """Start (or continue) the chat with a guide."""
    guide = db.session.get(GuideProfile, guide_id)
    if guide is None or guide.status != "approved":
        abort(404)
    existing = db.session.execute(
        db.select(Conversation).filter_by(traveler_id=g.user.id, guide_id=guide.id)
    ).scalar_one_or_none()
    if existing:
        return redirect(url_for("messages.conversation", conversation_id=existing.id))

    if request.method == "GET":   # empty chat with a "first message" box
        return render_template("messages/conversation.html", conversation=None, guide=guide,
                               other=guide.user, errors={}, values={})

    errors, cleaned = validate_message(request.form)
    if errors:
        return render_template("messages/conversation.html", conversation=None, guide=guide,
                               other=guide.user, errors=errors, values=cleaned), 400
    conversation = Conversation(traveler_id=g.user.id, guide=guide)
    conversation.messages.append(Message(sender_id=g.user.id, body=cleaned["body"]))
    db.session.add(conversation)
    db.session.commit()
    flash(f"Message sent to {guide.user.full_name}.", "success")
    return redirect(url_for("messages.conversation", conversation_id=conversation.id))


@messages_bp.route("/<int:conversation_id>", methods=["GET", "POST"])
@role_required("traveler", "guide")
def conversation(conversation_id):
    conversation = _open_conversation(conversation_id)
    other = conversation.other_person(g.user)
    if request.method == "POST":
        errors, cleaned = validate_message(request.form)
        if errors:
            return render_template("messages/conversation.html", conversation=conversation,
                                   guide=conversation.guide, other=other, errors=errors, values=cleaned), 400
        conversation.messages.append(Message(sender_id=g.user.id, body=cleaned["body"]))
        db.session.commit()
        # Redirect after POST: refreshing the page will not send the message twice.
        return redirect(url_for("messages.conversation", conversation_id=conversation.id) + "#bottom")

    _mark_read(conversation)
    return render_template("messages/conversation.html", conversation=conversation, guide=conversation.guide,
                           other=other, errors={}, values={})


@messages_bp.route("/<int:conversation_id>/new")
@role_required("traveler", "guide")
def new_messages(conversation_id):
    """JSON: messages with an id greater than ?after=..., for chat.js."""
    conversation = _open_conversation(conversation_id)
    after = request.args.get("after", 0, type=int)
    fresh = [m for m in conversation.messages if m.id > after]
    _mark_read(conversation)
    return jsonify([m.as_dict(g.user) for m in fresh])
