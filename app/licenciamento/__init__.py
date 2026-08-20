from flask import Blueprint


licenciamento_bp = Blueprint(
    "licenciamento",
    __name__,
    url_prefix="/licenciamento",
    template_folder="templates"
)


from app.licenciamento import routes