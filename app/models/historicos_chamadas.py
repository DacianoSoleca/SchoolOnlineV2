from datetime import datetime, timezone

from app.extensions import db


class HistoricoChamada(db.Model):
    """Auditoria das operações críticas de uma chamada escolar."""

    __tablename__ = "historicos_chamadas"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    aula_realizada_id = db.Column(db.Integer, db.ForeignKey("aulas_realizadas.id", ondelete="CASCADE"), nullable=False, index=True)
    acao = db.Column(db.String(30), nullable=False, index=True)
    estado_anterior = db.Column(db.String(20), nullable=True)
    estado_novo = db.Column(db.String(20), nullable=True)
    motivo = db.Column(db.String(255), nullable=True)
    detalhes = db.Column(db.JSON, nullable=True)
    utilizador_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    aula_realizada = db.relationship("AulaRealizada", back_populates="historico", foreign_keys=[aula_realizada_id])
    utilizador = db.relationship("Utilizador", foreign_keys=[utilizador_id])

    __table_args__ = (
        db.CheckConstraint(
            "acao IN ('abertura','alteracao','fecho','reabertura','justificacao','reversao_justificacao')",
            name="ck_historico_chamada_acao",
        ),
    )
