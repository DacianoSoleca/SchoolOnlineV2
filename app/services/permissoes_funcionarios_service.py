from flask import current_app
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    Perfil,
    Permissao,
)


class PermissoesFuncionariosService:
    """
    Catálogo e matriz inicial de permissões
    do módulo Funcionários.

    É idempotente:
    pode ser executado várias vezes.
    """

    MODULO = "FUNCIONARIOS"

    PERMISSOES = (
        {
            "codigo": "FUNCIONARIOS_VER",
            "nome": "Ver funcionários",
            "descricao": (
                "Permite consultar funcionários "
                "da escola."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_CRIAR",
            "nome": "Criar funcionários",
            "descricao": (
                "Permite cadastrar novos "
                "funcionários."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_EDITAR",
            "nome": "Editar funcionários",
            "descricao": (
                "Permite alterar dados pessoais "
                "e profissionais."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_ATIVAR",
            "nome": "Ativar funcionários",
            "descricao": (
                "Permite reativar funcionários "
                "inativos."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_DESATIVAR",
            "nome": "Desativar funcionários",
            "descricao": (
                "Permite suspender o acesso e "
                "desativar funcionários."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_ELIMINAR",
            "nome": "Eliminar funcionários",
            "descricao": (
                "Permite arquivar logicamente "
                "funcionários."
            ),
        },
                {
            "codigo": "FUNCIONARIOS_RESTAURAR",
            "nome": "Restaurar funcionários",
            "descricao": (
                "Permite restaurar funcionários "
                "arquivados."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_GERIR_ACESSO",
            "nome": "Gerir acesso dos funcionários",
            "descricao": (
                "Permite gerir contas de acesso "
                "associadas aos funcionários."
            ),
        },
        {
            "codigo": "FUNCIONARIOS_GERIR_PERFIL",
            "nome": "Gerir perfil dos funcionários",
            "descricao": (
                "Permite alterar o perfil de "
                "acesso ao sistema."
            ),
        },
    )

    # Perfis administrativos têm regras próprias:
    # e_admin=True já concede tudo.
    #
    # Aqui distribuímos apenas as permissões
    # dos perfis não administrativos.

    MATRIZ_PADRAO = {
        "RECURSOS_HUMANOS": {
            "FUNCIONARIOS_VER",
            "FUNCIONARIOS_CRIAR",
            "FUNCIONARIOS_EDITAR",
            "FUNCIONARIOS_ATIVAR",
            "FUNCIONARIOS_DESATIVAR",
        },

        "SECRETARIA": {
            "FUNCIONARIOS_VER",
        },

        "SUBDIRETOR": {
            "FUNCIONARIOS_VER",
            "FUNCIONARIOS_CRIAR",
            "FUNCIONARIOS_EDITAR",
            "FUNCIONARIOS_ATIVAR",
            "FUNCIONARIOS_DESATIVAR",
        },

        "COORDENADOR_PEDAGOGICO": {
            "FUNCIONARIOS_VER",
        },
    }

    @staticmethod
    def obter_permissao(
        codigo,
    ):

        return (
            db.session.execute(
                db.select(
                    Permissao
                )
                .where(
                    Permissao.codigo
                    == codigo
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def criar_catalogo(
        *,
        commit=True,
    ):

        try:

            criadas = 0
            existentes = 0

            for dados in (
                PermissoesFuncionariosService
                .PERMISSOES
            ):

                permissao = (
                    PermissoesFuncionariosService
                    .obter_permissao(
                        dados[
                            "codigo"
                        ]
                    )
                )

                if permissao:

                    existentes += 1

                    # Mantemos nome/descrição atualizados.
                    permissao.nome = (
                        dados[
                            "nome"
                        ]
                    )

                    permissao.modulo = (
                        PermissoesFuncionariosService
                        .MODULO
                    )

                    permissao.descricao = (
                        dados[
                            "descricao"
                        ]
                    )

                    permissao.estado = True

                    continue

                permissao = Permissao(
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
                    modulo=(
                        PermissoesFuncionariosService
                        .MODULO
                    ),
                    descricao=(
                        dados[
                            "descricao"
                        ]
                    ),
                    estado=True,
                )

                db.session.add(
                    permissao
                )

                criadas += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "criadas": criadas,
                "existentes": existentes,
                "mensagem": (
                    "Permissões de funcionários "
                    "preparadas com sucesso."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao criar permissões "
                    "de funcionários: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível preparar "
                    "as permissões."
                ),
            }

    @staticmethod
    def aplicar_matriz_escola(
        *,
        escola_id,
        commit=True,
    ):

        try:

            resultado_catalogo = (
                PermissoesFuncionariosService
                .criar_catalogo(
                    commit=False
                )
            )

            if not resultado_catalogo[
                "sucesso"
            ]:

                return resultado_catalogo

            perfis = (
                db.session.execute(
                    db.select(
                        Perfil
                    )
                    .where(
                        Perfil.escola_id
                        == escola_id,
                        Perfil.e_global.is_(
                            False
                        ),
                        Perfil.estado
                        == "ativo",
                    )
                )
                .scalars()
                .all()
            )

            permissoes = {
                permissao.codigo: permissao
                for permissao
                in (
                    db.session.execute(
                        db.select(
                            Permissao
                        )
                        .where(
                            Permissao.modulo
                            == (
                                PermissoesFuncionariosService
                                .MODULO
                            ),
                            Permissao.estado.is_(
                                True
                            ),
                        )
                    )
                    .scalars()
                    .all()
                )
            }

            atribuicoes = 0

            for perfil in perfis:

                # Administradores já têm todas
                # as permissões por e_admin=True.
                if perfil.e_admin:
                    continue

                codigos = (
                    PermissoesFuncionariosService
                    .MATRIZ_PADRAO
                    .get(
                        perfil.codigo,
                        set(),
                    )
                )

                for codigo in codigos:

                    permissao = (
                        permissoes.get(
                            codigo
                        )
                    )

                    if permissao is None:
                        continue

                    if (
                        permissao
                        in perfil.permissoes
                    ):
                        continue

                    perfil.permissoes.append(
                        permissao
                    )

                    atribuicoes += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "atribuicoes": atribuicoes,
                "mensagem": (
                    "Matriz de permissões "
                    "aplicada com sucesso."
                ),
            }

        except (
            IntegrityError,
            SQLAlchemyError,
        ) as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro ao aplicar matriz "
                    "de permissões: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível aplicar "
                    "a matriz de permissões."
                ),
            }

        except Exception as erro:

            db.session.rollback()

            current_app.logger.exception(
                (
                    "Erro inesperado ao aplicar "
                    "matriz de permissões: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Ocorreu um erro inesperado "
                    "ao configurar permissões."
                ),
            }