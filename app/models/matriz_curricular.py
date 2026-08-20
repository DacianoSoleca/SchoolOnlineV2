from datetime import datetime, timezone

from app.extensions import db


class MatrizCurricular(db.Model):
    """
    Plano curricular aplicado a uma OfertaClasse.

    A OfertaClasse contextualiza:
    - ano letivo;
    - subsistema;
    - ciclo;
    - área;
    - curso;
    - classe.

    As cargas horárias são snapshots calculados a partir
    das disciplinas e da quantidade de semanas letivas.
    """

    __tablename__ = "matrizes_curriculares"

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

    oferta_classe_id = db.Column(
        db.Integer,
        db.ForeignKey("ofertas_classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    codigo = db.Column(db.String(100), nullable=False)
    nome = db.Column(db.String(180), nullable=False)
    versao = db.Column(db.String(40), nullable=True)
    descricao = db.Column(db.Text, nullable=True)

    semanas_letivas = db.Column(
        db.Integer,
        nullable=False,
        default=40,
    )

    regime_avaliacao_periodo = db.Column(
        db.String(30),
        nullable=False,
        default="mac_npp_npt",
        server_default="mac_npp_npt",
        index=True,
    )

    casas_decimais_media = db.Column(
        db.Integer,
        nullable=False,
        default=2,
        server_default="2",
    )

    carga_horaria_semanal = db.Column(
        db.Numeric(8, 2),
        nullable=True,
    )

    carga_horaria_anual = db.Column(
        db.Numeric(10, 2),
        nullable=True,
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="rascunho",
        index=True,
    )

    principal = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    data_inicio_vigencia = db.Column(db.Date, nullable=True)
    data_fim_vigencia = db.Column(db.Date, nullable=True)
    observacoes = db.Column(db.Text, nullable=True)

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )

    publicado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
        nullable=True,
    )

    publicado_em = db.Column(db.DateTime, nullable=True)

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

    arquivado_em = db.Column(db.DateTime, nullable=True)

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    ano_letivo = db.relationship("AnoLetivo", foreign_keys=[ano_letivo_id])

    oferta_classe = db.relationship(
        "OfertaClasse",
        foreign_keys=[oferta_classe_id],
        back_populates="matrizes_curriculares",
    )

    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])
    publicado_por = db.relationship("Utilizador", foreign_keys=[publicado_por_id])

    disciplinas = db.relationship(
        "MatrizCurricularDisciplina",
        back_populates="matriz",
        cascade="all, delete-orphan",
        order_by=(
            "MatrizCurricularDisciplina.ordem.asc(), "
            "MatrizCurricularDisciplina.id.asc()"
        ),
    )

    ofertas_turmas = db.relationship(
        "OfertaTurma",
        back_populates="matriz_curricular",
        foreign_keys="OfertaTurma.matriz_curricular_id",
        order_by="OfertaTurma.criado_em.asc()",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name="uq_matriz_curricular_escola_ano_codigo",
        ),
        db.CheckConstraint(
            "semanas_letivas > 0",
            name="ck_matriz_curricular_semanas_letivas",
        ),
        db.CheckConstraint(
            "casas_decimais_media >= 0 AND casas_decimais_media <= 4",
            name="ck_matriz_curricular_casas_decimais_media",
        ),
        db.CheckConstraint(
            "carga_horaria_semanal IS NULL OR carga_horaria_semanal >= 0",
            name="ck_matriz_curricular_carga_semanal",
        ),
        db.CheckConstraint(
            "carga_horaria_anual IS NULL OR carga_horaria_anual >= 0",
            name="ck_matriz_curricular_carga_anual",
        ),
    )

    @property
    def esta_publicada(self):
        return self.estado == "publicada"

    @property
    def esta_ativa(self):
        return (
            self.estado in {"publicada", "ativa"}
            and self.arquivado_em is None
        )

    def __repr__(self):
        return (
            f"<MatrizCurricular "
            f"id={self.id} "
            f"oferta_classe_id={self.oferta_classe_id} "
            f"codigo='{self.codigo}' "
            f"estado='{self.estado}'>"
        )
