from datetime import datetime, timezone

from app.extensions import db


class Escola(db.Model):

    __tablename__ = "escolas"

    # =========================================================
    # IDENTIFICAÇÃO
    # =========================================================

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    nome = db.Column(
        db.String(150),
        nullable=False,
    )

    nome_curto = db.Column(
        db.String(60),
        nullable=True,
    )

    codigo = db.Column(
        db.String(30),
        nullable=False,
        unique=True,
        index=True,
    )

    nif = db.Column(
        db.String(30),
        nullable=True,
        unique=True,
        index=True,
    )

    ano_fundacao = db.Column(
        db.Integer,
        nullable=True,
    )

    descricao = db.Column(
        db.Text,
        nullable=True,
    )

    missao = db.Column(
        db.Text,
        nullable=True,
    )

    visao = db.Column(
        db.Text,
        nullable=True,
    )

    # =========================================================
    # CONTACTOS
    # =========================================================

    email = db.Column(
        db.String(150),
        nullable=True,
    )

    telefone = db.Column(
        db.String(30),
        nullable=True,
    )

    telefone_alternativo = db.Column(
        db.String(30),
        nullable=True,
    )

    website = db.Column(
        db.String(255),
        nullable=True,
    )

    # =========================================================
    # LOCALIZAÇÃO
    # =========================================================

    endereco = db.Column(
        db.String(255),
        nullable=True,
    )

    # Campos legados.
    # Mantidos temporariamente para compatibilidade.
    municipio = db.Column(
        db.String(100),
        nullable=True,
    )

    provincia = db.Column(
        db.String(100),
        nullable=True,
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

    pais = db.Column(
        db.String(100),
        nullable=False,
        default="Angola",
    )

    # =========================================================
    # IDENTIDADE VISUAL
    # =========================================================

    logotipo = db.Column(
        db.String(255),
        nullable=True,
    )

    slogan = db.Column(
        db.String(255),
        nullable=True,
    )

    cor_primaria = db.Column(
        db.String(20),
        nullable=True,
    )

    cor_secundaria = db.Column(
        db.String(20),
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

    # =========================================================
    # AUDITORIA TEMPORAL
    # =========================================================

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

    provincia_relacao = db.relationship(
        "Provincia",
        foreign_keys=[provincia_id],
    )

    municipio_relacao = db.relationship(
        "Municipio",
        foreign_keys=[municipio_id],
    )

    # =========================================================
    # PROPRIEDADES
    # =========================================================

    @property
    def nome_provincia(self):

        if self.provincia_relacao:
            return self.provincia_relacao.nome

        return self.provincia

    @property
    def nome_municipio(self):

        if self.municipio_relacao:
            return self.municipio_relacao.nome

        return self.municipio

    @property
    def possui_identidade_visual(self):

        return bool(
            self.logotipo
            or self.cor_primaria
            or self.cor_secundaria
        )

    @property
    def esta_ativa(self):

        return self.estado == "ativo"

    def __repr__(self):

        return (
            f"<Escola id={self.id} "
            f"codigo='{self.codigo}' "
            f"nome='{self.nome}'>"
        )