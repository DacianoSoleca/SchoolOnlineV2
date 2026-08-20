from flask import Blueprint


plataforma_bp = Blueprint(
    "plataforma",
    __name__,
    url_prefix="/plataforma",
    template_folder="templates"
)


from app.plataforma import routes