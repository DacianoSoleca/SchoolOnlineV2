from datetime import datetime, timezone
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models import Aluno, NotificacaoFinanceira


class EntregaNotificacaoFinanceiraService:
    @staticmethod
    def entregar_pendentes(*, escola_id=None, limite=500, commit=True):
        consulta = (
            db.select(NotificacaoFinanceira)
            .join(Aluno, Aluno.id == NotificacaoFinanceira.aluno_id)
            .where(
                NotificacaoFinanceira.estado == "pendente",
                Aluno.utilizador_id.is_not(None),
            )
            .order_by(NotificacaoFinanceira.id.asc())
            .limit(max(int(limite or 500), 1))
        )
        if escola_id is not None:
            consulta = consulta.where(
                NotificacaoFinanceira.escola_id == escola_id,
                Aluno.escola_id == escola_id,
            )
        notificacoes = db.session.execute(consulta).scalars().all()
        try:
            agora = datetime.now(timezone.utc)
            for notificacao in notificacoes:
                notificacao.estado = "enviado"
                if notificacao.enviado_em is None:
                    notificacao.enviado_em = agora
                notificacao.erro_envio = None
            db.session.flush()
            if commit:
                db.session.commit()
            return {
                "sucesso": True,
                "entregues": len(notificacoes),
                "sem_acesso": 0,
                "mensagem": f"{len(notificacoes)} notificação(ões) disponibilizada(s) no portal.",
            }
        except SQLAlchemyError as erro:
            db.session.rollback()
            return {"sucesso": False, "entregues": 0, "sem_acesso": 0, "mensagem": "Não foi possível disponibilizar as notificações no portal.", "erro": str(erro)}
