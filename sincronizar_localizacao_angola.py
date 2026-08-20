from app import create_app
from app.services.localizacao_sync_service import (
    LocalizacaoSyncService,
)


app = create_app()


with app.app_context():

    resultado = (
        LocalizacaoSyncService.sincronizar()
    )

    print()
    print("=" * 60)
    print("SINCRONIZACAO TERRITORIAL DE ANGOLA")
    print("=" * 60)

    print(
        "Sucesso:",
        resultado.get(
            "sucesso"
        ),
    )

    print(
        "Mensagem:",
        resultado.get(
            "mensagem"
        ),
    )

    print(
        "Provincias:",
        resultado.get(
            "provincias"
        ),
    )

    print(
        "Municipios:",
        resultado.get(
            "municipios"
        ),
    )

    if resultado.get(
        "sucesso"
    ):

        print(
            "Provincias criadas:",
            resultado.get(
                "provincias_criadas"
            ),
        )

        print(
            "Provincias atualizadas:",
            resultado.get(
                "provincias_atualizadas"
            ),
        )

        print(
            "Municipios criados:",
            resultado.get(
                "municipios_criados"
            ),
        )

        print(
            "Municipios atualizados:",
            resultado.get(
                "municipios_atualizados"
            ),
        )

    else:

        if resultado.get(
            "provincias_faltando"
        ):

            print(
                "Provincias faltando:",
                resultado[
                    "provincias_faltando"
                ],
            )

        if resultado.get(
            "erro"
        ):

            print(
                "Erro tecnico:",
                resultado["erro"],
            )

    print("=" * 60)
    print()