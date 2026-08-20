from flask import current_app

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db

from app.models import Perfil


class PerfilEscolarService:
    """
    Motor responsável pelos perfis padrão
    utilizados dentro de cada escola.

    Os perfis são criados por escola e podem
    posteriormente receber permissões próprias.
    """

    PERFIS_PADRAO = [
        {
            "codigo": "DIRETOR",
            "nome": "Diretor",
            "descricao": (
                "Responsável máximo pela gestão "
                "da instituição."
            ),
            "cor": "primary",
            "icone": "bi-person-badge",
            "e_admin": True,
        },
        {
            "codigo": "SUBDIRETOR",
            "nome": "Subdiretor",
            "descricao": (
                "Apoia a Direção na gestão "
                "administrativa e pedagógica."
            ),
            "cor": "primary",
            "icone": "bi-person-badge",
            "e_admin": False,
        },
        {
            "codigo": "COORDENADOR_PEDAGOGICO",
            "nome": "Coordenador Pedagógico",
            "descricao": (
                "Responsável pela coordenação "
                "e acompanhamento pedagógico."
            ),
            "cor": "info",
            "icone": "bi-diagram-3",
            "e_admin": False,
        },
        {
            "codigo": "PROFESSOR",
            "nome": "Professor",
            "descricao": (
                "Perfil destinado aos docentes "
                "da instituição."
            ),
            "cor": "success",
            "icone": "bi-person-video3",
            "e_admin": False,
        },
        {
            "codigo": "SECRETARIA",
            "nome": "Secretaria",
            "descricao": (
                "Perfil destinado aos colaboradores "
                "da secretaria escolar."
            ),
            "cor": "secondary",
            "icone": "bi-folder2-open",
            "e_admin": False,
        },
        {
            "codigo": "FINANCEIRO",
            "nome": "Financeiro",
            "descricao": (
                "Perfil destinado aos colaboradores "
                "da área financeira."
            ),
            "cor": "warning",
            "icone": "bi-wallet2",
            "e_admin": False,
        },
        {
            "codigo": "RECURSOS_HUMANOS",
            "nome": "Recursos Humanos",
            "descricao": (
                "Perfil destinado à gestão "
                "de funcionários e recursos humanos."
            ),
            "cor": "info",
            "icone": "bi-people",
            "e_admin": False,
        },
        {
            "codigo": "BIBLIOTECA",
            "nome": "Biblioteca",
            "descricao": (
                "Perfil destinado aos colaboradores "
                "da biblioteca."
            ),
            "cor": "secondary",
            "icone": "bi-book",
            "e_admin": False,
        },
        {
            "codigo": "TECNOLOGIA",
            "nome": "Tecnologia / Informática",
            "descricao": (
                "Perfil destinado aos responsáveis "
                "pelo suporte tecnológico."
            ),
            "cor": "dark",
            "icone": "bi-pc-display",
            "e_admin": False,
        },
        {
            "codigo": "SERVICOS_GERAIS",
            "nome": "Serviços Gerais",
            "descricao": (
                "Perfil destinado aos funcionários "
                "de apoio e serviços gerais."
            ),
            "cor": "secondary",
            "icone": "bi-person-workspace",
            "e_admin": False,
        },
        {
            "codigo": "FUNCIONARIO",
            "nome": "Funcionário",
            "descricao": (
                "Perfil escolar básico para "
                "colaboradores sem perfil específico."
            ),
            "cor": "secondary",
            "icone": "bi-person",
            "e_admin": False,
        },
    ]

    @staticmethod
    def listar(
        escola_id,
        *,
        apenas_ativos=True,
    ):

        consulta = (
            db.select(
                Perfil
            )
            .where(
                Perfil.escola_id
                == escola_id,
                Perfil.e_global.is_(
                    False
                ),
            )
        )

        if apenas_ativos:

            consulta = consulta.where(
                Perfil.estado
                == "ativo"
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Perfil.nome.asc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter_por_codigo(
        *,
        escola_id,
        codigo,
    ):

        if not codigo:
            return None

        codigo = (
            str(
                codigo
            )
            .strip()
            .upper()
        )

        return (
            db.session.execute(
                db.select(
                    Perfil
                )
                .where(
                    Perfil.escola_id
                    == escola_id,
                    Perfil.codigo
                    == codigo,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def criar_catalogo_inicial(
        *,
        escola,
        commit=True,
    ):
        """
        Garante que a escola possua os perfis
        escolares padrão.

        É idempotente:
        pode ser executado várias vezes.
        """

        if escola is None:

            return {
                "sucesso": False,
                "mensagem": (
                    "Escola inválida."
                ),
            }

        try:

            criados = 0
            existentes = 0

            for dados in (
                PerfilEscolarService
                .PERFIS_PADRAO
            ):

                perfil = (
                    PerfilEscolarService
                    .obter_por_codigo(
                        escola_id=(
                            escola.id
                        ),
                        codigo=(
                            dados[
                                "codigo"
                            ]
                        ),
                    )
                )

                if perfil is not None:

                    existentes += 1

                    # Não alteramos automaticamente
                    # o perfil já existente da escola.
                    continue

                perfil = Perfil(
                    escola_id=(
                        escola.id
                    ),
                    codigo=(
                        dados[
                            "codigo"
                        ]
                    ),
                    nome=(
                        dados[
                            "nome"
                        ]
                    ),
                    descricao=(
                        dados[
                            "descricao"
                        ]
                    ),
                    cor=(
                        dados[
                            "cor"
                        ]
                    ),
                    icone=(
                        dados[
                            "icone"
                        ]
                    ),
                    e_global=False,
                    e_sistema=True,
                    e_admin=(
                        dados[
                            "e_admin"
                        ]
                    ),
                    estado="ativo",
                )

                db.session.add(
                    perfil
                )

                criados += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Perfis escolares preparados "
                    "com sucesso."
                ),
                "criados": criados,
                "existentes": existentes,
            }

        except IntegrityError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de integridade ao "
                    "criar perfis escolares: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível preparar "
                    "os perfis escolares por "
                    "existirem dados duplicados."
                ),
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro de base de dados ao "
                    "criar perfis escolares: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível preparar "
                    "os perfis escolares."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao criar "
                    "perfis escolares: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao preparar os perfis "
                    "da escola."
                ),
            }