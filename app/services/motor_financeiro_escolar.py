from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    AlocacaoPagamentoEscolar,
    Aluno,
    AlunoServico,
    CobrancaAluno,
    EstornoPagamentoEscolar,
    Matricula,
    PagamentoEscolar,
    ParcelaCobranca,
    ServicoEscola,
)


class MotorFinanceiroEscolar:
    ESTADO_PENDENTE = "pendente"
    ESTADO_PARCIAL = "parcial"
    ESTADO_PAGA = "paga"
    ESTADO_CANCELADA = "cancelada"
    ESTADO_ISENTA = "isenta"

    PERIODICIDADES_MESES = {
        "mensal": 1,
        "trimestral": 3,
        "semestral": 6,
        "anual": 12,
    }

    @staticmethod
    def texto(valor):
        if valor is None:
            return None
        valor = str(valor).strip()
        return valor or None

    @staticmethod
    def inteiro(valor):
        if valor in {None, ""}:
            return None
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def decimal(valor):
        if valor in {None, ""}:
            return Decimal("0.00")
        if isinstance(valor, Decimal):
            return valor.quantize(Decimal("0.01"))
        try:
            return Decimal(str(valor).strip().replace(",", ".")).quantize(
                Decimal("0.01")
            )
        except Exception:
            return None

    @staticmethod
    def data(valor):
        if valor is None:
            return None
        if isinstance(valor, date):
            return valor
        valor = str(valor).strip()
        if not valor:
            return None
        try:
            return date.fromisoformat(valor)
        except ValueError:
            return None

    @staticmethod
    def adicionar_meses(data_base, meses):
        total = data_base.year * 12 + data_base.month - 1 + meses
        ano = total // 12
        mes = total % 12 + 1
        dia = min(data_base.day, monthrange(ano, mes)[1])
        return date(ano, mes, dia)

    @staticmethod
    def competencia_data(data_competencia):
        return f"{data_competencia.year:04d}-{data_competencia.month:02d}"

    @staticmethod
    def obter_cobranca(*, escola_id, cobranca_id):
        cobranca_id = MotorFinanceiroEscolar.inteiro(cobranca_id)
        if cobranca_id is None:
            return None
        return (
            db.session.execute(
                db.select(CobrancaAluno).where(
                    CobrancaAluno.id == cobranca_id,
                    CobrancaAluno.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def listar_contas_receber(
        *,
        escola_id,
        pesquisa=None,
        estado=None,
    ):
        """
        Lista cobranças da escola para o painel de contas a receber.
        """

        consulta = (
            db.select(
                CobrancaAluno
            )
            .where(
                CobrancaAluno.escola_id
                == escola_id
            )
        )

        pesquisa = (
            MotorFinanceiroEscolar.texto(
                pesquisa
            )
        )

        estado = (
            MotorFinanceiroEscolar.texto(
                estado
            )
        )

        if pesquisa:
            termo = f"%{pesquisa}%"

            consulta = consulta.join(
                Aluno,
                Aluno.id
                == CobrancaAluno.aluno_id,
            ).where(
                db.or_(
                    CobrancaAluno.referencia.ilike(
                        termo
                    ),
                    CobrancaAluno.codigo.ilike(
                        termo
                    ),
                    CobrancaAluno.servico_nome.ilike(
                        termo
                    ),
                    Aluno.nome_completo.ilike(
                        termo
                    ),
                    Aluno.codigo.ilike(
                        termo
                    ),
                )
            )

        if estado:
            consulta = consulta.where(
                CobrancaAluno.estado
                == estado
            )

        return (
            db.session.execute(
                consulta.order_by(
                    CobrancaAluno.criado_em.desc(),
                    CobrancaAluno.id.desc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter_pagamento(
        *,
        escola_id,
        pagamento_id,
    ):
        pagamento_id = (
            MotorFinanceiroEscolar.inteiro(
                pagamento_id
            )
        )

        if pagamento_id is None:
            return None

        return (
            db.session.execute(
                db.select(
                    PagamentoEscolar
                ).where(
                    PagamentoEscolar.id
                    == pagamento_id,
                    PagamentoEscolar.escola_id
                    == escola_id,
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def validar_contexto(*, escola_id, aluno_id, matricula_id, servico_id):
        aluno = (
            db.session.execute(
                db.select(Aluno).where(
                    Aluno.id == aluno_id,
                    Aluno.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )
        if aluno is None:
            return {"sucesso": False, "mensagem": "Aluno não encontrado."}
        if aluno.estado != "ativo":
            return {
                "sucesso": False,
                "mensagem": "O aluno deve estar ativo para receber cobranças.",
            }

        matricula = None
        if matricula_id is not None:
            matricula = (
                db.session.execute(
                    db.select(Matricula).where(
                        Matricula.id == matricula_id,
                        Matricula.escola_id == escola_id,
                    )
                )
                .scalar_one_or_none()
            )
            if matricula is None:
                return {"sucesso": False, "mensagem": "Matrícula não encontrada."}
            if matricula.aluno_id != aluno.id:
                return {
                    "sucesso": False,
                    "mensagem": "A matrícula não pertence ao aluno informado.",
                }

        servico = (
            db.session.execute(
                db.select(ServicoEscola).where(
                    ServicoEscola.id == servico_id,
                    ServicoEscola.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )
        if servico is None:
            return {
                "sucesso": False,
                "mensagem": "Serviço escolar não encontrado.",
            }
        if servico.estado != "ativo":
            return {
                "sucesso": False,
                "mensagem": "O serviço selecionado não está ativo.",
            }

        return {
            "sucesso": True,
            "aluno": aluno,
            "matricula": matricula,
            "servico": servico,
        }

    @staticmethod
    def gerar_plano_parcelas(
        *,
        servico,
        primeiro_vencimento,
        periodo_inicio=None,
        periodo_fim=None,
        quantidade_parcelas=None,
    ):
        primeiro_vencimento = MotorFinanceiroEscolar.data(primeiro_vencimento)
        if primeiro_vencimento is None:
            return {
                "sucesso": False,
                "mensagem": "Informe o primeiro vencimento.",
            }

        if servico.tipo_cobranca in {"unica", "gratuita"}:
            return {
                "sucesso": True,
                "parcelas": [
                    {
                        "numero": 1,
                        "competencia": MotorFinanceiroEscolar.competencia_data(
                            primeiro_vencimento
                        ),
                        "vencimento": primeiro_vencimento,
                    }
                ],
            }

        intervalo = MotorFinanceiroEscolar.PERIODICIDADES_MESES.get(
            servico.periodicidade
        )
        if intervalo is None:
            return {
                "sucesso": False,
                "mensagem": "Periodicidade recorrente não suportada.",
            }

        quantidade = MotorFinanceiroEscolar.inteiro(quantidade_parcelas)
        inicio = MotorFinanceiroEscolar.data(periodo_inicio)
        fim = MotorFinanceiroEscolar.data(periodo_fim)

        if quantidade is None:
            if inicio is None or fim is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Para serviço recorrente, informe quantidade de parcelas "
                        "ou período inicial e final."
                    ),
                }
            if fim < inicio:
                return {
                    "sucesso": False,
                    "mensagem": "O período final não pode ser anterior ao inicial.",
                }

            quantidade = 0
            cursor = inicio
            while cursor <= fim:
                quantidade += 1
                cursor = MotorFinanceiroEscolar.adicionar_meses(cursor, intervalo)

        if quantidade <= 0:
            return {
                "sucesso": False,
                "mensagem": "A quantidade de parcelas deve ser maior que zero.",
            }

        parcelas = []
        competencia_base = inicio or primeiro_vencimento

        for indice in range(quantidade):
            vencimento = MotorFinanceiroEscolar.adicionar_meses(
                primeiro_vencimento,
                indice * intervalo,
            )
            competencia = MotorFinanceiroEscolar.adicionar_meses(
                competencia_base,
                indice * intervalo,
            )
            parcelas.append(
                {
                    "numero": indice + 1,
                    "competencia": MotorFinanceiroEscolar.competencia_data(
                        competencia
                    ),
                    "vencimento": vencimento,
                }
            )

        return {"sucesso": True, "parcelas": parcelas}

    @staticmethod
    def criar_cobranca(
        *,
        escola_id,
        aluno_id,
        servico_id,
        utilizador,
        matricula_id=None,
        data_emissao=None,
        primeiro_vencimento=None,
        periodo_inicio=None,
        periodo_fim=None,
        quantidade_parcelas=None,
        origem="manual",
        origem_referencia=None,
        observacoes=None,
        commit=True,
    ):
        contexto = MotorFinanceiroEscolar.validar_contexto(
            escola_id=escola_id,
            aluno_id=aluno_id,
            matricula_id=matricula_id,
            servico_id=servico_id,
        )
        if not contexto["sucesso"]:
            return contexto

        aluno = contexto["aluno"]
        matricula = contexto["matricula"]
        servico = contexto["servico"]

        origem = MotorFinanceiroEscolar.texto(origem) or "manual"
        origem_referencia = MotorFinanceiroEscolar.texto(origem_referencia)

        if origem_referencia:
            existente = (
                db.session.execute(
                    db.select(CobrancaAluno).where(
                        CobrancaAluno.escola_id == escola_id,
                        CobrancaAluno.aluno_id == aluno.id,
                        CobrancaAluno.servico_id == servico.id,
                        CobrancaAluno.origem == origem,
                        CobrancaAluno.origem_referencia == origem_referencia,
                        CobrancaAluno.estado != "cancelada",
                    )
                )
                .scalar_one_or_none()
            )
            if existente is not None:
                return {
                    "sucesso": True,
                    "mensagem": "A cobrança já foi gerada anteriormente.",
                    "cobranca": existente,
                    "duplicada": True,
                }

        data_emissao = MotorFinanceiroEscolar.data(data_emissao) or date.today()
        primeiro_vencimento = (
            MotorFinanceiroEscolar.data(primeiro_vencimento) or data_emissao
        )

        plano = MotorFinanceiroEscolar.gerar_plano_parcelas(
            servico=servico,
            primeiro_vencimento=primeiro_vencimento,
            periodo_inicio=periodo_inicio,
            periodo_fim=periodo_fim,
            quantidade_parcelas=quantidade_parcelas,
        )
        if not plano["sucesso"]:
            return plano

        valor_unitario = MotorFinanceiroEscolar.decimal(servico.valor)
        if valor_unitario is None:
            return {
                "sucesso": False,
                "mensagem": "O serviço possui valor financeiro inválido.",
            }

        if servico.tipo_cobranca == "gratuita":
            valor_unitario = Decimal("0.00")

        quantidade = len(plano["parcelas"])
        valor_base = (valor_unitario * quantidade).quantize(Decimal("0.01"))
        estado = "isenta" if valor_base == 0 else "pendente"

        try:
            codigo = f"COB-{uuid4().hex[:12].upper()}"
            referencia = f"REF-{uuid4().hex.upper()}"

            cobranca = CobrancaAluno(
                escola_id=escola_id,
                aluno_id=aluno.id,
                matricula_id=matricula.id if matricula else None,
                servico_id=servico.id,
                codigo=codigo,
                referencia=referencia,
                servico_codigo=servico.codigo,
                servico_nome=servico.nome,
                servico_categoria=servico.categoria,
                tipo_cobranca=servico.tipo_cobranca,
                periodicidade=servico.periodicidade,
                permite_desconto=servico.permite_desconto,
                permite_isencao=servico.permite_isencao,
                aplica_multa=servico.aplica_multa,
                gera_divida=servico.gera_divida,
                obrigatorio=servico.obrigatorio,
                valor_unitario=valor_unitario,
                valor_base=valor_base,
                valor_desconto=Decimal("0.00"),
                valor_multa=Decimal("0.00"),
                valor_acrescimo=Decimal("0.00"),
                valor_total=valor_base,
                valor_pago=Decimal("0.00"),
                saldo=valor_base,
                moeda=servico.moeda,
                data_emissao=data_emissao,
                primeiro_vencimento=primeiro_vencimento,
                periodo_inicio=MotorFinanceiroEscolar.data(periodo_inicio),
                periodo_fim=MotorFinanceiroEscolar.data(periodo_fim),
                quantidade_parcelas=quantidade,
                origem=origem,
                origem_referencia=origem_referencia,
                estado=estado,
                observacoes=MotorFinanceiroEscolar.texto(observacoes),
                criado_por_id=utilizador.id if utilizador else None,
            )
            db.session.add(cobranca)
            db.session.flush()

            for item in plano["parcelas"]:
                parcela = ParcelaCobranca(
                    escola_id=escola_id,
                    cobranca_id=cobranca.id,
                    numero=item["numero"],
                    referencia=f"{codigo}-{item['numero']:03d}",
                    descricao=(
                        f"{servico.nome} - parcela "
                        f"{item['numero']}/{quantidade}"
                    ),
                    competencia=item["competencia"],
                    data_vencimento=item["vencimento"],
                    valor_base=valor_unitario,
                    valor_desconto=Decimal("0.00"),
                    valor_multa=Decimal("0.00"),
                    valor_acrescimo=Decimal("0.00"),
                    valor_total=valor_unitario,
                    valor_pago=Decimal("0.00"),
                    saldo=valor_unitario,
                    moeda=servico.moeda,
                    estado=estado,
                )
                db.session.add(parcela)

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Cobrança gerada com sucesso.",
                "cobranca": cobranca,
                "duplicada": False,
            }

        except (IntegrityError, SQLAlchemyError) as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao gerar cobrança escolar: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": "Não foi possível gerar a cobrança escolar.",
            }

    @staticmethod
    def gerar_servicos_matricula(
        *,
        matricula,
        utilizador,
        servicos_ids=None,
        incluir_obrigatorios=True,
        primeiro_vencimento=None,
        periodo_inicio=None,
        periodo_fim=None,
        quantidade_parcelas=None,
        commit=True,
    ):
        if matricula is None or matricula.estado != "ativa":
            return {
                "sucesso": False,
                "mensagem": "A matrícula deve estar ativa.",
            }

        ids = {
            MotorFinanceiroEscolar.inteiro(valor)
            for valor in (servicos_ids or [])
        }
        ids.discard(None)

        if incluir_obrigatorios:
            obrigatorios = (
                db.session.execute(
                    db.select(ServicoEscola.id).where(
                        ServicoEscola.escola_id == matricula.escola_id,
                        ServicoEscola.estado == "ativo",
                        ServicoEscola.obrigatorio.is_(True),
                    )
                )
                .scalars()
                .all()
            )
            ids.update(obrigatorios)

        if not ids:
            return {
                "sucesso": True,
                "mensagem": "Nenhum serviço financeiro foi selecionado.",
                "cobrancas": [],
            }

        cobrancas = []

        try:
            for servico_id in sorted(ids):
                resultado = MotorFinanceiroEscolar.criar_cobranca(
                    escola_id=matricula.escola_id,
                    aluno_id=matricula.aluno_id,
                    matricula_id=matricula.id,
                    servico_id=servico_id,
                    utilizador=utilizador,
                    primeiro_vencimento=primeiro_vencimento,
                    periodo_inicio=periodo_inicio,
                    periodo_fim=periodo_fim,
                    quantidade_parcelas=quantidade_parcelas,
                    origem="matricula",
                    origem_referencia=(
                        f"MATRICULA:{matricula.id}:SERVICO:{servico_id}"
                    ),
                    commit=False,
                )

                if not resultado["sucesso"]:
                    db.session.rollback()
                    return resultado

                cobrancas.append(resultado["cobranca"])

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Serviços financeiros da matrícula "
                    "processados com sucesso."
                ),
                "cobrancas": cobrancas,
            }

        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception(
                "Erro ao gerar serviços financeiros da matrícula: %s",
                erro,
            )
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível processar os serviços "
                    "financeiros da matrícula."
                ),
            }

    @staticmethod
    def sincronizar_matricula(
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
        Sincroniza uma matrícula existente com o financeiro.

        Regras:
        - a matrícula deve pertencer à escola;
        - a matrícula deve estar ativa;
        - considera AlunoServico ativos;
        - considera serviços obrigatórios ativos da escola;
        - ignora serviços que já possuem cobrança para a matrícula;
        - gera somente cobranças em falta;
        - a criação continua centralizada em criar_cobranca();
        - a operação pode ser executada várias vezes sem duplicar cobranças.
        """

        matricula_id = MotorFinanceiroEscolar.inteiro(
            matricula_id
        )

        if matricula_id is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula inválida.",
            }

        matricula = (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.id == matricula_id,
                    Matricula.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

        if matricula is None:
            return {
                "sucesso": False,
                "mensagem": "Matrícula não encontrada.",
            }

        if matricula.estado != "ativa":
            return {
                "sucesso": False,
                "mensagem": (
                    "Apenas matrículas ativas podem ser "
                    "sincronizadas com o financeiro."
                ),
            }

        aluno = (
            db.session.execute(
                db.select(Aluno).where(
                    Aluno.id == matricula.aluno_id,
                    Aluno.escola_id == escola_id,
                )
            )
            .scalar_one_or_none()
        )

        if aluno is None:
            return {
                "sucesso": False,
                "mensagem": "Aluno da matrícula não encontrado.",
            }

        if aluno.estado != "ativo":
            return {
                "sucesso": False,
                "mensagem": (
                    "O aluno deve estar ativo para sincronizar "
                    "os serviços financeiros."
                ),
            }

        # ---------------------------------------------------------
        # Serviços explicitamente associados ao aluno
        # ---------------------------------------------------------

        servicos_ids = set(
            db.session.execute(
                db.select(AlunoServico.servico_id).where(
                    AlunoServico.escola_id == escola_id,
                    AlunoServico.aluno_id == aluno.id,
                    AlunoServico.estado == "ativo",
                )
            )
            .scalars()
            .all()
        )

        # ---------------------------------------------------------
        # Serviços obrigatórios ativos da escola
        # ---------------------------------------------------------

        obrigatorios_ids = set(
            db.session.execute(
                db.select(ServicoEscola.id).where(
                    ServicoEscola.escola_id == escola_id,
                    ServicoEscola.estado == "ativo",
                    ServicoEscola.obrigatorio.is_(True),
                )
            )
            .scalars()
            .all()
        )

        servicos_ids.update(obrigatorios_ids)

        if not servicos_ids:
            return {
                "sucesso": True,
                "mensagem": (
                    "A matrícula não possui serviços financeiros "
                    "para sincronizar."
                ),
                "criadas": [],
                "existentes": [],
                "total_criadas": 0,
                "total_existentes": 0,
            }

        # ---------------------------------------------------------
        # Localizar serviços válidos
        # ---------------------------------------------------------

        servicos = (
            db.session.execute(
                db.select(ServicoEscola).where(
                    ServicoEscola.escola_id == escola_id,
                    ServicoEscola.id.in_(servicos_ids),
                    ServicoEscola.estado == "ativo",
                )
            )
            .scalars()
            .all()
        )

        if not servicos:
            return {
                "sucesso": True,
                "mensagem": (
                    "Nenhum serviço financeiro ativo foi encontrado."
                ),
                "criadas": [],
                "existentes": [],
                "total_criadas": 0,
                "total_existentes": 0,
            }

        # ---------------------------------------------------------
        # Descobrir cobranças que já pertencem à matrícula
        #
        # Não filtramos pelo estado.
        #
        # Se uma cobrança foi cancelada administrativamente,
        # "Sincronizar financeiro" não deve recriá-la
        # automaticamente.
        # ---------------------------------------------------------

        cobrancas_existentes = (
            db.session.execute(
                db.select(CobrancaAluno).where(
                    CobrancaAluno.escola_id == escola_id,
                    CobrancaAluno.aluno_id == aluno.id,
                    CobrancaAluno.matricula_id == matricula.id,
                    CobrancaAluno.servico_id.in_(
                        [servico.id for servico in servicos]
                    ),
                )
            )
            .scalars()
            .all()
        )

        existentes_por_servico = {
            cobranca.servico_id: cobranca
            for cobranca in cobrancas_existentes
        }

        criadas = []
        existentes = []

        # ---------------------------------------------------------
        # Datas padrão
        # ---------------------------------------------------------

        data_base = (
            matricula.data_inicio
            or matricula.data_matricula
            or date.today()
        )

        primeiro_vencimento_final = (
            MotorFinanceiroEscolar.data(
                primeiro_vencimento
            )
            or data_base
        )

        periodo_inicio_final = (
            MotorFinanceiroEscolar.data(
                periodo_inicio
            )
            or data_base
        )

        periodo_fim_final = (
            MotorFinanceiroEscolar.data(
                periodo_fim
            )
        )

        quantidade_parcelas_final = (
            MotorFinanceiroEscolar.inteiro(
                quantidade_parcelas
            )
        )

        # ---------------------------------------------------------
        # Se a chamada administrativa não informou o fim do período,
        # tentamos obtê-lo do ano letivo.
        #
        # getattr deixa o código compatível com pequenas diferenças
        # no nome utilizado pelo model.
        # ---------------------------------------------------------

        if periodo_fim_final is None:
            ano_letivo = getattr(
                matricula,
                "ano_letivo",
                None,
            )

            if ano_letivo is not None:
                for atributo in (
                    "data_fim",
                    "fim",
                    "data_termino",
                    "data_encerramento",
                ):
                    valor = getattr(
                        ano_letivo,
                        atributo,
                        None,
                    )

                    valor = MotorFinanceiroEscolar.data(
                        valor
                    )

                    if valor is not None:
                        periodo_fim_final = valor
                        break

        try:
            for servico in sorted(
                servicos,
                key=lambda item: item.id,
            ):
                cobranca_existente = (
                    existentes_por_servico.get(
                        servico.id
                    )
                )

                if cobranca_existente is not None:
                    existentes.append(
                        cobranca_existente
                    )
                    continue

                # Para cobranças recorrentes precisamos saber
                # até quando ou quantas parcelas serão geradas.
                if (
                    servico.tipo_cobranca
                    not in {"unica", "gratuita"}
                    and quantidade_parcelas_final is None
                    and periodo_fim_final is None
                ):
                    db.session.rollback()

                    return {
                        "sucesso": False,
                        "mensagem": (
                            f"O serviço '{servico.nome}' é recorrente, "
                            "mas não foi possível determinar o período "
                            "final nem a quantidade de parcelas. "
                            "Configure o fim do ano letivo ou informe "
                            "a quantidade de parcelas."
                        ),
                        "servico": servico,
                    }

                referencia = (
                    f"MATRICULA:{matricula.id}:"
                    f"SERVICO:{servico.id}"
                )

                resultado = (
                    MotorFinanceiroEscolar.criar_cobranca(
                        escola_id=escola_id,
                        aluno_id=aluno.id,
                        matricula_id=matricula.id,
                        servico_id=servico.id,
                        utilizador=utilizador,
                        primeiro_vencimento=(
                            primeiro_vencimento_final
                        ),
                        periodo_inicio=(
                            periodo_inicio_final
                        ),
                        periodo_fim=(
                            periodo_fim_final
                        ),
                        quantidade_parcelas=(
                            quantidade_parcelas_final
                        ),
                        origem="matricula",
                        origem_referencia=referencia,
                        observacoes=(
                            "Cobrança gerada pela sincronização "
                            "financeira da matrícula."
                        ),
                        commit=False,
                    )
                )

                if not resultado["sucesso"]:
                    db.session.rollback()
                    return resultado

                cobranca = resultado.get(
                    "cobranca"
                )

                if resultado.get("duplicada"):
                    if cobranca is not None:
                        existentes.append(
                            cobranca
                        )
                    continue

                if cobranca is not None:
                    criadas.append(
                        cobranca
                    )

            if commit:
                db.session.commit()

            total_criadas = len(criadas)
            total_existentes = len(existentes)

            if total_criadas == 0:
                mensagem = (
                    "Financeiro já estava sincronizado. "
                    "Nenhuma nova cobrança foi criada."
                )
            elif total_existentes == 0:
                mensagem = (
                    f"Sincronização concluída. "
                    f"{total_criadas} cobrança(s) criada(s)."
                )
            else:
                mensagem = (
                    f"Sincronização concluída. "
                    f"{total_criadas} cobrança(s) criada(s) e "
                    f"{total_existentes} já existente(s) ignorada(s)."
                )

            return {
                "sucesso": True,
                "mensagem": mensagem,
                "matricula": matricula,
                "criadas": criadas,
                "existentes": existentes,
                "total_criadas": total_criadas,
                "total_existentes": total_existentes,
            }

        except Exception as erro:
            db.session.rollback()

            current_app.logger.exception(
                "Erro ao sincronizar matrícula "
                "com o financeiro: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível sincronizar a matrícula "
                    "com o financeiro."
                ),
            }

    # =========================================================
    # PAGAMENTOS ESCOLARES
    # =========================================================

    @staticmethod
    def _normalizar_estado_parcela(
        parcela,
    ):
        """
        Recalcula o estado da parcela a partir dos seus valores.

        Esta função não altera parcelas canceladas.
        """

        if parcela.estado == "cancelada":
            return

        valor_total = (
            MotorFinanceiroEscolar.decimal(
                parcela.valor_total
            )
            or Decimal("0.00")
        )

        valor_pago = (
            MotorFinanceiroEscolar.decimal(
                parcela.valor_pago
            )
            or Decimal("0.00")
        )

        saldo = (
            valor_total
            - valor_pago
        ).quantize(
            Decimal("0.01")
        )

        if saldo < 0:
            saldo = Decimal("0.00")

        parcela.saldo = saldo

        if valor_total == Decimal("0.00"):
            parcela.estado = "isenta"
            parcela.valor_pago = Decimal("0.00")
            parcela.saldo = Decimal("0.00")
            parcela.paga_em = None
            return

        if saldo == Decimal("0.00"):
            parcela.estado = "paga"

            if parcela.paga_em is None:
                parcela.paga_em = datetime.now(
                    timezone.utc
                )

            return

        parcela.paga_em = None

        if valor_pago > Decimal("0.00"):
            parcela.estado = "parcial"
            return

        if (
            parcela.data_vencimento
            and parcela.data_vencimento
            < date.today()
        ):
            parcela.estado = "vencida"
            return

        parcela.estado = "pendente"

    @staticmethod
    def _recalcular_cobranca(
        cobranca,
    ):
        """
        Recalcula valor pago, saldo e estado da cobrança
        a partir das respetivas parcelas.
        """

        if cobranca.estado == "cancelada":
            return

        parcelas = list(
            cobranca.parcelas
            or []
        )

        valor_pago = sum(
            (
                MotorFinanceiroEscolar.decimal(
                    parcela.valor_pago
                )
                or Decimal("0.00")
            )
            for parcela in parcelas
        ).quantize(
            Decimal("0.01")
        )

        saldo = sum(
            (
                MotorFinanceiroEscolar.decimal(
                    parcela.saldo
                )
                or Decimal("0.00")
            )
            for parcela in parcelas
        ).quantize(
            Decimal("0.01")
        )

        cobranca.valor_pago = valor_pago
        cobranca.saldo = saldo

        valor_total = (
            MotorFinanceiroEscolar.decimal(
                cobranca.valor_total
            )
            or Decimal("0.00")
        )

        if valor_total == Decimal("0.00"):
            cobranca.estado = "isenta"
            cobranca.valor_pago = Decimal("0.00")
            cobranca.saldo = Decimal("0.00")
            return

        if saldo == Decimal("0.00"):
            cobranca.estado = "paga"
            return

        if valor_pago > Decimal("0.00"):
            cobranca.estado = "parcial"
            return

        cobranca.estado = "pendente"

    @staticmethod
    def _gerar_codigo_pagamento():
        return (
            "PAG-"
            f"{uuid4().hex[:14].upper()}"
        )

    @staticmethod
    def _gerar_numero_recibo(
        data_pagamento,
    ):
        data_pagamento = (
            MotorFinanceiroEscolar.data(
                data_pagamento
            )
            or date.today()
        )

        return (
            "REC-"
            f"{data_pagamento.strftime('%Y%m%d')}-"
            f"{uuid4().hex[:10].upper()}"
        )

    @staticmethod
    def registar_pagamento(
        *,
        escola_id,
        aluno_id,
        cobranca_id,
        valor,
        forma_pagamento,
        utilizador,
        data_pagamento=None,
        referencia_externa=None,
        banco=None,
        observacoes=None,
        parcelas_ids=None,
        commit=True,
    ):
        """
        Regista um pagamento escolar confirmado.

        Regras:
        - o pagamento pertence a uma única cobrança nesta operação;
        - o valor é distribuído pelas parcelas selecionadas;
        - sem parcelas_ids, aplica primeiro às parcelas mais antigas;
        - não permite pagar acima do saldo da cobrança;
        - cria PagamentoEscolar e AlocacaoPagamentoEscolar;
        - atualiza parcelas e cobrança na mesma transação;
        - o recibo é identificado por PagamentoEscolar.recibo_numero.
        """

        escola_id = (
            MotorFinanceiroEscolar.inteiro(
                escola_id
            )
        )

        aluno_id = (
            MotorFinanceiroEscolar.inteiro(
                aluno_id
            )
        )

        cobranca_id = (
            MotorFinanceiroEscolar.inteiro(
                cobranca_id
            )
        )

        valor = (
            MotorFinanceiroEscolar.decimal(
                valor
            )
        )

        forma_pagamento = (
            MotorFinanceiroEscolar.texto(
                forma_pagamento
            )
        )

        data_pagamento = (
            MotorFinanceiroEscolar.data(
                data_pagamento
            )
            or date.today()
        )

        referencia_externa = (
            MotorFinanceiroEscolar.texto(
                referencia_externa
            )
        )

        banco = (
            MotorFinanceiroEscolar.texto(
                banco
            )
        )

        observacoes = (
            MotorFinanceiroEscolar.texto(
                observacoes
            )
        )

        if (
            escola_id is None
            or aluno_id is None
            or cobranca_id is None
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Escola, aluno e cobrança "
                    "são obrigatórios."
                ),
            }

        if (
            valor is None
            or valor <= Decimal("0.00")
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O valor do pagamento deve "
                    "ser maior que zero."
                ),
            }

        if not forma_pagamento:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe a forma de pagamento."
                ),
            }

        if utilizador is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "É necessário informar o utilizador "
                    "responsável pelo pagamento."
                ),
            }

        if (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
            != escola_id
            and not bool(
                getattr(
                    utilizador,
                    "e_superadmin",
                    False,
                )
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador não possui acesso "
                    "a esta escola."
                ),
            }

        try:
            aluno = (
                db.session.execute(
                    db.select(
                        Aluno
                    )
                    .where(
                        Aluno.id
                        == aluno_id,
                        Aluno.escola_id
                        == escola_id,
                    )
                    .with_for_update()
                )
                .scalar_one_or_none()
            )

            if aluno is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Aluno não encontrado."
                    ),
                }

            cobranca = (
                db.session.execute(
                    db.select(
                        CobrancaAluno
                    )
                    .where(
                        CobrancaAluno.id
                        == cobranca_id,
                        CobrancaAluno.escola_id
                        == escola_id,
                        CobrancaAluno.aluno_id
                        == aluno.id,
                    )
                    .with_for_update()
                )
                .scalar_one_or_none()
            )

            if cobranca is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Cobrança não encontrada."
                    ),
                }

            if cobranca.estado in {
                "cancelada",
                "isenta",
            }:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Esta cobrança não aceita pagamento."
                    ),
                }

            saldo_cobranca = (
                MotorFinanceiroEscolar.decimal(
                    cobranca.saldo
                )
                or Decimal("0.00")
            )

            if saldo_cobranca <= Decimal("0.00"):
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Esta cobrança já se encontra liquidada."
                    ),
                }

            if valor > saldo_cobranca:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O valor informado não pode ser "
                        "superior ao saldo da cobrança."
                    ),
                }

            consulta_parcelas = (
                db.select(
                    ParcelaCobranca
                )
                .where(
                    ParcelaCobranca.escola_id
                    == escola_id,
                    ParcelaCobranca.cobranca_id
                    == cobranca.id,
                    ParcelaCobranca.estado
                    != "cancelada",
                    ParcelaCobranca.saldo
                    > 0,
                )
            )

            ids_normalizados = []

            for parcela_id in (
                parcelas_ids
                or []
            ):
                parcela_id = (
                    MotorFinanceiroEscolar.inteiro(
                        parcela_id
                    )
                )

                if (
                    parcela_id is not None
                    and parcela_id
                    not in ids_normalizados
                ):
                    ids_normalizados.append(
                        parcela_id
                    )

            if ids_normalizados:
                consulta_parcelas = (
                    consulta_parcelas.where(
                        ParcelaCobranca.id.in_(
                            ids_normalizados
                        )
                    )
                )

            parcelas = (
                db.session.execute(
                    consulta_parcelas
                    .order_by(
                        ParcelaCobranca.data_vencimento.asc(),
                        ParcelaCobranca.numero.asc(),
                        ParcelaCobranca.id.asc(),
                    )
                    .with_for_update()
                )
                .scalars()
                .all()
            )

            if not parcelas:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Nenhuma parcela disponível "
                        "para receber o pagamento."
                    ),
                }

            saldo_parcelas = sum(
                (
                    MotorFinanceiroEscolar.decimal(
                        parcela.saldo
                    )
                    or Decimal("0.00")
                )
                for parcela in parcelas
            ).quantize(
                Decimal("0.01")
            )

            if valor > saldo_parcelas:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O valor informado é superior ao "
                        "saldo das parcelas selecionadas."
                    ),
                }

            codigo = (
                MotorFinanceiroEscolar
                ._gerar_codigo_pagamento()
            )

            recibo_numero = (
                MotorFinanceiroEscolar
                ._gerar_numero_recibo(
                    data_pagamento
                )
            )

            pagamento = (
                PagamentoEscolar(
                    escola_id=escola_id,
                    aluno_id=aluno.id,
                    codigo=codigo,
                    recibo_numero=recibo_numero,
                    data_pagamento=data_pagamento,
                    valor=valor,
                    moeda=cobranca.moeda,
                    forma_pagamento=forma_pagamento,
                    referencia_externa=(
                        referencia_externa
                    ),
                    banco=banco,
                    observacoes=observacoes,
                    estado="confirmado",
                    criado_por_id=(
                        utilizador.id
                        if utilizador
                        else None
                    ),
                )
            )

            db.session.add(
                pagamento
            )

            db.session.flush()

            restante = valor
            alocacoes = []

            for parcela in parcelas:
                if restante <= Decimal("0.00"):
                    break

                saldo_parcela = (
                    MotorFinanceiroEscolar.decimal(
                        parcela.saldo
                    )
                    or Decimal("0.00")
                )

                if saldo_parcela <= Decimal("0.00"):
                    continue

                aplicar = min(
                    restante,
                    saldo_parcela,
                ).quantize(
                    Decimal("0.01")
                )

                if aplicar <= Decimal("0.00"):
                    continue

                alocacao = (
                    AlocacaoPagamentoEscolar(
                        escola_id=escola_id,
                        pagamento_id=pagamento.id,
                        parcela_id=parcela.id,
                        valor=aplicar,
                    )
                )

                db.session.add(
                    alocacao
                )

                alocacoes.append(
                    alocacao
                )

                parcela.valor_pago = (
                    (
                        MotorFinanceiroEscolar.decimal(
                            parcela.valor_pago
                        )
                        or Decimal("0.00")
                    )
                    + aplicar
                ).quantize(
                    Decimal("0.01")
                )

                MotorFinanceiroEscolar._normalizar_estado_parcela(
                    parcela
                )

                restante = (
                    restante
                    - aplicar
                ).quantize(
                    Decimal("0.01")
                )

            if restante != Decimal("0.00"):
                raise ValueError(
                    "Não foi possível alocar integralmente "
                    "o valor do pagamento."
                )

            MotorFinanceiroEscolar._recalcular_cobranca(
                cobranca
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Pagamento registado com sucesso."
                ),
                "pagamento": pagamento,
                "cobranca": cobranca,
                "alocacoes": alocacoes,
                "recibo_numero": (
                    pagamento.recibo_numero
                ),
            }

        except (
            IntegrityError,
            SQLAlchemyError,
            ValueError,
        ) as erro:
            db.session.rollback()

            current_app.logger.exception(
                "Erro ao registar pagamento escolar: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível registar "
                    "o pagamento escolar."
                ),
            }

    @staticmethod
    def estornar_pagamento(
        *,
        escola_id,
        pagamento_id,
        motivo,
        utilizador,
        commit=True,
    ):
        """
        Estorna um pagamento confirmado.

        O PagamentoEscolar e as alocações permanecem guardados.
        O estorno:
        - marca o pagamento como estornado;
        - cria EstornoPagamentoEscolar;
        - reverte os valores das parcelas;
        - recalcula as cobranças afetadas;
        - preserva todo o histórico financeiro.
        """

        escola_id = (
            MotorFinanceiroEscolar.inteiro(
                escola_id
            )
        )

        pagamento_id = (
            MotorFinanceiroEscolar.inteiro(
                pagamento_id
            )
        )

        motivo = (
            MotorFinanceiroEscolar.texto(
                motivo
            )
        )

        if (
            escola_id is None
            or pagamento_id is None
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "Escola e pagamento são obrigatórios."
                ),
            }

        if not motivo:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe o motivo do estorno."
                ),
            }

        if utilizador is None:
            return {
                "sucesso": False,
                "mensagem": (
                    "É necessário informar o utilizador "
                    "responsável pelo estorno."
                ),
            }

        if (
            getattr(
                utilizador,
                "escola_id",
                None,
            )
            != escola_id
            and not bool(
                getattr(
                    utilizador,
                    "e_superadmin",
                    False,
                )
            )
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "O utilizador não possui acesso "
                    "a esta escola."
                ),
            }

        try:
            pagamento = (
                db.session.execute(
                    db.select(
                        PagamentoEscolar
                    )
                    .where(
                        PagamentoEscolar.id
                        == pagamento_id,
                        PagamentoEscolar.escola_id
                        == escola_id,
                    )
                    .with_for_update()
                )
                .scalar_one_or_none()
            )

            if pagamento is None:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Pagamento não encontrado."
                    ),
                }

            if pagamento.estado == "estornado":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Este pagamento já foi estornado."
                    ),
                }

            if pagamento.estado != "confirmado":
                return {
                    "sucesso": False,
                    "mensagem": (
                        "Apenas pagamentos confirmados "
                        "podem ser estornados."
                    ),
                }

            alocacoes = (
                db.session.execute(
                    db.select(
                        AlocacaoPagamentoEscolar
                    )
                    .where(
                        AlocacaoPagamentoEscolar.escola_id
                        == escola_id,
                        AlocacaoPagamentoEscolar.pagamento_id
                        == pagamento.id,
                    )
                    .order_by(
                        AlocacaoPagamentoEscolar.id.asc()
                    )
                    .with_for_update()
                )
                .scalars()
                .all()
            )

            if not alocacoes:
                return {
                    "sucesso": False,
                    "mensagem": (
                        "O pagamento não possui alocações "
                        "financeiras para estornar."
                    ),
                }

            parcelas_ids = [
                alocacao.parcela_id
                for alocacao in alocacoes
            ]

            parcelas = (
                db.session.execute(
                    db.select(
                        ParcelaCobranca
                    )
                    .where(
                        ParcelaCobranca.escola_id
                        == escola_id,
                        ParcelaCobranca.id.in_(
                            parcelas_ids
                        ),
                    )
                    .with_for_update()
                )
                .scalars()
                .all()
            )

            parcelas_por_id = {
                parcela.id: parcela
                for parcela in parcelas
            }

            cobrancas_ids = set()

            for alocacao in alocacoes:
                parcela = (
                    parcelas_por_id.get(
                        alocacao.parcela_id
                    )
                )

                if parcela is None:
                    raise ValueError(
                        "Parcela associada ao pagamento "
                        "não foi encontrada."
                    )

                valor_alocado = (
                    MotorFinanceiroEscolar.decimal(
                        alocacao.valor
                    )
                    or Decimal("0.00")
                )

                valor_pago_atual = (
                    MotorFinanceiroEscolar.decimal(
                        parcela.valor_pago
                    )
                    or Decimal("0.00")
                )

                novo_valor_pago = (
                    valor_pago_atual
                    - valor_alocado
                ).quantize(
                    Decimal("0.01")
                )

                if novo_valor_pago < Decimal("0.00"):
                    novo_valor_pago = Decimal("0.00")

                parcela.valor_pago = (
                    novo_valor_pago
                )

                MotorFinanceiroEscolar._normalizar_estado_parcela(
                    parcela
                )

                cobrancas_ids.add(
                    parcela.cobranca_id
                )

            cobrancas = (
                db.session.execute(
                    db.select(
                        CobrancaAluno
                    )
                    .where(
                        CobrancaAluno.escola_id
                        == escola_id,
                        CobrancaAluno.id.in_(
                            cobrancas_ids
                        ),
                    )
                    .with_for_update()
                )
                .scalars()
                .all()
            )

            for cobranca in cobrancas:
                MotorFinanceiroEscolar._recalcular_cobranca(
                    cobranca
                )

            agora = datetime.now(
                timezone.utc
            )

            pagamento.estado = "estornado"
            pagamento.estornado_em = agora

            estorno = (
                EstornoPagamentoEscolar(
                    escola_id=escola_id,
                    pagamento_id=pagamento.id,
                    motivo=motivo,
                    criado_por_id=(
                        utilizador.id
                        if utilizador
                        else None
                    ),
                    criado_em=agora,
                )
            )

            db.session.add(
                estorno
            )

            db.session.flush()

            if commit:
                db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Pagamento estornado com sucesso."
                ),
                "pagamento": pagamento,
                "estorno": estorno,
                "cobrancas": cobrancas,
            }

        except (
            IntegrityError,
            SQLAlchemyError,
            ValueError,
        ) as erro:
            db.session.rollback()

            current_app.logger.exception(
                "Erro ao estornar pagamento escolar: %s",
                erro,
            )

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível estornar "
                    "o pagamento escolar."
                ),
            }

