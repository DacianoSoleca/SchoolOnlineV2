from datetime import date, datetime, timedelta
from decimal import Decimal

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    AssinaturaEscola,
    HistoricoLicenca,
    LicencaEscola,
    RecursoPlano,
)


class LicencaService:
    """
    Motor central de licenciamento da plataforma.

    Responsabilidades:
    - criar licenças a partir de assinaturas;
    - criar snapshot imutável dos recursos contratados;
    - validar acesso de utilizadores escolares;
    - atualizar automaticamente o estado da licença;
    - consultar recursos e limites contratados;
    - bloquear escolas com licença suspensa ou cancelada.
    """

    ESTADOS_COM_ACESSO = {
        "ativa",
        "carencia",
    }

    # =========================================================
    # NORMALIZAÇÃO JSON
    # =========================================================

    @staticmethod
    def normalizar_para_json(valor):
        """
        Converte valores Python/SQLAlchemy para tipos
        seguramente serializáveis em JSON.

        Resolve especialmente:
        - Decimal
        - datetime
        - date
        - dicts aninhados
        - listas/tuplas/sets
        """

        if valor is None:
            return None

        if isinstance(valor, bool):
            return valor

        if isinstance(valor, Decimal):
            return float(valor)

        if isinstance(valor, datetime):
            return valor.isoformat()

        if isinstance(valor, date):
            return valor.isoformat()

        if isinstance(valor, dict):
            return {
                str(chave): LicencaService.normalizar_para_json(
                    item
                )
                for chave, item in valor.items()
            }

        if isinstance(valor, (list, tuple, set)):
            return [
                LicencaService.normalizar_para_json(
                    item
                )
                for item in valor
            ]

        if isinstance(
            valor,
            (
                str,
                int,
                float,
            ),
        ):
            return valor

        return str(valor)

    # =========================================================
    # SNAPSHOT DE RECURSOS
    # =========================================================

    @staticmethod
    def construir_snapshot_recursos(plano):
        """
        Cria uma cópia completa e imutável dos recursos
        contratados pelo plano.

        Alterações futuras no plano não modificam
        licenças anteriormente emitidas.

        Todo o conteúdo retornado por este método é
        obrigatoriamente compatível com JSON.
        """

        recursos = {
            "LIMITE_ALUNOS": {
                "nome": "Limite de alunos",
                "valor": LicencaService.normalizar_para_json(
                    plano.limite_alunos
                ),
                "tipo_valor": "inteiro",
                "tipo_controle": "quantidade_atual",
                "periodicidade": "assinatura",
                "unidade": "alunos",
                "permite_excedente": False,
                "valor_excedente": None,
            },
        }

        registos = db.session.execute(
            db.select(RecursoPlano)
            .where(
                RecursoPlano.plano_id == plano.id,
                RecursoPlano.estado == "ativo",
            )
            .order_by(
                RecursoPlano.codigo.asc()
            )
        ).scalars().all()

        for recurso in registos:

            valor_recurso = recurso.obter_valor()

            recursos[recurso.codigo] = {
                "nome": recurso.nome,
                "valor": (
                    LicencaService.normalizar_para_json(
                        valor_recurso
                    )
                ),
                "tipo_valor": recurso.tipo_valor,
                "tipo_controle": recurso.tipo_controle,
                "periodicidade": recurso.periodicidade,
                "unidade": recurso.unidade,
                "permite_excedente": bool(
                    recurso.permite_excedente
                ),
                "valor_excedente": (
                    LicencaService.normalizar_para_json(
                        recurso.valor_excedente
                    )
                    if recurso.valor_excedente is not None
                    else None
                ),
            }

        return LicencaService.normalizar_para_json(
            recursos
        )

    # =========================================================
    # CONSULTA DE LICENÇA
    # =========================================================

    @staticmethod
    def obter_licenca_atual(escola_id):
        """
        Obtém a licença mais recente não cancelada
        da escola.
        """

        if not escola_id:
            return None

        return db.session.execute(
            db.select(LicencaEscola)
            .where(
                LicencaEscola.escola_id == escola_id,
                LicencaEscola.estado != "cancelada",
            )
            .order_by(
                LicencaEscola.data_fim.desc(),
                LicencaEscola.id.desc(),
            )
            .limit(1)
        ).scalar_one_or_none()

    # =========================================================
    # ESTADO DA LICENÇA
    # =========================================================

    @staticmethod
    def calcular_estado(licenca):
        """
        Calcula o estado real da licença com base
        nas datas e bloqueios administrativos.
        """

        agora = datetime.utcnow()

        if licenca.cancelada_em is not None:
            return "cancelada"

        if licenca.suspensa_em is not None:
            return "suspensa"

        if agora < licenca.data_inicio:
            return "pendente"

        if (
            licenca.data_inicio
            <= agora
            < licenca.data_fim
        ):
            return "ativa"

        if (
            licenca.data_fim
            <= agora
            < licenca.carencia_ate
        ):
            return "carencia"

        return "suspensa"

    @staticmethod
    def atualizar_estado_automatico(
        licenca,
        utilizador_id=None,
    ):
        """
        Atualiza o estado da licença quando as datas
        determinam uma mudança automática.

        Não executa commit.
        """

        estado_anterior = licenca.estado

        estado_novo = (
            LicencaService.calcular_estado(
                licenca
            )
        )

        if estado_anterior == estado_novo:
            return False

        licenca.estado = estado_novo

        if estado_novo == "suspensa":
            licenca.motivo_bloqueio = (
                "Licença expirada e período de "
                "carência terminado."
            )

        historico = HistoricoLicenca(
            licenca_id=licenca.id,
            escola_id=licenca.escola_id,
            utilizador_id=utilizador_id,
            acao="ATUALIZAR_ESTADO_AUTOMATICO",
            estado_anterior=estado_anterior,
            estado_novo=estado_novo,
            motivo=licenca.motivo_bloqueio,
        )

        db.session.add(historico)

        return True

    # =========================================================
    # ACESSO
    # =========================================================

    @staticmethod
    def validar_acesso_utilizador(utilizador):
        """
        Verifica se o utilizador pode aceder ao sistema.

        O SuperAdmin global não depende de licença escolar.
        """

        if utilizador is None:
            return {
                "permitido": False,
                "estado": "sem_utilizador",
                "mensagem": "Utilizador inválido.",
                "licenca": None,
            }

        if utilizador.e_superadmin:
            return {
                "permitido": True,
                "estado": "superadmin",
                "mensagem": None,
                "licenca": None,
            }

        if not utilizador.escola_id:
            return {
                "permitido": False,
                "estado": "sem_escola",
                "mensagem": (
                    "O utilizador não está associado "
                    "a uma escola."
                ),
                "licenca": None,
            }

        try:

            licenca = (
                LicencaService.obter_licenca_atual(
                    utilizador.escola_id
                )
            )

            if licenca is None:
                return {
                    "permitido": False,
                    "estado": "sem_licenca",
                    "mensagem": (
                        "A escola não possui uma "
                        "licença válida."
                    ),
                    "licenca": None,
                }

            estado_alterado = (
                LicencaService
                .atualizar_estado_automatico(
                    licenca,
                    utilizador_id=utilizador.id,
                )
            )

            if estado_alterado:
                db.session.commit()

            permitido = (
                licenca.estado
                in LicencaService.ESTADOS_COM_ACESSO
            )

            if licenca.estado == "carencia":

                mensagem = (
                    "A licença encontra-se no período "
                    "de carência. "
                    f"Restam "
                    f"{licenca.dias_carencia_restantes} "
                    f"dia(s)."
                )

            elif licenca.estado == "suspensa":

                mensagem = (
                    licenca.motivo_bloqueio
                    or (
                        "A licença da escola "
                        "encontra-se suspensa."
                    )
                )

            elif licenca.estado == "cancelada":

                mensagem = (
                    "A licença da escola foi cancelada."
                )

            elif licenca.estado == "pendente":

                mensagem = (
                    "A licença da escola ainda não iniciou."
                )

            else:
                mensagem = None

            return {
                "permitido": permitido,
                "estado": licenca.estado,
                "mensagem": mensagem,
                "licenca": licenca,
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            current_app.logger.exception(
                "Erro ao validar licença da escola: %s",
                erro,
            )

            return {
                "permitido": False,
                "estado": "erro",
                "mensagem": (
                    "Não foi possível validar a "
                    "licença da escola."
                ),
                "licenca": None,
            }

    # =========================================================
    # RECURSOS
    # =========================================================

    @staticmethod
    def obter_recurso(
        escola_id,
        codigo,
        valor_padrao=None,
    ):
        """
        Obtém um recurso contratado na licença
        atual da escola.
        """

        licenca = (
            LicencaService.obter_licenca_atual(
                escola_id
            )
        )

        if licenca is None:
            return valor_padrao

        return licenca.obter_recurso(
            codigo,
            valor_padrao,
        )

    @staticmethod
    def recurso_ativo(
        escola_id,
        codigo,
    ):
        """
        Verifica se um recurso booleano está ativo.
        """

        return bool(
            LicencaService.obter_recurso(
                escola_id,
                codigo,
                False,
            )
        )

    # =========================================================
    # LIMITES
    # =========================================================

    @staticmethod
    def validar_limite(
        *,
        escola_id,
        codigo_recurso,
        quantidade_atual,
        incremento=1,
    ):
        """
        Verifica se uma operação ultrapassará
        o limite contratado.
        """

        limite = (
            LicencaService.obter_recurso(
                escola_id,
                codigo_recurso,
            )
        )

        if limite is None:
            return {
                "permitido": False,
                "mensagem": (
                    f"O recurso {codigo_recurso} "
                    "não está configurado na licença."
                ),
                "limite": None,
                "quantidade_atual": quantidade_atual,
            }

        try:

            limite = int(limite)

            quantidade_atual = int(
                quantidade_atual
            )

            incremento = int(
                incremento
            )

        except (
            TypeError,
            ValueError,
        ):

            return {
                "permitido": False,
                "mensagem": (
                    f"O limite do recurso "
                    f"{codigo_recurso} é inválido."
                ),
                "limite": limite,
                "quantidade_atual": quantidade_atual,
            }

        quantidade_futura = (
            quantidade_atual
            + incremento
        )

        permitido = (
            quantidade_futura
            <= limite
        )

        return {
            "permitido": permitido,
            "mensagem": (
                None
                if permitido
                else (
                    f"O plano permite no máximo "
                    f"{limite} registo(s) para o "
                    f"recurso {codigo_recurso}."
                )
            ),
            "limite": limite,
            "quantidade_atual": quantidade_atual,
            "quantidade_futura": quantidade_futura,
        }

    @staticmethod
    def validar_limite_alunos(
        *,
        escola_id,
        total_alunos_ativos,
        incremento=1,
    ):
        """
        Atalho específico para validar
        o limite de alunos.
        """

        return LicencaService.validar_limite(
            escola_id=escola_id,
            codigo_recurso="LIMITE_ALUNOS",
            quantidade_atual=total_alunos_ativos,
            incremento=incremento,
        )

    # =========================================================
    # CRIAÇÃO DA LICENÇA
    # =========================================================

    @staticmethod
    def criar_licenca_da_assinatura(
        *,
        assinatura,
        utilizador_id=None,
    ):
        """
        Cria uma licença a partir de uma assinatura paga.

        IMPORTANTE:
        este método NÃO executa commit.

        O commit pertence ao serviço responsável
        pela ativação completa da escola.
        """

        if not isinstance(
            assinatura,
            AssinaturaEscola,
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Assinatura inválida."
                ),
            }

        if assinatura.pagamento is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "A assinatura não possui "
                    "pagamento associado."
                ),
            }

        if (
            assinatura.pagamento.estado
            != "confirmado"
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O pagamento da assinatura "
                    "ainda não foi confirmado."
                ),
            }

        if not assinatura.plano.esta_ativo:
            return {
                "sucesso": False,
                "mensagem": (
                    "O plano contratado "
                    "encontra-se inativo."
                ),
            }

        licenca_existente = db.session.execute(
            db.select(
                LicencaEscola.id
            ).where(
                LicencaEscola.assinatura_id
                == assinatura.id
            )
        ).scalar_one_or_none()

        if licenca_existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Esta assinatura já possui "
                    "uma licença."
                ),
            }

        try:

            # ---------------------------------------------
            # SNAPSHOT IMUTÁVEL DO PLANO
            # ---------------------------------------------

            recursos = (
                LicencaService
                .construir_snapshot_recursos(
                    assinatura.plano
                )
            )

            # Segunda proteção antes de enviar ao JSON.
            recursos = (
                LicencaService
                .normalizar_para_json(
                    recursos
                )
            )

            # ---------------------------------------------
            # DATAS
            # ---------------------------------------------

            carencia_dias = (
                assinatura.plano.carencia_dias
                or 0
            )

            carencia_ate = (
                assinatura.data_fim
                + timedelta(
                    days=int(
                        carencia_dias
                    )
                )
            )

            # ---------------------------------------------
            # LICENÇA
            # ---------------------------------------------

            licenca = LicencaEscola(
                escola_id=assinatura.escola_id,
                plano_id=assinatura.plano_id,
                assinatura_id=assinatura.id,
                pagamento_id=(
                    assinatura.pagamento_id
                ),
                data_inicio=(
                    assinatura.data_inicio
                ),
                data_fim=assinatura.data_fim,
                carencia_ate=carencia_ate,
                limite_alunos=(
                    assinatura.limite_alunos
                ),
                recursos_snapshot=recursos,
                estado="pendente",
            )

            db.session.add(
                licenca
            )

            # É aqui que os campos JSON são efetivamente
            # serializados pelo SQLAlchemy/MySQL.
            db.session.flush()

            # ---------------------------------------------
            # ESTADO REAL
            # ---------------------------------------------

            licenca.estado = (
                LicencaService.calcular_estado(
                    licenca
                )
            )

            # ---------------------------------------------
            # HISTÓRICO
            # ---------------------------------------------

            dados_historico = {
                "plano_id": licenca.plano_id,
                "assinatura_id": (
                    licenca.assinatura_id
                ),
                "pagamento_id": (
                    licenca.pagamento_id
                ),
                "data_inicio": (
                    licenca.data_inicio
                    .isoformat()
                ),
                "data_fim": (
                    licenca.data_fim
                    .isoformat()
                ),
                "carencia_ate": (
                    licenca.carencia_ate
                    .isoformat()
                ),
                "limite_alunos": (
                    licenca.limite_alunos
                ),
                "recursos": recursos,
            }

            dados_historico = (
                LicencaService
                .normalizar_para_json(
                    dados_historico
                )
            )

            historico = HistoricoLicenca(
                licenca_id=licenca.id,
                escola_id=licenca.escola_id,
                utilizador_id=utilizador_id,
                acao="CRIAR_LICENCA",
                estado_anterior=None,
                estado_novo=licenca.estado,
                motivo=(
                    "Licença criada a partir de "
                    "uma assinatura paga."
                ),
                dados_novos=dados_historico,
            )

            db.session.add(
                historico
            )

            # Validamos também o histórico dentro
            # da mesma transação.
            db.session.flush()

            return {
                "sucesso": True,
                "mensagem": (
                    "Licença criada com sucesso."
                ),
                "licenca": licenca,
            }

        except SQLAlchemyError as erro:

            db.session.rollback()

            # Agora qualquer erro real ficará
            # visível no terminal.
            current_app.logger.exception(
                (
                    "Erro ao criar licença da "
                    "assinatura %s: %s"
                ),
                getattr(
                    assinatura,
                    "id",
                    None,
                ),
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar a "
                    "licença da escola."
                ),
            }