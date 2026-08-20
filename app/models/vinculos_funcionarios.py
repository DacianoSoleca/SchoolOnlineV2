from datetime import datetime, timezone

from app.extensions import db


class VinculoFuncionario(db.Model):
    """
    Vínculo profissional de um funcionário.

    Mantém referências estruturadas para:
    - Departamento
    - Cargo
    - Função

    Isso permite histórico profissional consistente.
    """

    __tablename__ = "vinculos_funcionarios"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    funcionario_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "funcionarios.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    departamento_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "departamentos.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    cargo_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "cargos.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    funcao_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "funcoes.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    tipo_vinculo = db.Column(
        db.String(40),
        nullable=False,
        default="contrato",
        index=True,
    )

    numero_contrato = db.Column(
        db.String(60),
        nullable=True,
    )

    data_admissao = db.Column(
        db.Date,
        nullable=False,
    )

    data_inicio = db.Column(
        db.Date,
        nullable=False,
    )

    data_fim = db.Column(
        db.Date,
        nullable=True,
    )

    periodo_experimental_ate = db.Column(
        db.Date,
        nullable=True,
    )

    regime_trabalho = db.Column(
        db.String(40),
        nullable=True,
    )

    carga_horaria_semanal = db.Column(
        db.Numeric(
            5,
            2,
        ),
        nullable=True,
    )

    salario_base = db.Column(
        db.Numeric(
            14,
            2,
        ),
        nullable=True,
    )

    moeda = db.Column(
        db.String(10),
        nullable=False,
        default="AOA",
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    motivo_termino = db.Column(
        db.Text,
        nullable=True,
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

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ),
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        onupdate=lambda: datetime.now(
            timezone.utc
        ),
    )

    funcionario = db.relationship(
        "Funcionario",
        back_populates="vinculos",
        foreign_keys=[
            funcionario_id
        ],
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[
            escola_id
        ],
    )

    departamento = db.relationship(
        "Departamento",
        foreign_keys=[
            departamento_id
        ],
    )

    cargo = db.relationship(
        "Cargo",
        foreign_keys=[
            cargo_id
        ],
    )

    funcao = db.relationship(
        "Funcao",
        foreign_keys=[
            funcao_id
        ],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[
            criado_por_id
        ],
    )

    @property
    def esta_ativo(self):
        return self.estado == "ativo"

    def __repr__(self):
        return (
            f"<VinculoFuncionario "
            f"id={self.id} "
            f"funcionario_id={self.funcionario_id} "
            f"cargo_id={self.cargo_id} "
            f"estado='{self.estado}'>"
        )