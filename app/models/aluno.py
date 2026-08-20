from datetime import (
    date,
    datetime,
    timezone,
)

from app.extensions import db


class Aluno(db.Model):
    """
    Cadastro permanente do aluno.

    O aluno pertence sempre a uma escola.

    A matrícula em determinado ano letivo
    é tratada por um modelo próprio de Matricula.

    O aluno pode possuir um ou mais
    encarregados de educação.
    """

    __tablename__ = "alunos"

    # =========================================================
    # IDENTIFICAÇÃO
    # =========================================================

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

    utilizador_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "utilizadores.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        unique=True,
        index=True,
    )

    possui_acesso_sistema = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    codigo = db.Column(
        db.String(30),
        nullable=False,
    )

    nome = db.Column(
        db.String(100),
        nullable=False,
    )

    sobrenome = db.Column(
        db.String(150),
        nullable=False,
    )

    nome_completo = db.Column(
        db.String(255),
        nullable=False,
        index=True,
    )

    # =========================================================
    # DOCUMENTAÇÃO
    # =========================================================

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

    numero_registo_nascimento = db.Column(
        db.String(80),
        nullable=True,
    )

    # =========================================================
    # DADOS PESSOAIS
    # =========================================================

    data_nascimento = db.Column(
        db.Date,
        nullable=True,
    )

    sexo = db.Column(
        db.String(20),
        nullable=True,
        index=True,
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

    estado_civil = db.Column(
        db.String(30),
        nullable=True,
    )

    # =========================================================
    # CONTACTOS
    # =========================================================

    email = db.Column(
        db.String(150),
        nullable=True,
        index=True,
    )

    telefone = db.Column(
        db.String(30),
        nullable=True,
    )

    telefone_alternativo = db.Column(
        db.String(30),
        nullable=True,
    )

    # =========================================================
    # LOCALIZAÇÃO
    # =========================================================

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

    bairro = db.Column(
        db.String(120),
        nullable=True,
    )

    # =========================================================
    # INFORMAÇÃO ESCOLAR
    # =========================================================

    numero_processo = db.Column(
        db.String(40),
        nullable=True,
        index=True,
    )

    escola_anterior = db.Column(
        db.String(180),
        nullable=True,
    )

    classe_anterior = db.Column(
        db.String(80),
        nullable=True,
    )

    ano_letivo_anterior = db.Column(
        db.String(20),
        nullable=True,
    )

    # =========================================================
    # SAÚDE / NECESSIDADES ESPECIAIS
    # =========================================================

    grupo_sanguineo = db.Column(
        db.String(10),
        nullable=True,
    )

    alergias = db.Column(
        db.Text,
        nullable=True,
    )

    necessidades_especiais = db.Column(
        db.Text,
        nullable=True,
    )

    observacoes_saude = db.Column(
        db.Text,
        nullable=True,
    )

    # =========================================================
    # FOTOGRAFIA / FICHEIROS
    # =========================================================

    fotografia = db.Column(
        db.String(255),
        nullable=True,
    )

    # =========================================================
    # ESTADO
    # =========================================================

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True,
    )

    motivo_inativacao = db.Column(
        db.Text,
        nullable=True,
    )

    # =========================================================
    # OBSERVAÇÕES
    # =========================================================

    observacoes = db.Column(
        db.Text,
        nullable=True,
    )

    # =========================================================
    # AUDITORIA
    # =========================================================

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

    # =========================================================
    # RELAÇÕES
    # =========================================================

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

    encarregados_associados = db.relationship(
        "AlunoEncarregado",
        back_populates="aluno",
        cascade="all, delete-orphan",
    )

    matriculas = db.relationship(
    "Matricula",
    back_populates="aluno",
    cascade="all, delete-orphan",
    order_by="Matricula.criado_em.desc()",
)

    cobrancas = db.relationship(
        "CobrancaAluno",
        back_populates="aluno",
        cascade="all, delete-orphan",
        order_by="CobrancaAluno.criado_em.desc()",
    )

    servicos_associados = db.relationship(
        "AlunoServico",
        back_populates="aluno",
        cascade="all, delete-orphan",
        order_by="AlunoServico.criado_em.asc()",
    )

    utilizador = db.relationship(
        "Utilizador",
        foreign_keys=[
            utilizador_id
        ],
        uselist=False,
    )

    # =========================================================
    # RESTRIÇÕES
    # =========================================================

    __table_args__ = (

        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name=(
                "uq_aluno_"
                "escola_codigo"
            ),
        ),

        db.UniqueConstraint(
            "escola_id",
            "numero_processo",
            name=(
                "uq_aluno_"
                "escola_processo"
            ),
        ),

        db.UniqueConstraint(
            "escola_id",
            "numero_documento",
            name=(
                "uq_aluno_"
                "escola_documento"
            ),
        ),
    )

    # =========================================================
    # PROPRIEDADES
    # =========================================================

    @property
    def esta_ativo(self):

        return (
            self.estado
            == "ativo"
        )

    @property
    def idade(self):

        if not self.data_nascimento:
            return None

        hoje = date.today()

        return (
            hoje.year
            - self.data_nascimento.year
            - (
                (
                    hoje.month,
                    hoje.day,
                )
                < (
                    self.data_nascimento.month,
                    self.data_nascimento.day,
                )
            )
        )

    def __repr__(self):

        return (
            f"<Aluno "
            f"id={self.id} "
            f"escola_id={self.escola_id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome_completo}'>"
        )