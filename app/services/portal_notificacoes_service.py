from datetime import datetime, timezone
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models import Aluno, NotificacaoFinanceira


class PortalNotificacoesService:
    @staticmethod
    def _obter_aluno(*, escola_id, utilizador_id):
        return db.session.execute(
            db.select(Aluno).where(
                Aluno.escola_id == escola_id,
                Aluno.utilizador_id == utilizador_id,
            )
        ).scalar_one_or_none()

    @staticmethod
    def listar(*, escola_id, utilizador_id, limite=100):
        aluno = PortalNotificacoesService._obter_aluno(escola_id=escola_id, utilizador_id=utilizador_id)
        if aluno is None:
            return []
        return db.session.execute(
            db.select(NotificacaoFinanceira)
            .where(
                NotificacaoFinanceira.escola_id == escola_id,
                NotificacaoFinanceira.aluno_id == aluno.id,
            )
            .order_by(NotificacaoFinanceira.lida.asc(), NotificacaoFinanceira.criado_em.desc(), NotificacaoFinanceira.id.desc())
            .limit(max(int(limite or 100), 1))
        ).scalars().all()

    @staticmethod
    def contar_nao_lidas(*, escola_id, utilizador_id):
        aluno = PortalNotificacoesService._obter_aluno(escola_id=escola_id, utilizador_id=utilizador_id)
        if aluno is None:
            return 0
        total = db.session.execute(
            db.select(db.func.count(NotificacaoFinanceira.id)).where(
                NotificacaoFinanceira.escola_id == escola_id,
                NotificacaoFinanceira.aluno_id == aluno.id,
                NotificacaoFinanceira.lida.is_(False),
            )
        ).scalar_one() or 0
        return int(total)

    @staticmethod
    def obter(*, escola_id, utilizador_id, notificacao_id):
        aluno = PortalNotificacoesService._obter_aluno(escola_id=escola_id, utilizador_id=utilizador_id)
        if aluno is None:
            return None
        return db.session.execute(
            db.select(NotificacaoFinanceira).where(
                NotificacaoFinanceira.id == notificacao_id,
                NotificacaoFinanceira.escola_id == escola_id,
                NotificacaoFinanceira.aluno_id == aluno.id,
            )
        ).scalar_one_or_none()

    @staticmethod
    def marcar_lida(*, escola_id, utilizador_id, notificacao_id, commit=True):
        notificacao = PortalNotificacoesService.obter(
            escola_id=escola_id, utilizador_id=utilizador_id, notificacao_id=notificacao_id
        )
        if notificacao is None:
            return {"sucesso": False, "mensagem": "Notificação não encontrada."}
        try:
            notificacao.lida = True
            notificacao.lida_em = datetime.now(timezone.utc)
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "mensagem": "Notificação marcada como lida."}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível atualizar a notificação."}

    @staticmethod
    def marcar_todas_lidas(*, escola_id, utilizador_id, commit=True):
        aluno = PortalNotificacoesService._obter_aluno(escola_id=escola_id, utilizador_id=utilizador_id)
        if aluno is None:
            return {"sucesso": False, "alteradas": 0, "mensagem": "Aluno não encontrado."}
        notificacoes = db.session.execute(
            db.select(NotificacaoFinanceira).where(
                NotificacaoFinanceira.escola_id == escola_id,
                NotificacaoFinanceira.aluno_id == aluno.id,
                NotificacaoFinanceira.lida.is_(False),
            )
        ).scalars().all()
        try:
            agora = datetime.now(timezone.utc)
            for notificacao in notificacoes:
                notificacao.lida = True
                notificacao.lida_em = agora
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "alteradas": len(notificacoes), "mensagem": f"{len(notificacoes)} notificação(ões) marcada(s) como lida(s)."}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "alteradas": 0, "mensagem": "Não foi possível atualizar as notificações."}
