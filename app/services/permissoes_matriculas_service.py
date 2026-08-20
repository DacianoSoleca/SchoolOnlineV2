from flask import current_app

from app.extensions import db
from app.models import Permissao


class PermissoesMatriculasService:
    PERMISSOES = (
        {
            "codigo": "MATRICULAS_VER",
            "nome": "Ver matrículas",
            "descricao": "Permite consultar matrículas.",
        },
        {
            "codigo": "MATRICULAS_CRIAR",
            "nome": "Criar matrículas",
            "descricao": "Permite criar matrículas.",
        },
        {
            "codigo": "MATRICULAS_EDITAR",
            "nome": "Editar matrículas",
            "descricao": "Permite editar matrículas ativas.",
        },
        {
            "codigo": "MATRICULAS_CANCELAR",
            "nome": "Cancelar matrículas",
            "descricao": "Permite cancelar matrículas.",
        },
        {
            "codigo": "MATRICULAS_CONCLUIR",
            "nome": "Concluir matrículas",
            "descricao": "Permite concluir matrículas.",
        },
    )

    @staticmethod
    def criar_catalogo(*, commit=True):
        try:
            criadas = 0
            existentes = 0

            for dados in PermissoesMatriculasService.PERMISSOES:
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
                        modulo="matriculas",
                        descricao=dados["descricao"],
                        estado=True,
                    )
                    db.session.add(permissao)
                    criadas += 1
                else:
                    permissao.nome = dados["nome"]
                    permissao.modulo = "matriculas"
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
                "mensagem": "Permissões de matrículas preparadas com sucesso.",
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao preparar permissões de matrículas: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível preparar as permissões de matrículas.",
            }
