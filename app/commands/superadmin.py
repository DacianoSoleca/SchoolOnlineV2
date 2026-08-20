import re

import click
from flask.cli import with_appcontext
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Perfil, Utilizador
from app.services import AuditoriaService


CODIGO_PERFIL_SUPERADMIN = "SUPERADMIN"


def normalizar_texto(valor):
    if valor is None:
        return None

    valor = str(valor).strip()

    return valor or None


def normalizar_username(valor):
    valor = normalizar_texto(valor)

    if valor is None:
        return None

    return valor.lower()


def normalizar_email(valor):
    valor = normalizar_texto(valor)

    if valor is None:
        return None

    return valor.lower()


def validar_email(email):
    if email is None:
        return True

    padrao = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    return bool(
        re.match(
            padrao,
            email
        )
    )


def validar_username(username):
    if not username:
        return False

    if len(username) < 4:
        return False

    return bool(
        re.match(
            r"^[a-z0-9._-]+$",
            username
        )
    )


def criar_superadmin(
    *,
    nome,
    apelido,
    username,
    email,
    telefone,
    password,
):
    """
    Cria o perfil global SUPERADMIN e o primeiro utilizador SuperAdmin.

    A operação é transacional.
    """

    nome = normalizar_texto(nome)
    apelido = normalizar_texto(apelido)
    username = normalizar_username(username)
    email = normalizar_email(email)
    telefone = normalizar_texto(telefone)

    if not nome:
        return {
            "sucesso": False,
            "mensagem": "Informe o nome do SuperAdmin."
        }

    if not validar_username(username):
        return {
            "sucesso": False,
            "mensagem": (
                "O username deve possuir pelo menos 4 caracteres "
                "e conter apenas letras minúsculas, números, ponto, "
                "hífen ou sublinhado."
            )
        }

    if not validar_email(email):
        return {
            "sucesso": False,
            "mensagem": "O e-mail informado é inválido."
        }

    if not password or len(password) < 8:
        return {
            "sucesso": False,
            "mensagem": (
                "A palavra-passe deve possuir pelo menos 8 caracteres."
            )
        }

    try:
        perfil_superadmin = db.session.execute(
            db.select(Perfil).where(
                Perfil.escola_id.is_(None),
                Perfil.codigo == CODIGO_PERFIL_SUPERADMIN,
                Perfil.e_global.is_(True),
            )
        ).scalar_one_or_none()

        if perfil_superadmin is None:
            perfil_superadmin = Perfil(
                escola_id=None,
                codigo=CODIGO_PERFIL_SUPERADMIN,
                nome="SuperAdministrador",
                descricao=(
                    "Perfil global responsável pela administração "
                    "da plataforma e criação das escolas."
                ),
                cor="#dc3545",
                icone="fa-user-shield",
                e_global=True,
                e_sistema=True,
                e_admin=True,
                estado="ativo",
            )

            db.session.add(perfil_superadmin)
            db.session.flush()

        elif perfil_superadmin.estado != "ativo":
            return {
                "sucesso": False,
                "mensagem": (
                    "O perfil global SuperAdmin existe, mas encontra-se "
                    "inativo."
                )
            }

        username_existente = db.session.execute(
            db.select(Utilizador.id).where(
                func.lower(Utilizador.username)
                == username.lower()
            )
        ).scalar_one_or_none()

        if username_existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um utilizador com este username."
                )
            }

        if email:
            email_existente = db.session.execute(
                db.select(Utilizador.id).where(
                    func.lower(Utilizador.email)
                    == email.lower()
                )
            ).scalar_one_or_none()

            if email_existente is not None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Já existe um utilizador com este e-mail."
                    )
                }

        superadmin_existente = db.session.execute(
            db.select(Utilizador.id)
            .join(
                Perfil,
                Perfil.id == Utilizador.perfil_id
            )
            .where(
                Utilizador.escola_id.is_(None),
                Perfil.codigo == CODIGO_PERFIL_SUPERADMIN,
                Perfil.e_global.is_(True),
                Utilizador.estado == "ativo",
            )
        ).scalar_one_or_none()

        if superadmin_existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Já existe um SuperAdmin global ativo. "
                    "Utilize o processo administrativo de gestão "
                    "de SuperAdmins para criar outro."
                )
            }

        superadmin = Utilizador(
            escola_id=None,
            perfil_id=perfil_superadmin.id,
            nome=nome,
            apelido=apelido,
            username=username,
            email=email,
            telefone=telefone,
            estado="ativo",
        )

        superadmin.definir_password(
            password,
            exigir_alteracao=True
        )

        db.session.add(superadmin)
        db.session.flush()

        superadmin.validar_escopo()

        AuditoriaService.registar(
            utilizador=superadmin,
            escola_id=None,
            acao="CRIAR_SUPERADMIN",
            modulo="PLATAFORMA",
            entidade="Utilizador",
            entidade_id=superadmin.id,
            descricao=(
                f"SuperAdmin global '{superadmin.nome_completo}' criado."
            ),
            dados_novos={
                "id": superadmin.id,
                "username": superadmin.username,
                "email": superadmin.email,
                "perfil_id": perfil_superadmin.id,
                "perfil_codigo": perfil_superadmin.codigo,
            },
            sucesso=True,
            metodo_http="CLI",
            rota="flask criar-superadmin",
        )

        db.session.commit()

        return {
            "sucesso": True,
            "mensagem": "SuperAdmin global criado com sucesso.",
            "superadmin_id": superadmin.id,
            "perfil_id": perfil_superadmin.id,
            "username": superadmin.username,
        }

    except IntegrityError:
        db.session.rollback()

        return {
            "sucesso": False,
            "mensagem": (
                "Não foi possível criar o SuperAdmin devido a "
                "dados duplicados ou inconsistentes."
            )
        }

    except ValueError as erro:
        db.session.rollback()

        return {
            "sucesso": False,
            "mensagem": str(erro)
        }

    except SQLAlchemyError:
        db.session.rollback()

        return {
            "sucesso": False,
            "mensagem": (
                "Ocorreu um erro de base de dados ao criar "
                "o SuperAdmin."
            )
        }

    except Exception:
        db.session.rollback()

        return {
            "sucesso": False,
            "mensagem": (
                "Ocorreu um erro inesperado ao criar o SuperAdmin."
            )
        }


@click.command("criar-superadmin")
@click.option(
    "--nome",
    prompt="Nome",
    help="Nome do SuperAdmin."
)
@click.option(
    "--apelido",
    prompt="Apelido",
    default="",
    show_default=False,
    help="Apelido do SuperAdmin."
)
@click.option(
    "--username",
    prompt="Username",
    help="Username global do SuperAdmin."
)
@click.option(
    "--email",
    prompt="E-mail",
    default="",
    show_default=False,
    help="E-mail do SuperAdmin."
)
@click.option(
    "--telefone",
    prompt="Telefone",
    default="",
    show_default=False,
    help="Telefone do SuperAdmin."
)
@click.password_option(
    "--password",
    prompt="Palavra-passe",
    confirmation_prompt=True,
    help="Palavra-passe inicial do SuperAdmin."
)
@with_appcontext
def criar_superadmin_command(
    nome,
    apelido,
    username,
    email,
    telefone,
    password,
):
    """
    Cria o primeiro SuperAdmin global da plataforma.
    """

    resultado = criar_superadmin(
        nome=nome,
        apelido=apelido,
        username=username,
        email=email,
        telefone=telefone,
        password=password,
    )

    if resultado["sucesso"]:
        click.secho(
            resultado["mensagem"],
            fg="green",
            bold=True
        )

        click.echo(
            f"ID: {resultado['superadmin_id']}"
        )

        click.echo(
            f"Username: {resultado['username']}"
        )

        click.secho(
            (
                "O utilizador deverá alterar a palavra-passe "
                "no primeiro acesso."
            ),
            fg="yellow"
        )

        return

    raise click.ClickException(
        resultado["mensagem"]
    )


def registrar_comandos_superadmin(app):
    """
    Regista os comandos relacionados com o SuperAdmin.
    """

    app.cli.add_command(
        criar_superadmin_command
    )