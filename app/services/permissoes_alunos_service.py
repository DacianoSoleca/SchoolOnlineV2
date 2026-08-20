from flask import current_app

from app.extensions import db
from app.models import Permissao


class PermissoesAlunosService:
    PERMISSOES = (
        {
            "codigo": "ALUNOS_VER",
            "nome": "Ver alunos",
            "descricao": "Permite consultar alunos.",
        },
        {
            "codigo": "ALUNOS_CRIAR",
            "nome": "Criar alunos",
            "descricao": "Permite cadastrar novos alunos.",
        },
        {
            "codigo": "ALUNOS_EDITAR",
            "nome": "Editar alunos",
            "descricao": "Permite editar dados de alunos.",
        },
        {
            "codigo": "ALUNOS_ATIVAR",
            "nome": "Ativar alunos",
            "descricao": "Permite ativar alunos inativos.",
        },
        {
            "codigo": "ALUNOS_DESATIVAR",
            "nome": "Desativar alunos",
            "descricao": "Permite desativar alunos.",
        },
        {
            "codigo": "ALUNOS_ARQUIVAR",
            "nome": "Arquivar alunos",
            "descricao": "Permite arquivar alunos preservando histórico.",
        },
        {
            "codigo": "ALUNOS_GERIR_ENCARREGADOS",
            "nome": "Gerir encarregados",
            "descricao": "Permite associar e gerir encarregados dos alunos.",
        },
    )

    @staticmethod
    def criar_catalogo(*, commit=True):
        try:
            criadas = 0
            existentes = 0

            for dados in PermissoesAlunosService.PERMISSOES:
                permissao = (
                    db.session.execute(
                        db.select(Permissao).where(
                            Permissao.codigo == dados["codigo"]
                        )
                    )
                    .scalar_one_or_none()
                )

                if permissao is None:
                    permissao = Permissao(
                        codigo=dados["codigo"],
                        nome=dados["nome"],
                        modulo="alunos",
                        descricao=dados["descricao"],
                        estado=True,
                    )
                    db.session.add(permissao)
                    criadas += 1
                else:
                    permissao.nome = dados["nome"]
                    permissao.modulo = "alunos"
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
                "mensagem": "Permissões de alunos preparadas com sucesso.",
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao preparar permissões de alunos: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível preparar as permissões de alunos.",
            }
