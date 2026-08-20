from datetime import datetime, timezone

from app.extensions import db


class PagamentoEscolar(db.Model):
    """Pagamento recebido de um aluno.

    O pagamento é imutável após confirmação. Um cancelamento financeiro
    é realizado por estorno auditável, nunca por DELETE.
    """

    __tablename__ = "pagamentos_escolares"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    aluno_id = db.Column(db.Integer, db.ForeignKey("alunos.id", ondelete="RESTRICT"), nullable=False, index=True)
    codigo = db.Column(db.String(50), nullable=False)
    recibo_numero = db.Column(db.String(60), nullable=False, index=True)
    data_pagamento = db.Column(db.Date, nullable=False, index=True)
    valor = db.Column(db.Numeric(14, 2), nullable=False)
    moeda = db.Column(db.String(10), nullable=False, default="AOA")
    forma_pagamento = db.Column(db.String(30), nullable=False, index=True)
    referencia_externa = db.Column(db.String(120), nullable=True, index=True)
    banco = db.Column(db.String(100), nullable=True)
    observacoes = db.Column(db.Text, nullable=True)
    estado = db.Column(db.String(20), nullable=False, default="confirmado", index=True)
    criado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    estornado_em = db.Column(db.DateTime, nullable=True)

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    aluno = db.relationship("Aluno", foreign_keys=[aluno_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])
    alocacoes = db.relationship("AlocacaoPagamentoEscolar", back_populates="pagamento", cascade="all, delete-orphan", order_by="AlocacaoPagamentoEscolar.id.asc()")
    estornos = db.relationship("EstornoPagamentoEscolar", back_populates="pagamento", cascade="all, delete-orphan", order_by="EstornoPagamentoEscolar.criado_em.desc()")

    __table_args__ = (
        db.UniqueConstraint("escola_id", "codigo", name="uq_pagamento_escolar_codigo"),
        db.UniqueConstraint("escola_id", "recibo_numero", name="uq_pagamento_escolar_recibo"),
    )

    @property
    def esta_confirmado(self):
        return self.estado == "confirmado"

    @property
    def esta_estornado(self):
        return self.estado == "estornado"
