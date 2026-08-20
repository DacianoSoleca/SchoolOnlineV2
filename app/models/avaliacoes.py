from datetime import datetime, timezone

from app.extensions import db


class Avaliacao(db.Model):
    """
    Avaliação concreta de uma disciplina de uma turma,
    num período letivo.
    """

    __tablename__ = "avaliacoes"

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

    tipo_avaliacao_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "tipos_avaliacoes.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    codigo = db.Column(
        db.String(100),
        nullable=False,
    )

    nome = db.Column(
        db.String(180),
        nullable=False,
    )

    data_avaliacao = db.Column(
        db.Date,
        nullable=False,
        index=True,
    )

    nota_maxima = db.Column(
        db.Numeric(8, 2),
        nullable=False,
    )

    peso_percentual = db.Column(
        db.Numeric(6, 2),
        nullable=False,
        default=100,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="rascunho",
        index=True,
    )

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    publicado_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    publicado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(timezone.utc),
    )

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    oferta_turma_disciplina = db.relationship(
        "OfertaTurmaDisciplina",
        foreign_keys=[oferta_turma_disciplina_id],
    )

    tipo_avaliacao = db.relationship(
        "TipoAvaliacao",
        foreign_keys=[tipo_avaliacao_id],
    )

    periodo_letivo = db.relationship(
        "PeriodoLetivo",
        foreign_keys=[periodo_letivo_id],
    )

    notas = db.relationship(
        "NotaAluno",
        back_populates="avaliacao",
        cascade="all, delete-orphan",
        order_by="NotaAluno.aluno_id.asc()",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name="uq_avaliacao_escola_ano_codigo",
        ),
        db.CheckConstraint(
            "nota_maxima > 0",
            name="ck_avaliacao_nota_maxima",
        ),
        db.CheckConstraint(
            "peso_percentual > 0 AND peso_percentual <= 100",
            name="ck_avaliacao_peso",
        ),
    )

    @property
    def esta_publicada(self):
        return self.estado == "publicada"
