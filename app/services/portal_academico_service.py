from decimal import Decimal

from app.extensions import db
from app.models import (
    Avaliacao,
    Disciplina,
    EncerramentoAcademico,
    Matricula,
    MediaPeriodoDisciplina,
    NotaAluno,
    OfertaTurma,
    OfertaTurmaDisciplina,
)

from app.services.motor_medias_escolares import MotorMediasEscolares


class PortalAcademicoService:
    @staticmethod
    def _rotulo_periodo(periodo):
        if periodo is None:
            return "Período"
        return (
            getattr(periodo, "nome", None)
            or getattr(periodo, "descricao", None)
            or getattr(periodo, "titulo", None)
            or f"Período {periodo.id}"
        )

    @staticmethod
    def _nome_disciplina(item):
        disciplina_id = getattr(item, "disciplina_id", None)
        if disciplina_id:
            disciplina = db.session.get(Disciplina, disciplina_id)
            if disciplina is not None:
                return (
                    getattr(disciplina, "nome", None)
                    or getattr(disciplina, "descricao", None)
                    or f"Disciplina {disciplina.id}"
                )
        relacao = getattr(item, "disciplina", None)
        if relacao is not None:
            return (
                getattr(relacao, "nome", None)
                or getattr(relacao, "descricao", None)
                or f"Disciplina {item.id}"
            )
        return f"Disciplina {item.id}"

    @staticmethod
    def _tipo_avaliacao(avaliacao):
        tipo = getattr(avaliacao, "tipo_avaliacao", None)
        if tipo is None:
            return "Avaliação"
        return (
            getattr(tipo, "nome", None)
            or getattr(tipo, "descricao", None)
            or getattr(tipo, "codigo", None)
            or "Avaliação"
        )

    @staticmethod
    def matriculas_do_aluno(*, escola_id, aluno_id):
        return (
            db.session.execute(
                db.select(Matricula)
                .where(
                    Matricula.escola_id == escola_id,
                    Matricula.aluno_id == aluno_id,
                )
                .order_by(
                    Matricula.ano_letivo_id.desc(),
                    Matricula.data_matricula.desc(),
                    Matricula.id.desc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def obter_matricula(*, escola_id, aluno_id, matricula_id=None):
        if matricula_id:
            return (
                db.session.execute(
                    db.select(Matricula).where(
                        Matricula.id == matricula_id,
                        Matricula.escola_id == escola_id,
                        Matricula.aluno_id == aluno_id,
                    )
                )
                .scalar_one_or_none()
            )
        matriculas = PortalAcademicoService.matriculas_do_aluno(
            escola_id=escola_id,
            aluno_id=aluno_id,
        )
        return matriculas[0] if matriculas else None

    @staticmethod
    def _oferta_turma(*, escola_id, matricula):
        if matricula is None or not matricula.turma_id:
            return None
        return (
            db.session.execute(
                db.select(OfertaTurma)
                .where(
                    OfertaTurma.escola_id == escola_id,
                    OfertaTurma.ano_letivo_id == matricula.ano_letivo_id,
                    OfertaTurma.turma_id == matricula.turma_id,
                    OfertaTurma.estado == "ativo",
                    OfertaTurma.arquivado_em.is_(None),
                )
                .order_by(OfertaTurma.id.desc())
            )
            .scalars()
            .first()
        )

    @staticmethod
    def _disciplinas(*, escola_id, oferta):
        if oferta is None:
            return []
        return (
            db.session.execute(
                db.select(OfertaTurmaDisciplina)
                .where(
                    OfertaTurmaDisciplina.escola_id == escola_id,
                    OfertaTurmaDisciplina.oferta_turma_id == oferta.id,
                    OfertaTurmaDisciplina.estado == "ativo",
                    OfertaTurmaDisciplina.arquivado_em.is_(None),
                )
                .order_by(
                    OfertaTurmaDisciplina.ordem.asc(),
                    OfertaTurmaDisciplina.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def montar(*, escola_id, aluno_id, matricula_id=None):
        matriculas = PortalAcademicoService.matriculas_do_aluno(
            escola_id=escola_id,
            aluno_id=aluno_id,
        )
        matricula = PortalAcademicoService.obter_matricula(
            escola_id=escola_id,
            aluno_id=aluno_id,
            matricula_id=matricula_id,
        )

        if matricula is None:
            return {
                "sucesso": True,
                "matriculas": matriculas,
                "matricula": None,
                "oferta": None,
                "periodos": [],
                "disciplinas": [],
                "periodos_detalhados": [],
                "avaliacoes": [],
                "celulas_anuais": [],
                "resultado_anual": {
                    "codigo": "incompleto",
                    "rotulo": "Sem resultado",
                    "observacao": "Não existe matrícula académica.",
                },
                "encerramento": None,
            }

        oferta = PortalAcademicoService._oferta_turma(
            escola_id=escola_id,
            matricula=matricula,
        )
        if oferta is None:
            return {
                "sucesso": True,
                "matriculas": matriculas,
                "matricula": matricula,
                "oferta": None,
                "periodos": [],
                "disciplinas": [],
                "periodos_detalhados": [],
                "avaliacoes": [],
                "celulas_anuais": [],
                "resultado_anual": {
                    "codigo": "incompleto",
                    "rotulo": "Em configuração",
                    "observacao": "A turma ainda não possui oferta académica ativa.",
                },
                "encerramento": None,
            }

        periodos = MotorMediasEscolares.periodos_do_ano(
            escola_id=escola_id,
            ano_letivo_id=matricula.ano_letivo_id,
        )
        disciplinas = PortalAcademicoService._disciplinas(
            escola_id=escola_id,
            oferta=oferta,
        )

        medias_lista = []
        if periodos and disciplinas:
            medias_lista = (
                db.session.execute(
                    db.select(MediaPeriodoDisciplina).where(
                        MediaPeriodoDisciplina.escola_id == escola_id,
                        MediaPeriodoDisciplina.matricula_id == matricula.id,
                        MediaPeriodoDisciplina.periodo_letivo_id.in_(
                            [p.id for p in periodos]
                        ),
                        MediaPeriodoDisciplina.oferta_turma_disciplina_id.in_(
                            [d.id for d in disciplinas]
                        ),
                    )
                )
                .scalars()
                .all()
            )

        medias = {
            (m.periodo_letivo_id, m.oferta_turma_disciplina_id): m
            for m in medias_lista
        }

        periodos_detalhados = []
        for periodo in periodos:
            celulas = []
            positivas = 0
            negativas = 0
            incompletas = 0

            for item in disciplinas:
                registo = medias.get((periodo.id, item.id))
                if registo is None or registo.media is None:
                    estado = "incompleto"
                    incompletas += 1
                elif registo.resultado == "aprovado":
                    estado = "aprovado"
                    positivas += 1
                elif registo.resultado == "reprovado":
                    estado = "reprovado"
                    negativas += 1
                else:
                    estado = "incompleto"
                    incompletas += 1

                frequencia = MotorMediasEscolares._frequencia_disciplina(
                    escola_id=escola_id,
                    matricula_id=matricula.id,
                    oferta_disciplina=item,
                    data_inicio=periodo.data_inicio,
                    data_fim=periodo.data_fim,
                )

                celulas.append({
                    "disciplina": item,
                    "disciplina_nome": PortalAcademicoService._nome_disciplina(item),
                    "resultado": registo,
                    "estado": estado,
                    "media": registo.media if registo is not None else None,
                    "nota_maxima": registo.nota_maxima if registo is not None else None,
                    "frequencia": frequencia,
                })

            resultado_trimestre = MotorMediasEscolares._resultado_global_trimestre(
                celulas=celulas
            )
            periodos_detalhados.append({
                "periodo": periodo,
                "rotulo": PortalAcademicoService._rotulo_periodo(periodo),
                "celulas": celulas,
                "positivas": positivas,
                "negativas": negativas,
                "incompletas": incompletas,
                "resultado": resultado_trimestre,
            })

        celulas_anuais = []
        for item in disciplinas:
            valores = []
            por_periodo = []

            for periodo in periodos:
                registo = medias.get((periodo.id, item.id))
                valor = registo.media if registo is not None else None
                por_periodo.append({
                    "periodo": periodo,
                    "media": valor,
                    "resultado": registo,
                })
                if valor is not None:
                    valores.append(Decimal(str(valor)))

            completa = bool(periodos) and len(valores) == len(periodos)
            media_final = None
            if valores:
                casas = int(
                    getattr(
                        getattr(oferta, "matriz_curricular", None),
                        "casas_decimais_media",
                        2,
                    )
                    or 2
                )
                media_final = MotorMediasEscolares._quantizar(
                    sum(valores, Decimal("0")) / Decimal(str(len(valores))),
                    casas,
                )

            regra = getattr(item, "matriz_disciplina", None)
            minima = Decimal(
                str(getattr(regra, "nota_minima_aprovacao", 10) or 10)
            )
            situacao = "incompleto"
            if completa and media_final is not None:
                situacao = "aprovado" if media_final >= minima else "reprovado"

            frequencia = MotorMediasEscolares._frequencia_disciplina(
                escola_id=escola_id,
                matricula_id=matricula.id,
                oferta_disciplina=item,
                data_inicio=oferta.ano_letivo.data_inicio,
                data_fim=oferta.ano_letivo.data_fim,
            )

            celulas_anuais.append({
                "disciplina": item,
                "disciplina_nome": PortalAcademicoService._nome_disciplina(item),
                "periodos": por_periodo,
                "media_final": media_final,
                "completa": completa,
                "situacao": situacao,
                "frequencia": frequencia,
            })

        resultado_anual = MotorMediasEscolares._resultado_global_anual(
            oferta_turma=oferta,
            celulas=celulas_anuais,
        )

        abaixo = [
            c for c in celulas_anuais
            if c.get("completa")
            and c.get("frequencia", {}).get("abaixo_minimo")
        ]
        if resultado_anual.get("codigo") != "incompleto" and abaixo:
            resultado_anual = {
                "codigo": "reprovado",
                "rotulo": "Reprovado",
                "observacao": (
                    f"Frequência inferior ao mínimo em {len(abaixo)} disciplina(s)."
                ),
            }

        encerramento = (
            db.session.execute(
                db.select(EncerramentoAcademico)
                .where(
                    EncerramentoAcademico.escola_id == escola_id,
                    EncerramentoAcademico.matricula_id == matricula.id,
                )
                .order_by(EncerramentoAcademico.id.desc())
            )
            .scalars()
            .first()
        )

        if encerramento is not None:
            codigo_final = (
                getattr(encerramento, "resultado_final", None)
                or getattr(encerramento, "situacao_final", None)
            )
            if codigo_final:
                codigo = str(codigo_final).strip().lower()
                rotulos = {
                    "aprovado": "Aprovado",
                    "reprovado": "Reprovado",
                    "recurso": "Recurso",
                    "incompleto": "Incompleto",
                }
                resultado_anual = {
                    "codigo": codigo,
                    "rotulo": rotulos.get(
                        codigo,
                        str(codigo_final).replace("_", " ").title(),
                    ),
                    "observacao": (
                        getattr(encerramento, "observacoes", None)
                        or "Resultado anual encerrado pela escola."
                    ),
                }

        avaliacoes = []
        if periodos and disciplinas:
            avaliacoes_obj = (
                db.session.execute(
                    db.select(Avaliacao)
                    .where(
                        Avaliacao.escola_id == escola_id,
                        Avaliacao.periodo_letivo_id.in_([p.id for p in periodos]),
                        Avaliacao.oferta_turma_disciplina_id.in_(
                            [d.id for d in disciplinas]
                        ),
                        Avaliacao.estado == "publicada",
                        Avaliacao.arquivado_em.is_(None),
                    )
                    .order_by(
                        Avaliacao.data_avaliacao.desc(),
                        Avaliacao.id.desc(),
                    )
                )
                .scalars()
                .all()
            )

            itens = {d.id: d for d in disciplinas}
            periodos_mapa = {p.id: p for p in periodos}

            for avaliacao in avaliacoes_obj:
                nota = (
                    db.session.execute(
                        db.select(NotaAluno).where(
                            NotaAluno.avaliacao_id == avaliacao.id,
                            NotaAluno.matricula_id == matricula.id,
                        )
                    )
                    .scalars()
                    .first()
                )
                if nota is None:
                    continue

                item = itens.get(avaliacao.oferta_turma_disciplina_id)
                periodo = periodos_mapa.get(avaliacao.periodo_letivo_id)

                avaliacoes.append({
                    "avaliacao": avaliacao,
                    "nota_obj": nota,
                    "nota": getattr(nota, "nota", None),
                    "ausente": bool(getattr(nota, "ausente", False)),
                    "justificada": bool(getattr(nota, "justificada", False)),
                    "disciplina": PortalAcademicoService._nome_disciplina(item),
                    "tipo": PortalAcademicoService._tipo_avaliacao(avaliacao),
                    "periodo": periodo,
                    "periodo_rotulo": PortalAcademicoService._rotulo_periodo(periodo),
                })

        return {
            "sucesso": True,
            "matriculas": matriculas,
            "matricula": matricula,
            "oferta": oferta,
            "periodos": periodos,
            "disciplinas": disciplinas,
            "periodos_detalhados": periodos_detalhados,
            "avaliacoes": avaliacoes,
            "celulas_anuais": celulas_anuais,
            "resultado_anual": resultado_anual,
            "encerramento": encerramento,
        }
