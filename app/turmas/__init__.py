from flask import Blueprint


turmas_bp = Blueprint(
    "turmas",
    __name__,
    url_prefix="/turmas",
)


from app.turmas import routes
