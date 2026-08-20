import click

from app.services.rotina_financeira_diaria_service import (
    RotinaFinanceiraDiariaService,
)


def registrar_comandos_regularidade(app):

    @app.cli.command("regularidade-financeira-processar")
    def regularidade_financeira_processar():
        resultados = (
            RotinaFinanceiraDiariaService
            .executar_todas()
        )

        total = len(resultados)
        sucesso = sum(
            1 for item in resultados
            if item["sucesso"]
        )
        falhas = total - sucesso

        click.echo(f"Escolas processadas: {total}")
        click.echo(f"Sucesso: {sucesso}")
        click.echo(f"Falhas: {falhas}")

        for item in resultados:
            escola_id = item["escola_id"]

            if item["sucesso"]:
                regularidade = item["regularidade"]
                entrega = item["entrega"]

                click.echo(
                    f"[OK] Escola {escola_id}: "
                    f"multas={regularidade.get('multas', 0)}, "
                    f"fila={regularidade.get('notificacoes', 0)}, "
                    f"portal={entrega.get('entregues', 0)}"
                )
            else:
                click.echo(f"[ERRO] Escola {escola_id}")
