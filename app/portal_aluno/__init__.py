from flask import Blueprint


portal_aluno_bp = Blueprint(
    "portal_aluno",
    __name__,
    url_prefix="/portal-aluno",
)


from app.portal_aluno import routes
