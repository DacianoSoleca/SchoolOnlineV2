from datetime import datetime, timezone
from app.extensions import db


class MuralPublicacao(db.Model):
    __tablename__ = "mural_publicacoes"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    autor_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="CASCADE"), nullable=False, index=True)
    titulo = db.Column(db.String(180), nullable=True)
    conteudo = db.Column(db.Text, nullable=False)
    publico = db.Column(db.String(20), nullable=False, default="escola", index=True)
    turma_id = db.Column(db.Integer, db.ForeignKey("turmas.id", ondelete="SET NULL"), nullable=True, index=True)
    fixada = db.Column(db.Boolean, nullable=False, default=False, index=True)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    atualizado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    autor = db.relationship("Utilizador", foreign_keys=[autor_id])
    turma = db.relationship("Turma", foreign_keys=[turma_id])
