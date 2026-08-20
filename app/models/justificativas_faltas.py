from datetime import datetime, timezone

from app.extensions import db


class JustificativaFalta(db.Model):
    """Histórico formal de justificação de uma falta.

    O professor regista presença/falta. A Direção valida a
    justificação e a FrequenciaAluno passa a falta_justificada.
    """

    __tablename__ = "justificativas_faltas"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    frequencia_aluno_id = db.Column(db.Integer, db.ForeignKey("frequencias_alunos.id", ondelete="CASCADE"), nullable=False, index=True)
    motivo = db.Column(db.String(180), nullable=False)
    descricao = db.Column(db.Text, nullable=True)
    documento_referencia = db.Column(db.String(180), nullable=True)
    estado = db.Column(db.String(20), nullable=False, default="aprovada", index=True)
    registado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    analisado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    registado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    analisado_em = db.Column(db.DateTime, nullable=True)
    cancelado_em = db.Column(db.DateTime, nullable=True)

    frequencia = db.relationship("FrequenciaAluno", back_populates="justificativas", foreign_keys=[frequencia_aluno_id])
    registado_por = db.relationship("Utilizador", foreign_keys=[registado_por_id])
    analisado_por = db.relationship("Utilizador", foreign_keys=[analisado_por_id])

    __table_args__ = (
        db.CheckConstraint("estado IN ('pendente','aprovada','rejeitada','cancelada')", name="ck_justificativa_falta_estado"),
    )
