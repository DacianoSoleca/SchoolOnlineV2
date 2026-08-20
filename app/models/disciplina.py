from datetime import datetime, timezone

from app.extensions import db


class Disciplina(db.Model):
    __tablename__ = "disciplinas"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    codigo = db.Column(db.String(40), nullable=False)
    nome = db.Column(db.String(120), nullable=False, index=True)
    nome_curto = db.Column(db.String(50), nullable=True)
    descricao = db.Column(db.String(255), nullable=True)
    area = db.Column(db.String(80), nullable=True, index=True)
    componente = db.Column(db.String(60), nullable=True, index=True)
    cor = db.Column(db.String(30), nullable=True)
    ordem = db.Column(db.Integer, nullable=False, default=0)

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    e_sistema = db.Column(db.Boolean, nullable=False, default=False)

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
    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    classes_associadas = db.relationship(
        "ClasseDisciplina",
        back_populates="disciplina",
        cascade="all, delete-orphan",
        order_by="ClasseDisciplina.ordem.asc()",
    )

    turmas_associadas = db.relationship(
        "TurmaDisciplina",
        back_populates="disciplina",
        cascade="all, delete-orphan",
        order_by="TurmaDisciplina.criado_em.asc()",
    )

    itens_matrizes = db.relationship(
    "MatrizCurricularDisciplina",
    back_populates="disciplina",
    foreign_keys="MatrizCurricularDisciplina.disciplina_id",
    order_by="MatrizCurricularDisciplina.criado_em.desc()",
)

    ofertas_turmas = db.relationship(
    "OfertaTurmaDisciplina",
    back_populates="disciplina",
    foreign_keys="OfertaTurmaDisciplina.disciplina_id",
    order_by="OfertaTurmaDisciplina.criado_em.desc()",
)

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_disciplina_escola_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "nome",
            name="uq_disciplina_escola_nome",
        ),
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<Disciplina id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
