from datetime import datetime, timezone
from app.extensions import db


class MuralReacao(db.Model):
    __tablename__ = "mural_reacoes"

    id = db.Column(db.Integer, primary_key=True)
    publicacao_id = db.Column(db.Integer, db.ForeignKey("mural_publicacoes.id", ondelete="CASCADE"), nullable=False, index=True)
    utilizador_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="CASCADE"), nullable=False, index=True)
    emoji = db.Column(db.String(20), nullable=False)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    publicacao = db.relationship("MuralPublicacao", backref=db.backref("reacoes", lazy="selectin", cascade="all, delete-orphan"))
    utilizador = db.relationship("Utilizador", foreign_keys=[utilizador_id])

    __table_args__ = (db.UniqueConstraint("publicacao_id", "utilizador_id", name="uq_mural_reacao_utilizador"),)
