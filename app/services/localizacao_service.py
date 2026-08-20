from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    Municipio,
    Provincia,
)


class LocalizacaoService:
    """
    Serviço central do catálogo geográfico.

    Futuramente poderá ser expandido para:
    - comunas;
    - distritos;
    - outros países.
    """

    @staticmethod
    def listar_provincias_ativas():

        try:

            provincias = db.session.execute(
                db.select(Provincia)
                .where(
                    Provincia.estado == "ativo"
                )
                .order_by(
                    Provincia.ordem.asc(),
                    Provincia.nome.asc(),
                )
            ).scalars().all()

            return {
                "sucesso": True,
                "provincias": provincias,
            }

        except SQLAlchemyError as erro:

            current_app.logger.exception(
                "Erro ao listar províncias: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar "
                    "as províncias."
                ),
                "provincias": [],
            }

    @staticmethod
    def listar_municipios_provincia(
        provincia_id,
    ):

        try:

            municipios = db.session.execute(
                db.select(Municipio)
                .where(
                    Municipio.provincia_id
                    == provincia_id,
                    Municipio.estado == "ativo",
                )
                .order_by(
                    Municipio.ordem.asc(),
                    Municipio.nome.asc(),
                )
            ).scalars().all()

            return {
                "sucesso": True,
                "municipios": municipios,
            }

        except SQLAlchemyError as erro:

            current_app.logger.exception(
                (
                    "Erro ao listar municípios "
                    "da província %s: %s"
                ),
                provincia_id,
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar "
                    "os municípios."
                ),
                "municipios": [],
            }

    @staticmethod
    def validar_localizacao(
        *,
        provincia_id,
        municipio_id,
    ):

        try:

            provincia = db.session.get(
                Provincia,
                provincia_id,
            )

            if (
                provincia is None
                or provincia.estado != "ativo"
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Selecione uma província válida."
                    ),
                }

            municipio = db.session.get(
                Municipio,
                municipio_id,
            )

            if (
                municipio is None
                or municipio.estado != "ativo"
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Selecione um município válido."
                    ),
                }

            if (
                municipio.provincia_id
                != provincia.id
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O município selecionado não "
                        "pertence à província indicada."
                    ),
                }

            return {
                "sucesso": True,
                "provincia": provincia,
                "municipio": municipio,
            }

        except SQLAlchemyError as erro:

            current_app.logger.exception(
                (
                    "Erro ao validar localização: %s"
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível validar "
                    "a localização."
                ),
            }