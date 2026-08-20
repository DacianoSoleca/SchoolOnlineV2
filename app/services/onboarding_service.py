from datetime import datetime

from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    OnboardingEscola,
    OnboardingEtapa,
)


class OnboardingService:
    """
    Motor central de onboarding das escolas.

    Responsabilidades:
    - criar automaticamente o onboarding;
    - criar as etapas iniciais;
    - impedir duplicação;
    - controlar a ordem das etapas;
    - calcular o progresso;
    - concluir etapas;
    - controlar quando a escola está totalmente configurada;
    - servir de base para o middleware de onboarding.
    """

    ESTADO_PENDENTE = "pendente"
    ESTADO_EM_ANDAMENTO = "em_andamento"
    ESTADO_CONCLUIDO = "concluido"

    ETAPA_PENDENTE = "pendente"
    ETAPA_EM_ANDAMENTO = "em_andamento"
    ETAPA_CONCLUIDA = "concluida"

    # =========================================================
    # ETAPAS OFICIAIS
    # =========================================================

    ETAPAS_PADRAO = (
        {
            "codigo": "ALTERAR_PASSWORD",
            "nome": "Alterar palavra-passe",
            "descricao": (
                "Substituir a palavra-passe provisória "
                "do primeiro Diretor."
            ),
            "ordem": 10,
            "obrigatoria": True,
        },
        {
            "codigo": "DADOS_ESCOLA",
            "nome": "Completar dados da escola",
            "descricao": (
                "Confirmar e completar os dados "
                "institucionais da escola."
            ),
            "ordem": 20,
            "obrigatoria": True,
        },
        {
            "codigo": "ANO_LETIVO",
            "nome": "Configurar ano letivo",
            "descricao": (
                "Criar e configurar o primeiro "
                "ano letivo da escola."
            ),
            "ordem": 30,
            "obrigatoria": True,
        },
        {
            "codigo": "SERVICOS",
            "nome": "Criar serviços",
            "descricao": (
                "Configurar os serviços disponibilizados "
                "pela instituição."
            ),
            "ordem": 40,
            "obrigatoria": True,
        },
        {
            "codigo": "FUNCIONARIOS",
            "nome": "Cadastrar funcionários",
            "descricao": (
                "Cadastrar os primeiros funcionários "
                "que irão operar o sistema."
            ),
            "ordem": 50,
            "obrigatoria": True,
        },
    )

    # =========================================================
    # CONSULTAS
    # =========================================================

    @staticmethod
    def obter_por_escola(
        escola_id,
        *,
        bloquear=False,
    ):
        """
        Obtém o onboarding associado à escola.
        """

        if not escola_id:
            return None

        consulta = (
            db.select(OnboardingEscola)
            .where(
                OnboardingEscola.escola_id
                == escola_id
            )
        )

        if bloquear:
            consulta = consulta.with_for_update()

        return db.session.execute(
            consulta
        ).scalar_one_or_none()

    @staticmethod
    def obter_por_id(
        onboarding_id,
    ):
        if not onboarding_id:
            return None

        return db.session.get(
            OnboardingEscola,
            onboarding_id,
        )

    @staticmethod
    def obter_etapa(
        *,
        onboarding,
        codigo,
    ):
        """
        Procura uma etapa dentro do onboarding.
        """

        if onboarding is None:
            return None

        codigo = str(
            codigo or ""
        ).strip().upper()

        for etapa in onboarding.etapas:

            if etapa.codigo == codigo:
                return etapa

        return None

    @staticmethod
    def listar_etapas(
        onboarding,
    ):
        """
        Retorna as etapas ordenadas.
        """

        if onboarding is None:
            return []

        return sorted(
            onboarding.etapas,
            key=lambda etapa: etapa.ordem,
        )

    @staticmethod
    def obter_primeira_pendente(
        onboarding,
    ):
        """
        Retorna a primeira etapa obrigatória
        ainda não concluída.
        """

        for etapa in (
            OnboardingService.listar_etapas(
                onboarding
            )
        ):

            if (
                etapa.obrigatoria
                and etapa.estado
                != OnboardingService.ETAPA_CONCLUIDA
            ):
                return etapa

        return None

    # =========================================================
    # PROGRESSO
    # =========================================================

    @staticmethod
    def calcular_progresso(
        onboarding,
    ):
        """
        Calcula a percentagem de conclusão
        considerando apenas etapas obrigatórias.
        """

        if onboarding is None:
            return 0

        obrigatorias = [
            etapa
            for etapa in onboarding.etapas
            if etapa.obrigatoria
        ]

        if not obrigatorias:
            return 100

        concluidas = [
            etapa
            for etapa in obrigatorias
            if etapa.estado
            == OnboardingService.ETAPA_CONCLUIDA
        ]

        progresso = round(
            (
                len(concluidas)
                / len(obrigatorias)
            )
            * 100
        )

        return max(
            0,
            min(
                progresso,
                100,
            ),
        )

    @staticmethod
    def atualizar_estado(
        onboarding,
    ):
        """
        Sincroniza:
        - progresso;
        - etapa atual;
        - estado global;
        - data de conclusão.
        """

        if onboarding is None:
            return None

        agora = datetime.utcnow()

        progresso = (
            OnboardingService
            .calcular_progresso(
                onboarding
            )
        )

        onboarding.progresso = progresso
        onboarding.atualizado_em = agora

        proxima = (
            OnboardingService
            .obter_primeira_pendente(
                onboarding
            )
        )

        if proxima is None:

            onboarding.estado = (
                OnboardingService
                .ESTADO_CONCLUIDO
            )

            onboarding.etapa_atual = None
            onboarding.progresso = 100

            if onboarding.concluido_em is None:
                onboarding.concluido_em = agora

        else:

            onboarding.estado = (
                OnboardingService
                .ESTADO_EM_ANDAMENTO
            )

            onboarding.etapa_atual = (
                proxima.codigo
            )

            onboarding.concluido_em = None

            # A primeira etapa pendente passa
            # visualmente para "em andamento".
            if (
                proxima.estado
                == OnboardingService.ETAPA_PENDENTE
            ):
                proxima.estado = (
                    OnboardingService
                    .ETAPA_EM_ANDAMENTO
                )

        return onboarding

    # =========================================================
    # CRIAÇÃO
    # =========================================================

    @staticmethod
    def criar_onboarding_inicial(
        *,
        escola,
        diretor,
        assinatura=None,
        licenca=None,
        commit=False,
    ):
        """
        Cria o onboarding inicial de uma escola recém-ativada.

        Deve ser chamado pelo Motor de Ativação.

        IMPORTANTE:
        por padrão não executa commit, permitindo que:

        Escola
        + Diretor
        + Assinatura
        + Licença
        + Onboarding

        pertençam à mesma transação.
        """

        if escola is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida para criação "
                    "do onboarding."
                ),
            }

        if not getattr(
            escola,
            "id",
            None,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A escola precisa estar persistida "
                    "antes da criação do onboarding."
                ),
            }

        if diretor is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "O primeiro Diretor não foi informado."
                ),
            }

        if (
            getattr(
                diretor,
                "escola_id",
                None,
            )
            != escola.id
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O Diretor informado não pertence "
                    "à escola do onboarding."
                ),
            }

        try:

            existente = (
                OnboardingService.obter_por_escola(
                    escola.id,
                    bloquear=True,
                )
            )

            if existente is not None:

                return {
                    "sucesso": True,
                    "mensagem": (
                        "O onboarding desta escola "
                        "já existe."
                    ),
                    "onboarding": existente,
                    "idempotente": True,
                }

            onboarding = OnboardingEscola(
                escola_id=escola.id,
                estado=(
                    OnboardingService
                    .ESTADO_EM_ANDAMENTO
                ),
                etapa_atual=(
                    OnboardingService
                    .ETAPAS_PADRAO[0]["codigo"]
                ),
                progresso=0,
                iniciado_em=datetime.utcnow(),
            )

            db.session.add(
                onboarding
            )

            db.session.flush()

            for indice, configuracao in enumerate(
                OnboardingService.ETAPAS_PADRAO
            ):

                estado_etapa = (
                    OnboardingService
                    .ETAPA_EM_ANDAMENTO
                    if indice == 0
                    else OnboardingService
                    .ETAPA_PENDENTE
                )

                etapa = OnboardingEtapa(
                    onboarding_id=onboarding.id,
                    codigo=configuracao[
                        "codigo"
                    ],
                    nome=configuracao[
                        "nome"
                    ],
                    descricao=configuracao[
                        "descricao"
                    ],
                    ordem=configuracao[
                        "ordem"
                    ],
                    obrigatoria=configuracao[
                        "obrigatoria"
                    ],
                    estado=estado_etapa,
                )

                db.session.add(
                    etapa
                )

            db.session.flush()

            # Guardamos também referências úteis
            # no primeiro processo.
            dados_inicio = {
                "diretor_id": getattr(
                    diretor,
                    "id",
                    None,
                ),
                "assinatura_id": getattr(
                    assinatura,
                    "id",
                    None,
                ),
                "licenca_id": getattr(
                    licenca,
                    "id",
                    None,
                ),
            }

            primeira_etapa = (
                OnboardingService.obter_etapa(
                    onboarding=onboarding,
                    codigo="ALTERAR_PASSWORD",
                )
            )

            if primeira_etapa is not None:
                primeira_etapa.dados = (
                    dados_inicio
                )

            OnboardingService.atualizar_estado(
                onboarding
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Onboarding da escola criado "
                    "com sucesso."
                ),
                "onboarding": onboarding,
                "idempotente": False,
            }

        except IntegrityError as erro:

            if commit:
                db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao criar "
                    "onboarding da escola %s: %s"
                ),
                escola.id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar o onboarding "
                    "porque já existe uma configuração "
                    "incompatível para esta escola."
                ),
            }

        except SQLAlchemyError as erro:

            if commit:
                db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao criar onboarding "
                    "da escola %s: %s"
                ),
                escola.id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar "
                    "o onboarding da escola."
                ),
            }

    @staticmethod
    def criar_para_escola(
        *,
        escola,
        diretor,
        assinatura=None,
        licenca=None,
        commit=True,
    ):
        """
        Alias público para criação manual/backfill.
        """

        return (
            OnboardingService
            .criar_onboarding_inicial(
                escola=escola,
                diretor=diretor,
                assinatura=assinatura,
                licenca=licenca,
                commit=commit,
            )
        )

    # =========================================================
    # VALIDAÇÃO DE ORDEM
    # =========================================================

    @staticmethod
    def pode_concluir_etapa(
        *,
        onboarding,
        codigo,
    ):
        """
        Impede que etapas obrigatórias
        sejam saltadas.
        """

        etapa = (
            OnboardingService.obter_etapa(
                onboarding=onboarding,
                codigo=codigo,
            )
        )

        if etapa is None:
            return {
                "permitido": False,
                "mensagem": (
                    "Etapa de onboarding "
                    "não encontrada."
                ),
                "etapa": None,
            }

        if (
            etapa.estado
            == OnboardingService.ETAPA_CONCLUIDA
        ):
            return {
                "permitido": True,
                "mensagem": None,
                "etapa": etapa,
                "idempotente": True,
            }

        primeira_pendente = (
            OnboardingService
            .obter_primeira_pendente(
                onboarding
            )
        )

        if primeira_pendente is None:
            return {
                "permitido": False,
                "mensagem": (
                    "O onboarding da escola "
                    "já foi concluído."
                ),
                "etapa": etapa,
            }

        if (
            primeira_pendente.codigo
            != etapa.codigo
        ):
            return {
                "permitido": False,
                "mensagem": (
                    "Conclua primeiro a etapa "
                    f"'{primeira_pendente.nome}'."
                ),
                "etapa": etapa,
            }

        return {
            "permitido": True,
            "mensagem": None,
            "etapa": etapa,
            "idempotente": False,
        }

    # =========================================================
    # CONCLUSÃO DE ETAPA
    # =========================================================

    @staticmethod
    def concluir_etapa(
        *,
        escola_id,
        codigo,
        utilizador_id=None,
        dados=None,
        commit=True,
    ):
        """
        Conclui uma etapa do onboarding.

        Deve ser chamado pelo motor responsável
        pela operação verdadeira.

        Exemplo:

        AuthService altera password
                ↓
        OnboardingService.concluir_etapa(
            codigo="ALTERAR_PASSWORD"
        )
        """

        if not escola_id:
            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida."
                ),
            }

        codigo = str(
            codigo or ""
        ).strip().upper()

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Código da etapa inválido."
                ),
            }

        try:

            onboarding = (
                OnboardingService
                .obter_por_escola(
                    escola_id,
                    bloquear=True,
                )
            )

            if onboarding is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O onboarding da escola "
                        "não foi encontrado."
                    ),
                }

            validacao = (
                OnboardingService
                .pode_concluir_etapa(
                    onboarding=onboarding,
                    codigo=codigo,
                )
            )

            if not validacao["permitido"]:
                return {
                    "sucesso": False,
                    "mensagem": (
                        validacao["mensagem"]
                    ),
                    "onboarding": onboarding,
                }

            etapa = validacao["etapa"]

            if (
                etapa.estado
                == OnboardingService
                .ETAPA_CONCLUIDA
            ):

                return {
                    "sucesso": True,
                    "mensagem": (
                        f"A etapa '{etapa.nome}' "
                        "já estava concluída."
                    ),
                    "etapa": etapa,
                    "onboarding": onboarding,
                    "progresso": (
                        onboarding.progresso
                    ),
                    "concluido": (
                        onboarding.concluido
                    ),
                    "idempotente": True,
                }

            etapa.estado = (
                OnboardingService
                .ETAPA_CONCLUIDA
            )

            etapa.concluida_em = (
                datetime.utcnow()
            )

            etapa.concluida_por_id = (
                utilizador_id
            )

            if dados is not None:
                etapa.dados = dados

            OnboardingService.atualizar_estado(
                onboarding
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    f"Etapa '{etapa.nome}' "
                    "concluída com sucesso."
                ),
                "etapa": etapa,
                "onboarding": onboarding,
                "progresso": (
                    onboarding.progresso
                ),
                "concluido": (
                    onboarding.concluido
                ),
                "idempotente": False,
            }

        except SQLAlchemyError as erro:

            if commit:
                db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao concluir etapa %s "
                    "do onboarding da escola %s: %s"
                ),
                codigo,
                escola_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível concluir "
                    "a etapa do onboarding."
                ),
            }

    # =========================================================
    # RESUMO
    # =========================================================

    @staticmethod
    def obter_resumo(
        escola_id,
    ):
        """
        Retorna os dados utilizados pelo futuro
        Dashboard de Onboarding.
        """

        onboarding = (
            OnboardingService.obter_por_escola(
                escola_id
            )
        )

        if onboarding is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Onboarding não encontrado."
                ),
                "onboarding": None,
                "etapas": [],
            }

        etapas = (
            OnboardingService.listar_etapas(
                onboarding
            )
        )

        atual = (
            OnboardingService
            .obter_primeira_pendente(
                onboarding
            )
        )

        return {
            "sucesso": True,
            "onboarding": onboarding,
            "etapas": etapas,
            "etapa_atual": atual,
            "progresso": onboarding.progresso,
            "concluido": onboarding.concluido,
        }

    # =========================================================
    # CONTROLO DE ACESSO
    # =========================================================

    @staticmethod
    def validar_acesso_sistema(
        utilizador,
    ):
        """
        Determina se o utilizador pode utilizar
        normalmente os módulos escolares.

        SuperAdmin não depende do onboarding.
        """

        if utilizador is None:
            return {
                "permitido": False,
                "redirecionar_onboarding": False,
                "mensagem": (
                    "Utilizador inválido."
                ),
                "onboarding": None,
            }

        if getattr(
            utilizador,
            "e_superadmin",
            False,
        ):
            return {
                "permitido": True,
                "redirecionar_onboarding": False,
                "mensagem": None,
                "onboarding": None,
            }

        escola_id = getattr(
            utilizador,
            "escola_id",
            None,
        )

        if not escola_id:
            return {
                "permitido": False,
                "redirecionar_onboarding": False,
                "mensagem": (
                    "O utilizador não pertence "
                    "a uma escola."
                ),
                "onboarding": None,
            }

        onboarding = (
            OnboardingService
            .obter_por_escola(
                escola_id
            )
        )

        if onboarding is None:
            return {
                "permitido": False,
                "redirecionar_onboarding": True,
                "mensagem": (
                    "A configuração inicial "
                    "da escola ainda não foi criada."
                ),
                "onboarding": None,
            }

        if onboarding.concluido:
            return {
                "permitido": True,
                "redirecionar_onboarding": False,
                "mensagem": None,
                "onboarding": onboarding,
            }

        return {
            "permitido": False,
            "redirecionar_onboarding": True,
            "mensagem": (
                "Conclua a configuração inicial "
                "da escola para continuar."
            ),
            "onboarding": onboarding,
        }