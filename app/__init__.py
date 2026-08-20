from flask import (
    Flask,
    redirect,
    request,
    url_for,
)

from flask_login import (
    current_user,
)

from config import Config

from app.extensions import (
    db,
    login_manager,
    migrate,
)


# ============================================================
# FACTORY DA APLICAÇÃO
# ============================================================

def create_app(
    config_class=Config,
):
    app = Flask(
        __name__
    )

    app.config.from_object(
        config_class
    )

    inicializar_extensoes(
        app
    )

    carregar_modelos()

    registrar_blueprints(
        app
    )

    registrar_erros(
        app
    )

    registrar_comandos(
        app
    )

    registrar_middlewares(
        app
    )

    registrar_contexto_global(
        app
    )

    return app


# ============================================================
# EXTENSÕES
# ============================================================

def inicializar_extensoes(
    app,
):
    db.init_app(
        app
    )

    migrate.init_app(
        app,
        db,
    )

    login_manager.init_app(
        app
    )


# ============================================================
# MODELS
# ============================================================

def carregar_modelos():
    from app import models

    return models


# ============================================================
# BLUEPRINTS
# ============================================================

def registrar_blueprints(
    app,
):
    from app.auth import (
        auth_bp,
    )

    from app.financeiro_plataforma import (
        financeiro_plataforma_bp,
    )

    from app.licenciamento import (
        licenciamento_bp,
    )

    from app.main import (
        main_bp,
    )

    from app.onboarding import (
        onboarding_bp,
    )

    from app.plataforma import (
        plataforma_bp,
    )

    from app.localizacao import (
        localizacao_bp,
    )

    from app.funcionarios import (
        funcionarios_bp,
    )

    from app.matriculas import (
        matriculas_bp,
    )

    from app.alunos import (
        alunos_bp,
    )

    from app.financeiro_escolar import (
        financeiro_escolar_bp,
    )

    from app.portal_aluno import (
        portal_aluno_bp,
    )

    from app.academico import (
        academico_bp,
    )

    from app.mensagens import (
        mensagens_bp,
    )

    from app.mural import (
        mural_bp,
    )


    # ========================================================
    # ÁREA ESCOLAR
    # ========================================================

    app.register_blueprint(
        matriculas_bp
    )

    app.register_blueprint(
        alunos_bp
    )

    app.register_blueprint(
        funcionarios_bp
    )

    app.register_blueprint(
        academico_bp
    )

    app.register_blueprint(
        financeiro_escolar_bp
    )

    app.register_blueprint(
        localizacao_bp
    )

    app.register_blueprint(
        mensagens_bp
    )

    app.register_blueprint(
        mural_bp
    )


    # ========================================================
    # AUTENTICAÇÃO
    # ========================================================

    app.register_blueprint(
        auth_bp
    )


    # ========================================================
    # PLATAFORMA
    # ========================================================

    app.register_blueprint(
        financeiro_plataforma_bp
    )

    app.register_blueprint(
        licenciamento_bp
    )

    app.register_blueprint(
        main_bp
    )

    app.register_blueprint(
        onboarding_bp
    )

    app.register_blueprint(
        plataforma_bp
    )


    # ========================================================
    # PORTAL DO ALUNO
    # ========================================================

    app.register_blueprint(
        portal_aluno_bp
    )


# ============================================================
# HANDLERS DE ERRO
# ============================================================

def registrar_erros(
    app,
):
    from app.errors.handlers import (
        errors_bp,
    )

    app.register_blueprint(
        errors_bp
    )


# ============================================================
# COMANDOS CLI
# ============================================================

def registrar_comandos(
    app,
):

    # --------------------------------------------------------
    # SUPERADMIN
    # --------------------------------------------------------

    from app.commands import (
        registrar_comandos_superadmin,
    )

    registrar_comandos_superadmin(
        app
    )


    # --------------------------------------------------------
    # REGULARIDADE FINANCEIRA V28
    # --------------------------------------------------------

    from app.commands.regularidade_financeira import (
        registrar_comandos_regularidade,
    )

    registrar_comandos_regularidade(
        app
    )


    # --------------------------------------------------------
    # AUDITORIA FINANCEIRA V29
    # --------------------------------------------------------

    from app.commands.auditoria_financeira import (
        registrar_comandos_auditoria_financeira,
    )

    registrar_comandos_auditoria_financeira(
        app
    )


    # --------------------------------------------------------
    # AUDITORIA DE MENSAGENS V32.2
    # --------------------------------------------------------

    from app.commands.auditoria_mensagens import (
        registrar_comandos_auditoria_mensagens,
    )

    registrar_comandos_auditoria_mensagens(
        app
    )


    # --------------------------------------------------------
    # GRUPOS E COMUNIDADES V35
    # --------------------------------------------------------

    from app.commands.grupos_mensagens import (
        registrar_comandos_grupos_mensagens,
    )

    registrar_comandos_grupos_mensagens(
        app
    )


# ============================================================
# CONTEXTO GLOBAL
# ============================================================

def registrar_contexto_global(
    app,
):
    from app.services.mensagem_service import (
        MensagemService,
    )

    @app.context_processor
    def contexto_global_mensagens():

        if not current_user.is_authenticated:
            return {
                "total_mensagens_nao_lidas": 0,
            }

        escola_id = getattr(
            current_user,
            "escola_id",
            None,
        )

        utilizador_id = getattr(
            current_user,
            "id",
            None,
        )

        if (
            escola_id is None
            or utilizador_id is None
        ):
            return {
                "total_mensagens_nao_lidas": 0,
            }

        return {
            "total_mensagens_nao_lidas": (
                MensagemService
                .contar_nao_lidas(
                    escola_id=escola_id,
                    utilizador_id=utilizador_id,
                )
            ),
        }


# ============================================================
# MIDDLEWARES
# ============================================================

def registrar_middlewares(
    app,
):
    from app.licenciamento.middleware import (
        registar_middleware_licenciamento,
    )

    registar_middleware_licenciamento(
        app
    )


    # ========================================================
    # PROTEÇÃO DA ÁREA ADMINISTRATIVA
    # ========================================================

    @app.before_request
    def proteger_area_administrativa_de_alunos():
        """
        Impede utilizadores com perfil ALUNO
        de entrarem nas áreas administrativas.
        """

        if not current_user.is_authenticated:
            return None

        perfil = getattr(
            current_user,
            "perfil",
            None,
        )

        if not (
            perfil
            and getattr(
                perfil,
                "codigo",
                None,
            )
            == "ALUNO"
        ):
            return None

        endpoint = (
            request.endpoint
            or ""
        )

        endpoints_permitidos = {
            "static",
            "auth.login",
            "auth.logout",
            "auth.alterar_password",
            "portal_aluno.dashboard",
            "portal_aluno.financeiro",
            "portal_aluno.detalhe_cobranca",
            "portal_aluno.recibo_pagamento",
        }

        if (
            endpoint
            in endpoints_permitidos
        ):
            return None

        if endpoint.startswith(
            "portal_aluno."
        ):
            return None

        return redirect(
            url_for(
                "portal_aluno.dashboard"
            )
        )
