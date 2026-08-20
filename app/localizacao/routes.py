from flask import jsonify
from flask_login import login_required

from app.localizacao import localizacao_bp
from app.services import LocalizacaoService


@localizacao_bp.route(
    "/provincias",
    methods=["GET"],
)
@login_required
def listar_provincias():

    resultado = (
        LocalizacaoService
        .listar_provincias_ativas()
    )

    if not resultado[
        "sucesso"
    ]:

        return jsonify(
            {
                "sucesso": False,
                "mensagem": (
                    resultado["mensagem"]
                ),
                "dados": [],
            }
        ), 500

    dados = [
        {
            "id": provincia.id,
            "codigo": provincia.codigo,
            "nome": provincia.nome,
        }
        for provincia
        in resultado["provincias"]
    ]

    return jsonify(
        {
            "sucesso": True,
            "dados": dados,
        }
    )


@localizacao_bp.route(
    "/provincias/<int:provincia_id>/municipios",
    methods=["GET"],
)
@login_required
def listar_municipios(
    provincia_id,
):

    resultado = (
        LocalizacaoService
        .listar_municipios_provincia(
            provincia_id
        )
    )

    if not resultado[
        "sucesso"
    ]:

        return jsonify(
            {
                "sucesso": False,
                "mensagem": (
                    resultado["mensagem"]
                ),
                "dados": [],
            }
        ), 500

    dados = [
        {
            "id": municipio.id,
            "codigo": municipio.codigo,
            "nome": municipio.nome,
        }
        for municipio
        in resultado["municipios"]
    ]

    return jsonify(
        {
            "sucesso": True,
            "dados": dados,
        }
    )