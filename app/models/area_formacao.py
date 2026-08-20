from datetime import datetime, timezone

from app.extensions import db


class AreaFormacao(db.Model):
    __tablename__ = "areas_formacao"

    id = db.Column(db.Integer, primary_key=True)

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey("escolas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    subsistema_id = db.Column(
        db.Integer,
        db.ForeignKey("subsistemas_ensino.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ciclo_id = db.Column(
        db.Integer,
        db.ForeignKey("ciclos_ensino.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    codigo = db.Column(db.String(60), nullable=False)
    nome = db.Column(db.String(150), nullable=False)

    tipo = db.Column(
        db.String(40),
        nullable=False,
        default="area_formacao",
        index=True,
    )

    descricao = db.Column(db.String(255), nullable=True)
    ordem = db.Column(db.Integer, nullable=False, default=0)
    estado = db.Column(db.String(20), nullable=False, default="ativo", index=True)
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

    subsistema = db.relationship(
        "SubsistemaEnsino",
        foreign_keys=[subsistema_id],
        back_populates="areas",
    )

    ciclo = db.relationship(
        "CicloEnsino",
        foreign_keys=[ciclo_id],
        back_populates="areas",
    )

    cursos = db.relationship(
        "Curso",
        back_populates="area",
        foreign_keys="Curso.area_id",
        order_by="Curso.ordem.asc()",
    )

    ofertas_classes = db.relationship(
    "OfertaClasse",
    back_populates="area",
    foreign_keys="OfertaClasse.area_id",
    order_by="OfertaClasse.ordem.asc()",
)

    criado_por = db.relationship("Utilizador", foreign_keys=[criado_por_id])

    __table_args__ = (
        db.UniqueConstraint( 
            "escola_id",
            "subsistema_id",
            "codigo",
            name="uq_area_formacao_escola_subsistema_codigo",
        ),
        db.UniqueConstraint(
            "escola_id",
            "subsistema_id",
            "nome",
            name="uq_area_formacao_escola_subsistema_nome",
        ),
    )

    @property
    def esta_ativa(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<AreaFormacao id={self.id} "
            f"escola_id={self.escola_id} "
            f"subsistema_id={self.subsistema_id} "
            f"ciclo_id={self.ciclo_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )
