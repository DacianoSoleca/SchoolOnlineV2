from flask import Blueprint


mensagens_bp = Blueprint(
    "mensagens",
    __name__,
    url_prefix="/mensagens",
)


from app.mensagens import routes  # noqa: E402, F401
