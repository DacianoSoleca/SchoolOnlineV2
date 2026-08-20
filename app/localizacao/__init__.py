from flask import Blueprint


localizacao_bp = Blueprint(
    "localizacao",
    __name__,
    url_prefix="/api/localizacao",
)


from app.localizacao import routes