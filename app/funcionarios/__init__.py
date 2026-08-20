from flask import Blueprint


funcionarios_bp = Blueprint(
    "funcionarios",
    __name__,
    url_prefix="/funcionarios",
    template_folder="templates",
)


from app.funcionarios import routes