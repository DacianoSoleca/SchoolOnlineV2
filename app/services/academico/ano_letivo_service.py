from datetime import (
    date,
    datetime,
    timedelta,
)

from flask import current_app
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db

from app.models import (
    AnoLetivo,
    PeriodoLetivo,
)

from app.services.auditoria_service import (
    AuditoriaService,
)

from app.services.onboarding_service import (
    OnboardingService,
)


class AnoLetivoService:
    """
    Motor central de gestão de anos letivos.

    Responsabilidades:
    - validar datas;
    - criar anos letivos;
    - garantir apenas um ano atual por escola;
    - criar períodos automaticamente;
    - integrar com onboarding;
    - registar auditoria.
    """

    TIPOS_CALENDARIO = {
        "trimestral",
        "semestral",
    }

    ESTADOS_VALIDOS = {
        "planeado",
        "ativo",
        "encerrado",
        "arquivado",
    }

    # =========================================================
    # AUXILIARES
    # =========================================================

    @staticmethod
    def limpar_texto(valor):

        if valor is None:
            return None

        valor = str(
            valor
        ).strip()

        return valor or None

    @staticmethod
    def converter_data(valor):
        """
        Aceita:
        - date;
        - datetime;
        - string YYYY-MM-DD.
        """

        if valor is None:
            return None

        if isinstance(
            valor,
            datetime,
        ):
            return valor.date()

        if isinstance(
            valor,
            date,
        ):
            return valor

        valor = str(
            valor
        ).strip()

        if not valor:
            return None

        try:

            return datetime.strptime(
                valor,
                "%Y-%m-%d",
            ).date()

        except ValueError:
            return None

    @staticmethod
    def gerar_codigo(
        data_inicio,
        data_fim,
    ):
        """
        Exemplo:
        2026-09-01 / 2027-07-31
        -> 2026_2027
        """

        return (
            f"{data_inicio.year}_"
            f"{data_fim.year}"
        )

    @staticmethod
    def gerar_nome(
        data_inicio,
        data_fim,
    ):
        """
        Exemplo:
        2026 / 2027
        """

        return (
            f"{data_inicio.year} / "
            f"{data_fim.year}"
        )

    # =========================================================
    # VALIDAÇÕES
    # =========================================================

    @staticmethod
    def validar_datas(
        *,
        data_inicio,
        data_fim,
    ):

        data_inicio = (
            AnoLetivoService
            .converter_data(
                data_inicio
            )
        )

        data_fim = (
            AnoLetivoService
            .converter_data(
                data_fim
            )
        )

        if data_inicio is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe uma data "
                    "de início válida."
                ),
            }

        if data_fim is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe uma data "
                    "de fim válida."
                ),
            }

        if data_fim <= data_inicio:

            return {
                "sucesso": False,
                "mensagem": (
                    "A data de fim deve "
                    "ser posterior à "
                    "data de início."
                ),
            }

        if (
            data_fim.year
            - data_inicio.year
            > 1
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O intervalo do ano "
                    "letivo é demasiado "
                    "longo."
                ),
            }

        return {
            "sucesso": True,
            "data_inicio": (
                data_inicio
            ),
            "data_fim": (
                data_fim
            ),
        }

    # =========================================================
    # CONSULTAS
    # =========================================================

    @staticmethod
    def obter(
        ano_letivo_id,
    ):

        return db.session.get(
            AnoLetivo,
            ano_letivo_id,
        )

    @staticmethod
    def listar(
        escola_id,
    ):

        return (
            db.session.execute(
                db.select(
                    AnoLetivo
                )
                .where(
                    AnoLetivo.escola_id
                    == escola_id
                )
                .order_by(
                    AnoLetivo
                    .data_inicio
                    .desc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter_atual(
        escola_id,
    ):

        return (
            db.session.execute(
                db.select(
                    AnoLetivo
                )
                .where(
                    AnoLetivo.escola_id
                    == escola_id,
                    AnoLetivo.atual.is_(
                        True
                    ),
                )
            )
            .scalar_one_or_none()
        )

    # =========================================================
    # PERÍODOS
    # =========================================================

    @staticmethod
    def criar_periodos_padrao(
        *,
        ano_letivo,
        tipo_calendario,
    ):
        """
        Cria automaticamente os períodos
        do ano letivo.

        Suporta:
        - trimestral;
        - semestral.
        """

        tipo_calendario = (
            AnoLetivoService
            .limpar_texto(
                tipo_calendario
            )
            or "trimestral"
        ).lower()

        if (
            tipo_calendario
            not in AnoLetivoService
            .TIPOS_CALENDARIO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Tipo de calendário "
                    "inválido."
                ),
            }

        if (
            tipo_calendario
            == "trimestral"
        ):

            configuracao = [
                {
                    "codigo": "T1",
                    "nome": (
                        "1.º Trimestre"
                    ),
                    "ordem": 1,
                },
                {
                    "codigo": "T2",
                    "nome": (
                        "2.º Trimestre"
                    ),
                    "ordem": 2,
                },
                {
                    "codigo": "T3",
                    "nome": (
                        "3.º Trimestre"
                    ),
                    "ordem": 3,
                },
            ]

        else:

            configuracao = [
                {
                    "codigo": "S1",
                    "nome": (
                        "1.º Semestre"
                    ),
                    "ordem": 1,
                },
                {
                    "codigo": "S2",
                    "nome": (
                        "2.º Semestre"
                    ),
                    "ordem": 2,
                },
            ]

        total_dias = (
            ano_letivo.data_fim
            - ano_letivo.data_inicio
        ).days + 1

        quantidade_periodos = len(
            configuracao
        )

        if (
            total_dias
            < quantidade_periodos
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O intervalo do ano "
                    "letivo é demasiado "
                    "curto para criar "
                    "os períodos."
                ),
            }

        dias_base = (
            total_dias
            // quantidade_periodos
        )

        periodos = []

        inicio_periodo = (
            ano_letivo.data_inicio
        )

        for (
            indice,
            configuracao_periodo,
        ) in enumerate(
            configuracao
        ):

            codigo = (
                configuracao_periodo[
                    "codigo"
                ]
            )

            nome = (
                configuracao_periodo[
                    "nome"
                ]
            )

            ordem = (
                configuracao_periodo[
                    "ordem"
                ]
            )

            if (
                indice
                == quantidade_periodos - 1
            ):

                fim_periodo = (
                    ano_letivo.data_fim
                )

            else:

                fim_periodo = (
                    inicio_periodo
                    + timedelta(
                        days=(
                            dias_base
                            - 1
                        )
                    )
                )

            periodo = (
                PeriodoLetivo(
                    ano_letivo_id=(
                        ano_letivo.id
                    ),
                    codigo=codigo,
                    nome=nome,
                    tipo=(
                        tipo_calendario
                    ),
                    ordem=ordem,
                    data_inicio=(
                        inicio_periodo
                    ),
                    data_fim=(
                        fim_periodo
                    ),
                    estado="planeado",
                    permite_lancamento_notas=False,
                )
            )

            db.session.add(
                periodo
            )

            periodos.append(
                periodo
            )

            inicio_periodo = (
                fim_periodo
                + timedelta(
                    days=1
                )
            )

        db.session.flush()

        return {
            "sucesso": True,
            "periodos": (
                periodos
            ),
        }

    # =========================================================
    # ANO ATUAL
    # =========================================================

    @staticmethod
    def desmarcar_outros_anos_atuais(
        escola_id,
    ):
        """
        Garante que uma escola possua
        apenas um ano letivo atual.
        """

        anos = (
            db.session.execute(
                db.select(
                    AnoLetivo
                )
                .where(
                    AnoLetivo.escola_id
                    == escola_id,
                    AnoLetivo.atual.is_(
                        True
                    ),
                )
                .with_for_update()
            )
            .scalars()
            .all()
        )

        for ano in anos:
            ano.atual = False

    # =========================================================
    # CRIAÇÃO
    # =========================================================

    @staticmethod
    def criar(
        *,
        escola,
        utilizador,
        nome=None,
        data_inicio,
        data_fim,
        tipo_calendario=(
            "trimestral"
        ),
        observacoes=None,
        concluir_onboarding=True,
        commit=True,
    ):
        """
        Cria um ano letivo completo.

        Fluxo:
        1. valida dados;
        2. verifica duplicação;
        3. desmarca outro ano atual;
        4. cria o ano;
        5. cria os períodos;
        6. conclui onboarding;
        7. regista auditoria;
        8. commit.
        """

        if escola is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida."
                ),
            }

        if utilizador is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Utilizador inválido."
                ),
            }

        utilizador_escola_id = (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
        )

        if (
            utilizador_escola_id
            != escola.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador não "
                    "pertence à escola "
                    "informada."
                ),
            }

        validacao_datas = (
            AnoLetivoService
            .validar_datas(
                data_inicio=(
                    data_inicio
                ),
                data_fim=(
                    data_fim
                ),
            )
        )

        if not (
            validacao_datas[
                "sucesso"
            ]
        ):
            return validacao_datas

        data_inicio = (
            validacao_datas[
                "data_inicio"
            ]
        )

        data_fim = (
            validacao_datas[
                "data_fim"
            ]
        )

        tipo_calendario = (
            AnoLetivoService
            .limpar_texto(
                tipo_calendario
            )
            or "trimestral"
        ).lower()

        if (
            tipo_calendario
            not in AnoLetivoService
            .TIPOS_CALENDARIO
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Escolha um tipo de "
                    "calendário válido."
                ),
            }

        codigo = (
            AnoLetivoService
            .gerar_codigo(
                data_inicio,
                data_fim,
            )
        )

        nome = (
            AnoLetivoService
            .limpar_texto(
                nome
            )
            or
            AnoLetivoService
            .gerar_nome(
                data_inicio,
                data_fim,
            )
        )

        observacoes = (
            AnoLetivoService
            .limpar_texto(
                observacoes
            )
        )

        try:

            existente = (
                db.session.execute(
                    db.select(
                        AnoLetivo
                    )
                    .where(
                        AnoLetivo.escola_id
                        == escola.id,
                        db.or_(
                            AnoLetivo.codigo
                            == codigo,
                            AnoLetivo.nome
                            == nome,
                        ),
                    )
                )
                .scalar_one_or_none()
            )

            if existente is not None:

                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe um "
                        "ano letivo com "
                        "este período nesta "
                        "escola."
                    ),
                }

            (
                AnoLetivoService
                .desmarcar_outros_anos_atuais(
                    escola.id
                )
            )

            ano_letivo = (
                AnoLetivo(
                    escola_id=(
                        escola.id
                    ),
                    codigo=codigo,
                    nome=nome,
                    data_inicio=(
                        data_inicio
                    ),
                    data_fim=(
                        data_fim
                    ),
                    estado="ativo",
                    atual=True,
                    permite_matriculas=True,
                    observacoes=(
                        observacoes
                    ),
                    criado_por_id=(
                        utilizador.id
                    ),
                )
            )

            db.session.add(
                ano_letivo
            )

            db.session.flush()

            resultado_periodos = (
                AnoLetivoService
                .criar_periodos_padrao(
                    ano_letivo=(
                        ano_letivo
                    ),
                    tipo_calendario=(
                        tipo_calendario
                    ),
                )
            )

            if not (
                resultado_periodos[
                    "sucesso"
                ]
            ):

                db.session.rollback()

                return (
                    resultado_periodos
                )

            resultado_onboarding = None

            if concluir_onboarding:

                resultado_onboarding = (
                    OnboardingService
                    .concluir_etapa(
                        escola_id=(
                            escola.id
                        ),
                        codigo=(
                            "ANO_LETIVO"
                        ),
                        utilizador_id=(
                            utilizador.id
                        ),
                        dados={
                            "ano_letivo_id": (
                                ano_letivo.id
                            ),
                            "codigo": (
                                ano_letivo.codigo
                            ),
                            "nome": (
                                ano_letivo.nome
                            ),
                            "tipo_calendario": (
                                tipo_calendario
                            ),
                            "periodos_criados": (
                                len(
                                    resultado_periodos[
                                        "periodos"
                                    ]
                                )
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
                utilizador=(
                    utilizador
                ),
                escola=escola,
                acao=(
                    "CRIAR_ANO_LETIVO"
                ),
                modulo="ACADEMICO",
                entidade=(
                    "AnoLetivo"
                ),
                entidade_id=(
                    ano_letivo.id
                ),
                descricao=(
                    "Ano letivo criado "
                    "com sucesso."
                ),
                dados_novos={
                    "codigo": (
                        ano_letivo.codigo
                    ),
                    "nome": (
                        ano_letivo.nome
                    ),
                    "data_inicio": str(
                        ano_letivo
                        .data_inicio
                    ),
                    "data_fim": str(
                        ano_letivo
                        .data_fim
                    ),
                    "estado": (
                        ano_letivo.estado
                    ),
                    "atual": (
                        ano_letivo.atual
                    ),
                    "tipo_calendario": (
                        tipo_calendario
                    ),
                },
                sucesso=True,
            )

            if commit:
                db.session.commit()

            progresso = None

            if resultado_onboarding:

                progresso = (
                    resultado_onboarding
                    .get(
                        "progresso"
                    )
                )

            return {
                "sucesso": True,
                "mensagem": (
                    "Ano letivo criado "
                    "com sucesso."
                ),
                "ano_letivo": (
                    ano_letivo
                ),
                "periodos": (
                    resultado_periodos[
                        "periodos"
                    ]
                ),
                "onboarding": (
                    resultado_onboarding[
                        "onboarding"
                    ]
                    if (
                        resultado_onboarding
                    )
                    else None
                ),
                "progresso": (
                    progresso
                ),
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade "
                    "ao criar ano letivo: "
                    "%s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um "
                    "ano letivo com "
                    "estes dados."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados "
                    "ao criar ano letivo: "
                    "%s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível "
                    "criar o ano letivo."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao "
                    "criar ano letivo: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro "
                    "inesperado ao criar "
                    "o ano letivo."
                ),
            }