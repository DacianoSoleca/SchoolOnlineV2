from datetime import datetime, timezone
from app.extensions import db

class DisciplinaCatalogoEscola(db.Model):
    __tablename__ = "disciplinas_catalogo_escola"

    id = db.Column(db.Integer, primary_key=True)
    escola_id = db.Column(db.Integer, db.ForeignKey("escolas.id", ondelete="CASCADE"), nullable=False, index=True)
    catalogo_disciplina_id = db.Column(db.Integer, db.ForeignKey("catalogo_disciplinas.id", ondelete="RESTRICT"), nullable=False, index=True)
    disciplina_id = db.Column(db.Integer, db.ForeignKey("disciplinas.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    criado_por_id = db.Column(db.Integer, db.ForeignKey("utilizadores.id", ondelete="SET NULL"), nullable=True)
    criado_em = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    catalogo_disciplina = db.relationship("CatalogoDisciplina", foreign_keys=[catalogo_disciplina_id], back_populates="importacoes")
    disciplina = db.relationship("Disciplina", foreign_keys=[disciplina_id])
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "catalogo_disciplina_id",
            name="uq_disciplina_catalogo_escola_catalogo",
        ),
    )
