from flask import current_app

from app.services.licenca_service import LicencaService
from app.services.onboarding_service import OnboardingService


class AcessoEscolarService:
    """
    Motor central de entrada e acesso ao sistema.

    Este serviço NÃO faz redirect.
    Ele apenas decide:

    - se o acesso é permitido;
    - por que motivo foi bloqueado;
    - para onde o utilizador deve ser encaminhado.

    As rotas, decorators e middlewares apenas executam
    a decisão produzida por este motor.
    """

    # =========================================================
    # DESTINOS OFICIAIS
    # =========================================================

    DESTINO_LOGIN = "LOGIN"

    DESTINO_PLATAFORMA = "PLATAFORMA"

    DESTINO_ALTERAR_PASSWORD = (
        "ALTERAR_PASSWORD"
    )

    DESTINO_ONBOARDING = "ONBOARDING"

    DESTINO_DASHBOARD_ESCOLA = (
        "DASHBOARD_ESCOLA"
    )

    DESTINO_BLOQUEIO = "BLOQUEIO"

    DESTINO_PORTAL_ALUNO = "PORTAL_ALUNO"

    # =========================================================
    # MOTIVOS
    # =========================================================

    MOTIVO_NAO_AUTENTICADO = (
        "NAO_AUTENTICADO"
    )

    MOTIVO_UTILIZADOR_INATIVO = (
        "UTILIZADOR_INATIVO"
    )

    MOTIVO_SEM_ESCOLA = "SEM_ESCOLA"

    MOTIVO_ESCOLA_INATIVA = (
        "ESCOLA_INATIVA"
    )

    MOTIVO_SEM_LICENCA = "SEM_LICENCA"

    MOTIVO_LICENCA_BLOQUEADA = (
        "LICENCA_BLOQUEADA"
    )

    MOTIVO_PASSWORD_PROVISORIA = (
        "PASSWORD_PROVISORIA"
    )

    MOTIVO_ONBOARDING_PENDENTE = (
        "ONBOARDING_PENDENTE"
    )

    MOTIVO_PERFIL_INATIVO = (
        "PERFIL_INATIVO"
    )

    MOTIVO_ACESSO_LIBERADO = (
        "ACESSO_LIBERADO"
    )

    # =========================================================
    # RESULTADOS
    # =========================================================

    @staticmethod
    def resultado(
        *,
        permitido,
        destino,
        motivo,
        mensagem=None,
        utilizador=None,
        escola=None,
        licenca=None,
        onboarding=None,
        etapa=None,
        dados=None,
    ):
        """
        Padroniza todas as respostas do Motor de Acesso.
        """

        return {
            "permitido": permitido,
            "destino": destino,
            "motivo": motivo,
            "mensagem": mensagem,
            "utilizador": utilizador,
            "escola": escola,
            "licenca": licenca,
            "onboarding": onboarding,
            "etapa": etapa,
            "dados": dados or {},
        }

    # =========================================================
    # AUXILIARES
    # =========================================================

    @staticmethod
    def utilizador_autenticado(
        utilizador,
    ):
        """
        Verifica autenticação de forma compatível
        com Flask-Login.
        """

        if utilizador is None:
            return False

        return bool(
            getattr(
                utilizador,
                "is_authenticated",
                False,
            )
        )

    @staticmethod
    def utilizador_ativo(
        utilizador,
    ):
        """
        Aceita o padrão Flask-Login is_active
        e também protege pelo estado do registo.
        """

        if utilizador is None:
            return False

        is_active = getattr(
            utilizador,
            "is_active",
            None,
        )

        if is_active is not None:
            if not bool(is_active):
                return False

        estado = getattr(
            utilizador,
            "estado",
            None,
        )

        if estado is not None:
            return (
                str(estado)
                .strip()
                .lower()
                == "ativo"
            )

        return True

    @staticmethod
    def perfil_ativo(
        utilizador,
    ):
        """
        Confirma se o perfil associado continua ativo.

        SuperAdmin é tratado antes desta etapa.
        """

        perfil = getattr(
            utilizador,
            "perfil",
            None,
        )

        if perfil is None:
            return False

        estado = getattr(
            perfil,
            "estado",
            None,
        )

        if estado is None:
            return True

        return (
            str(estado)
            .strip()
            .lower()
            == "ativo"
        )

    @staticmethod
    def escola_ativa(
        escola,
    ):
        if escola is None:
            return False

        estado = getattr(
            escola,
            "estado",
            None,
        )

        if estado is None:
            return False

        return (
            str(estado)
            .strip()
            .lower()
            == "ativo"
        )

    @staticmethod
    def precisa_alterar_password(
        utilizador,
    ):
        return bool(
            getattr(
                utilizador,
                "deve_alterar_password",
                False,
            )
        )


    @staticmethod
    def e_aluno(
        utilizador,
    ):
        perfil = getattr(
            utilizador,
            "perfil",
            None,
        )

        return bool(
            perfil
            and getattr(
                perfil,
                "codigo",
                None,
            )
            == "ALUNO"
            and not getattr(
                perfil,
                "e_global",
                False,
            )
        )

    # =========================================================
    # DECISÃO PRINCIPAL
    # =========================================================

    @staticmethod
    def avaliar(
        utilizador,
    ):
        """
        Executa o Gateway completo.

        Esta é a principal função do motor.
        """

        # -----------------------------------------------------
        # 1. AUTENTICAÇÃO
        # -----------------------------------------------------

        if not (
            AcessoEscolarService
            .utilizador_autenticado(
                utilizador
            )
        ):
            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_LOGIN
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_NAO_AUTENTICADO
                    ),
                    mensagem=(
                        "Inicie sessão para continuar."
                    ),
                )
            )

        # -----------------------------------------------------
        # 2. UTILIZADOR ATIVO
        # -----------------------------------------------------

        if not (
            AcessoEscolarService
            .utilizador_ativo(
                utilizador
            )
        ):
            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_BLOQUEIO
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_UTILIZADOR_INATIVO
                    ),
                    mensagem=(
                        "A sua conta encontra-se "
                        "inativa ou bloqueada."
                    ),
                    utilizador=utilizador,
                )
            )

        # -----------------------------------------------------
        # 3. SUPERADMIN
        # -----------------------------------------------------

        if bool(
            getattr(
                utilizador,
                "e_superadmin",
                False,
            )
        ):
            return (
                AcessoEscolarService.resultado(
                    permitido=True,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_PLATAFORMA
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_ACESSO_LIBERADO
                    ),
                    mensagem=None,
                    utilizador=utilizador,
                    dados={
                        "tipo_acesso": (
                            "superadmin"
                        ),
                    },
                )
            )

        # -----------------------------------------------------
        # 4. ESCOLA
        # -----------------------------------------------------

        escola_id = getattr(
            utilizador,
            "escola_id",
            None,
        )

        if not escola_id:
            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_BLOQUEIO
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_SEM_ESCOLA
                    ),
                    mensagem=(
                        "O utilizador não está "
                        "associado a uma escola."
                    ),
                    utilizador=utilizador,
                )
            )

        escola = getattr(
            utilizador,
            "escola",
            None,
        )

        if escola is None:
            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_BLOQUEIO
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_SEM_ESCOLA
                    ),
                    mensagem=(
                        "Não foi possível localizar "
                        "a escola do utilizador."
                    ),
                    utilizador=utilizador,
                )
            )

        # -----------------------------------------------------
        # 5. ESTADO DA ESCOLA
        # -----------------------------------------------------

        if not (
            AcessoEscolarService
            .escola_ativa(
                escola
            )
        ):
            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_BLOQUEIO
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_ESCOLA_INATIVA
                    ),
                    mensagem=(
                        "A escola encontra-se "
                        "inativa ou bloqueada."
                    ),
                    utilizador=utilizador,
                    escola=escola,
                )
            )

        # -----------------------------------------------------
        # 6. LICENCIAMENTO
        # -----------------------------------------------------

        resultado_licenca = (
            LicencaService
            .validar_acesso_utilizador(
                utilizador
            )
        )

        licenca = resultado_licenca.get(
            "licenca"
        )

        if not resultado_licenca.get(
            "permitido",
            False,
        ):
            estado_licenca = (
                resultado_licenca.get(
                    "estado"
                )
            )

            if estado_licenca == "sem_licenca":
                motivo = (
                    AcessoEscolarService
                    .MOTIVO_SEM_LICENCA
                )
            else:
                motivo = (
                    AcessoEscolarService
                    .MOTIVO_LICENCA_BLOQUEADA
                )

            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_BLOQUEIO
                    ),
                    motivo=motivo,
                    mensagem=(
                        resultado_licenca.get(
                            "mensagem"
                        )
                        or (
                            "A licença da escola "
                            "não permite acesso."
                        )
                    ),
                    utilizador=utilizador,
                    escola=escola,
                    licenca=licenca,
                    dados={
                        "estado_licenca": (
                            estado_licenca
                        ),
                    },
                )
            )

        # -----------------------------------------------------
        # 7. PASSWORD PROVISÓRIA
        # -----------------------------------------------------

        if (
            AcessoEscolarService
            .precisa_alterar_password(
                utilizador
            )
        ):

            onboarding = (
                OnboardingService
                .obter_por_escola(
                    escola_id
                )
            )

            etapa = None

            if onboarding is not None:
                etapa = (
                    OnboardingService
                    .obter_etapa(
                        onboarding=onboarding,
                        codigo=(
                            "ALTERAR_PASSWORD"
                        ),
                    )
                )

            return (
                AcessoEscolarService.resultado(
                    permitido=False,
                    destino=(
                        AcessoEscolarService
                        .DESTINO_ALTERAR_PASSWORD
                    ),
                    motivo=(
                        AcessoEscolarService
                        .MOTIVO_PASSWORD_PROVISORIA
                    ),
                    mensagem=(
                        "Por segurança, altere a "
                        "palavra-passe provisória "
                        "antes de continuar."
                    ),
                    utilizador=utilizador,
                    escola=escola,
                    licenca=licenca,
                    onboarding=onboarding,
                    etapa=etapa,
                )
            )

        # -----------------------------------------------------
        # 8. PERFIL
        # -----------------------------------------------------

        if not (
            AcessoEscolarService
            .perfil_ativo(
                utilizador
            )
        ):
            return AcessoEscolarService.resultado(
                permitido=False,
                destino=AcessoEscolarService.DESTINO_BLOQUEIO,
                motivo=AcessoEscolarService.MOTIVO_PERFIL_INATIVO,
                mensagem=(
                    "O perfil de acesso do utilizador "
                    "encontra-se inativo ou inválido."
                ),
                utilizador=utilizador,
                escola=escola,
                licenca=licenca,
            )

        # -----------------------------------------------------
        # 9. PORTAL DO ALUNO
        # -----------------------------------------------------

        if AcessoEscolarService.e_aluno(
            utilizador
        ):
            return AcessoEscolarService.resultado(
                permitido=True,
                destino=AcessoEscolarService.DESTINO_PORTAL_ALUNO,
                motivo=AcessoEscolarService.MOTIVO_ACESSO_LIBERADO,
                mensagem=None,
                utilizador=utilizador,
                escola=escola,
                licenca=licenca,
                dados={
                    "tipo_acesso": "aluno",
                    "perfil_codigo": "ALUNO",
                },
            )

        # -----------------------------------------------------
        # 10. ONBOARDING ADMINISTRATIVO
        # -----------------------------------------------------

        resultado_onboarding = (
            OnboardingService
            .obter_resumo(
                escola_id
            )
        )

        if not resultado_onboarding.get(
            "sucesso",
            False,
        ):
            return AcessoEscolarService.resultado(
                permitido=False,
                destino=AcessoEscolarService.DESTINO_ONBOARDING,
                motivo=AcessoEscolarService.MOTIVO_ONBOARDING_PENDENTE,
                mensagem=(
                    "A configuração inicial da escola "
                    "precisa ser concluída."
                ),
                utilizador=utilizador,
                escola=escola,
                licenca=licenca,
            )

        onboarding = resultado_onboarding.get(
            "onboarding"
        )
        etapa_atual = resultado_onboarding.get(
            "etapa_atual"
        )

        if not resultado_onboarding.get(
            "concluido",
            False,
        ):
            return AcessoEscolarService.resultado(
                permitido=False,
                destino=AcessoEscolarService.DESTINO_ONBOARDING,
                motivo=AcessoEscolarService.MOTIVO_ONBOARDING_PENDENTE,
                mensagem="Conclua a configuração inicial da escola.",
                utilizador=utilizador,
                escola=escola,
                licenca=licenca,
                onboarding=onboarding,
                etapa=etapa_atual,
                dados={
                    "progresso": resultado_onboarding.get(
                        "progresso",
                        0,
                    ),
                },
            )

        # -----------------------------------------------------
        # 11. ACESSO ESCOLAR ADMINISTRATIVO
        # -----------------------------------------------------

        return AcessoEscolarService.resultado(
            permitido=True,
            destino=AcessoEscolarService.DESTINO_DASHBOARD_ESCOLA,
            motivo=AcessoEscolarService.MOTIVO_ACESSO_LIBERADO,
            mensagem=None,
            utilizador=utilizador,
            escola=escola,
            licenca=licenca,
            onboarding=onboarding,
            dados={
                "tipo_acesso": "escolar",
                "perfil_codigo": getattr(
                    getattr(
                        utilizador,
                        "perfil",
                        None,
                    ),
                    "codigo",
                    None,
                ),
            },
        )

    # =========================================================
    # DIAGNÓSTICO
    # =========================================================

    @staticmethod
    def diagnosticar(
        utilizador,
    ):
        """
        Versão destinada a diagnóstico administrativo.

        Nunca deve conter password ou dados sensíveis.
        """

        try:
            resultado = (
                AcessoEscolarService.avaliar(
                    utilizador
                )
            )

            return {
                "sucesso": True,
                "permitido": resultado[
                    "permitido"
                ],
                "destino": resultado[
                    "destino"
                ],
                "motivo": resultado[
                    "motivo"
                ],
                "mensagem": resultado[
                    "mensagem"
                ],
                "utilizador_id": getattr(
                    utilizador,
                    "id",
                    None,
                ),
                "escola_id": getattr(
                    utilizador,
                    "escola_id",
                    None,
                ),
                "licenca_id": getattr(
                    resultado.get(
                        "licenca"
                    ),
                    "id",
                    None,
                ),
                "onboarding_id": getattr(
                    resultado.get(
                        "onboarding"
                    ),
                    "id",
                    None,
                ),
                "etapa": getattr(
                    resultado.get(
                        "etapa"
                    ),
                    "codigo",
                    None,
                ),
            }

        except Exception as erro:
            current_app.logger.exception(
                (
                    "Erro ao executar diagnóstico "
                    "do Motor de Acesso Escolar: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "permitido": False,
                "destino": (
                    AcessoEscolarService
                    .DESTINO_BLOQUEIO
                ),
                "motivo": "ERRO_INTERNO",
                "mensagem": (
                    "Não foi possível verificar "
                    "o acesso ao sistema."
                ),
            }