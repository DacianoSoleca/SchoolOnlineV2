from app.extensions import db
from app.models import Escola

from app.services.motor_regularidade_financeira import (
    MotorRegularidadeFinanceira,
)
from app.services.entrega_notificacao_financeira_service import (
    EntregaNotificacaoFinanceiraService,
)


class RotinaFinanceiraDiariaService:

    @staticmethod
    def executar_escola(*, escola_id, utilizador=None):
        regularidade = MotorRegularidadeFinanceira.processar_escola(
            escola_id=escola_id,
            utilizador=utilizador,
            commit=True,
        )

        if not regularidade["sucesso"]:
            return {
                "sucesso": False,
                "escola_id": escola_id,
                "regularidade": regularidade,
                "entrega": None,
            }

        entrega = (
            EntregaNotificacaoFinanceiraService
            .entregar_pendentes(
                escola_id=escola_id,
                commit=True,
            )
        )

        return {
            "sucesso": entrega["sucesso"],
            "escola_id": escola_id,
            "regularidade": regularidade,
            "entrega": entrega,
        }

    @staticmethod
    def executar_todas():
        escolas = (
            db.session.execute(
                db.select(Escola).where(
                    Escola.estado == "ativo"
                )
            )
            .scalars()
            .all()
        )

        return [
            RotinaFinanceiraDiariaService.executar_escola(
                escola_id=escola.id,
                utilizador=None,
            )
            for escola in escolas
        ]
