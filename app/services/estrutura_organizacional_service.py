from flask import current_app
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db

from app.models import (
    Cargo,
    Departamento,
    Funcao,
)


class EstruturaOrganizacionalService:
    """
    Motor responsável pela estrutura organizacional
    de cada escola.

    Responsabilidades:
    - criar catálogo inicial;
    - evitar duplicações;
    - listar departamentos;
    - listar cargos;
    - listar funções;
    - validar se entidades pertencem à escola.
    """

    # =========================================================
    # CATÁLOGO PADRÃO
    # =========================================================

    CATALOGO_PADRAO = [
        {
            "departamento": {
                "codigo": "DIRECAO",
                "nome": "Direção",
                "descricao": (
                    "Órgão responsável pela direção "
                    "e gestão geral da escola."
                ),
                "ordem": 10,
            },
            "cargos": [
                {
                    "codigo": "DIRETOR",
                    "nome": "Diretor",
                    "descricao": (
                        "Responsável máximo pela "
                        "gestão da escola."
                    ),
                    "nivel_hierarquico": 100,
                    "e_gestao": True,
                    "ordem": 10,
                },
                {
                    "codigo": "SUBDIRETOR",
                    "nome": "Subdiretor",
                    "descricao": (
                        "Apoia a direção geral "
                        "da escola."
                    ),
                    "nivel_hierarquico": 90,
                    "e_gestao": True,
                    "ordem": 20,
                },
            ],
            "funcoes": [
                {
                    "codigo": "GESTAO_ESCOLAR",
                    "nome": "Gestão Escolar",
                    "descricao": (
                        "Gestão administrativa e "
                        "institucional da escola."
                    ),
                    "categoria": "gestao",
                    "ordem": 10,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "PEDAGOGICO",
                "nome": "Área Pedagógica",
                "descricao": (
                    "Coordenação das atividades "
                    "pedagógicas e académicas."
                ),
                "ordem": 20,
            },
            "cargos": [
                {
                    "codigo": "COORDENADOR_PEDAGOGICO",
                    "nome": "Coordenador Pedagógico",
                    "descricao": (
                        "Responsável pela coordenação "
                        "pedagógica."
                    ),
                    "nivel_hierarquico": 70,
                    "e_gestao": True,
                    "ordem": 10,
                },
                {
                    "codigo": "PROFESSOR",
                    "nome": "Professor",
                    "descricao": (
                        "Responsável pela docência."
                    ),
                    "nivel_hierarquico": 30,
                    "e_gestao": False,
                    "ordem": 20,
                },
                {
                    "codigo": "EDUCADOR",
                    "nome": "Educador",
                    "descricao": (
                        "Profissional responsável por "
                        "atividades educativas."
                    ),
                    "nivel_hierarquico": 30,
                    "e_gestao": False,
                    "ordem": 30,
                },
            ],
            "funcoes": [
                {
                    "codigo": "COORDENACAO_PEDAGOGICA",
                    "nome": "Coordenação Pedagógica",
                    "descricao": (
                        "Coordenação e acompanhamento "
                        "pedagógico."
                    ),
                    "categoria": "pedagogico",
                    "ordem": 10,
                },
                {
                    "codigo": "DOCENCIA",
                    "nome": "Docência",
                    "descricao": (
                        "Lecionação e acompanhamento "
                        "dos alunos."
                    ),
                    "categoria": "pedagogico",
                    "ordem": 20,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "SECRETARIA",
                "nome": "Secretaria",
                "descricao": (
                    "Gestão administrativa, documental "
                    "e atendimento escolar."
                ),
                "ordem": 30,
            },
            "cargos": [
                {
                    "codigo": "SECRETARIO",
                    "nome": "Secretário",
                    "descricao": (
                        "Responsável pela secretaria "
                        "escolar."
                    ),
                    "nivel_hierarquico": 50,
                    "e_gestao": True,
                    "ordem": 10,
                },
                {
                    "codigo": "TECNICO_SECRETARIA",
                    "nome": "Técnico de Secretaria",
                    "descricao": (
                        "Executa atividades administrativas "
                        "da secretaria."
                    ),
                    "nivel_hierarquico": 20,
                    "e_gestao": False,
                    "ordem": 20,
                },
            ],
            "funcoes": [
                {
                    "codigo": "GESTAO_SECRETARIA",
                    "nome": "Gestão de Secretaria",
                    "descricao": (
                        "Coordenação dos processos "
                        "da secretaria."
                    ),
                    "categoria": "administrativo",
                    "ordem": 10,
                },
                {
                    "codigo": "ATENDIMENTO_SECRETARIA",
                    "nome": "Atendimento de Secretaria",
                    "descricao": (
                        "Atendimento e processamento "
                        "administrativo."
                    ),
                    "categoria": "administrativo",
                    "ordem": 20,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "FINANCEIRO",
                "nome": "Administração e Finanças",
                "descricao": (
                    "Responsável pela gestão administrativa "
                    "e financeira."
                ),
                "ordem": 40,
            },
            "cargos": [
                {
                    "codigo": "ADMINISTRADOR",
                    "nome": "Administrador",
                    "descricao": (
                        "Responsável pela administração "
                        "da escola."
                    ),
                    "nivel_hierarquico": 60,
                    "e_gestao": True,
                    "ordem": 10,
                },
                {
                    "codigo": "CONTABILISTA",
                    "nome": "Contabilista",
                    "descricao": (
                        "Responsável pelos processos "
                        "contabilísticos."
                    ),
                    "nivel_hierarquico": 30,
                    "e_gestao": False,
                    "ordem": 20,
                },
                {
                    "codigo": "TESOUREIRO",
                    "nome": "Tesoureiro",
                    "descricao": (
                        "Responsável pelos recebimentos "
                        "e tesouraria."
                    ),
                    "nivel_hierarquico": 30,
                    "e_gestao": False,
                    "ordem": 30,
                },
            ],
            "funcoes": [
                {
                    "codigo": "ADMINISTRACAO",
                    "nome": "Administração",
                    "descricao": (
                        "Gestão administrativa."
                    ),
                    "categoria": "administrativo",
                    "ordem": 10,
                },
                {
                    "codigo": "CONTABILIDADE",
                    "nome": "Contabilidade",
                    "descricao": (
                        "Execução de atividades "
                        "contabilísticas."
                    ),
                    "categoria": "financeiro",
                    "ordem": 20,
                },
                {
                    "codigo": "TESOURARIA",
                    "nome": "Tesouraria",
                    "descricao": (
                        "Gestão de caixa e recebimentos."
                    ),
                    "categoria": "financeiro",
                    "ordem": 30,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "RECURSOS_HUMANOS",
                "nome": "Recursos Humanos",
                "descricao": (
                    "Gestão dos colaboradores "
                    "da escola."
                ),
                "ordem": 50,
            },
            "cargos": [
                {
                    "codigo": "RESPONSAVEL_RH",
                    "nome": "Responsável de RH",
                    "descricao": (
                        "Responsável pela gestão "
                        "de recursos humanos."
                    ),
                    "nivel_hierarquico": 50,
                    "e_gestao": True,
                    "ordem": 10,
                },
                {
                    "codigo": "TECNICO_RH",
                    "nome": "Técnico de RH",
                    "descricao": (
                        "Executa atividades de "
                        "recursos humanos."
                    ),
                    "nivel_hierarquico": 20,
                    "e_gestao": False,
                    "ordem": 20,
                },
            ],
            "funcoes": [
                {
                    "codigo": "GESTAO_RH",
                    "nome": "Gestão de Recursos Humanos",
                    "descricao": (
                        "Gestão dos processos de "
                        "recursos humanos."
                    ),
                    "categoria": "rh",
                    "ordem": 10,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "BIBLIOTECA",
                "nome": "Biblioteca",
                "descricao": (
                    "Gestão do acervo e serviços "
                    "da biblioteca."
                ),
                "ordem": 60,
            },
            "cargos": [
                {
                    "codigo": "BIBLIOTECARIO",
                    "nome": "Bibliotecário",
                    "descricao": (
                        "Responsável pela biblioteca."
                    ),
                    "nivel_hierarquico": 20,
                    "e_gestao": False,
                    "ordem": 10,
                },
            ],
            "funcoes": [
                {
                    "codigo": "GESTAO_BIBLIOTECA",
                    "nome": "Gestão de Biblioteca",
                    "descricao": (
                        "Gestão do acervo e atendimento."
                    ),
                    "categoria": "apoio",
                    "ordem": 10,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "TECNOLOGIA",
                "nome": "Tecnologia",
                "descricao": (
                    "Suporte e gestão das tecnologias "
                    "da escola."
                ),
                "ordem": 70,
            },
            "cargos": [
                {
                    "codigo": "TECNICO_INFORMATICA",
                    "nome": "Técnico de Informática",
                    "descricao": (
                        "Responsável pelo suporte "
                        "tecnológico."
                    ),
                    "nivel_hierarquico": 20,
                    "e_gestao": False,
                    "ordem": 10,
                },
            ],
            "funcoes": [
                {
                    "codigo": "SUPORTE_TECNOLOGICO",
                    "nome": "Suporte Tecnológico",
                    "descricao": (
                        "Suporte técnico e manutenção "
                        "dos recursos tecnológicos."
                    ),
                    "categoria": "tecnologia",
                    "ordem": 10,
                },
            ],
        },

        {
            "departamento": {
                "codigo": "SERVICOS_GERAIS",
                "nome": "Serviços Gerais",
                "descricao": (
                    "Serviços operacionais e de apoio "
                    "ao funcionamento da escola."
                ),
                "ordem": 80,
            },
            "cargos": [
                {
                    "codigo": "MOTORISTA",
                    "nome": "Motorista",
                    "descricao": (
                        "Responsável pelo transporte."
                    ),
                    "nivel_hierarquico": 10,
                    "e_gestao": False,
                    "ordem": 10,
                },
                {
                    "codigo": "SEGURANCA",
                    "nome": "Segurança",
                    "descricao": (
                        "Responsável pela segurança "
                        "das instalações."
                    ),
                    "nivel_hierarquico": 10,
                    "e_gestao": False,
                    "ordem": 20,
                },
                {
                    "codigo": "AUXILIAR",
                    "nome": "Auxiliar",
                    "descricao": (
                        "Executa atividades gerais "
                        "de apoio."
                    ),
                    "nivel_hierarquico": 10,
                    "e_gestao": False,
                    "ordem": 30,
                },
            ],
            "funcoes": [
                {
                    "codigo": "TRANSPORTE",
                    "nome": "Transporte",
                    "descricao": (
                        "Execução de atividades "
                        "de transporte."
                    ),
                    "categoria": "apoio",
                    "ordem": 10,
                },
                {
                    "codigo": "SEGURANCA_ESCOLAR",
                    "nome": "Segurança Escolar",
                    "descricao": (
                        "Proteção das pessoas "
                        "e instalações."
                    ),
                    "categoria": "apoio",
                    "ordem": 20,
                },
                {
                    "codigo": "SERVICOS_AUXILIARES",
                    "nome": "Serviços Auxiliares",
                    "descricao": (
                        "Atividades operacionais "
                        "de apoio."
                    ),
                    "categoria": "apoio",
                    "ordem": 30,
                },
            ],
        },
    ]

    # =========================================================
    # CONSULTAS
    # =========================================================

    @staticmethod
    def listar_departamentos(
        escola_id,
        *,
        apenas_ativos=True,
    ):

        consulta = (
            db.select(
                Departamento
            )
            .where(
                Departamento.escola_id
                == escola_id
            )
        )

        if apenas_ativos:
            consulta = consulta.where(
                Departamento.estado
                == "ativo"
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Departamento.ordem.asc(),
                    Departamento.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def listar_cargos(
        escola_id,
        *,
        departamento_id=None,
        apenas_ativos=True,
    ):

        consulta = (
            db.select(
                Cargo
            )
            .where(
                Cargo.escola_id
                == escola_id
            )
        )

        if departamento_id is not None:

            consulta = consulta.where(
                Cargo.departamento_id
                == departamento_id
            )

        if apenas_ativos:

            consulta = consulta.where(
                Cargo.estado
                == "ativo"
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Cargo.ordem.asc(),
                    Cargo.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def listar_funcoes(
        escola_id,
        *,
        departamento_id=None,
        apenas_ativas=True,
    ):

        consulta = (
            db.select(
                Funcao
            )
            .where(
                Funcao.escola_id
                == escola_id
            )
        )

        if departamento_id is not None:

            consulta = consulta.where(
                Funcao.departamento_id
                == departamento_id
            )

        if apenas_ativas:

            consulta = consulta.where(
                Funcao.estado
                == "ativo"
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Funcao.ordem.asc(),
                    Funcao.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    # =========================================================
    # OBTENÇÃO / VALIDAÇÃO
    # =========================================================

    @staticmethod
    def obter_departamento(
        *,
        escola_id,
        departamento_id,
    ):

        departamento = db.session.get(
            Departamento,
            departamento_id,
        )

        if (
            departamento is None
            or departamento.escola_id
            != escola_id
        ):
            return None

        return departamento

    @staticmethod
    def obter_cargo(
        *,
        escola_id,
        cargo_id,
    ):

        cargo = db.session.get(
            Cargo,
            cargo_id,
        )

        if (
            cargo is None
            or cargo.escola_id
            != escola_id
        ):
            return None

        return cargo

    @staticmethod
    def obter_funcao(
        *,
        escola_id,
        funcao_id,
    ):

        if not funcao_id:
            return None

        funcao = db.session.get(
            Funcao,
            funcao_id,
        )

        if (
            funcao is None
            or funcao.escola_id
            != escola_id
        ):
            return None

        return funcao

    # =========================================================
    # CATÁLOGO INICIAL
    # =========================================================

    @staticmethod
    def criar_catalogo_inicial(
        *,
        escola,
        utilizador=None,
        commit=True,
    ):
        """
        Cria o catálogo inicial da escola.

        É idempotente:
        se um registo já existir, será reutilizado.
        """

        if escola is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida."
                ),
            }

        try:

            departamentos_criados = 0
            cargos_criados = 0
            funcoes_criadas = 0

            for grupo in (
                EstruturaOrganizacionalService
                .CATALOGO_PADRAO
            ):

                dados_departamento = (
                    grupo[
                        "departamento"
                    ]
                )

                departamento = (
                    db.session.execute(
                        db.select(
                            Departamento
                        )
                        .where(
                            Departamento.escola_id
                            == escola.id,
                            Departamento.codigo
                            == dados_departamento[
                                "codigo"
                            ],
                        )
                    )
                    .scalar_one_or_none()
                )

                if departamento is None:

                    departamento = Departamento(
                        escola_id=(
                            escola.id
                        ),
                        codigo=(
                            dados_departamento[
                                "codigo"
                            ]
                        ),
                        nome=(
                            dados_departamento[
                                "nome"
                            ]
                        ),
                        descricao=(
                            dados_departamento[
                                "descricao"
                            ]
                        ),
                        ordem=(
                            dados_departamento[
                                "ordem"
                            ]
                        ),
                        estado="ativo",
                        e_sistema=True,
                        criado_por_id=(
                            utilizador.id
                            if utilizador
                            else None
                        ),
                    )

                    db.session.add(
                        departamento
                    )

                    db.session.flush()

                    departamentos_criados += 1

                # =============================================
                # CARGOS
                # =============================================

                for dados_cargo in (
                    grupo[
                        "cargos"
                    ]
                ):

                    cargo = (
                        db.session.execute(
                            db.select(
                                Cargo
                            )
                            .where(
                                Cargo.escola_id
                                == escola.id,
                                Cargo.codigo
                                == dados_cargo[
                                    "codigo"
                                ],
                            )
                        )
                        .scalar_one_or_none()
                    )

                    if cargo is None:

                        cargo = Cargo(
                            escola_id=(
                                escola.id
                            ),
                            departamento_id=(
                                departamento.id
                            ),
                            codigo=(
                                dados_cargo[
                                    "codigo"
                                ]
                            ),
                            nome=(
                                dados_cargo[
                                    "nome"
                                ]
                            ),
                            descricao=(
                                dados_cargo[
                                    "descricao"
                                ]
                            ),
                            nivel_hierarquico=(
                                dados_cargo[
                                    "nivel_hierarquico"
                                ]
                            ),
                            e_gestao=(
                                dados_cargo[
                                    "e_gestao"
                                ]
                            ),
                            ordem=(
                                dados_cargo[
                                    "ordem"
                                ]
                            ),
                            estado="ativo",
                            e_sistema=True,
                            criado_por_id=(
                                utilizador.id
                                if utilizador
                                else None
                            ),
                        )

                        db.session.add(
                            cargo
                        )

                        cargos_criados += 1

                # =============================================
                # FUNÇÕES
                # =============================================

                for dados_funcao in (
                    grupo[
                        "funcoes"
                    ]
                ):

                    funcao = (
                        db.session.execute(
                            db.select(
                                Funcao
                            )
                            .where(
                                Funcao.escola_id
                                == escola.id,
                                Funcao.codigo
                                == dados_funcao[
                                    "codigo"
                                ],
                            )
                        )
                        .scalar_one_or_none()
                    )

                    if funcao is None:

                        funcao = Funcao(
                            escola_id=(
                                escola.id
                            ),
                            departamento_id=(
                                departamento.id
                            ),
                            codigo=(
                                dados_funcao[
                                    "codigo"
                                ]
                            ),
                            nome=(
                                dados_funcao[
                                    "nome"
                                ]
                            ),
                            descricao=(
                                dados_funcao[
                                    "descricao"
                                ]
                            ),
                            categoria=(
                                dados_funcao[
                                    "categoria"
                                ]
                            ),
                            ordem=(
                                dados_funcao[
                                    "ordem"
                                ]
                            ),
                            estado="ativo",
                            e_sistema=True,
                            criado_por_id=(
                                utilizador.id
                                if utilizador
                                else None
                            ),
                        )

                        db.session.add(
                            funcao
                        )

                        funcoes_criadas += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Estrutura organizacional "
                    "preparada com sucesso."
                ),
                "departamentos_criados": (
                    departamentos_criados
                ),
                "cargos_criados": (
                    cargos_criados
                ),
                "funcoes_criadas": (
                    funcoes_criadas
                ),
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao "
                    "criar estrutura "
                    "organizacional: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Existem dados duplicados "
                    "na estrutura organizacional."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao "
                    "criar estrutura "
                    "organizacional: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível preparar "
                    "a estrutura organizacional."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao criar "
                    "estrutura organizacional: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao preparar a estrutura "
                    "organizacional."
                ),
            }