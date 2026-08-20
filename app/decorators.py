from functools import wraps

from flask import (
    abort,
    flash,
    redirect,
    request,
    url_for,
)
from flask_login import current_user

from app.services import (
    AcessoEscolarService,
)


def superadmin_required(funcao):
    """
    Acesso exclusivo ao SuperAdmin global.
    """

    @wraps(funcao)
    def funcao_decorada(
        *args,
        **kwargs,
    ):

        if not current_user.is_authenticated:
            return redirect(
                url_for(
                    "auth.login"
                )
            )

        if not current_user.e_superadmin:
            abort(403)

        if not current_user.is_active:
            abort(403)

        return funcao(
            *args,
            **kwargs,
        )

    return funcao_decorada


def utilizador_escolar_required(
    funcao,
):
    """
    Exige um utilizador escolar com acesso
    completamente libertado pelo Gateway.

    Não deve ser usado nas páginas de onboarding.
    """

    @wraps(funcao)
    def funcao_decorada(
        *args,
        **kwargs,
    ):

        if not current_user.is_authenticated:
            return redirect(
                url_for(
                    "auth.login",
                    next=request.path,
                )
            )

        if current_user.e_superadmin:
            abort(403)

        if not current_user.e_utilizador_escolar:
            abort(403)

        resultado = (
            AcessoEscolarService
            .avaliar(
                current_user
            )
        )

        if resultado["permitido"]:
            return funcao(
                *args,
                **kwargs,
            )

        destino = resultado[
            "destino"
        ]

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

        flash(
            resultado["mensagem"]
            or (
                "O acesso ao sistema "
                "encontra-se bloqueado."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    return funcao_decorada


def permissao_required(
    codigo,
):
    """
    Exige:
    1. acesso escolar liberado;
    2. permissão específica.
    """

    def decorador(funcao):

        @wraps(funcao)
        def funcao_decorada(
            *args,
            **kwargs,
        ):

            if not current_user.is_authenticated:
                return redirect(
                    url_for(
                        "auth.login",
                        next=request.path,
                    )
                )

            if current_user.e_superadmin:
                # O SuperAdmin global não deve
                # utilizar permissões escolares.
                abort(403)

            resultado = (
                AcessoEscolarService
                .avaliar(
                    current_user
                )
            )

            if not resultado[
                "permitido"
            ]:

                destino = resultado[
                    "destino"
                ]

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

                flash(
                    resultado["mensagem"]
                    or (
                        "O acesso encontra-se "
                        "bloqueado."
                    ),
                    "danger",
                )

                return redirect(
                    url_for(
                        "onboarding.bloqueado"
                    )
                )

            if not current_user.possui_permissao(
                codigo
            ):

                flash(
                    (
                        "Não possui permissão "
                        "para realizar esta ação."
                    ),
                    "danger",
                )

                abort(403)

            return funcao(
                *args,
                **kwargs,
            )

        return funcao_decorada

    return decorador