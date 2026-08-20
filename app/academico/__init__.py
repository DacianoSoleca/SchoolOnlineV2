from flask import Blueprint


academico_bp = Blueprint(
    "academico",
    __name__,
    url_prefix="/academico",
)


from app.academico import routes
from app.academico import nucleo_routes
from app.academico import catalogo_disciplinas_routes
