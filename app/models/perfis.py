from datetime import datetime

from app.extensions import db
from app.models.permissoes import perfil_permissoes


class Perfil(db.Model):
    __tablename__ = "perfis"

    __table_args__ = (
        db.UniqueConstraint(
            "escola_id",
            "codigo",
            name="uq_perfis_escola_codigo"
        ),
        db.CheckConstraint(
            """
            (
                e_global = 1
                AND escola_id IS NULL
            )
            OR
            (
                e_global = 0
                AND escola_id IS NOT NULL
            )
            """,
            name="ck_perfis_escopo"
        ),
    )

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="CASCADE"
        ),
        nullable=True,
        index=True
    )

    codigo = db.Column(
        db.String(80),
        nullable=False,
        index=True
    )

    nome = db.Column(
        db.String(100),
        nullable=False
    )

    descricao = db.Column(
        db.String(255),
        nullable=True
    )

    cor = db.Column(
        db.String(30),
        nullable=True
    )

    icone = db.Column(
        db.String(50),
        nullable=True
    )

    # Perfil global da plataforma.
    # Exemplo: SUPERADMIN.
    e_global = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True
    )

    # Perfil protegido do sistema.
    # Não poderá ser eliminado ou alterado livremente.
    e_sistema = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    # Concede todas as permissões dentro do escopo do perfil.
    # No SuperAdmin, o escopo é global.
    # Num Administrador escolar, o escopo é a respetiva escola.
    e_admin = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    atualizado_em = db.Column(
        db.DateTime,
        nullable=True,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    arquivado_em = db.Column(
        db.DateTime,
        nullable=True
    )

    escola = db.relationship(
        "Escola",
        backref=db.backref(
            "perfis",
            lazy="dynamic"
        )
    )

    permissoes = db.relationship(
        "Permissao",
        secondary=perfil_permissoes,
        lazy="selectin",
        backref=db.backref(
            "perfis",
            lazy="selectin"
        )
    )

    @property
    def ativo(self):
        return self.estado == "ativo"

    def possui_permissao(self, codigo):
        """
        Verifica se o perfil possui determinada permissão.
        """

        if not self.ativo:
            return False

        if self.e_admin:
            return True

        return any(
            permissao.codigo == codigo
            and permissao.estado
            for permissao in self.permissoes
        )

    def __repr__(self):
        return (
            f"<Perfil id={self.id} "
            f"codigo='{self.codigo}' "
            f"global={self.e_global}>"
        )