from datetime import datetime, timezone

from app.extensions import db


class ClasseDisciplina(db.Model):
    __tablename__ = "classes_disciplinas"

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

    classe_id = db.Column(
        db.Integer,
        db.ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    disciplina_id = db.Column(
        db.Integer,
        db.ForeignKey("disciplinas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    codigo = db.Column(db.String(60), nullable=False)
    obrigatoria = db.Column(db.Boolean, nullable=False, default=True, index=True)
    carga_horaria_semanal = db.Column(db.Numeric(6, 2), nullable=True)
    aulas_semanais = db.Column(db.Integer, nullable=True)
    duracao_aula_minutos = db.Column(db.Integer, nullable=True)
    coeficiente = db.Column(db.Numeric(6, 3), nullable=False, default=1)
    nota_maxima = db.Column(db.Numeric(6, 2), nullable=False, default=20)
    nota_minima_aprovacao = db.Column(db.Numeric(6, 2), nullable=False, default=10)
    permite_exame = db.Column(db.Boolean, nullable=False, default=True)
    permite_recurso = db.Column(db.Boolean, nullable=False, default=True)
    ordem = db.Column(db.Integer, nullable=False, default=0)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
    observacoes = db.Column(db.Text, nullable=True)

    criado_por_id = db.Column(
        db.Integer,
        db.ForeignKey("utilizadores.id", ondelete="SET NULL"),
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

    arquivado_em = db.Column(db.DateTime, nullable=True)

    escola = db.relationship("Escola", foreign_keys=[escola_id])
    ano_letivo = db.relationship("AnoLetivo", foreign_keys=[ano_letivo_id])
    classe = db.relationship("Classe", foreign_keys=[classe_id])

    disciplina = db.relationship(
        "Disciplina",
        foreign_keys=[disciplina_id],
        back_populates="classes_associadas",
    )

    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    turmas = db.relationship(
        "TurmaDisciplina",
        back_populates="classe_disciplina",
        cascade="all, delete-orphan",
        order_by="TurmaDisciplina.criado_em.asc()",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "classe_id",
            "disciplina_id",
            name="uq_classe_disciplina_escola_ano_classe_disc",
        ),
        db.UniqueConstraint(
            "escola_id",
            "ano_letivo_id",
            "codigo",
            name="uq_classe_disciplina_escola_ano_codigo",
        ),
        db.CheckConstraint("coeficiente > 0", name="ck_classe_disciplina_coeficiente"),
        db.CheckConstraint("nota_maxima > 0", name="ck_classe_disciplina_nota_maxima"),
        db.CheckConstraint(
            "nota_minima_aprovacao >= 0 AND nota_minima_aprovacao <= nota_maxima",
            name="ck_classe_disciplina_nota_aprovacao",
        ),
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<ClasseDisciplina id={self.id} "
            f"ano_letivo_id={self.ano_letivo_id} "
            f"classe_id={self.classe_id} "
            f"disciplina_id={self.disciplina_id}>"
        )
