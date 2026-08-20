from datetime import datetime, timezone

from app.extensions import db


class EncarregadoEducacao(db.Model):
    """
    Pessoa responsável por um ou mais alunos.

    Pode representar:
    - Pai
    - Mãe
    - Tutor
    - Irmão
    - Outro responsável

    Um encarregado pode estar associado
    a vários alunos.
    """

    __tablename__ = "encarregados_educacao"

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
        index=True,
    )

    nome = db.Column(
        db.String(100),
        nullable=False,
    )

    sobrenome = db.Column(
        db.String(150),
        nullable=True,
    )

    nome_completo = db.Column(
        db.String(255),
        nullable=False,
        index=True,
    )

    tipo_documento = db.Column(
        db.String(30),
        nullable=True,
    )

    numero_documento = db.Column(
        db.String(60),
        nullable=True,
        index=True,
    )

    nif = db.Column(
        db.String(30),
        nullable=True,
        index=True,
    )

    sexo = db.Column(
        db.String(20),
        nullable=True,
    )

    nacionalidade = db.Column(
        db.String(80),
        nullable=True,
        default="Angolana",
    )

    naturalidade = db.Column(
        db.String(100),
        nullable=True,
    )

    profissao = db.Column(
        db.String(120),
        nullable=True,
    )

    local_trabalho = db.Column(
        db.String(180),
        nullable=True,
    )

    email = db.Column(
        db.String(150),
        nullable=True,
        index=True,
    )

    telefone = db.Column(
        db.String(30),
        nullable=False,
        index=True,
    )

    telefone_alternativo = db.Column(
        db.String(30),
        nullable=True,
    )

    pais = db.Column(
        db.String(100),
        nullable=False,
        default="Angola",
    )

    provincia_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "provincias.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    municipio_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "municipios.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    endereco = db.Column(
        db.String(255),
        nullable=True,
    )

    fotografia = db.Column(
        db.String(255),
        nullable=True,
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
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

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True,
    )

    escola = db.relationship(
        "Escola",
        foreign_keys=[
            escola_id
        ],
    )

    provincia = db.relationship(
        "Provincia",
        foreign_keys=[
            provincia_id
        ],
    )

    municipio = db.relationship(
        "Municipio",
        foreign_keys=[
            municipio_id
        ],
    )

    criado_por = db.relationship(
        "Utilizador",
        foreign_keys=[
            criado_por_id
        ],
    )

    alunos_associados = db.relationship(
        "AlunoEncarregado",
        back_populates="encarregado",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "numero_documento",
            name=(
                "uq_encarregado_"
                "escola_documento"
            ),
        ),
    )

    @property
    def esta_ativo(self):
        return (
            self.estado
            == "ativo"
        )

    def __repr__(self):
        return (
            f"<EncarregadoEducacao "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"nome='{self.nome_completo}'>"
        )