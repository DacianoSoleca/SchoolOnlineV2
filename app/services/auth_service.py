from datetime import datetime, timedelta
import re

from flask import current_app
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import Utilizador
from app.services.auditoria_service import AuditoriaService
from app.services.onboarding_service import OnboardingService


class AuthService:
    """
    Serviço central de autenticação e segurança.

    Responsabilidades:
    - autenticação;
    - proteção contra tentativas excessivas;
    - alteração segura de password;
    - auditoria;
    - integração do primeiro acesso com onboarding.
    """

    MAX_TENTATIVAS = 5
    MINUTOS_BLOQUEIO = 15

    # =========================================================
    # IDENTIFICADOR
    # =========================================================

    @staticmethod
    def normalizar_identificador(valor):

        if valor is None:
            return None

        valor = str(valor).strip().lower()

        return valor or None

    @staticmethod
    def obter_utilizador_por_identificador(
        identificador,
    ):
        """
        Procura por username ou e-mail.
        """

        identificador = (
            AuthService.normalizar_identificador(
                identificador
            )
        )

        if not identificador:
            return None

        return db.session.execute(
            db.select(Utilizador).where(
                db.or_(
                    func.lower(
                        Utilizador.username
                    )
                    == identificador,
                    func.lower(
                        Utilizador.email
                    )
                    == identificador,
                )
            )
        ).scalar_one_or_none()

    # =========================================================
    # BLOQUEIO TEMPORÁRIO
    # =========================================================

    @staticmethod
    def desbloquear_se_expirado(
        utilizador,
    ):

        if (
            utilizador.bloqueado_ate
            is not None
            and utilizador.bloqueado_ate
            <= datetime.utcnow()
        ):
            utilizador.bloqueado_ate = None
            utilizador.tentativas_falhadas = 0

    @staticmethod
    def registar_falha(
        utilizador,
        endereco_ip=None,
    ):

        utilizador.tentativas_falhadas += 1

        bloqueado = False

        if (
            utilizador.tentativas_falhadas
            >= AuthService.MAX_TENTATIVAS
        ):

            utilizador.bloqueado_ate = (
                datetime.utcnow()
                + timedelta(
                    minutes=(
                        AuthService
                        .MINUTOS_BLOQUEIO
                    )
                )
            )

            bloqueado = True

        AuditoriaService.registar(
            utilizador=utilizador,
            escola=utilizador.escola,
            acao=(
                "BLOQUEAR_UTILIZADOR"
                if bloqueado
                else "LOGIN_FALHADO"
            ),
            modulo="AUTENTICACAO",
            entidade="Utilizador",
            entidade_id=utilizador.id,
            descricao=(
                "Conta temporariamente bloqueada "
                "por excesso de tentativas."
                if bloqueado
                else (
                    "Tentativa de autenticação "
                    "inválida."
                )
            ),
            sucesso=False,
            mensagem_erro=(
                "Credenciais inválidas."
            ),
            endereco_ip=endereco_ip,
        )

        return bloqueado

    # =========================================================
    # AUTENTICAÇÃO
    # =========================================================

    @staticmethod
    def autenticar(
        *,
        identificador,
        password,
        endereco_ip=None,
    ):

        identificador = (
            AuthService.normalizar_identificador(
                identificador
            )
        )

        if not identificador or not password:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome de utilizador "
                    "ou e-mail e a palavra-passe."
                ),
            }

        try:

            utilizador = (
                AuthService
                .obter_utilizador_por_identificador(
                    identificador
                )
            )

            if utilizador is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Credenciais inválidas."
                    ),
                }

            AuthService.desbloquear_se_expirado(
                utilizador
            )

            if utilizador.estado != "ativo":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A sua conta encontra-se "
                        "inativa. Contacte o "
                        "administrador."
                    ),
                }

            if utilizador.esta_bloqueado():
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A conta encontra-se "
                        "temporariamente bloqueada. "
                        "Tente novamente mais tarde."
                    ),
                }

            if (
                utilizador.escola is not None
                and utilizador.escola.estado
                != "ativo"
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A escola associada à sua "
                        "conta encontra-se inativa."
                    ),
                }

            if not utilizador.verificar_password(
                password
            ):

                bloqueado = (
                    AuthService.registar_falha(
                        utilizador,
                        endereco_ip=endereco_ip,
                    )
                )

                db.session.commit()

                return {
                    "sucesso": False,
                    "mensagem": (
                        "A conta foi temporariamente "
                        "bloqueada por excesso de "
                        "tentativas."
                        if bloqueado
                        else "Credenciais inválidas."
                    ),
                }

            utilizador.registar_login(
                ip=endereco_ip
            )

            AuditoriaService.registar(
                utilizador=utilizador,
                escola=utilizador.escola,
                acao="LOGIN",
                modulo="AUTENTICACAO",
                entidade="Utilizador",
                entidade_id=utilizador.id,
                descricao=(
                    "Sessão iniciada com sucesso."
                ),
                sucesso=True,
                endereco_ip=endereco_ip,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Sessão iniciada com sucesso."
                ),
                "utilizador": utilizador,
                "deve_alterar_password": (
                    utilizador
                    .deve_alterar_password
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                "Erro de base de dados no login: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base de "
                    "dados durante a autenticação."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                "Erro inesperado no login: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "durante a autenticação."
                ),
            }

    # =========================================================
    # PASSWORD
    # =========================================================

    @staticmethod
    def validar_nova_password(
        password,
    ):

        if not password:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe a nova palavra-passe."
                ),
            }

        if len(password) < 8:
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe deve "
                    "possuir pelo menos 8 caracteres."
                ),
            }

        if len(password) > 128:
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe não pode "
                    "possuir mais de 128 caracteres."
                ),
            }

        if not re.search(
            r"[A-Z]",
            password,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe deve "
                    "conter pelo menos uma "
                    "letra maiúscula."
                ),
            }

        if not re.search(
            r"[a-z]",
            password,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe deve "
                    "conter pelo menos uma "
                    "letra minúscula."
                ),
            }

        if not re.search(
            r"[0-9]",
            password,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe deve "
                    "conter pelo menos um número."
                ),
            }

        if not re.search(
            r"[^A-Za-z0-9]",
            password,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe deve "
                    "conter pelo menos um "
                    "carácter especial."
                ),
            }

        return {
            "sucesso": True,
        }

    @staticmethod
    def alterar_password(
        *,
        utilizador,
        password_atual,
        nova_password,
        confirmar_password,
        endereco_ip=None,
    ):
        """
        Altera a password.

        Se for o primeiro acesso escolar,
        conclui ALTERAR_PASSWORD no onboarding
        antes do commit.
        """

        if utilizador is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Utilizador inválido."
                ),
            }

        if not password_atual:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe a palavra-passe atual."
                ),
            }

        if not utilizador.verificar_password(
            password_atual
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A palavra-passe atual "
                    "está incorreta."
                ),
            }

        if (
            nova_password
            != confirmar_password
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A confirmação da nova "
                    "palavra-passe não corresponde."
                ),
            }

        validacao = (
            AuthService.validar_nova_password(
                nova_password
            )
        )

        if not validacao["sucesso"]:
            return validacao

        if utilizador.verificar_password(
            nova_password
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A nova palavra-passe deve "
                    "ser diferente da atual."
                ),
            }

        primeiro_acesso = bool(
            utilizador.deve_alterar_password
        )

        try:

            utilizador.definir_password(
                nova_password,
                exigir_alteracao=False,
            )

            utilizador.tentativas_falhadas = 0
            utilizador.bloqueado_ate = None

            onboarding = None
            resultado_onboarding = None

            # -----------------------------------------
            # PRIMEIRO ACESSO DA ESCOLA
            # -----------------------------------------

            if (
                primeiro_acesso
                and utilizador.escola_id
                and not utilizador.e_superadmin
            ):

                onboarding = (
                    OnboardingService
                    .obter_por_escola(
                        utilizador.escola_id
                    )
                )

                if onboarding is not None:

                    resultado_onboarding = (
                        OnboardingService
                        .concluir_etapa(
                            escola_id=(
                                utilizador
                                .escola_id
                            ),
                            codigo=(
                                "ALTERAR_PASSWORD"
                            ),
                            utilizador_id=(
                                utilizador.id
                            ),
                            dados={
                                "concluida_por": (
                                    utilizador.id
                                ),
                                "primeiro_acesso": (
                                    True
                                ),
                            },
                            commit=False,
                        )
                    )

                    if not (
                        resultado_onboarding[
                            "sucesso"
                        ]
                    ):
                        db.session.rollback()

                        return {
                            "sucesso": False,
                            "mensagem": (
                                resultado_onboarding[
                                    "mensagem"
                                ]
                            ),
                        }

            AuditoriaService.registar(
                utilizador=utilizador,
                escola=utilizador.escola,
                acao="ALTERAR_PASSWORD",
                modulo="AUTENTICACAO",
                entidade="Utilizador",
                entidade_id=utilizador.id,
                descricao=(
                    "Palavra-passe alterada "
                    "com sucesso."
                ),
                dados_novos={
                    "primeiro_acesso": (
                        primeiro_acesso
                    ),
                    "onboarding_atualizado": (
                        resultado_onboarding
                        is not None
                    ),
                    "progresso_onboarding": (
                        resultado_onboarding.get(
                            "progresso"
                        )
                        if resultado_onboarding
                        else None
                    ),
                },
                sucesso=True,
                endereco_ip=endereco_ip,
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Palavra-passe alterada "
                    "com sucesso."
                ),
                "primeiro_acesso": (
                    primeiro_acesso
                ),
                "onboarding": onboarding,
                "progresso": (
                    resultado_onboarding.get(
                        "progresso"
                    )
                    if resultado_onboarding
                    else None
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao "
                    "alterar password: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro de base "
                    "de dados ao alterar a "
                    "palavra-passe."
                ),
            }

        except ValueError as erro:

            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": str(erro),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao alterar "
                    "password: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao alterar a palavra-passe."
                ),
            }

    # =========================================================
    # LOGOUT
    # =========================================================

    @staticmethod
    def registar_logout(
        utilizador,
    ):

        if utilizador is None:
            return

        try:

            AuditoriaService.registar(
                utilizador=utilizador,
                escola=utilizador.escola,
                acao="LOGOUT",
                modulo="AUTENTICACAO",
                entidade="Utilizador",
                entidade_id=utilizador.id,
                descricao="Sessão encerrada.",
                sucesso=True,
            )

            db.session.commit()

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                "Erro ao registar logout: %s",
                erro,
            )