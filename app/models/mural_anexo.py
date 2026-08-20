from datetime import datetime, timezone
from app.extensions import db


class MuralAnexo(db.Model):
    __tablename__ = "mural_anexos"

    id = db.Column(db.Integer, primary_key=True)
    publicacao_id = db.Column(db.Integer, db.ForeignKey("mural_publicacoes.id", ondelete="CASCADE"), nullable=False, index=True)
    nome_original = db.Column(db.String(255), nullable=False)
    nome_guardado = db.Column(db.String(255), nullable=False, unique=True)
    caminho = db.Column(db.String(500), nullable=False)
    mime_type = db.Column(db.String(120), nullable=True)
    tamanho_bytes = db.Column(db.BigInteger, nullable=True)
    tipo = db.Column(db.String(30), nullable=False, default="arquivo")
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    publicacao = db.relationship("MuralPublicacao", backref=db.backref("anexos", lazy="selectin", cascade="all, delete-orphan"))
