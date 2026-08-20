import click
from flask.cli import with_appcontext

from app.extensions import db
from app.models import Escola
from app.services.mensagem_grupo_service import MensagemGrupoService


def registrar_comandos_grupos_mensagens(app):
    @app.cli.command("mensagens-grupos-sincronizar")
    @click.option("--escola-id", type=int, default=None)
    @with_appcontext
    def sincronizar(escola_id):
        if escola_id is not None:
            escolas_ids = [escola_id]
        else:
            escolas_ids = db.session.execute(
                db.select(Escola.id).order_by(Escola.id.asc())
            ).scalars().all()

        total_ok = 0
        total_falhas = 0

        for atual in escolas_ids:
            resultado = MensagemGrupoService.sincronizar_grupos_turmas(
                escola_id=atual,
                commit=True,
            )

            if resultado.get("sucesso"):
                total_ok += 1
                click.echo(
                    f"[OK] Escola {atual}: "
                    f"grupos={resultado['grupos_criados']}, "
                    f"membros+={resultado['membros_adicionados']}, "
                    f"membros-={resultado['membros_desativados']}"
                )
            else:
                total_falhas += 1
                click.echo(f"[ERRO] Escola {atual}: {resultado.get('mensagem')}")

        click.echo(f"Sucesso: {total_ok}")
        click.echo(f"Falhas: {total_falhas}")
