from flask import Blueprint


matriculas_bp = Blueprint(
    "matriculas",
    __name__,
    url_prefix="/matriculas",
)


from app.matriculas import routes
