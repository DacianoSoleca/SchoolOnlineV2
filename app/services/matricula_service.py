from datetime import date

from flask import current_app
from sqlalchemy import func, or_
from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    Aluno,
    AlunoServico,
    AnoLetivo,
    Classe,
    Matricula,
    Turma,
)

from app.services.motor_financeiro_escolar import (
    MotorFinanceiroEscolar,
)

from app.services.acesso_aluno_service import (
    AcessoAlunoService,
)


class MatriculaService:
    """
    Motor operacional de matrículas.

    Responsabilidades:
    - listar e pesquisar matrículas;
    - validar aluno, ano letivo, classe e turma;
    - criar matrícula;
    - editar matrícula;
    - cancelar;
    - concluir;
    - reativar quando aplicável;
    - manter histórico académico por ano letivo.

    A matrícula não gera cobrança diretamente.
    A integração financeira deve ser feita por um
    motor financeiro próprio depois da matrícula.
    """

    ESTADO_ATIVA = "ativa"
    ESTADO_CANCELADA = "cancelada"
    ESTADO_CONCLUIDA = "concluida"

    TIPOS = {
        "matricula",
        "confirmacao",
        "transferencia",
        "reingresso",
    }

    @staticmethod
    def _texto(valor):
        if valor is None:
            return ""
        return str(valor).strip()

    @staticmethod
    def _inteiro(valor):
        if valor in {None, ""}:
            return None
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _data(valor):
        if valor in {None, ""}:
            return None
        if isinstance(valor, date):
            return valor
        try:
            return date.fromisoformat(str(valor))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _consulta_base():
        return (
            db.select(Matricula)
            .join(Aluno, Matricula.aluno_id == Aluno.id)
        )

    @staticmethod
    def obter(*, escola_id, matricula_id):
        matricula_id = MatriculaService._inteiro(matricula_id)
        if matricula_id is None:
            return None

        return (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.id == matricula_id,
                    Matricula.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def listar(
        *,
        escola_id,
        pesquisa=None,
        ano_letivo_id=None,
        classe_id=None,
        turma_id=None,
        estado=None,
    ):
        consulta = MatriculaService._consulta_base().where(
            Matricula.escola_id == escola_id
        )

        pesquisa = MatriculaService._texto(pesquisa)
        ano_letivo_id = MatriculaService._inteiro(ano_letivo_id)
        classe_id = MatriculaService._inteiro(classe_id)
        turma_id = MatriculaService._inteiro(turma_id)
        estado = MatriculaService._texto(estado)

        if pesquisa:
            termo = f"%{pesquisa}%"
            consulta = consulta.where(
                or_(
                    Aluno.nome_completo.ilike(termo),
                    Aluno.codigo.ilike(termo),
                    Aluno.numero_documento.ilike(termo),
                    Matricula.numero_matricula.ilike(termo),
                    Matricula.codigo.ilike(termo),
                )
            )

        if ano_letivo_id:
            consulta = consulta.where(
                Matricula.ano_letivo_id == ano_letivo_id
            )

        if classe_id:
            consulta = consulta.where(
                Matricula.classe_id == classe_id
            )

        if turma_id:
            consulta = consulta.where(
                Matricula.turma_id == turma_id
            )

        if estado:
            consulta = consulta.where(
                Matricula.estado == estado
            )

        consulta = consulta.order_by(
            Aluno.nome_completo.asc(),
            Matricula.id.desc(),
        )

        return db.session.execute(consulta).scalars().all()

    @staticmethod
    def obter_resumo(*, escola_id):
        total = (
            db.session.execute(
                db.select(func.count(Matricula.id)).where(
                    Matricula.escola_id == escola_id
                )
            )
            .scalar_one()
        )

        ativas = (
            db.session.execute(
                db.select(func.count(Matricula.id)).where(
                    Matricula.escola_id == escola_id,
                    Matricula.estado == MatriculaService.ESTADO_ATIVA,
                )
            )
            .scalar_one()
        )

        canceladas = (
            db.session.execute(
                db.select(func.count(Matricula.id)).where(
                    Matricula.escola_id == escola_id,
                    Matricula.estado == MatriculaService.ESTADO_CANCELADA,
                )
            )
            .scalar_one()
        )

        concluidas = (
            db.session.execute(
                db.select(func.count(Matricula.id)).where(
                    Matricula.escola_id == escola_id,
                    Matricula.estado == MatriculaService.ESTADO_CONCLUIDA,
                )
            )
            .scalar_one()
        )

        return {
            "total": total,
            "ativas": ativas,
            "canceladas": canceladas,
            "concluidas": concluidas,
        }

    @staticmethod
    def _validar_estrutura(
        *,
        escola_id,
        aluno_id,
        ano_letivo_id,
        classe_id,
        turma_id=None,
    ):
        aluno_id = MatriculaService._inteiro(aluno_id)
        ano_letivo_id = MatriculaService._inteiro(ano_letivo_id)
        classe_id = MatriculaService._inteiro(classe_id)
        turma_id = MatriculaService._inteiro(turma_id)

        aluno = db.session.get(Aluno, aluno_id) if aluno_id else None
        if (
            aluno is None
            or aluno.escola_id != escola_id
            or aluno.estado != "ativo"
        ):
            return {
                "sucesso": False,
                "mensagem": "Aluno inválido ou inativo.",
            }

        ano_letivo = (
            db.session.execute(
                db.select(AnoLetivo).where(
                    AnoLetivo.id == ano_letivo_id,
                    AnoLetivo.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

        if ano_letivo is None:
            return {
                "sucesso": False,
                "mensagem": "Ano letivo inválido.",
            }

        classe = (
            db.session.execute(
                db.select(Classe).where(
                    Classe.id == classe_id,
                    Classe.escola_id == escola_id,
                    Classe.estado == "ativo",
                )
            )
            .scalar_one_or_none()
        )

        if classe is None:
            return {
                "sucesso": False,
                "mensagem": "Classe inválida.",
            }

        turma = None
        if turma_id is not None:
            turma = (
                db.session.execute(
                    db.select(Turma).where(
                        Turma.id == turma_id,
                        Turma.escola_id == escola_id,
                        Turma.ano_letivo_id == ano_letivo.id,
                        Turma.classe_id == classe.id,
                        Turma.estado == "ativo",
                    )
                )
                .scalar_one_or_none()
            )

            if turma is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "A turma selecionada não pertence "
                        "à classe e ao ano letivo escolhidos."
                    ),
                }

        return {
            "sucesso": True,
            "aluno": aluno,
            "ano_letivo": ano_letivo,
            "classe": classe,
            "turma": turma,
        }

    @staticmethod
    def _gerar_numero(*, escola_id, ano_letivo_id):
        quantidade = (
            db.session.execute(
                db.select(func.count(Matricula.id)).where(
                    Matricula.escola_id == escola_id,
                    Matricula.ano_letivo_id == ano_letivo_id,
                )
            )
            .scalar_one()
        )

        sequencia = int(quantidade) + 1
        return f"MAT-{ano_letivo_id:04d}-{sequencia:06d}"

    @staticmethod
    def processar_servicos_financeiros(
        *,
        matricula,
        utilizador,
        dados,
        commit=True,
    ):
        """
        Processa os serviços financeiros associados
        à matrícula através do MotorFinanceiroEscolar.

        A matrícula não escreve diretamente em
        CobrancaAluno nem em ParcelaCobranca.
        """

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula inválida.",
            }

        servicos_ids = (
            dados.get("servicos_ids")
            or []
        )

        # Se a matrícula não recebeu uma seleção explícita, usa a
        # configuração persistente do cadastro do aluno.
        if not servicos_ids:
            servicos_ids = [
                item.servico_id
                for item in db.session.execute(
                    db.select(AlunoServico).where(
                        AlunoServico.escola_id == matricula.escola_id,
                        AlunoServico.aluno_id == matricula.aluno_id,
                        AlunoServico.estado == "ativo",
                    )
                ).scalars().all()
            ]

        primeiro_vencimento = (
            dados.get(
                "primeiro_vencimento"
            )
        )

        periodo_inicio = (
            dados.get(
                "periodo_inicio"
            )
        )

        periodo_fim = (
            dados.get(
                "periodo_fim"
            )
        )

        quantidade_parcelas = (
            dados.get(
                "quantidade_parcelas"
            )
        )

        incluir_obrigatorios = (
            dados.get(
                "incluir_servicos_obrigatorios",
                True,
            )
        )

        if isinstance(
            incluir_obrigatorios,
            str,
        ):
            incluir_obrigatorios = (
                incluir_obrigatorios
                .strip()
                .lower()
                in {
                    "1",
                    "true",
                    "sim",
                    "yes",
                    "on",
                }
            )

        return (
            MotorFinanceiroEscolar
            .gerar_servicos_matricula(
                matricula=matricula,
                utilizador=utilizador,
                servicos_ids=servicos_ids,
                incluir_obrigatorios=(
                    incluir_obrigatorios
                ),
                primeiro_vencimento=(
                    primeiro_vencimento
                ),
                periodo_inicio=(
                    periodo_inicio
                ),
                periodo_fim=(
                    periodo_fim
                ),
                quantidade_parcelas=(
                    quantidade_parcelas
                ),
                commit=commit,
            )
        )

    @staticmethod
    def sincronizar_financeiro(
        *,
        escola_id,
        matricula_id,
        utilizador,
        primeiro_vencimento=None,
        periodo_inicio=None,
        periodo_fim=None,
        quantidade_parcelas=None,
        commit=True,
    ):
        """
        Encaminha a sincronização financeira da matrícula
        para o MotorFinanceiroEscolar.

        O MatriculaService não cria nem decide cobranças.
        """

        return (
            MotorFinanceiroEscolar
            .sincronizar_matricula(
                escola_id=escola_id,
                matricula_id=matricula_id,
                utilizador=utilizador,
                primeiro_vencimento=primeiro_vencimento,
                periodo_inicio=periodo_inicio,
                periodo_fim=periodo_fim,
                quantidade_parcelas=quantidade_parcelas,
                commit=commit,
            )
        )
    
    @staticmethod
    def criar(
        *,
        escola_id,
        utilizador,
        dados,
        commit=True,
    ):
        validacao = MatriculaService._validar_estrutura(
            escola_id=escola_id,
            aluno_id=dados.get("aluno_id"),
            ano_letivo_id=dados.get("ano_letivo_id"),
            classe_id=dados.get("classe_id"),
            turma_id=dados.get("turma_id"),
        )

        if not validacao["sucesso"]:
            return validacao

        existente = (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.aluno_id == validacao["aluno"].id,
                    Matricula.ano_letivo_id == validacao["ano_letivo"].id,
                )
            )
            .scalar_one_or_none()
        )

        if existente is not None:
            return {
                "sucesso": False,
                "mensagem": (
                    "Este aluno já possui matrícula "
                    "neste ano letivo."
                ),
            }

        tipo = MatriculaService._texto(
            dados.get("tipo")
        ) or "matricula"

        if tipo not in MatriculaService.TIPOS:
            return {
                "sucesso": False,
                "mensagem": "Tipo de matrícula inválido.",
            }

        data_matricula = MatriculaService._data(
            dados.get("data_matricula")
        ) or date.today()

        data_inicio = MatriculaService._data(
            dados.get("data_inicio")
        )

        try:
            numero = MatriculaService._gerar_numero(
                escola_id=escola_id,
                ano_letivo_id=validacao["ano_letivo"].id,
            )

            matricula = Matricula(
                escola_id=escola_id,
                aluno_id=validacao["aluno"].id,
                ano_letivo_id=validacao["ano_letivo"].id,
                classe_id=validacao["classe"].id,
                turma_id=(
                    validacao["turma"].id
                    if validacao["turma"]
                    else None
                ),
                codigo=numero,
                numero_matricula=numero,
                data_matricula=data_matricula,
                data_inicio=data_inicio,
                tipo=tipo,
                origem=MatriculaService._texto(
                    dados.get("origem")
                ) or None,
                estado=MatriculaService.ESTADO_ATIVA,
                situacao_academica="matriculado",
                observacoes=MatriculaService._texto(
                    dados.get("observacoes")
                ) or None,
                criado_por_id=utilizador.id if utilizador else None,
            )

            db.session.add(
                matricula
            )

            db.session.flush()

            resultado_financeiro = (
                MatriculaService
                .processar_servicos_financeiros(
                    matricula=matricula,
                    utilizador=utilizador,
                    dados=dados,
                    commit=False,
                )
            )

            if not resultado_financeiro[
                "sucesso"
            ]:
                db.session.rollback()

                return {
                    "sucesso": False,
                    "mensagem": (
                        "A matrícula não foi concluída "
                        "porque ocorreu um erro ao "
                        "processar os serviços financeiros: "
                        f"{resultado_financeiro['mensagem']}"
                    ),
                }

            # -------------------------------------------------
            # ACESSO DO ALUNO
            # -------------------------------------------------
            # O provisionamento faz parte da mesma transação da
            # matrícula. Se falhar, nenhuma das operações deve
            # permanecer parcialmente gravada.
            resultado_acesso = (
                AcessoAlunoService
                .provisionar(
                    aluno=validacao["aluno"],
                    commit=False,
                )
            )

            if not resultado_acesso[
                "sucesso"
            ]:
                db.session.rollback()

                return {
                    "sucesso": False,
                    "mensagem": (
                        "A matrícula não foi concluída "
                        "porque não foi possível criar "
                        "o acesso do aluno ao sistema: "
                        f"{resultado_acesso['mensagem']}"
                    ),
                }

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Matrícula criada com sucesso."
                ),
                "matricula": matricula,
                "financeiro": resultado_financeiro,
                "acesso": resultado_acesso,
                "utilizador": resultado_acesso.get(
                    "utilizador"
                ),
                "username": resultado_acesso.get(
                    "username"
                ),
                "password_provisoria": (
                    resultado_acesso.get(
                        "password_provisoria"
                    )
                ),
                "criou_acesso": resultado_acesso.get(
                    "criou_acesso",
                    False,
                ),
            }
        except IntegrityError as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro de integridade ao criar matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível criar a matrícula "
                    "porque existem dados duplicados."
                ),
            }

        except SQLAlchemyError as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro de base de dados ao criar matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível criar a matrícula.",
            }

    @staticmethod
    def atualizar(
        *,
        escola_id,
        matricula_id,
        utilizador,
        dados,
        commit=True,
    ):
        matricula = MatriculaService.obter(
            escola_id=escola_id,
            matricula_id=matricula_id,
        )

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula não encontrada.",
            }

        if matricula.estado != MatriculaService.ESTADO_ATIVA:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas matrículas ativas "
                    "podem ser editadas."
                ),
            }

        validacao = MatriculaService._validar_estrutura(
            escola_id=escola_id,
            aluno_id=matricula.aluno_id,
            ano_letivo_id=dados.get("ano_letivo_id"),
            classe_id=dados.get("classe_id"),
            turma_id=dados.get("turma_id"),
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            matricula.ano_letivo_id = validacao["ano_letivo"].id
            matricula.classe_id = validacao["classe"].id
            matricula.turma_id = (
                validacao["turma"].id
                if validacao["turma"]
                else None
            )
            matricula.data_inicio = MatriculaService._data(
                dados.get("data_inicio")
            )
            matricula.tipo = MatriculaService._texto(
                dados.get("tipo")
            ) or "matricula"
            matricula.origem = MatriculaService._texto(
                dados.get("origem")
            ) or None
            matricula.observacoes = MatriculaService._texto(
                dados.get("observacoes")
            ) or None

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Matrícula atualizada com sucesso.",
                "matricula": matricula,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao atualizar matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível atualizar a matrícula.",
            }

    @staticmethod
    def cancelar(
        *,
        escola_id,
        matricula_id,
        motivo,
        commit=True,
    ):
        matricula = MatriculaService.obter(
            escola_id=escola_id,
            matricula_id=matricula_id,
        )

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula não encontrada.",
            }

        if matricula.estado == MatriculaService.ESTADO_CANCELADA:
            return {
                "sucesso": True,
                "mensagem": "A matrícula já está cancelada.",
                "matricula": matricula,
            }

        motivo = MatriculaService._texto(motivo)
        if not motivo:
            return {
                "sucesso": False,
                "mensagem": "Informe o motivo do cancelamento.",
            }

        try:
            matricula.estado = MatriculaService.ESTADO_CANCELADA
            matricula.situacao_academica = "cancelado"
            matricula.motivo_cancelamento = motivo
            matricula.cancelada_em = db.func.now()

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Matrícula cancelada com sucesso.",
                "matricula": matricula,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao cancelar matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível cancelar a matrícula.",
            }

    @staticmethod
    def concluir(
        *,
        escola_id,
        matricula_id,
        situacao_academica,
        commit=True,
    ):
        """
        Encerra a matrícula somente quando o ano letivo terminou.

        Durante o ano letivo a matrícula deve permanecer ATIVA, pois
        é esse estado que permite ao aluno participar de avaliações,
        notas, médias, presenças e demais rotinas académicas.
        """
        matricula = MatriculaService.obter(
            escola_id=escola_id,
            matricula_id=matricula_id,
        )

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula não encontrada.",
            }

        if matricula.estado != MatriculaService.ESTADO_ATIVA:
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas matrículas ativas podem ser encerradas."
                ),
            }

        ano_letivo = matricula.ano_letivo

        if ano_letivo is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "A matrícula não possui um ano letivo válido."
                ),
            }

        if not ano_letivo.data_fim:
            return {
                "sucesso": False,
                "mensagem": (
                    "Defina a data de fim do ano letivo antes de "
                    "encerrar matrículas."
                ),
            }

        if date.today() < ano_letivo.data_fim:
            return {
                "sucesso": False,
                "mensagem": (
                    "Esta matrícula não pode ser concluída agora. "
                    "O ano letivo ainda está em curso e termina em "
                    f"{ano_letivo.data_fim.strftime('%d/%m/%Y')}."
                ),
            }

        situacao = MatriculaService._texto(
            situacao_academica
        ) or "concluido"

        try:
            matricula.estado = MatriculaService.ESTADO_CONCLUIDA
            matricula.situacao_academica = situacao
            matricula.concluida_em = db.func.now()
            matricula.data_fim = date.today()

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Matrícula concluída com sucesso.",
                "matricula": matricula,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao concluir matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível concluir a matrícula.",
            }

    @staticmethod
    def reativar(
        *,
        escola_id,
        matricula_id,
        utilizador=None,
        commit=True,
    ):
        """
        Reabre uma matrícula concluída por engano durante o mesmo
        ano letivo. Não cria nova matrícula nem altera turma/classe.
        """
        matricula = MatriculaService.obter(
            escola_id=escola_id,
            matricula_id=matricula_id,
        )

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula não encontrada.",
            }

        if matricula.estado == MatriculaService.ESTADO_ATIVA:
            return {
                "sucesso": True,
                "mensagem": "A matrícula já está ativa.",
                "matricula": matricula,
            }

        if matricula.estado != MatriculaService.ESTADO_CONCLUIDA:
            return {
                "sucesso": False,
                "mensagem": (
                    "Somente matrículas concluídas podem ser reativadas "
                    "por esta operação."
                ),
            }

        ano_letivo = matricula.ano_letivo

        if ano_letivo is None:
            return {
                "sucesso": False,
                "mensagem": "Ano letivo da matrícula não encontrado.",
            }

        if ano_letivo.data_fim and date.today() > ano_letivo.data_fim:
            return {
                "sucesso": False,
                "mensagem": (
                    "Não é possível reativar esta matrícula porque o "
                    "ano letivo já terminou."
                ),
            }

        try:
            matricula.estado = MatriculaService.ESTADO_ATIVA
            matricula.situacao_academica = "matriculado"
            matricula.concluida_em = None
            matricula.data_fim = None

            linha = (
                "Matrícula reativada administrativamente em "
                f"{date.today().strftime('%d/%m/%Y')}"
            )

            if utilizador is not None:
                nome = getattr(utilizador, "nome_completo", None)
                username = getattr(utilizador, "username", None)
                responsavel = nome or username
                if responsavel:
                    linha += f" por {responsavel}"

            texto_anterior = (matricula.observacoes or "").strip()
            matricula.observacoes = (
                f"{texto_anterior}\n{linha}".strip()
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Matrícula reativada. O aluno volta a participar "
                    "das operações académicas da turma."
                ),
                "matricula": matricula,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao reativar matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível reativar a matrícula.",
            }

    @staticmethod
    def obter_historico_aluno(*, escola_id, aluno_id):
        aluno_id = MatriculaService._inteiro(aluno_id)
        if aluno_id is None:
            return []

        return (
            db.session.execute(
                db.select(Matricula)
                .where(
                    Matricula.escola_id == escola_id,
                    Matricula.aluno_id == aluno_id,
                )
                .order_by(
                    Matricula.data_matricula.desc(),
                    Matricula.id.desc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def transferir(
        *,
        escola_id,
        matricula_id,
        classe_id,
        turma_id,
        observacoes=None,
        commit=True,
    ):
        matricula = MatriculaService.obter(
            escola_id=escola_id,
            matricula_id=matricula_id,
        )

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula não encontrada.",
            }

        if matricula.estado != MatriculaService.ESTADO_ATIVA:
            return {
                "sucesso": False,
                "mensagem": "Apenas matrículas ativas podem ser transferidas.",
            }

        validacao = MatriculaService._validar_estrutura(
            escola_id=escola_id,
            aluno_id=matricula.aluno_id,
            ano_letivo_id=matricula.ano_letivo_id,
            classe_id=classe_id,
            turma_id=turma_id,
        )

        if not validacao["sucesso"]:
            return validacao

        try:
            classe_anterior_id = matricula.classe_id
            turma_anterior_id = matricula.turma_id

            matricula.classe_id = validacao["classe"].id
            matricula.turma_id = (
                validacao["turma"].id
                if validacao["turma"]
                else None
            )

            observacao = MatriculaService._texto(observacoes)

            if observacao:
                texto_anterior = (matricula.observacoes or "").strip()
                linha = (
                    "Transferência académica: "
                    f"classe {classe_anterior_id} -> {matricula.classe_id}; "
                    f"turma {turma_anterior_id or '-'} -> "
                    f"{matricula.turma_id or '-'}. {observacao}"
                )
                matricula.observacoes = (
                    f"{texto_anterior}\n{linha}".strip()
                )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Transferência académica registada com sucesso.",
                "matricula": matricula,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao transferir matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível concluir a transferência académica.",
            }
