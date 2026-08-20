from datetime import datetime, timezone
from app.extensions import db

class CatalogoDisciplina(db.Model):
    __tablename__ = "catalogo_disciplinas"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(40), nullable=False, unique=True, index=True)
    nome = db.Column(db.String(150), nullable=False, unique=True, index=True)
    nome_curto = db.Column(db.String(80), nullable=True)
    grupo = db.Column(db.String(80), nullable=True, index=True)
    descricao = db.Column(db.String(255), nullable=True)
    ordem = db.Column(db.Integer, nullable=False, default=0)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    e_sistema = db.Column(db.Boolean, nullable=False, default=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    atualizado_em = db.Column(db.DateTime, nullable=True, onupdate=lambda: datetime.now(timezone.utc))
    arquivado_em = db.Column(db.DateTime, nullable=True)

    importacoes = db.relationship(
        "DisciplinaCatalogoEscola",
        back_populates="catalogo_disciplina",
        cascade="all, delete-orphan",
        order_by="DisciplinaCatalogoEscola.criado_em.asc()",
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo" and self.arquivado_em is None
