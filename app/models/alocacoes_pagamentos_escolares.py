from datetime import datetime, timezone

from app.extensions import db


class AlocacaoPagamentoEscolar(db.Model):
    """Valor de um pagamento aplicado a uma parcela específica."""

    __tablename__ = "alocacoes_pagamentos_escolares"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    pagamento_id = db.Column(db.Integer, db.ForeignKey("pagamentos_escolares.id", ondelete="CASCADE"), nullable=False, index=True)
    parcela_id = db.Column(db.Integer, db.ForeignKey("parcelas_cobrancas.id", ondelete="RESTRICT"), nullable=False, index=True)
    valor = db.Column(db.Numeric(14, 2), nullable=False)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    pagamento = db.relationship("PagamentoEscolar", back_populates="alocacoes", foreign_keys=[pagamento_id])
    parcela = db.relationship("ParcelaCobranca", foreign_keys=[parcela_id])
    escola = db.relationship("Escola", foreign_keys=[escola_id])

    __table_args__ = (
        db.UniqueConstraint("pagamento_id", "parcela_id", name="uq_pagamento_parcela"),
    )
