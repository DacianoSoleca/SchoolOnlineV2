from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth import auth_bp
from app.services import AcessoEscolarService, AuthService


def obter_ip_cliente():
    endereco_ip = request.headers.get(
        "X-Forwarded-For",
        request.remote_addr,
    )
    if endereco_ip and "," in endereco_ip:
        endereco_ip = endereco_ip.split(",")[0].strip()
    return endereco_ip


def redirecionar_por_acesso(utilizador):
    resultado = AcessoEscolarService.avaliar(
        utilizador
    )
    destino = resultado["destino"]

    if destino == AcessoEscolarService.DESTINO_PLATAFORMA:
        return redirect(url_for("plataforma.dashboard"))

    if destino == AcessoEscolarService.DESTINO_ALTERAR_PASSWORD:
        return redirect(url_for("auth.alterar_password"))

    if destino == AcessoEscolarService.DESTINO_PORTAL_ALUNO:
        return redirect(url_for("portal_aluno.dashboard"))

    if destino == AcessoEscolarService.DESTINO_ONBOARDING:
        return redirect(url_for("onboarding.dashboard"))

    if destino == AcessoEscolarService.DESTINO_BLOQUEIO:
        return redirect(url_for("onboarding.bloqueado"))

    if destino == AcessoEscolarService.DESTINO_DASHBOARD_ESCOLA:
        return redirect(url_for("main.dashboard"))

    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirecionar_por_acesso(
            current_user
        )

    identificador = ""

    if request.method == "POST":
        identificador = request.form.get(
            "identificador",
            "",
        )
        password = request.form.get(
            "password",
            "",
        )
        lembrar = (
            request.form.get("lembrar") == "1"
        )

        resultado = AuthService.autenticar(
            identificador=identificador,
            password=password,
            endereco_ip=obter_ip_cliente(),
        )

        if not resultado["sucesso"]:
            flash(
                resultado["mensagem"],
                "danger",
            )
            return render_template(
                "auth/login.html",
                identificador=identificador,
            )

        utilizador = resultado["utilizador"]

        login_user(
            utilizador,
            remember=lembrar,
        )

        resultado_acesso = AcessoEscolarService.avaliar(
            utilizador
        )

        if (
            resultado_acesso["mensagem"]
            and not resultado_acesso["permitido"]
        ):
            flash(
                resultado_acesso["mensagem"],
                "warning",
            )
        else:
            flash(
                resultado["mensagem"],
                "success",
            )

        destino_next = request.args.get(
            "next"
        )

        if (
            resultado_acesso["permitido"]
            and resultado_acesso["destino"]
            == AcessoEscolarService.DESTINO_DASHBOARD_ESCOLA
            and destino_next
            and destino_next.startswith("/")
            and not destino_next.startswith("//")
        ):
            return redirect(
                destino_next
            )

        return redirecionar_por_acesso(
            utilizador
        )

    return render_template(
        "auth/login.html",
        identificador=identificador,
    )


@auth_bp.route("/alterar-password", methods=["GET", "POST"])
@login_required
def alterar_password():
    if request.method == "POST":
        resultado = AuthService.alterar_password(
            utilizador=current_user,
            password_atual=request.form.get("password_atual", ""),
            nova_password=request.form.get("nova_password", ""),
            confirmar_password=request.form.get("confirmar_password", ""),
            endereco_ip=obter_ip_cliente(),
        )

        if not resultado["sucesso"]:
            flash(
                resultado["mensagem"],
                "danger",
            )
            return render_template(
                "auth/alterar_password.html"
            )

        flash(
            resultado["mensagem"],
            "success",
        )

        perfil = getattr(
            current_user,
            "perfil",
            None,
        )
        e_aluno = bool(
            perfil
            and getattr(
                perfil,
                "codigo",
                None,
            )
            == "ALUNO"
        )

        if (
            not e_aluno
            and resultado.get("progresso") is not None
        ):
            flash(
                (
                    "Primeira etapa concluída. "
                    f"Configuração inicial: "
                    f"{resultado['progresso']}%."
                ),
                "info",
            )

        return redirecionar_por_acesso(
            current_user
        )

    return render_template(
        "auth/alterar_password.html"
    )


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    utilizador = current_user
    AuthService.registar_logout(
        utilizador
    )
    logout_user()

    flash(
        "Sessão encerrada com sucesso.",
        "success",
    )

    return redirect(
        url_for("auth.login")
    )
