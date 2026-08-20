from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import re
import unicodedata

from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    AnoLetivo,
    AulaRealizada,
    Avaliacao,
    FechoNotasPeriodo,
    FrequenciaAluno,
    Funcionario,
    Matricula,
    MediaPeriodoDisciplina,
    NotaAluno,
    OfertaTurma,
    OfertaTurmaDisciplina,
    PeriodoLetivo,
)


class MotorMediasEscolares:
    """
    Motor de resultados trimestrais.

    A Matriz Curricular define o regime de cálculo:

    mac_npp_npt:
        MAC = média das avaliações contínuas publicadas
        MT = (MAC + NPP + NPT) / 3

    mac_npt:
        MAC = média das avaliações contínuas publicadas
        MT = (MAC + NPT) / 2

    ponderada:
        MT = média ponderada de todas as avaliações publicadas

    Todas as notas são normalizadas para a escala definida em
    MatrizCurricularDisciplina antes do cálculo.
    """

    CODIGO_MAC = "MAC"
    CODIGO_NPP = "NPP"
    CODIGO_NPT = "NPT"

    @staticmethod
    def _erro(mensagem):
        return {"sucesso": False, "mensagem": mensagem}

    @staticmethod
    def _perfil_codigo(utilizador):
        perfil = getattr(utilizador, "perfil", None)
        return str(getattr(perfil, "codigo", "") or "").strip().upper()

    @staticmethod
    def _funcionario(utilizador, escola_id):
        if utilizador is None:
            return None
        return (
            db.session.execute(
                db.select(Funcionario).where(
                    Funcionario.escola_id == escola_id,
                    Funcionario.utilizador_id == utilizador.id,
                    Funcionario.estado == "ativo",
                    Funcionario.arquivado_em.is_(None),
                )
            )
            .scalars()
            .first()
        )

    @staticmethod
    def _pode_operar_item(*, escola_id, item, utilizador):
        if utilizador is None:
            return False

        perfil = MotorMediasEscolares._perfil_codigo(utilizador)

        if perfil == "PROFESSOR":
            funcionario = MotorMediasEscolares._funcionario(
                utilizador,
                escola_id,
            )
            return bool(
                funcionario
                and item.professor_id == funcionario.id
            )

        return bool(
            utilizador.possui_permissao("ACADEMICO_VER")
        )

    @staticmethod
    def _periodo_fechado(periodo_id, oferta_disciplina_id):
        return (
            db.session.execute(
                db.select(FechoNotasPeriodo.id).where(
                    FechoNotasPeriodo.periodo_letivo_id == periodo_id,
                    FechoNotasPeriodo.oferta_turma_disciplina_id
                    == oferta_disciplina_id,
                    FechoNotasPeriodo.estado == "fechado",
                )
            ).first()
            is not None
        )

    @staticmethod
    def _quantizar(valor, casas):
        casas = max(0, min(int(casas or 0), 4))
        unidade = Decimal("1") if casas == 0 else Decimal("1." + ("0" * casas))
        return Decimal(str(valor)).quantize(
            unidade,
            rounding=ROUND_HALF_UP,
        )

    @staticmethod
    def _normalizar(nota, escala_origem, escala_destino):
        origem = Decimal(str(escala_origem))
        destino = Decimal(str(escala_destino))
        if origem <= 0:
            return None
        return (Decimal(str(nota)) / origem) * destino

    @staticmethod
    def _avaliacoes_publicadas(*, escola_id, periodo_id, item_id):
        return (
            db.session.execute(
                db.select(Avaliacao).where(
                    Avaliacao.escola_id == escola_id,
                    Avaliacao.periodo_letivo_id == periodo_id,
                    Avaliacao.oferta_turma_disciplina_id == item_id,
                    Avaliacao.estado == "publicada",
                    Avaliacao.arquivado_em.is_(None),
                ).order_by(
                    Avaliacao.data_avaliacao.asc(),
                    Avaliacao.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _componente_tipo(*, avaliacoes, matricula_id, codigo_tipo, escala_destino):
        soma = Decimal("0")
        pesos = Decimal("0")
        quantidade = 0
        detalhes = []

        for avaliacao in avaliacoes:
            codigo = str(
                getattr(avaliacao.tipo_avaliacao, "codigo", "") or ""
            ).strip().upper()

            if codigo != codigo_tipo:
                continue

            nota_obj = (
                db.session.execute(
                    db.select(NotaAluno).where(
                        NotaAluno.avaliacao_id == avaliacao.id,
                        NotaAluno.matricula_id == matricula_id,
                    )
                )
                .scalars()
                .first()
            )

            detalhe = {
                "avaliacao_id": avaliacao.id,
                "codigo": avaliacao.codigo,
                "nome": avaliacao.nome,
                "tipo": codigo,
                "nota": None,
                "nota_normalizada": None,
                "nota_maxima": str(avaliacao.nota_maxima),
                "peso": str(avaliacao.peso_percentual),
                "ausente": False,
                "justificada": False,
            }

            if nota_obj is None or nota_obj.nota is None:
                if nota_obj is not None:
                    detalhe["ausente"] = bool(nota_obj.ausente)
                    detalhe["justificada"] = bool(nota_obj.justificada)
                detalhes.append(detalhe)
                continue

            peso = Decimal(str(avaliacao.peso_percentual or 100))
            if peso <= 0:
                peso = Decimal("100")

            normalizada = MotorMediasEscolares._normalizar(
                nota_obj.nota,
                avaliacao.nota_maxima,
                escala_destino,
            )

            if normalizada is None:
                detalhes.append(detalhe)
                continue

            soma += normalizada * peso
            pesos += peso
            quantidade += 1

            detalhe["nota"] = str(nota_obj.nota)
            detalhe["nota_normalizada"] = str(normalizada)
            detalhe["ausente"] = bool(nota_obj.ausente)
            detalhe["justificada"] = bool(nota_obj.justificada)
            detalhes.append(detalhe)

        valor = None
        if pesos > 0:
            valor = soma / pesos

        return {
            "valor": valor,
            "quantidade": quantidade,
            "peso_total": pesos,
            "detalhes": detalhes,
        }

    @staticmethod
    def _media_ponderada_geral(*, avaliacoes, matricula_id, escala_destino):
        soma = Decimal("0")
        pesos = Decimal("0")
        quantidade = 0
        detalhes = []

        for avaliacao in avaliacoes:
            nota_obj = (
                db.session.execute(
                    db.select(NotaAluno).where(
                        NotaAluno.avaliacao_id == avaliacao.id,
                        NotaAluno.matricula_id == matricula_id,
                    )
                )
                .scalars()
                .first()
            )

            codigo_tipo = str(
                getattr(avaliacao.tipo_avaliacao, "codigo", "") or ""
            ).strip().upper()

            detalhe = {
                "avaliacao_id": avaliacao.id,
                "codigo": avaliacao.codigo,
                "nome": avaliacao.nome,
                "tipo": codigo_tipo,
                "nota": None,
                "nota_normalizada": None,
                "nota_maxima": str(avaliacao.nota_maxima),
                "peso": str(avaliacao.peso_percentual),
            }

            if nota_obj is None or nota_obj.nota is None:
                detalhes.append(detalhe)
                continue

            peso = Decimal(str(avaliacao.peso_percentual or 100))
            normalizada = MotorMediasEscolares._normalizar(
                nota_obj.nota,
                avaliacao.nota_maxima,
                escala_destino,
            )

            if normalizada is None or peso <= 0:
                detalhes.append(detalhe)
                continue

            soma += normalizada * peso
            pesos += peso
            quantidade += 1
            detalhe["nota"] = str(nota_obj.nota)
            detalhe["nota_normalizada"] = str(normalizada)
            detalhes.append(detalhe)

        return {
            "valor": (soma / pesos) if pesos > 0 else None,
            "quantidade": quantidade,
            "peso_total": pesos,
            "detalhes": detalhes,
        }

    @staticmethod
    def calcular_aluno(
        *,
        escola_id,
        periodo_id,
        oferta_disciplina_id,
        matricula_id,
        utilizador,
        permitir_fechado=False,
        commit=True,
    ):
        periodo = db.session.get(PeriodoLetivo, periodo_id)
        item = db.session.get(OfertaTurmaDisciplina, oferta_disciplina_id)
        matricula = db.session.get(Matricula, matricula_id)

        ano_periodo = (
            db.session.get(AnoLetivo, periodo.ano_letivo_id)
            if periodo is not None
            else None
        )

        if (
            periodo is None
            or ano_periodo is None
            or item is None
            or matricula is None
            or ano_periodo.escola_id != escola_id
            or item.escola_id != escola_id
            or matricula.escola_id != escola_id
        ):
            return MotorMediasEscolares._erro("Contexto académico inválido.")

        if periodo.ano_letivo_id != item.ano_letivo_id:
            return MotorMediasEscolares._erro(
                "O período não pertence ao ano letivo da disciplina."
            )

        turma = item.oferta_turma.turma
        if (
            matricula.ano_letivo_id != item.ano_letivo_id
            or matricula.turma_id != turma.id
        ):
            return MotorMediasEscolares._erro(
                "A matrícula não pertence à turma/ano desta disciplina."
            )

        fechado = MotorMediasEscolares._periodo_fechado(periodo.id, item.id)
        if fechado and not permitir_fechado:
            return MotorMediasEscolares._erro(
                "O período está fechado. O resultado está congelado."
            )

        regra_disciplina = item.matriz_disciplina
        matriz = getattr(regra_disciplina, "matriz", None)

        if regra_disciplina is None or matriz is None:
            return MotorMediasEscolares._erro(
                "A disciplina não possui Matriz Curricular válida."
            )

        escala = Decimal(str(regra_disciplina.nota_maxima))
        minima = Decimal(str(regra_disciplina.nota_minima_aprovacao))
        regime = str(
            getattr(matriz, "regime_avaliacao_periodo", "mac_npp_npt")
            or "mac_npp_npt"
        ).strip().lower()
        casas = int(getattr(matriz, "casas_decimais_media", 2) or 0)

        avaliacoes = MotorMediasEscolares._avaliacoes_publicadas(
            escola_id=escola_id,
            periodo_id=periodo.id,
            item_id=item.id,
        )

        componentes = {}
        media = None
        estado_calculo = "incompleto"

        if regime in {"mac_npp_npt", "mac_npt"}:
            mac = MotorMediasEscolares._componente_tipo(
                avaliacoes=avaliacoes,
                matricula_id=matricula.id,
                codigo_tipo=MotorMediasEscolares.CODIGO_MAC,
                escala_destino=escala,
            )
            npt = MotorMediasEscolares._componente_tipo(
                avaliacoes=avaliacoes,
                matricula_id=matricula.id,
                codigo_tipo=MotorMediasEscolares.CODIGO_NPT,
                escala_destino=escala,
            )
            npp = MotorMediasEscolares._componente_tipo(
                avaliacoes=avaliacoes,
                matricula_id=matricula.id,
                codigo_tipo=MotorMediasEscolares.CODIGO_NPP,
                escala_destino=escala,
            )

            componentes = {"MAC": mac, "NPP": npp, "NPT": npt}

            if regime == "mac_npp_npt":
                if all(
                    componentes[codigo]["valor"] is not None
                    for codigo in ("MAC", "NPP", "NPT")
                ):
                    media = (
                        mac["valor"] + npp["valor"] + npt["valor"]
                    ) / Decimal("3")
                    estado_calculo = "completo"
            else:
                if mac["valor"] is not None and npt["valor"] is not None:
                    media = (mac["valor"] + npt["valor"]) / Decimal("2")
                    estado_calculo = "completo"

            total_com_nota = sum(
                componente["quantidade"]
                for componente in componentes.values()
            )
            soma_pesos = sum(
                (componente["peso_total"] for componente in componentes.values()),
                Decimal("0"),
            )
            detalhes = {
                "regime": regime,
                "estado_calculo": estado_calculo,
                "componentes": {
                    codigo: {
                        "valor": (
                            str(MotorMediasEscolares._quantizar(info["valor"], casas))
                            if info["valor"] is not None
                            else None
                        ),
                        "quantidade": info["quantidade"],
                        "peso_total": str(info["peso_total"]),
                        "avaliacoes": info["detalhes"],
                    }
                    for codigo, info in componentes.items()
                },
            }
        else:
            geral = MotorMediasEscolares._media_ponderada_geral(
                avaliacoes=avaliacoes,
                matricula_id=matricula.id,
                escala_destino=escala,
            )
            media = geral["valor"]
            estado_calculo = "completo" if media is not None else "incompleto"
            total_com_nota = geral["quantidade"]
            soma_pesos = geral["peso_total"]
            detalhes = {
                "regime": "ponderada",
                "estado_calculo": estado_calculo,
                "avaliacoes": geral["detalhes"],
            }

        media_q = (
            MotorMediasEscolares._quantizar(media, casas)
            if media is not None
            else None
        )

        resultado = "incompleto"
        if media_q is not None:
            resultado = "aprovado" if media_q >= minima else "reprovado"

        registro = (
            db.session.execute(
                db.select(MediaPeriodoDisciplina).where(
                    MediaPeriodoDisciplina.periodo_letivo_id == periodo.id,
                    MediaPeriodoDisciplina.oferta_turma_disciplina_id == item.id,
                    MediaPeriodoDisciplina.matricula_id == matricula.id,
                )
            )
            .scalars()
            .first()
        )

        if registro is None:
            registro = MediaPeriodoDisciplina(
                escola_id=escola_id,
                ano_letivo_id=item.ano_letivo_id,
                periodo_letivo_id=periodo.id,
                oferta_turma_disciplina_id=item.id,
                matricula_id=matricula.id,
                aluno_id=matricula.aluno_id,
            )
            db.session.add(registro)

        registro.media = media_q
        registro.nota_maxima = escala
        registro.nota_minima_aprovacao = minima
        registro.total_avaliacoes = len(avaliacoes)
        registro.total_avaliacoes_com_nota = total_com_nota
        registro.soma_pesos = soma_pesos
        registro.resultado = resultado
        registro.estado = "fechada" if fechado else "calculada"
        registro.detalhes_calculo = detalhes
        registro.calculado_por_id = utilizador.id
        registro.calculado_em = datetime.now(timezone.utc)

        try:
            if commit:
                db.session.commit()
            else:
                db.session.flush()

            return {
                "sucesso": True,
                "mensagem": "Resultado trimestral calculado com sucesso.",
                "objeto": registro,
            }
        except SQLAlchemyError:
            db.session.rollback()
            return MotorMediasEscolares._erro(
                "Não foi possível calcular o resultado trimestral."
            )

    @staticmethod
    def calcular_turma_disciplina(
        *,
        escola_id,
        periodo_id,
        oferta_disciplina_id,
        utilizador,
        permitir_fechado=False,
    ):
        item = db.session.get(OfertaTurmaDisciplina, oferta_disciplina_id)
        if item is None or item.escola_id != escola_id:
            return MotorMediasEscolares._erro("Disciplina da turma inválida.")

        if not MotorMediasEscolares._pode_operar_item(
            escola_id=escola_id,
            item=item,
            utilizador=utilizador,
        ):
            return MotorMediasEscolares._erro(
                "Não possui acesso a esta disciplina."
            )

        fechado = MotorMediasEscolares._periodo_fechado(periodo_id, item.id)
        if fechado and not permitir_fechado:
            return MotorMediasEscolares._erro(
                "O período está fechado. Os resultados estão congelados."
            )

        turma = item.oferta_turma.turma
        matriculas = (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.escola_id == escola_id,
                    Matricula.ano_letivo_id == item.ano_letivo_id,
                    Matricula.turma_id == turma.id,
                    Matricula.estado == "ativa",
                ).order_by(Matricula.aluno_id.asc())
            )
            .scalars()
            .all()
        )

        try:
            for matricula in matriculas:
                resultado = MotorMediasEscolares.calcular_aluno(
                    escola_id=escola_id,
                    periodo_id=periodo_id,
                    oferta_disciplina_id=item.id,
                    matricula_id=matricula.id,
                    utilizador=utilizador,
                    permitir_fechado=permitir_fechado,
                    commit=False,
                )
                if not resultado["sucesso"]:
                    db.session.rollback()
                    return resultado

            db.session.commit()
            return {
                "sucesso": True,
                "mensagem": f"Resultados recalculados para {len(matriculas)} aluno(s).",
            }
        except SQLAlchemyError:
            db.session.rollback()
            return MotorMediasEscolares._erro(
                "Não foi possível recalcular os resultados."
            )

    @staticmethod
    def recalcular_apos_avaliacao(*, avaliacao, utilizador):
        if avaliacao is None:
            return
        MotorMediasEscolares.calcular_turma_disciplina(
            escola_id=avaliacao.escola_id,
            periodo_id=avaliacao.periodo_letivo_id,
            oferta_disciplina_id=avaliacao.oferta_turma_disciplina_id,
            utilizador=utilizador,
        )

    @staticmethod
    def listar(
        *,
        escola_id,
        periodo_id=None,
        oferta_disciplina_id=None,
        utilizador=None,
    ):
        stmt = db.select(MediaPeriodoDisciplina).where(
            MediaPeriodoDisciplina.escola_id == escola_id
        )

        if periodo_id:
            stmt = stmt.where(
                MediaPeriodoDisciplina.periodo_letivo_id == int(periodo_id)
            )

        if oferta_disciplina_id:
            stmt = stmt.where(
                MediaPeriodoDisciplina.oferta_turma_disciplina_id
                == int(oferta_disciplina_id)
            )

        if utilizador is not None and MotorMediasEscolares._perfil_codigo(utilizador) == "PROFESSOR":
            funcionario = MotorMediasEscolares._funcionario(utilizador, escola_id)
            if funcionario is None:
                return []
            stmt = stmt.join(
                OfertaTurmaDisciplina,
                OfertaTurmaDisciplina.id
                == MediaPeriodoDisciplina.oferta_turma_disciplina_id,
            ).where(
                OfertaTurmaDisciplina.professor_id == funcionario.id
            )

        return (
            db.session.execute(
                stmt.order_by(
                    MediaPeriodoDisciplina.periodo_letivo_id.desc(),
                    MediaPeriodoDisciplina.oferta_turma_disciplina_id.asc(),
                    MediaPeriodoDisciplina.aluno_id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def turmas_para_pauta(*, escola_id):
        """
        Lista ofertas de turma ativas disponíveis para pauta.

        A pauta é construída sobre OfertaTurma porque ela congela
        a ligação Turma -> OfertaClasse -> MatrizCurricular.
        """
        return (
            db.session.execute(
                db.select(OfertaTurma).where(
                    OfertaTurma.escola_id == escola_id,
                    OfertaTurma.estado == "ativo",
                    OfertaTurma.arquivado_em.is_(None),
                ).order_by(
                    OfertaTurma.ano_letivo_id.desc(),
                    OfertaTurma.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _texto_normalizado(valor):
        texto = str(valor or "").strip().lower()
        texto = unicodedata.normalize("NFKD", texto)
        texto = "".join(c for c in texto if not unicodedata.combining(c))
        return " ".join(texto.split())

    @staticmethod
    def _nivel_classe(oferta_turma):
        oferta_classe = getattr(oferta_turma, "oferta_classe", None)
        classe = getattr(oferta_classe, "classe", None)
        nivel = getattr(classe, "nivel", None)
        try:
            if nivel is not None:
                return int(nivel)
        except (TypeError, ValueError):
            pass
        nome = str(getattr(classe, "nome", "") or "")
        m = re.search(r"(\d{1,2})", nome)
        return int(m.group(1)) if m else None

    @staticmethod
    def _subsistema_texto(oferta_turma):
        oferta_classe = getattr(oferta_turma, "oferta_classe", None)
        subsistema = getattr(oferta_classe, "subsistema", None)
        return MotorMediasEscolares._texto_normalizado(
            f"{getattr(subsistema, 'codigo', '')} {getattr(subsistema, 'nome', '')}"
        )

    @staticmethod
    def _papel_disciplina(oferta_disciplina):
        disciplina = getattr(oferta_disciplina, "disciplina", None)
        regra = getattr(oferta_disciplina, "matriz_disciplina", None)
        codigo = MotorMediasEscolares._texto_normalizado(
            getattr(disciplina, "codigo", "")
        )
        nome = MotorMediasEscolares._texto_normalizado(
            getattr(disciplina, "nome", "")
        )
        componente = MotorMediasEscolares._texto_normalizado(
            getattr(regra, "componente", "")
        )
        natureza = MotorMediasEscolares._texto_normalizado(
            getattr(regra, "natureza", "")
        )
        area = MotorMediasEscolares._texto_normalizado(
            getattr(disciplina, "area", "")
        )

        if codigo in {"lp", "port", "por"} or "lingua portuguesa" in nome or nome == "portugues":
            return "lingua_portuguesa"
        if codigo in {"mat", "matem"} or "matematica" in nome:
            return "matematica"
        if (
            "especific" in componente
            or "especific" in natureza
            or "formacao especifica" in area
        ):
            return "formacao_especifica"
        return "normal"

    @staticmethod
    def _frequencia_disciplina(*, escola_id, matricula_id, oferta_disciplina, data_inicio=None, data_fim=None):
        stmt = (
            db.select(FrequenciaAluno)
            .join(AulaRealizada, AulaRealizada.id == FrequenciaAluno.aula_realizada_id)
            .where(
                FrequenciaAluno.escola_id == escola_id,
                FrequenciaAluno.matricula_id == matricula_id,
                AulaRealizada.oferta_turma_disciplina_id == oferta_disciplina.id,
                AulaRealizada.arquivado_em.is_(None),
            )
        )
        if data_inicio is not None: stmt = stmt.where(AulaRealizada.data_aula >= data_inicio)
        if data_fim is not None: stmt = stmt.where(AulaRealizada.data_aula <= data_fim)
        regs=db.session.execute(stmt).scalars().all()
        pres=sum(1 for r in regs if r.situacao=='presente')
        falt=sum(1 for r in regs if r.situacao=='falta')
        just=sum(1 for r in regs if r.situacao=='falta_justificada')
        regra=oferta_disciplina.matriz_disciplina
        minimo=Decimal(str(getattr(regra,'frequencia_minima_percentual',75) or 75))
        conta_just=bool(getattr(regra,'faltas_justificadas_contam_limite',True))
        aplica=bool(getattr(regra,'reprova_por_frequencia',True))
        total=len(regs); faltas_limite=falt+(just if conta_just else 0)
        pct=Decimal('100.00') if total==0 else ((Decimal(total-faltas_limite)/Decimal(total))*Decimal('100')).quantize(Decimal('0.01'))
        return {'total':total,'presencas':pres,'faltas':falt,'justificadas':just,'percentual':pct,'minimo':minimo,'aplica':aplica,'abaixo_minimo': bool(aplica and total>0 and pct < minimo)}

    @staticmethod
    def _resultado_global_trimestre(*, celulas):
        if not celulas or any(c.get("estado") == "incompleto" for c in celulas):
            return {
                "codigo": "incompleto",
                "rotulo": "Incompleto",
                "observacao": "Existem disciplinas sem Média Trimestral concluída.",
            }
        negativas = [c for c in celulas if c.get("estado") == "reprovado"]
        if negativas:
            return {
                "codigo": "reprovado",
                "rotulo": "Reprovado",
                "observacao": f"{len(negativas)} disciplina(s) com resultado trimestral negativo.",
            }
        return {
            "codigo": "aprovado",
            "rotulo": "Aprovado",
            "observacao": "Todas as disciplinas possuem resultado trimestral positivo.",
        }

    @staticmethod
    def _resultado_global_anual(*, oferta_turma, celulas):
        """
        Resultado anual consolidado.

        Para o Subsistema do Ensino Geral aplica as condições do RAA/2025
        usando o nível da classe e as médias finais por disciplina.

        Para outros subsistemas, quando não existe uma regra nacional
        representada no modelo, aplica a regra conservadora: todas as
        disciplinas devem estar positivas; caso contrário fica Reprovado.
        """
        if not celulas or any(not c.get("completa") for c in celulas):
            return {
                "codigo": "incompleto",
                "rotulo": "Incompleto",
                "observacao": "Nem todos os períodos possuem Média Trimestral em todas as disciplinas.",
            }

        negativas = [
            c for c in celulas
            if c.get("situacao") == "reprovado" and c.get("media_final") is not None
        ]
        if not negativas:
            return {
                "codigo": "aprovado",
                "rotulo": "Aprovado",
                "observacao": "Aprovado em todas as disciplinas.",
            }

        nivel = MotorMediasEscolares._nivel_classe(oferta_turma)
        subsistema = MotorMediasEscolares._subsistema_texto(oferta_turma)
        eh_primario = "primar" in subsistema or (nivel is not None and 1 <= nivel <= 6)
        eh_secundario_geral = (
            "secundario geral" in subsistema
            or "esg" in subsistema.split()
        )

        def entre(celula, minimo, maximo):
            valor = Decimal(str(celula.get("media_final")))
            return Decimal(str(minimo)) <= valor <= Decimal(str(maximo))

        papeis_negativos = {
            MotorMediasEscolares._papel_disciplina(c["disciplina"])
            for c in negativas
        }

        # Educação Pré-Escolar / Iniciação: progressão sem retenção.
        if nivel is None and "pre" in subsistema:
            return {
                "codigo": "aprovado",
                "rotulo": "Aprovado",
                "observacao": "Progressão automática no nível pré-escolar.",
            }

        # Ensino Primário: na 6.ª classe pode haver Exame de Recurso.
        if eh_primario:
            if nivel == 6:
                elegivel = (
                    1 <= len(negativas) <= 2
                    and all(entre(c, 3, 4) for c in negativas)
                    and not {
                        "lingua_portuguesa", "matematica"
                    }.issubset(papeis_negativos)
                )
                if elegivel:
                    return {
                        "codigo": "recurso",
                        "rotulo": "Recurso",
                        "observacao": "Elegível para Exame de Recurso nas disciplinas negativas.",
                    }
            return {
                "codigo": "reprovado",
                "rotulo": "Reprovado",
                "observacao": f"{len(negativas)} disciplina(s) com classificação final negativa.",
            }

        if eh_secundario_geral and nivel in {7, 8}:
            transita = (
                1 <= len(negativas) <= 2
                and all(entre(c, 7, 9) for c in negativas)
                and not {"lingua_portuguesa", "matematica"}.issubset(papeis_negativos)
            )
            if transita:
                return {
                    "codigo": "aprovado",
                    "rotulo": "Aprovado",
                    "observacao": (
                        "Transita com disciplina(s) pendente(s) para Exame Extraordinário, "
                        "nos termos aplicáveis à classe."
                    ),
                }

        if eh_secundario_geral and nivel == 9:
            elegivel = (
                1 <= len(negativas) <= 3
                and all(entre(c, 6, 9) for c in negativas)
                and not {"lingua_portuguesa", "matematica"}.issubset(papeis_negativos)
            )
            if elegivel:
                return {
                    "codigo": "recurso",
                    "rotulo": "Recurso",
                    "observacao": "Elegível para Exame de Recurso nas disciplinas negativas.",
                }

        if eh_secundario_geral and nivel in {10, 11}:
            bloqueio = (
                "lingua_portuguesa" in papeis_negativos
                and "formacao_especifica" in papeis_negativos
            )
            transita = (
                1 <= len(negativas) <= 2
                and all(entre(c, 7, 9) for c in negativas)
                and not bloqueio
            )
            if transita:
                return {
                    "codigo": "aprovado",
                    "rotulo": "Aprovado",
                    "observacao": (
                        "Transita com disciplina(s) pendente(s) para Exame Extraordinário, "
                        "nos termos aplicáveis à classe."
                    ),
                }

        if eh_secundario_geral and nivel == 12:
            bloqueio = (
                ("lingua_portuguesa" in papeis_negativos or "matematica" in papeis_negativos)
                and "formacao_especifica" in papeis_negativos
            )
            elegivel = (
                1 <= len(negativas) <= 3
                and all(entre(c, 6, 9) for c in negativas)
                and not bloqueio
            )
            if elegivel:
                return {
                    "codigo": "recurso",
                    "rotulo": "Recurso",
                    "observacao": "Elegível para Exame de Recurso nas disciplinas negativas.",
                }

        return {
            "codigo": "reprovado",
            "rotulo": "Reprovado",
            "observacao": f"{len(negativas)} disciplina(s) com classificação final negativa.",
        }

    @staticmethod
    def montar_pauta_trimestral(
        *,
        escola_id,
        periodo_id,
        oferta_turma_id,
        utilizador,
    ):
        """
        Monta a pauta trimestral completa de uma turma.

        Segurança:
        - pauta global é destinada à Direção/gestão académica;
        - professor continua limitado aos resultados da disciplina
          que lhe foi atribuída.

        Não recalcula notas automaticamente. A pauta consome os
        snapshots MediaPeriodoDisciplina já produzidos pelo motor.
        """
        if utilizador is None:
            return MotorMediasEscolares._erro(
                "Utilizador inválido."
            )

        if MotorMediasEscolares._perfil_codigo(utilizador) == "PROFESSOR":
            return MotorMediasEscolares._erro(
                "A pauta global da turma é reservada à Direção."
            )

        if not utilizador.possui_permissao("ACADEMICO_VER"):
            return MotorMediasEscolares._erro(
                "Não possui permissão para consultar a pauta."
            )

        periodo = db.session.get(PeriodoLetivo, periodo_id)
        oferta_turma = db.session.get(OfertaTurma, oferta_turma_id)

        if (
            periodo is None
            or oferta_turma is None
            or oferta_turma.escola_id != escola_id
            or oferta_turma.estado != "ativo"
            or oferta_turma.arquivado_em is not None
        ):
            return MotorMediasEscolares._erro(
                "Turma ou período letivo inválido."
            )

        if periodo.ano_letivo_id != oferta_turma.ano_letivo_id:
            return MotorMediasEscolares._erro(
                "O período selecionado não pertence ao ano letivo da turma."
            )

        turma = oferta_turma.turma

        disciplinas = (
            db.session.execute(
                db.select(OfertaTurmaDisciplina).where(
                    OfertaTurmaDisciplina.escola_id == escola_id,
                    OfertaTurmaDisciplina.oferta_turma_id == oferta_turma.id,
                    OfertaTurmaDisciplina.estado == "ativo",
                    OfertaTurmaDisciplina.arquivado_em.is_(None),
                ).order_by(
                    OfertaTurmaDisciplina.ordem.asc(),
                    OfertaTurmaDisciplina.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        matriculas = (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.escola_id == escola_id,
                    Matricula.ano_letivo_id == oferta_turma.ano_letivo_id,
                    Matricula.turma_id == turma.id,
                    Matricula.estado == "ativa",
                ).order_by(
                    Matricula.aluno_id.asc()
                )
            )
            .scalars()
            .all()
        )

        medias = (
            db.session.execute(
                db.select(MediaPeriodoDisciplina).where(
                    MediaPeriodoDisciplina.escola_id == escola_id,
                    MediaPeriodoDisciplina.periodo_letivo_id == periodo.id,
                    MediaPeriodoDisciplina.oferta_turma_disciplina_id.in_(
                        [d.id for d in disciplinas] or [-1]
                    ),
                    MediaPeriodoDisciplina.matricula_id.in_(
                        [m.id for m in matriculas] or [-1]
                    ),
                )
            )
            .scalars()
            .all()
        )

        mapa = {
            (m.matricula_id, m.oferta_turma_disciplina_id): m
            for m in medias
        }

        linhas = []

        for matricula in matriculas:
            celulas = []
            positivas = 0
            negativas = 0
            incompletas = 0

            for disciplina in disciplinas:
                resultado = mapa.get(
                    (matricula.id, disciplina.id)
                )

                if resultado is None or resultado.media is None:
                    estado = "incompleto"
                    incompletas += 1
                elif resultado.resultado == "aprovado":
                    estado = "aprovado"
                    positivas += 1
                elif resultado.resultado == "reprovado":
                    estado = "reprovado"
                    negativas += 1
                else:
                    estado = "incompleto"
                    incompletas += 1

                celulas.append({
                    "disciplina": disciplina,
                    "resultado": resultado,
                    "estado": estado,
                    "media": (
                        resultado.media
                        if resultado is not None
                        else None
                    ),
                    "detalhes": (
                        resultado.detalhes_calculo
                        if resultado is not None
                        else None
                    ),
                    "frequencia": MotorMediasEscolares._frequencia_disciplina(
                        escola_id=escola_id, matricula_id=matricula.id,
                        oferta_disciplina=disciplina, data_inicio=periodo.data_inicio, data_fim=periodo.data_fim,
                    ),
                })

            resultado_global = MotorMediasEscolares._resultado_global_trimestre(
                celulas=celulas
            )

            linhas.append({
                "matricula": matricula,
                "aluno": matricula.aluno,
                "celulas": celulas,
                "positivas": positivas,
                "negativas": negativas,
                "incompletas": incompletas,
                "completa": incompletas == 0,
                "resultado_trimestre": resultado_global,
            })

        return {
            "sucesso": True,
            "mensagem": "Pauta trimestral carregada com sucesso.",
            "periodo": periodo,
            "oferta_turma": oferta_turma,
            "turma": turma,
            "disciplinas": disciplinas,
            "linhas": linhas,
        }


    @staticmethod
    def periodos_do_ano(*, escola_id, ano_letivo_id):
        """Períodos do ano letivo em ordem cronológica/configurada."""
        ano = db.session.get(AnoLetivo, ano_letivo_id)
        if ano is None or ano.escola_id != escola_id:
            return []
        periodos = (
            db.session.execute(
                db.select(PeriodoLetivo).where(
                    PeriodoLetivo.ano_letivo_id == ano_letivo_id
                )
            ).scalars().all()
        )
        return sorted(
            periodos,
            key=lambda p: (
                getattr(p, 'ordem', 0) or 0,
                getattr(p, 'data_inicio', None) or datetime.min.date(),
                p.id,
            ),
        )

    @staticmethod
    def montar_boletim_trimestral(*, escola_id, periodo_id, matricula_id, utilizador):
        """Boletim individual: uma linha por disciplina, sem duplicar o aluno."""
        if utilizador is None or not utilizador.possui_permissao('ACADEMICO_VER'):
            return MotorMediasEscolares._erro('Não possui permissão para consultar o boletim.')
        periodo = db.session.get(PeriodoLetivo, periodo_id)
        matricula = db.session.get(Matricula, matricula_id)
        if periodo is None or matricula is None or matricula.escola_id != escola_id:
            return MotorMediasEscolares._erro('Período ou matrícula inválido.')
        ano = db.session.get(AnoLetivo, periodo.ano_letivo_id)
        if ano is None or ano.escola_id != escola_id or matricula.ano_letivo_id != ano.id:
            return MotorMediasEscolares._erro('A matrícula não pertence ao ano letivo do período.')
        if not matricula.turma_id:
            return MotorMediasEscolares._erro('A matrícula ainda não possui turma.')
        oferta = (
            db.session.execute(
                db.select(OfertaTurma).where(
                    OfertaTurma.escola_id == escola_id,
                    OfertaTurma.ano_letivo_id == ano.id,
                    OfertaTurma.turma_id == matricula.turma_id,
                    OfertaTurma.estado == 'ativo',
                    OfertaTurma.arquivado_em.is_(None),
                )
            ).scalars().first()
        )
        if oferta is None:
            return MotorMediasEscolares._erro('Não existe oferta académica ativa para a turma da matrícula.')
        pauta = MotorMediasEscolares.montar_pauta_trimestral(
            escola_id=escola_id, periodo_id=periodo.id,
            oferta_turma_id=oferta.id, utilizador=utilizador,
        )
        if not pauta['sucesso']:
            return pauta
        linha = next((x for x in pauta['linhas'] if x['matricula'].id == matricula.id), None)
        if linha is None:
            return MotorMediasEscolares._erro('O aluno não foi encontrado na pauta desta turma.')
        return {
            'sucesso': True, 'mensagem': 'Boletim carregado com sucesso.',
            'periodo': periodo, 'matricula': matricula, 'aluno': matricula.aluno,
            'oferta_turma': oferta, 'turma': oferta.turma,
            'disciplinas': pauta['disciplinas'], 'linha': linha,
        }

    @staticmethod
    def montar_pauta_anual(*, escola_id, oferta_turma_id, utilizador):
        """Consolida as MT dos períodos. A MF é a média aritmética das MT completas.
        Só é marcada como final quando todos os períodos configurados têm MT.
        """
        if utilizador is None or MotorMediasEscolares._perfil_codigo(utilizador) == 'PROFESSOR':
            return MotorMediasEscolares._erro('A pauta anual global é reservada à Direção.')
        if not utilizador.possui_permissao('ACADEMICO_VER'):
            return MotorMediasEscolares._erro('Não possui permissão para consultar a pauta anual.')
        oferta = db.session.get(OfertaTurma, oferta_turma_id)
        if oferta is None or oferta.escola_id != escola_id or oferta.arquivado_em is not None:
            return MotorMediasEscolares._erro('Turma inválida.')
        periodos = MotorMediasEscolares.periodos_do_ano(
            escola_id=escola_id, ano_letivo_id=oferta.ano_letivo_id
        )
        disciplinas = (
            db.session.execute(
                db.select(OfertaTurmaDisciplina).where(
                    OfertaTurmaDisciplina.escola_id == escola_id,
                    OfertaTurmaDisciplina.oferta_turma_id == oferta.id,
                    OfertaTurmaDisciplina.estado == 'ativo',
                    OfertaTurmaDisciplina.arquivado_em.is_(None),
                ).order_by(OfertaTurmaDisciplina.ordem.asc(), OfertaTurmaDisciplina.id.asc())
            ).scalars().all()
        )
        matriculas = (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.escola_id == escola_id,
                    Matricula.ano_letivo_id == oferta.ano_letivo_id,
                    Matricula.turma_id == oferta.turma_id,
                    Matricula.estado == 'ativa',
                ).order_by(Matricula.aluno_id.asc())
            ).scalars().all()
        )
        medias = (
            db.session.execute(
                db.select(MediaPeriodoDisciplina).where(
                    MediaPeriodoDisciplina.escola_id == escola_id,
                    MediaPeriodoDisciplina.periodo_letivo_id.in_([p.id for p in periodos] or [-1]),
                    MediaPeriodoDisciplina.oferta_turma_disciplina_id.in_([d.id for d in disciplinas] or [-1]),
                    MediaPeriodoDisciplina.matricula_id.in_([m.id for m in matriculas] or [-1]),
                )
            ).scalars().all()
        )
        mapa = {(x.matricula_id, x.oferta_turma_disciplina_id, x.periodo_letivo_id): x for x in medias}
        linhas = []
        for matricula in matriculas:
            celulas = []
            for disciplina in disciplinas:
                valores = []
                por_periodo = []
                for periodo in periodos:
                    r = mapa.get((matricula.id, disciplina.id, periodo.id))
                    valor = r.media if r is not None else None
                    por_periodo.append({'periodo': periodo, 'resultado': r, 'media': valor})
                    if valor is not None:
                        valores.append(Decimal(str(valor)))
                completa = bool(periodos) and len(valores) == len(periodos)
                mf = None
                if valores:
                    casas = int(getattr(oferta.matriz_curricular, 'casas_decimais_media', 2) or 2)
                    mf = MotorMediasEscolares._quantizar(sum(valores, Decimal('0')) / Decimal(str(len(valores))), casas)
                minima = Decimal(str(getattr(disciplina.matriz_disciplina, 'nota_minima_aprovacao', 10) or 10))
                situacao = 'incompleto'
                if completa and mf is not None:
                    situacao = 'aprovado' if mf >= minima else 'reprovado'
                frequencia = MotorMediasEscolares._frequencia_disciplina(
                    escola_id=escola_id, matricula_id=matricula.id, oferta_disciplina=disciplina,
                    data_inicio=oferta.ano_letivo.data_inicio, data_fim=oferta.ano_letivo.data_fim,
                )
                celulas.append({
                    'disciplina': disciplina, 'periodos': por_periodo,
                    'media_final': mf, 'completa': completa, 'situacao': situacao,
                    'frequencia': frequencia,
                })
            resultado_anual = MotorMediasEscolares._resultado_global_anual(
                oferta_turma=oferta,
                celulas=celulas,
            )
            abaixo = [c for c in celulas if c.get('completa') and c.get('frequencia', {}).get('abaixo_minimo')]
            if resultado_anual.get('codigo') != 'incompleto' and abaixo:
                resultado_anual = {
                    'codigo': 'reprovado',
                    'rotulo': 'Reprovado',
                    'observacao': (
                        f"Frequência inferior ao mínimo em {len(abaixo)} disciplina(s). "
                        "Consulte a coluna de frequência."
                    ),
                }
            linhas.append({
                'matricula': matricula,
                'aluno': matricula.aluno,
                'celulas': celulas,
                'resultado_anual': resultado_anual,
            })
        return {
            'sucesso': True, 'mensagem': 'Pauta anual carregada com sucesso.',
            'oferta_turma': oferta, 'turma': oferta.turma, 'periodos': periodos,
            'disciplinas': disciplinas, 'linhas': linhas,
        }

    @staticmethod
    def resultado_anual_aluno(
        *,
        escola_id,
        matricula_id,
        utilizador,
    ):
        """
        Expõe o resultado anual individual para outros motores.

        Esta função NÃO recalcula regras anuais em paralelo.
        Ela reutiliza montar_pauta_anual(), garantindo que pauta,
        boletim e encerramento académico usem exatamente a mesma
        decisão de Aprovado/Reprovado/Recurso.
        """
        matricula = db.session.get(
            Matricula,
            matricula_id,
        )

        if (
            matricula is None
            or matricula.escola_id != escola_id
        ):
            return MotorMediasEscolares._erro(
                "Matrícula não encontrada."
            )

        if not matricula.turma_id:
            return MotorMediasEscolares._erro(
                "A matrícula não possui turma."
            )

        oferta = (
            db.session.execute(
                db.select(OfertaTurma).where(
                    OfertaTurma.escola_id == escola_id,
                    OfertaTurma.ano_letivo_id
                    == matricula.ano_letivo_id,
                    OfertaTurma.turma_id
                    == matricula.turma_id,
                    OfertaTurma.estado == "ativo",
                    OfertaTurma.arquivado_em.is_(None),
                )
            )
            .scalars()
            .first()
        )

        if oferta is None:
            return MotorMediasEscolares._erro(
                "Não existe oferta académica ativa para a turma da matrícula."
            )

        pauta = MotorMediasEscolares.montar_pauta_anual(
            escola_id=escola_id,
            oferta_turma_id=oferta.id,
            utilizador=utilizador,
        )

        if not pauta.get("sucesso"):
            return pauta

        linha = next(
            (
                item
                for item in pauta.get("linhas", [])
                if item["matricula"].id == matricula.id
            ),
            None,
        )

        if linha is None:
            return MotorMediasEscolares._erro(
                "O aluno não foi encontrado na pauta anual da turma."
            )

        resultado = linha.get("resultado_anual") or {}
        codigo = str(
            resultado.get("codigo") or "incompleto"
        ).strip().lower()
        observacao = str(
            resultado.get("observacao") or ""
        ).strip()

        # A pauta apresenta 'Aprovado' para transição legal com
        # disciplinas pendentes. Para o encerramento administrativo
        # preservamos essa distinção sem mudar a apresentação da pauta.
        resultado_final = codigo
        if (
            codigo == "aprovado"
            and "pendente" in MotorMediasEscolares._texto_normalizado(
                observacao
            )
        ):
            resultado_final = "transita_pendente"

        celulas = linha.get("celulas", [])
        positivas = sum(
            1
            for celula in celulas
            if celula.get("situacao") == "aprovado"
        )
        negativas = sum(
            1
            for celula in celulas
            if celula.get("situacao") == "reprovado"
        )
        incompletas = sum(
            1
            for celula in celulas
            if not celula.get("completa")
            or celula.get("situacao") == "incompleto"
        )

        detalhes = []
        for celula in celulas:
            disciplina_item = celula.get("disciplina")
            disciplina = getattr(
                disciplina_item,
                "disciplina",
                None,
            )
            detalhes.append({
                "oferta_turma_disciplina_id": getattr(
                    disciplina_item,
                    "id",
                    None,
                ),
                "disciplina_id": getattr(
                    disciplina,
                    "id",
                    None,
                ),
                "disciplina": getattr(
                    disciplina,
                    "nome",
                    None,
                ),
                "media_final": (
                    str(celula.get("media_final"))
                    if celula.get("media_final") is not None
                    else None
                ),
                "situacao": celula.get("situacao"),
                "completa": bool(celula.get("completa")),
                "frequencia_percentual": (
                    str(
                        (celula.get("frequencia") or {}).get(
                            "percentual"
                        )
                    )
                    if (celula.get("frequencia") or {}).get(
                        "percentual"
                    ) is not None
                    else None
                ),
                "frequencia_abaixo_minimo": bool(
                    (celula.get("frequencia") or {}).get(
                        "abaixo_minimo"
                    )
                ),
            })

        return {
            "sucesso": True,
            "mensagem": "Resultado anual individual carregado com sucesso.",
            "resultado_final": resultado_final,
            "resultado": resultado_final,
            "rotulo": resultado.get("rotulo"),
            "observacao": observacao,
            "total_disciplinas": len(celulas),
            "disciplinas_positivas": positivas,
            "disciplinas_negativas": negativas,
            "disciplinas_incompletas": incompletas,
            "detalhes": detalhes,
            "oferta_turma_id": oferta.id,
            "matricula_id": matricula.id,
        }

