from datetime import datetime

from app.extensions import db


class OnboardingEscola(db.Model):
    __tablename__ = "onboardings_escolas"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        unique=True,
        index=True,
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="pendente",
        index=True,
    )

    etapa_atual = db.Column(
        db.String(80),
        nullable=True,
        index=True,
    )

    progresso = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    iniciado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    concluido_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "onboarding",
            uselist=False,
            cascade="all, delete-orphan",
        ),
    )

    etapas = db.relationship(
        "OnboardingEtapa",
        back_populates="onboarding",
        cascade="all, delete-orphan",
        order_by="OnboardingEtapa.ordem",
    )

    @property
    def concluido(self):
        return self.estado == "concluido"

    @property
    def em_andamento(self):
        return self.estado == "em_andamento"

    def __repr__(self):
        return (
            f"<OnboardingEscola "
            f"escola_id={self.escola_id} "
            f"estado={self.estado}>"
        )


class OnboardingEtapa(db.Model):
    __tablename__ = "onboarding_etapas"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    onboarding_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "onboardings_escolas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    codigo = db.Column(
        db.String(80),
        nullable=False,
    )

    nome = db.Column(
        db.String(150),
        nullable=False,
    )

    descricao = db.Column(
        db.String(255),
        nullable=True,
    )

    ordem = db.Column(
        db.Integer,
        nullable=False,
    )

    obrigatoria = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    estado = db.Column(
        db.String(30),
        nullable=False,
        default="pendente",
        index=True,
    )

    concluida_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    concluida_por_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    dados = db.Column(
        db.JSON,
        nullable=True,
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    onboarding = db.relationship(
        "OnboardingEscola",
        back_populates="etapas",
    )

    concluida_por = db.relationship(
        "Utilizador",
        foreign_keys=[concluida_por_id],
    )

    __table_args__ = (
        db.UniqueConstraint(
            "onboarding_id",
            "codigo",
            name="uq_onboarding_etapa_codigo",
        ),
        db.UniqueConstraint(
            "onboarding_id",
            "ordem",
            name="uq_onboarding_etapa_ordem",
        ),
    )

    @property
    def concluida(self):
        return self.estado == "concluida"

    def __repr__(self):
        return (
            f"<OnboardingEtapa "
            f"codigo={self.codigo} "
            f"estado={self.estado}>"
        )