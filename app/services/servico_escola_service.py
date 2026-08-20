from decimal import (
    Decimal,
    InvalidOperation,
)

from flask import current_app
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db

from app.models import (
    ServicoEscola,
)

from app.services.onboarding_service import (
    OnboardingService,
)


class ServicoEscolaService:
    """
    Motor central de gestão dos serviços
    disponibilizados por cada escola.

    Responsabilidades:
    - validar serviços;
    - criar;
    - editar;
    - listar;
    - ativar;
    - desativar;
    - impedir duplicações;
    - integrar com onboarding.
    """

    CATEGORIAS_VALIDAS = {
        "matricula",
        "propina",
        "academico",
        "documento",
        "transporte",
        "alimentacao",
        "biblioteca",
        "uniforme",
        "atividade",
        "outro",
    }

    TIPOS_COBRANCA_VALIDOS = {
        "unica",
        "recorrente",
        "gratuita",
    }

    PERIODICIDADES_VALIDAS = {
        "nenhuma",
        "mensal",
        "trimestral",
        "semestral",
        "anual",
    }

    ESTADOS_VALIDOS = {
        "ativo",
        "inativo",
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
    def converter_booleano(
        valor,
        padrao=False,
    ):

        if valor is None:
            return padrao

        if isinstance(
            valor,
            bool,
        ):
            return valor

        valor = str(
            valor
        ).strip().lower()

        return valor in {
            "1",
            "true",
            "sim",
            "yes",
            "on",
        }

    @staticmethod
    def converter_decimal(
        valor,
    ):

        if valor is None:
            return Decimal("0.00")

        if isinstance(
            valor,
            Decimal,
        ):
            return valor

        valor = str(
            valor
        ).strip()

        if not valor:
            return Decimal("0.00")

        valor = valor.replace(
            " ",
            "",
        )

        # Permite:
        # 25000
        # 25000.50
        # 25000,50

        if (
            "," in valor
            and "." not in valor
        ):
            valor = valor.replace(
                ",",
                ".",
            )

        try:

            return Decimal(
                valor
            ).quantize(
                Decimal("0.01")
            )

        except (
            InvalidOperation,
            ValueError,
        ):
            return None

    @staticmethod
    def normalizar_codigo(
        codigo,
    ):

        codigo = (
            ServicoEscolaService
            .limpar_texto(
                codigo
            )
        )

        if not codigo:
            return None

        codigo = (
            codigo
            .upper()
            .replace(
                " ",
                "_",
            )
            .replace(
                "-",
                "_",
            )
        )

        return codigo

    # =========================================================
    # VALIDAÇÃO
    # =========================================================

    @staticmethod
    def validar_dados(
        *,
        dados,
    ):

        nome = (
            ServicoEscolaService
            .limpar_texto(
                dados.get(
                    "nome"
                )
            )
        )

        codigo = (
            ServicoEscolaService
            .normalizar_codigo(
                dados.get(
                    "codigo"
                )
            )
        )

        categoria = (
            ServicoEscolaService
            .limpar_texto(
                dados.get(
                    "categoria"
                )
            )
            or "outro"
        ).lower()

        tipo_cobranca = (
            ServicoEscolaService
            .limpar_texto(
                dados.get(
                    "tipo_cobranca"
                )
            )
            or "unica"
        ).lower()

        periodicidade = (
            ServicoEscolaService
            .limpar_texto(
                dados.get(
                    "periodicidade"
                )
            )
            or "nenhuma"
        ).lower()

        valor = (
            ServicoEscolaService
            .converter_decimal(
                dados.get(
                    "valor"
                )
            )
        )

        moeda = (
            ServicoEscolaService
            .limpar_texto(
                dados.get(
                    "moeda"
                )
            )
            or "AOA"
        ).upper()

        if not nome:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome "
                    "do serviço."
                ),
            }

        if len(
            nome
        ) > 150:

            return {
                "sucesso": False,
                "mensagem": (
                    "O nome do serviço "
                    "é demasiado longo."
                ),
            }

        if not codigo:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o código "
                    "do serviço."
                ),
            }

        if len(
            codigo
        ) > 40:

            return {
                "sucesso": False,
                "mensagem": (
                    "O código do serviço "
                    "é demasiado longo."
                ),
            }

        if (
            categoria
            not in ServicoEscolaService
            .CATEGORIAS_VALIDAS
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Categoria de serviço "
                    "inválida."
                ),
            }

        if (
            tipo_cobranca
            not in ServicoEscolaService
            .TIPOS_COBRANCA_VALIDOS
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Tipo de cobrança "
                    "inválido."
                ),
            }

        if (
            periodicidade
            not in ServicoEscolaService
            .PERIODICIDADES_VALIDAS
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Periodicidade inválida."
                ),
            }

        if valor is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Informe um valor válido."
                ),
            }

        if valor < 0:

            return {
                "sucesso": False,
                "mensagem": (
                    "O valor do serviço "
                    "não pode ser negativo."
                ),
            }

        if (
            tipo_cobranca
            == "gratuita"
        ):
            valor = Decimal(
                "0.00"
            )

            periodicidade = (
                "nenhuma"
            )

        if (
            tipo_cobranca
            == "unica"
        ):
            periodicidade = (
                "nenhuma"
            )

        if (
            tipo_cobranca
            == "recorrente"
            and periodicidade
            == "nenhuma"
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Um serviço recorrente "
                    "deve possuir uma "
                    "periodicidade."
                ),
            }

        return {
            "sucesso": True,
            "dados": {
                "nome": nome,
                "codigo": codigo,
                "descricao": (
                    ServicoEscolaService
                    .limpar_texto(
                        dados.get(
                            "descricao"
                        )
                    )
                ),
                "categoria": (
                    categoria
                ),
                "tipo_cobranca": (
                    tipo_cobranca
                ),
                "periodicidade": (
                    periodicidade
                ),
                "valor": valor,
                "moeda": moeda,
                "obrigatorio": (
                    ServicoEscolaService
                    .converter_booleano(
                        dados.get(
                            "obrigatorio"
                        )
                    )
                ),
                "permite_desconto": (
                    ServicoEscolaService
                    .converter_booleano(
                        dados.get(
                            "permite_desconto"
                        ),
                        True,
                    )
                ),
                "permite_isencao": (
                    ServicoEscolaService
                    .converter_booleano(
                        dados.get(
                            "permite_isencao"
                        ),
                        True,
                    )
                ),
                "aplica_multa": (
                    ServicoEscolaService
                    .converter_booleano(
                        dados.get(
                            "aplica_multa"
                        )
                    )
                ),
                "gera_divida": (
                    ServicoEscolaService
                    .converter_booleano(
                        dados.get(
                            "gera_divida"
                        ),
                        True,
                    )
                ),
            },
        }

    # =========================================================
    # CONSULTAS
    # =========================================================

    @staticmethod
    def obter(
        servico_id,
    ):

        return db.session.get(
            ServicoEscola,
            servico_id,
        )

    @staticmethod
    def listar(
        escola_id,
        *,
        apenas_ativos=False,
    ):

        consulta = (
            db.select(
                ServicoEscola
            )
            .where(
                ServicoEscola.escola_id
                == escola_id
            )
        )

        if apenas_ativos:

            consulta = (
                consulta.where(
                    ServicoEscola.estado
                    == "ativo"
                )
            )

        consulta = (
            consulta.order_by(
                ServicoEscola.ordem.asc(),
                ServicoEscola.nome.asc(),
            )
        )

        return (
            db.session.execute(
                consulta
            )
            .scalars()
            .all()
        )

    @staticmethod
    def contar_ativos(
        escola_id,
    ):

        return (
            db.session.execute(
                db.select(
                    db.func.count(
                        ServicoEscola.id
                    )
                )
                .where(
                    ServicoEscola.escola_id
                    == escola_id,
                    ServicoEscola.estado
                    == "ativo",
                )
            )
            .scalar_one()
        )

    # =========================================================
    # DUPLICAÇÃO
    # =========================================================

    @staticmethod
    def verificar_duplicado(
        *,
        escola_id,
        codigo,
        nome,
        ignorar_id=None,
    ):

        consulta = (
            db.select(
                ServicoEscola
            )
            .where(
                ServicoEscola.escola_id
                == escola_id,
                db.or_(
                    ServicoEscola.codigo
                    == codigo,
                    ServicoEscola.nome
                    == nome,
                ),
            )
        )

        if ignorar_id is not None:

            consulta = (
                consulta.where(
                    ServicoEscola.id
                    != ignorar_id
                )
            )

        return (
            db.session.execute(
                consulta
            )
            .scalars()
            .first()
        )

    # =========================================================
    # CRIAÇÃO
    # =========================================================

    @staticmethod
    def criar(
        *,
        escola,
        utilizador,
        dados,
        concluir_onboarding=False,
        commit=True,
    ):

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

        if (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
            != escola.id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador não "
                    "pertence à escola."
                ),
            }

        validacao = (
            ServicoEscolaService
            .validar_dados(
                dados=dados
            )
        )

        if not validacao[
            "sucesso"
        ]:

            return validacao

        dados_normalizados = (
            validacao[
                "dados"
            ]
        )

        existente = (
            ServicoEscolaService
            .verificar_duplicado(
                escola_id=(
                    escola.id
                ),
                codigo=(
                    dados_normalizados[
                        "codigo"
                    ]
                ),
                nome=(
                    dados_normalizados[
                        "nome"
                    ]
                ),
            )
        )

        if existente is not None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um serviço "
                    "com este nome ou código."
                ),
            }

        try:

            maior_ordem = (
                db.session.execute(
                    db.select(
                        db.func.max(
                            ServicoEscola.ordem
                        )
                    )
                    .where(
                        ServicoEscola.escola_id
                        == escola.id
                    )
                )
                .scalar_one()
            )

            ordem = (
                int(
                    maior_ordem or 0
                )
                + 1
            )

            servico = (
                ServicoEscola(
                    escola_id=(
                        escola.id
                    ),
                    codigo=(
                        dados_normalizados[
                            "codigo"
                        ]
                    ),
                    nome=(
                        dados_normalizados[
                            "nome"
                        ]
                    ),
                    descricao=(
                        dados_normalizados[
                            "descricao"
                        ]
                    ),
                    categoria=(
                        dados_normalizados[
                            "categoria"
                        ]
                    ),
                    tipo_cobranca=(
                        dados_normalizados[
                            "tipo_cobranca"
                        ]
                    ),
                    periodicidade=(
                        dados_normalizados[
                            "periodicidade"
                        ]
                    ),
                    valor=(
                        dados_normalizados[
                            "valor"
                        ]
                    ),
                    moeda=(
                        dados_normalizados[
                            "moeda"
                        ]
                    ),
                    obrigatorio=(
                        dados_normalizados[
                            "obrigatorio"
                        ]
                    ),
                    permite_desconto=(
                        dados_normalizados[
                            "permite_desconto"
                        ]
                    ),
                    permite_isencao=(
                        dados_normalizados[
                            "permite_isencao"
                        ]
                    ),
                    aplica_multa=(
                        dados_normalizados[
                            "aplica_multa"
                        ]
                    ),
                    gera_divida=(
                        dados_normalizados[
                            "gera_divida"
                        ]
                    ),
                    ordem=ordem,
                    estado="ativo",
                    criado_por_id=(
                        utilizador.id
                    ),
                )
            )

            db.session.add(
                servico
            )

            db.session.flush()

            resultado_onboarding = None

            if concluir_onboarding:

                resultado_onboarding = (
                    ServicoEscolaService
                    .concluir_onboarding(
                        escola=escola,
                        utilizador=(
                            utilizador
                        ),
                        commit=False,
                    )
                )

                if not (
                    resultado_onboarding[
                        "sucesso"
                    ]
                ):

                    db.session.rollback()

                    return (
                        resultado_onboarding
                    )

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Serviço criado "
                    "com sucesso."
                ),
                "servico": servico,
                "servico_id": (
                    servico.id
                ),
                "progresso": (
                    resultado_onboarding
                    .get(
                        "progresso"
                    )
                    if (
                        resultado_onboarding
                    )
                    else None
                ),
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade "
                    "ao criar serviço: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um serviço "
                    "com estes dados."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados "
                    "ao criar serviço: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível "
                    "criar o serviço."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao "
                    "criar serviço: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro "
                    "inesperado ao criar "
                    "o serviço."
                ),
            }

    # =========================================================
    # EDIÇÃO
    # =========================================================

    @staticmethod
    def editar(
        *,
        servico,
        utilizador,
        dados,
        commit=True,
    ):

        if servico is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Serviço não encontrado."
                ),
            }

        if (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
            != servico.escola_id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Não possui acesso "
                    "a este serviço."
                ),
            }

        validacao = (
            ServicoEscolaService
            .validar_dados(
                dados=dados
            )
        )

        if not validacao[
            "sucesso"
        ]:

            return validacao

        novos_dados = (
            validacao[
                "dados"
            ]
        )

        duplicado = (
            ServicoEscolaService
            .verificar_duplicado(
                escola_id=(
                    servico.escola_id
                ),
                codigo=(
                    novos_dados[
                        "codigo"
                    ]
                ),
                nome=(
                    novos_dados[
                        "nome"
                    ]
                ),
                ignorar_id=(
                    servico.id
                ),
            )
        )

        if duplicado is not None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe outro "
                    "serviço com este "
                    "nome ou código."
                ),
            }

        try:

            servico.codigo = (
                novos_dados[
                    "codigo"
                ]
            )

            servico.nome = (
                novos_dados[
                    "nome"
                ]
            )

            servico.descricao = (
                novos_dados[
                    "descricao"
                ]
            )

            servico.categoria = (
                novos_dados[
                    "categoria"
                ]
            )

            servico.tipo_cobranca = (
                novos_dados[
                    "tipo_cobranca"
                ]
            )

            servico.periodicidade = (
                novos_dados[
                    "periodicidade"
                ]
            )

            servico.valor = (
                novos_dados[
                    "valor"
                ]
            )

            servico.moeda = (
                novos_dados[
                    "moeda"
                ]
            )

            servico.obrigatorio = (
                novos_dados[
                    "obrigatorio"
                ]
            )

            servico.permite_desconto = (
                novos_dados[
                    "permite_desconto"
                ]
            )

            servico.permite_isencao = (
                novos_dados[
                    "permite_isencao"
                ]
            )

            servico.aplica_multa = (
                novos_dados[
                    "aplica_multa"
                ]
            )

            servico.gera_divida = (
                novos_dados[
                    "gera_divida"
                ]
            )

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Serviço atualizado "
                    "com sucesso."
                ),
                "servico": servico,
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao editar "
                    "serviço: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível "
                    "atualizar o serviço."
                ),
            }

    # =========================================================
    # ESTADO
    # =========================================================

    @staticmethod
    def alterar_estado(
        *,
        servico,
        utilizador,
        estado,
        commit=True,
    ):

        if servico is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Serviço não encontrado."
                ),
            }

        if (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
            != servico.escola_id
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Não possui acesso "
                    "a este serviço."
                ),
            }

        estado = (
            ServicoEscolaService
            .limpar_texto(
                estado
            )
            or ""
        ).lower()

        if (
            estado
            not in ServicoEscolaService
            .ESTADOS_VALIDOS
        ):

            return {
                "sucesso": False,
                "mensagem": (
                    "Estado de serviço "
                    "inválido."
                ),
            }

        try:

            servico.estado = estado

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Estado do serviço "
                    "alterado com sucesso."
                ),
                "servico": servico,
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao alterar "
                    "estado do serviço: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível "
                    "alterar o estado "
                    "do serviço."
                ),
            }

    # =========================================================
    # ONBOARDING
    # =========================================================

    @staticmethod
    def concluir_onboarding(
        *,
        escola,
        utilizador,
        commit=True,
    ):
        """
        Conclui a etapa SERVICOS.

        Exige pelo menos um serviço ativo
        antes de permitir a conclusão.
        """

        total_ativos = (
            ServicoEscolaService
            .contar_ativos(
                escola.id
            )
        )

        if total_ativos <= 0:

            return {
                "sucesso": False,
                "mensagem": (
                    "Crie pelo menos um "
                    "serviço ativo antes "
                    "de concluir esta etapa."
                ),
            }

        resultado = (
            OnboardingService
            .concluir_etapa(
                escola_id=(
                    escola.id
                ),
                codigo="SERVICOS",
                utilizador_id=(
                    utilizador.id
                ),
                dados={
                    "total_servicos": (
                        total_ativos
                    ),
                },
                commit=commit,
            )
        )

        if not resultado[
            "sucesso"
        ]:

            return resultado

        return {
            "sucesso": True,
            "mensagem": (
                "Configuração dos "
                "serviços concluída "
                "com sucesso."
            ),
            "onboarding": (
                resultado.get(
                    "onboarding"
                )
            ),
            "progresso": (
                resultado.get(
                    "progresso"
                )
            ),
        }