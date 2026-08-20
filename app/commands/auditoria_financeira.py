import click

from app.extensions import db
from app.models import Escola
from app.services.auditoria_integridade_financeira_service import (
    AuditoriaIntegridadeFinanceiraService,
)


def registrar_comandos_auditoria_financeira(app):

    @app.cli.command("financeiro-auditar")
    @click.option(
        "--escola-id",
        type=int,
        default=None,
        help="Audita apenas uma escola. Sem esta opção, audita todas.",
    )
    def financeiro_auditar(escola_id):
        if escola_id:
            escolas_ids = [escola_id]
        else:
            escolas_ids = list(
                db.session.execute(
                    db.select(Escola.id).where(
                        Escola.estado == "ativo"
                    )
                ).scalars().all()
            )

        falhas = 0

        for atual_id in escolas_ids:
            resultado = (
                AuditoriaIntegridadeFinanceiraService
                .auditar_escola(
                    escola_id=atual_id
                )
            )

            click.echo("")
            click.echo("=" * 64)
            click.echo(f"ESCOLA {atual_id}")
            click.echo("=" * 64)

            click.echo(
                f"Cobrancas: {resultado['total_cobrancas']}"
            )
            click.echo(
                f"Parcelas: {resultado['total_parcelas']}"
            )
            click.echo(
                f"Pagamentos: {resultado['total_pagamentos']}"
            )
            click.echo(
                "Notificacoes pendentes: "
                f"{resultado['notificacoes_pendentes']}"
            )
            click.echo(
                f"Problemas: {resultado['total_problemas']}"
            )
            click.echo(
                f"Criticos: {resultado['criticos']}"
            )
            click.echo(
                f"Altos: {resultado['altos']}"
            )

            if resultado["integro"]:
                click.echo(
                    "[OK] Integridade financeira validada."
                )
                continue

            falhas += 1

            click.echo(
                "[ATENCAO] Foram encontradas inconsistencias:"
            )

            for problema in resultado["problemas"]:
                click.echo(
                    (
                        f"- [{problema['nivel'].upper()}] "
                        f"{problema['codigo']} | "
                        f"{problema['titulo']} | "
                        f"ref={problema['referencia']} | "
                        f"{problema['detalhe']}"
                    )
                )

        click.echo("")

        if falhas == 0:
            click.echo("AUDITORIA FINAL: APROVADA")
        else:
            click.echo(
                "AUDITORIA FINAL: "
                f"{falhas} escola(s) com inconsistencias."
            )
