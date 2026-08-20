from flask import redirect, request, url_for
from flask_login import current_user

from app.services import LicencaService


ROTAS_LIVRES_LICENCIAMENTO = {
    "auth.login",
    "auth.logout",
    "licenciamento.bloqueado",
    "static",
}


def registar_middleware_licenciamento(app):

    @app.before_request
    def validar_licenca_escola():

        if request.endpoint is None:
            return None

        if request.endpoint in ROTAS_LIVRES_LICENCIAMENTO:
            return None

        if not current_user.is_authenticated:
            return None

        if current_user.e_superadmin:
            return None

        resultado = LicencaService.validar_acesso_utilizador(
            current_user
        )

        if resultado["permitido"]:
            return None

        return redirect(
            url_for("licenciamento.bloqueado")
        )