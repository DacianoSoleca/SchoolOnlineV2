from flask import Blueprint

financeiro_escolar_bp = Blueprint(
    "financeiro_escolar",
    __name__,
    url_prefix="/financeiro",
)

from app.financeiro_escolar import routes
