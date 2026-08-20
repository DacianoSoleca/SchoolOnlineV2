from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    AdesaoPlataforma,
    AssinaturaEscola,
    LicencaEscola,
    PagamentoPlataforma,
)


class FinanceiroPlataformaService:
    """
    Serviço de consultas do financeiro da plataforma.

    As operações financeiras de escrita continuam concentradas
    no PagamentoPlataformaService e no AssinaturaService.
    """

    @staticmethod
    def obter_dashboard():
        try:
            total_pagamentos = db.session.scalar(
                db.select(
                    func.count(PagamentoPlataforma.id)
                )
            ) or 0

            pagamentos_pendentes = db.session.scalar(
                db.select(
                    func.count(PagamentoPlataforma.id)
                ).where(
                    PagamentoPlataforma.estado == "pendente"
                )
            ) or 0

            pagamentos_confirmados = db.session.scalar(
                db.select(
                    func.count(PagamentoPlataforma.id)
                ).where(
                    PagamentoPlataforma.estado == "confirmado"
                )
            ) or 0

            pagamentos_rejeitados = db.session.scalar(
                db.select(
                    func.count(PagamentoPlataforma.id)
                ).where(
                    PagamentoPlataforma.estado == "rejeitado"
                )
            ) or 0

            adesoes_aguardando_pagamento = db.session.scalar(
                db.select(
                    func.count(AdesaoPlataforma.id)
                ).where(
                    AdesaoPlataforma.estado
                    == "aguardando_pagamento"
                )
            ) or 0

            adesoes_pagas = db.session.scalar(
                db.select(
                    func.count(AdesaoPlataforma.id)
                ).where(
                    AdesaoPlataforma.estado == "pago"
                )
            ) or 0

            assinaturas_ativas = db.session.scalar(
                db.select(
                    func.count(AssinaturaEscola.id)
                ).where(
                    AssinaturaEscola.estado == "ativa"
                )
            ) or 0

            licencas_ativas = db.session.scalar(
                db.select(
                    func.count(LicencaEscola.id)
                ).where(
                    LicencaEscola.estado == "ativa"
                )
            ) or 0

            total_recebido = db.session.scalar(
                db.select(
                    func.coalesce(
                        func.sum(PagamentoPlataforma.valor),
                        0
                    )
                ).where(
                    PagamentoPlataforma.estado == "confirmado"
                )
            ) or 0

            pagamentos_recentes = db.session.execute(
                db.select(PagamentoPlataforma)
                .order_by(
                    PagamentoPlataforma.criado_em.desc()
                )
                .limit(10)
            ).scalars().all()

            return {
                "sucesso": True,
                "total_pagamentos": total_pagamentos,
                "pagamentos_pendentes": pagamentos_pendentes,
                "pagamentos_confirmados": pagamentos_confirmados,
                "pagamentos_rejeitados": pagamentos_rejeitados,
                "adesoes_aguardando_pagamento": (
                    adesoes_aguardando_pagamento
                ),
                "adesoes_pagas": adesoes_pagas,
                "assinaturas_ativas": assinaturas_ativas,
                "licencas_ativas": licencas_ativas,
                "total_recebido": total_recebido,
                "pagamentos_recentes": pagamentos_recentes,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar o dashboard financeiro."
                ),
                "total_pagamentos": 0,
                "pagamentos_pendentes": 0,
                "pagamentos_confirmados": 0,
                "pagamentos_rejeitados": 0,
                "adesoes_aguardando_pagamento": 0,
                "adesoes_pagas": 0,
                "assinaturas_ativas": 0,
                "licencas_ativas": 0,
                "total_recebido": 0,
                "pagamentos_recentes": [],
            }

    @staticmethod
    def listar_pagamentos(
        *,
        pesquisa=None,
        estado=None,
    ):
        try:
            consulta = db.select(
                PagamentoPlataforma
            )

            pesquisa = (
                str(pesquisa).strip()
                if pesquisa
                else None
            )

            estado = (
                str(estado).strip().lower()
                if estado
                else None
            )

            if pesquisa:
                termo = f"%{pesquisa}%"

                consulta = (
                    consulta
                    .join(
                        AdesaoPlataforma,
                        AdesaoPlataforma.id
                        == PagamentoPlataforma.adesao_id
                    )
                    .where(
                        db.or_(
                            PagamentoPlataforma.referencia.ilike(
                                termo
                            ),
                            PagamentoPlataforma.referencia_externa.ilike(
                                termo
                            ),
                            AdesaoPlataforma.nome_escola.ilike(
                                termo
                            ),
                            AdesaoPlataforma.codigo_proposto.ilike(
                                termo
                            ),
                        )
                    )
                )

            if estado:
                consulta = consulta.where(
                    PagamentoPlataforma.estado == estado
                )

            consulta = consulta.order_by(
                PagamentoPlataforma.criado_em.desc()
            )

            pagamentos = db.session.execute(
                consulta
            ).scalars().unique().all()

            return {
                "sucesso": True,
                "pagamentos": pagamentos,
                "total": len(pagamentos),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível carregar os pagamentos."
                ),
                "pagamentos": [],
                "total": 0,
            }

    @staticmethod
    def obter_pagamento(pagamento_id):
        return db.session.get(
            PagamentoPlataforma,
            pagamento_id
        )

    @staticmethod
    def obter_adesao(adesao_id):
        return db.session.get(
            AdesaoPlataforma,
            adesao_id
        )