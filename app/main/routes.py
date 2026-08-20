from flask import (
    redirect,
    render_template,
    url_for,
)

from flask_login import (
    current_user,
    login_required,
)

from app.main import main_bp
from app.services import (
    AcessoEscolarService,
)


def redirecionar_por_acesso():
    """
    Converte a decisão do Motor de Acesso Escolar
    num redirecionamento apropriado.

    Esta função é usada principalmente quando
    um utilizador autenticado tenta entrar no
    dashboard principal.
    """

    resultado = (
        AcessoEscolarService.avaliar(
            current_user
        )
    )

    destino = resultado[
        "destino"
    ]

    # ---------------------------------------------------------
    # SUPERADMIN
    # ---------------------------------------------------------

    if (
        destino
        == AcessoEscolarService
        .DESTINO_PLATAFORMA
    ):
        return redirect(
            url_for(
                "plataforma.dashboard"
            )
        )

    # ---------------------------------------------------------
    # PASSWORD PROVISÓRIA
    # ---------------------------------------------------------

    if (
        destino
        == AcessoEscolarService
        .DESTINO_ALTERAR_PASSWORD
    ):
        return redirect(
            url_for(
                "auth.alterar_password"
            )
        )

    # ---------------------------------------------------------
    # ONBOARDING
    # ---------------------------------------------------------

    if (
        destino
        == AcessoEscolarService
        .DESTINO_ONBOARDING
    ):
        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    # ---------------------------------------------------------
    # BLOQUEIO
    # ---------------------------------------------------------

    if (
        destino
        == AcessoEscolarService
        .DESTINO_BLOQUEIO
    ):
        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    # ---------------------------------------------------------
    # ACESSO ESCOLAR LIBERADO
    # ---------------------------------------------------------

    if (
        destino
        == AcessoEscolarService
        .DESTINO_DASHBOARD_ESCOLA
        and resultado[
            "permitido"
        ]
    ):
        return None

    # ---------------------------------------------------------
    # FALLBACK
    # ---------------------------------------------------------

    return redirect(
        url_for(
            "auth.login"
        )
    )


@main_bp.route("/")
def inicio():

    if current_user.is_authenticated:

        resultado_redirect = (
            redirecionar_por_acesso()
        )

        if resultado_redirect is not None:
            return resultado_redirect

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    return render_template(
        "main/inicio.html"
    )


@main_bp.route("/dashboard")
@login_required
def dashboard():

    resultado_redirect = (
        redirecionar_por_acesso()
    )

    if resultado_redirect is not None:
        return resultado_redirect

    return render_template(
        "main/dashboard.html"
    )


@main_bp.route("/health")
def health_check():

    return {
        "status": "ok",
        "aplicacao": "Gestão Escolar V2",
    }, 200