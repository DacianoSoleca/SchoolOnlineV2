from datetime import datetime, timezone

from app.extensions import db


class CicloClasse(db.Model):
    """Enquadramento explícito de uma Classe num Ciclo de Ensino."""

    __tablename__ = "ciclos_classes"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    ciclo_id = db.Column(db.Integer, db.ForeignKey("ciclos_ensino.id", ondelete="CASCADE"), nullable=False, index=True)
    classe_id = db.Column(db.Integer, db.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True)
    ordem = db.Column(db.Integer, nullable=False, default=0)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    criado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    atualizado_em = db.Column(db.DateTime, nullable=True, onupdate=lambda: datetime.now(timezone.utc))

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    ciclo = db.relationship("CicloEnsino", foreign_keys=[ciclo_id])
    classe = db.relationship("Classe", foreign_keys=[classe_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    __table_args__ = (
        db.UniqueConstraint("escola_id", "ciclo_id", "classe_id", name="uq_ciclo_classe_escola_ciclo_classe"),
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"
