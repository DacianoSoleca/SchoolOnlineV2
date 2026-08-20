from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Disciplina


class DisciplinaService:

    @staticmethod
    def texto(valor):
        if valor is None:
            return None

        valor = str(valor).strip()

        return valor or None

    @staticmethod
    def inteiro(
        valor,
        padrao=0,
    ):
        try:
            return int(valor)
        except (
            TypeError,
            ValueError,
        ):
            return padrao

    @staticmethod
    def listar(
        *,
        escola_id,
        pesquisa=None,
        estado=None,
    ):
        consulta = db.select(
            Disciplina
        ).where(
            Disciplina.escola_id
            == escola_id
        )

        pesquisa = (
            DisciplinaService.texto(
                pesquisa
            )
        )

        estado = (
            DisciplinaService.texto(
                estado
            )
        )

        if pesquisa:
            termo = f"%{pesquisa}%"

            consulta = consulta.where(
                db.or_(
                    Disciplina.codigo.ilike(
                        termo
                    ),
                    Disciplina.nome.ilike(
                        termo
                    ),
                    Disciplina.nome_curto.ilike(
                        termo
                    ),
                    Disciplina.area.ilike(
                        termo
                    ),
                )
            )

        if estado == "arquivado":
            consulta = consulta.where(
                Disciplina.arquivado_em.is_not(
                    None
                )
            )

        elif estado:
            consulta = consulta.where(
                Disciplina.estado
                == estado,
                Disciplina.arquivado_em.is_(
                    None
                ),
            )

        else:
            consulta = consulta.where(
                Disciplina.arquivado_em.is_(
                    None
                )
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Disciplina.ordem.asc(),
                    Disciplina.nome.asc(),
                    Disciplina.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter(
        *,
        escola_id,
        disciplina_id,
    ):
        return (
            db.session.execute(
                db.select(
                    Disciplina
                ).where(
                    Disciplina.id
                    == disciplina_id,
                    Disciplina.escola_id
                    == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def criar(
        *,
        escola_id,
        dados,
        utilizador,
    ):
        codigo = (
            DisciplinaService.texto(
                dados.get(
                    "codigo"
                )
            )
        )

        nome = (
            DisciplinaService.texto(
                dados.get(
                    "nome"
                )
            )
        )

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o código da disciplina."
                ),
            }

        if not nome:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome da disciplina."
                ),
            }

        existente = (
            db.session.execute(
                db.select(
                    Disciplina
                ).where(
                    Disciplina.escola_id
                    == escola_id,
                    db.or_(
                        Disciplina.codigo
                        == codigo,
                        Disciplina.nome
                        == nome,
                    ),
                )
            )
            .scalars()
            .first()
        )

        if existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe uma disciplina com "
                    "esse código ou nome nesta escola."
                ),
            }

        disciplina = Disciplina(
            escola_id=escola_id,
            codigo=codigo,
            nome=nome,
            nome_curto=(
                DisciplinaService.texto(
                    dados.get(
                        "nome_curto"
                    )
                )
            ),
            descricao=(
                DisciplinaService.texto(
                    dados.get(
                        "descricao"
                    )
                )
            ),
            area=(
                DisciplinaService.texto(
                    dados.get(
                        "area"
                    )
                )
            ),
            componente=(
                DisciplinaService.texto(
                    dados.get(
                        "componente"
                    )
                )
            ),
            cor=(
                DisciplinaService.texto(
                    dados.get(
                        "cor"
                    )
                )
            ),
            ordem=(
                DisciplinaService.inteiro(
                    dados.get(
                        "ordem"
                    ),
                    0,
                )
            ),
            estado="ativo",
            criado_por_id=(
                utilizador.id
                if utilizador
                else None
            ),
        )

        try:
            db.session.add(
                disciplina
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Disciplina criada com sucesso."
                ),
                "disciplina": disciplina,
            }

        except (
            IntegrityError,
            SQLAlchemyError,
        ):
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar a disciplina."
                ),
            }

    @staticmethod
    def atualizar(
        *,
        disciplina,
        dados,
    ):
        codigo = (
            DisciplinaService.texto(
                dados.get(
                    "codigo"
                )
            )
        )

        nome = (
            DisciplinaService.texto(
                dados.get(
                    "nome"
                )
            )
        )

        if not codigo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o código da disciplina."
                ),
            }

        if not nome:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o nome da disciplina."
                ),
            }

        conflito = (
            db.session.execute(
                db.select(
                    Disciplina
                ).where(
                    Disciplina.escola_id
                    == disciplina.escola_id,
                    Disciplina.id
                    != disciplina.id,
                    db.or_(
                        Disciplina.codigo
                        == codigo,
                        Disciplina.nome
                        == nome,
                    ),
                )
            )
            .scalars()
            .first()
        )

        if conflito is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe outra disciplina com "
                    "esse código ou nome nesta escola."
                ),
            }

        disciplina.codigo = codigo
        disciplina.nome = nome

        disciplina.nome_curto = (
            DisciplinaService.texto(
                dados.get(
                    "nome_curto"
                )
            )
        )

        disciplina.descricao = (
            DisciplinaService.texto(
                dados.get(
                    "descricao"
                )
            )
        )

        disciplina.area = (
            DisciplinaService.texto(
                dados.get(
                    "area"
                )
            )
        )

        disciplina.componente = (
            DisciplinaService.texto(
                dados.get(
                    "componente"
                )
            )
        )

        disciplina.cor = (
            DisciplinaService.texto(
                dados.get(
                    "cor"
                )
            )
        )

        disciplina.ordem = (
            DisciplinaService.inteiro(
                dados.get(
                    "ordem"
                ),
                0,
            )
        )

        try:
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Disciplina atualizada com sucesso."
                ),
                "disciplina": disciplina,
            }

        except (
            IntegrityError,
            SQLAlchemyError,
        ):
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar "
                    "a disciplina."
                ),
            }

    @staticmethod
    def arquivar(
        *,
        disciplina,
    ):
        if disciplina.arquivado_em is not None:
            return {
                "sucesso": True,
                "mensagem": (
                    "A disciplina já se encontra arquivada."
                ),
            }

        disciplina.estado = "inativo"

        disciplina.arquivado_em = datetime.now(
            timezone.utc
        )

        try:
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Disciplina arquivada com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível arquivar "
                    "a disciplina."
                ),
            }

    @staticmethod
    def restaurar(
        *,
        disciplina,
    ):
        disciplina.estado = "ativo"
        disciplina.arquivado_em = None

        try:
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Disciplina restaurada com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível restaurar "
                    "a disciplina."
                ),
            }
