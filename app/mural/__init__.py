from flask import Blueprint

mural_bp = Blueprint("mural", __name__, url_prefix="/mural")

from app.mural import routes  # noqa: E402,F401
