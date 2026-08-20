from flask import current_app

from app.extensions import db
from app.models import (
    Perfil,
    Permissao,
)


class PermissoesTurmasService:
    """
    Catálogo de permissões do módulo Turmas.
    """

    PERMISSOES = (
        {
            "codigo": "TURMAS_VER",
            "nome": "Ver turmas",
            "descricao": "Permite consultar as turmas da escola.",
        },
        {
            "codigo": "TURMAS_CRIAR",
            "nome": "Criar turmas",
            "descricao": "Permite criar novas turmas.",
        },
        {
            "codigo": "TURMAS_EDITAR",
            "nome": "Editar turmas",
            "descricao": "Permite alterar os dados de uma turma.",
        },
        {
            "codigo": "TURMAS_ATIVAR",
            "nome": "Ativar turmas",
            "descricao": "Permite ativar turmas inativas.",
        },
        {
            "codigo": "TURMAS_DESATIVAR",
            "nome": "Desativar turmas",
            "descricao": "Permite desativar turmas.",
        },
        {
            "codigo": "TURMAS_ARQUIVAR",
            "nome": "Arquivar turmas",
            "descricao": "Permite arquivar turmas preservando o histórico.",
        },
    )

    @staticmethod
    def criar_catalogo(
        *,
        commit=True,
    ):
        try:
            criadas = 0
            existentes = 0

            for dados in PermissoesTurmasService.PERMISSOES:
                permissao = (
                    db.session.execute(
                        db.select(
                            Permissao
                        )
                        .where(
                            Permissao.codigo
                            == dados["codigo"]
                        )
                    )
                    .scalar_one_or_none()
                )

                if permissao is None:
                    permissao = Permissao(
                        codigo=dados["codigo"],
                        nome=dados["nome"],
                        modulo="turmas",
                        descricao=dados["descricao"],
                        estado=True,
                    )
                    db.session.add(permissao)
                    criadas += 1
                else:
                    permissao.nome = dados["nome"]
                    permissao.modulo = "turmas"
                    permissao.descricao = dados["descricao"]
                    permissao.estado = True
                    existentes += 1

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "criadas": criadas,
                "existentes": existentes,
                "mensagem": "Permissões de turmas preparadas com sucesso.",
            }

        except Exception as erro:
            db.session.rollback()

            current_app.logger.exception(
                "Erro ao preparar permissões de turmas: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": "Não foi possível preparar as permissões de turmas.",
            }
