from flask import Blueprint


financeiro_plataforma_bp = Blueprint(
    "financeiro_plataforma",
    __name__,
    url_prefix="/plataforma/financeiro",
    template_folder="templates"
)


from app.financeiro_plataforma import routes