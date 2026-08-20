from datetime import datetime, timezone

from app.extensions import db


class EstornoPagamentoEscolar(db.Model):
    """Registo imutável de estorno de um pagamento escolar."""

    __tablename__ = "estornos_pagamentos_escolares"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    pagamento_id = db.Column(db.Integer, db.ForeignKey("pagamentos_escolares.id", ondelete="RESTRICT"), nullable=False, index=True)
    motivo = db.Column(db.Text, nullable=False)
    criado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    pagamento = db.relationship("PagamentoEscolar", back_populates="estornos", foreign_keys=[pagamento_id])
    escola = db.relationship("Escola", foreign_keys=[escola_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])
