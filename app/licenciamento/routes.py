from flask import render_template
from flask_login import current_user, login_required

from app.licenciamento import licenciamento_bp
from app.services import LicencaService


@licenciamento_bp.route("/bloqueado")
@login_required
def bloqueado():
    resultado = LicencaService.validar_acesso_utilizador(
        current_user
    )

    return render_template(
        "licenciamento/bloqueado.html",
        estado=resultado["estado"],
        mensagem=resultado["mensagem"],
        licenca=resultado["licenca"],
    )