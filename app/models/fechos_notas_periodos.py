from datetime import datetime, timezone

from app.extensions import db


class FechoNotasPeriodo(db.Model):
    """
    Fecho administrativo de notas de uma disciplina/turma/período.

    Impede alterações acidentais após conferência.
    """

    __tablename__ = "fechos_notas_periodos"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ano_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("anos_letivos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    periodo_letivo_id = db.Column(
        db.Integer,
        db.ForeignKey("periodos_letivos.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    oferta_turma_disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "ofertas_turmas_disciplinas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="fechado",
        index=True,
    )

    fechado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    fechado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    __table_args__ = (
        db.UniqueConstraint(
            "periodo_letivo_id",
            "oferta_turma_disciplina_id",
            name="uq_fecho_periodo_oferta_disciplina",
        ),
    )
