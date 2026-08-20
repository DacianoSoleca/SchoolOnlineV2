from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import (
    check_password_hash,
    generate_password_hash,
)

from app.extensions import db, login_manager


class Utilizador(UserMixin, db.Model):
    __tablename__ = "utilizadores"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # NULL apenas para utilizadores globais, como o SuperAdmin.
    escola_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "escolas.id",
            ondelete="RESTRICT"
        ),
        nullable=True,
        index=True
    )

    perfil_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "perfis.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    nome = db.Column(
        db.String(100),
        nullable=False
    )

    apelido = db.Column(
        db.String(100),
        nullable=True
    )

    # O username será único em toda a plataforma.
    # Isto simplifica o login e evita selecionar escola.
    username = db.Column(
        db.String(80),
        nullable=False,
        unique=True,
        index=True
    )

    email = db.Column(
        db.String(150),
        nullable=True,
        unique=True,
        index=True
    )

    telefone = db.Column(
        db.String(30),
        nullable=True
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    foto = db.Column(
        db.String(255),
        nullable=True
    )

    estado = db.Column(
        db.String(20),
        nullable=False,
        default="ativo",
        index=True
    )

    tentativas_falhadas = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    bloqueado_ate = db.Column(
        db.DateTime,
        nullable=True
    )

    ultimo_login = db.Column(
        db.DateTime,
        nullable=True
    )

    ultimo_ip = db.Column(
        db.String(45),
        nullable=True
    )

    password_alterada_em = db.Column(
        db.DateTime,
        nullable=True
    )

    deve_alterar_password = db.Column(
        db.Boolean,
        nullable=False,
        default=True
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
            "utilizadores",
            lazy="dynamic"
        )
    )

    perfil = db.relationship(
        "Perfil",
        backref=db.backref(
            "utilizadores",
            lazy="dynamic"
        )
    )

    @property
    def nome_completo(self):
        partes = [
            self.nome,
            self.apelido
        ]

        return " ".join(
            parte.strip()
            for parte in partes
            if parte and parte.strip()
        )

    @property
    def e_superadmin(self):
        """
        Um SuperAdmin possui perfil global, administrativo
        e não está associado a uma escola.
        """

        return bool(
            self.perfil
            and self.perfil.e_global
            and self.perfil.e_admin
            and self.escola_id is None
        )

    @property
    def e_utilizador_escolar(self):
        return bool(
            self.escola_id is not None
            and self.perfil
            and not self.perfil.e_global
        )

    @property
    def is_active(self):
        return (
            self.estado == "ativo"
            and not self.esta_bloqueado()
        )

    def definir_password(
        self,
        password,
        exigir_alteracao=False
    ):
        """
        Cria o hash seguro da palavra-passe.
        """

        if not password or len(password) < 8:
            raise ValueError(
                "A palavra-passe deve possuir pelo menos 8 caracteres."
            )

        self.password_hash = generate_password_hash(
            password
        )

        self.password_alterada_em = datetime.utcnow()

        self.deve_alterar_password = bool(
            exigir_alteracao
        )

    def verificar_password(self, password):
        if not password or not self.password_hash:
            return False

        return check_password_hash(
            self.password_hash,
            password
        )

    def esta_bloqueado(self):
        if self.bloqueado_ate is None:
            return False

        return self.bloqueado_ate > datetime.utcnow()

    def possui_permissao(self, codigo):
        if not self.perfil:
            return False

        return self.perfil.possui_permissao(
            codigo
        )

    def registar_login(self, ip=None):
        self.ultimo_login = datetime.utcnow()
        self.ultimo_ip = ip
        self.tentativas_falhadas = 0
        self.bloqueado_ate = None

    def validar_escopo(self):
        """
        Valida a consistência entre utilizador, perfil e escola.

        Esta função será chamada pelos serviços antes de guardar.
        """

        if not self.perfil:
            raise ValueError(
                "O utilizador deve possuir um perfil."
            )

        if self.perfil.e_global:

            if self.escola_id is not None:
                raise ValueError(
                    "Um utilizador global não pode pertencer "
                    "a uma escola."
                )

        else:

            if self.escola_id is None:
                raise ValueError(
                    "Um utilizador escolar deve pertencer "
                    "a uma escola."
                )

            if self.perfil.escola_id != self.escola_id:
                raise ValueError(
                    "O perfil e o utilizador devem pertencer "
                    "à mesma escola."
                )

        return True

    def __repr__(self):
        return (
            f"<Utilizador id={self.id} "
            f"username='{self.username}' "
            f"escola_id={self.escola_id}>"
        )


@login_manager.user_loader
def carregar_utilizador(utilizador_id):
    try:
        return db.session.get(
            Utilizador,
            int(utilizador_id)
        )

    except (TypeError, ValueError):
        return None