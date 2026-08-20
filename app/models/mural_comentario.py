from datetime import datetime, timezone
from app.extensions import db


class MuralComentario(db.Model):
    __tablename__ = "mural_comentarios"

    id = db.Column(db.Integer, primary_key=True)
    publicacao_id = db.Column(db.Integer, db.ForeignKey("mural_publicacoes.id", ondelete="CASCADE"), nullable=False, index=True)
    utilizador_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="CASCADE"), nullable=False, index=True)
    conteudo = db.Column(db.Text, nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    publicacao = db.relationship("MuralPublicacao", backref=db.backref("comentarios", lazy="selectin", cascade="all, delete-orphan"))
    utilizador = db.relationship("Utilizador", foreign_keys=[utilizador_id])
