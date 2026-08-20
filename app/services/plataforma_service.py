from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import Escola, Utilizador


class PlataformaService:
    """
    Consultas e indicadores administrativos da plataforma.
    """

    @staticmethod
    def obter_dashboard():
        """
        Obtém os indicadores globais apresentados ao SuperAdmin.
        """

        try:
            total_escolas = db.session.scalar(
                db.select(
                    func.count(Escola.id)
                )
            ) or 0

            escolas_ativas = db.session.scalar(
                db.select(
                    func.count(Escola.id)
                ).where(
                    Escola.estado == "ativo"
                )
            ) or 0

            escolas_inativas = db.session.scalar(
                db.select(
                    func.count(Escola.id)
                ).where(
                    Escola.estado != "ativo"
                )
            ) or 0

            total_utilizadores_escolares = db.session.scalar(
                db.select(
                    func.count(Utilizador.id)
                ).where(
                    Utilizador.escola_id.is_not(None)
                )
            ) or 0

            escolas_recentes = db.session.execute(
                db.select(Escola)
                .order_by(
                    Escola.criado_em.desc()
                )
                .limit(5)
            ).scalars().all()

            return {
                "sucesso": True,
                "total_escolas": total_escolas,
                "escolas_ativas": escolas_ativas,
                "escolas_inativas": escolas_inativas,
                "total_utilizadores_escolares": (
                    total_utilizadores_escolares
                ),
                "escolas_recentes": escolas_recentes,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar os indicadores "
                    "da plataforma."
                ),
                "total_escolas": 0,
                "escolas_ativas": 0,
                "escolas_inativas": 0,
                "total_utilizadores_escolares": 0,
                "escolas_recentes": [],
            }

    @staticmethod
    def listar_escolas(
        *,
        pesquisa=None,
        estado=None
    ):
        """
        Lista as escolas com pesquisa e filtro de estado.
        """

        try:
            consulta = db.select(Escola)

            pesquisa = (
                str(pesquisa).strip()
                if pesquisa
                else None
            )

            estado = (
                str(estado).strip().lower()
                if estado
                else None
            )

            if pesquisa:
                termo = f"%{pesquisa}%"

                consulta = consulta.where(
                    db.or_(
                        Escola.nome.ilike(termo),
                        Escola.codigo.ilike(termo),
                        Escola.nif.ilike(termo),
                        Escola.email.ilike(termo),
                    )
                )

            if estado:
                consulta = consulta.where(
                    Escola.estado == estado
                )

            consulta = consulta.order_by(
                Escola.nome.asc()
            )

            escolas = db.session.execute(
                consulta
            ).scalars().all()

            return {
                "sucesso": True,
                "escolas": escolas,
                "total": len(escolas),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar a lista de escolas."
                ),
                "escolas": [],
                "total": 0,
            }