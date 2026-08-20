from datetime import date, datetime, timezone

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    AnoLetivo,
    AulaRealizada,
    FrequenciaAluno,
    Funcionario,
    HorarioAula,
    JustificativaFalta,
    HistoricoChamada,
    Matricula,
    OfertaTurmaDisciplina,
    PeriodoLetivo,
)


class MotorFrequenciaEscolar:
    """
    Motor de Presenças e Faltas.

    Regras:
    - a frequência nasce de um HorarioAula existente;
    - Professor opera somente aulas das disciplinas atribuídas a ele;
    - Direção consulta, mas não lança frequência;
    - somente matrículas ativas da mesma turma/ano entram na chamada;
    - uma frequência por aluno e aula realizada;
    - aula futura não pode receber frequência;
    - a data deve corresponder ao dia semanal do HorarioAula;
    - aula fechada não aceita alterações.
    """

    PERFIL_PROFESSOR = "PROFESSOR"

    @staticmethod
    def _erro(mensagem):
        return {"sucesso": False, "mensagem": mensagem}

    @staticmethod
    def _auditar(*, aula, acao, utilizador, estado_anterior=None, estado_novo=None, motivo=None, detalhes=None):
        db.session.add(HistoricoChamada(
            escola_id=aula.escola_id,
            aula_realizada_id=aula.id,
            acao=acao,
            estado_anterior=estado_anterior,
            estado_novo=estado_novo,
            motivo=(str(motivo).strip() if motivo else None),
            detalhes=detalhes,
            utilizador_id=getattr(utilizador, "id", None),
        ))

    @staticmethod
    def _perfil_codigo(utilizador):
        perfil = getattr(utilizador, "perfil", None)
        return str(getattr(perfil, "codigo", "") or "").strip().upper()

    @staticmethod
    def e_professor(utilizador):
        return MotorFrequenciaEscolar._perfil_codigo(utilizador) == "PROFESSOR"

    @staticmethod
    def funcionario_do_utilizador(*, escola_id, utilizador):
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
    def professor_do_utilizador(*, escola_id, utilizador):
        if not MotorFrequenciaEscolar.e_professor(utilizador):
            return None
        return MotorFrequenciaEscolar.funcionario_do_utilizador(
            escola_id=escola_id,
            utilizador=utilizador,
        )

    @staticmethod
    def pode_monitorar(utilizador):
        if MotorFrequenciaEscolar.e_professor(utilizador):
            return True
        return bool(utilizador and utilizador.possui_permissao("ACADEMICO_VER"))

    @staticmethod
    def _data(valor):
        if isinstance(valor, date):
            return valor
        try:
            return datetime.strptime(str(valor), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return None

    @staticmethod
    def periodo_da_data(*, ano_letivo_id, data_aula):
        return (
            db.session.execute(
                db.select(PeriodoLetivo).where(
                    PeriodoLetivo.ano_letivo_id == ano_letivo_id,
                    PeriodoLetivo.data_inicio <= data_aula,
                    PeriodoLetivo.data_fim >= data_aula,
                ).order_by(PeriodoLetivo.ordem.asc())
            )
            .scalars()
            .first()
        )

    @staticmethod
    def data_em_ano_letivo(*, escola_id, data_aula):
        """
        Indica se a data pertence a algum ano letivo da escola.

        Essa validação é usada antes de listar horários para evitar
        oferecer "Abrir chamada" em datas fora do calendário letivo.
        """
        data_aula = MotorFrequenciaEscolar._data(data_aula)
        if data_aula is None:
            return False

        return (
            db.session.execute(
                db.select(AnoLetivo.id).where(
                    AnoLetivo.escola_id == escola_id,
                    AnoLetivo.data_inicio <= data_aula,
                    AnoLetivo.data_fim >= data_aula,
                )
            ).first()
            is not None
        )

    @staticmethod
    def horarios_do_dia(*, escola_id, data_aula, utilizador):
        data_aula = MotorFrequenciaEscolar._data(data_aula)
        if data_aula is None:
            return []

        # Uma data fora do ano letivo não pode oferecer aulas para chamada.
        if not MotorFrequenciaEscolar.data_em_ano_letivo(
            escola_id=escola_id,
            data_aula=data_aula,
        ):
            return []

        consulta = (
            db.select(HorarioAula)
            .join(
                AnoLetivo,
                AnoLetivo.id == HorarioAula.ano_letivo_id,
            )
            .where(
                HorarioAula.escola_id == escola_id,
                HorarioAula.estado == "ativo",
                HorarioAula.arquivado_em.is_(None),
                HorarioAula.dia_semana == data_aula.isoweekday(),
                AnoLetivo.escola_id == escola_id,
                AnoLetivo.data_inicio <= data_aula,
                AnoLetivo.data_fim >= data_aula,
            )
        )

        if MotorFrequenciaEscolar.e_professor(utilizador):
            professor = MotorFrequenciaEscolar.professor_do_utilizador(
                escola_id=escola_id,
                utilizador=utilizador,
            )
            if professor is None:
                return []
            consulta = consulta.where(HorarioAula.professor_id == professor.id)

        return (
            db.session.execute(
                consulta.order_by(
                    HorarioAula.hora_inicio.asc(),
                    HorarioAula.turma_id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def pode_operar_horario(*, escola_id, horario, utilizador):
        if horario is None or horario.escola_id != escola_id:
            return False
        professor = MotorFrequenciaEscolar.professor_do_utilizador(
            escola_id=escola_id,
            utilizador=utilizador,
        )
        if professor is None:
            return False
        item = horario.oferta_turma_disciplina
        return bool(
            horario.professor_id == professor.id
            and item is not None
            and item.professor_id == professor.id
        )

    @staticmethod
    def abrir_aula(*, escola_id, horario_id, data_aula, utilizador):
        data_aula = MotorFrequenciaEscolar._data(data_aula)
        horario = db.session.get(HorarioAula, horario_id)

        if data_aula is None:
            return MotorFrequenciaEscolar._erro("Informe uma data de aula válida.")
        if data_aula > date.today():
            return MotorFrequenciaEscolar._erro(
                "Não é possível lançar frequência para uma aula futura."
            )
        if not MotorFrequenciaEscolar.pode_operar_horario(
            escola_id=escola_id,
            horario=horario,
            utilizador=utilizador,
        ):
            return MotorFrequenciaEscolar._erro(
                "Esta aula não pertence ao professor autenticado."
            )
        if horario.dia_semana != data_aula.isoweekday():
            return MotorFrequenciaEscolar._erro(
                "A data selecionada não corresponde ao dia semanal desta aula."
            )

        ano = db.session.get(AnoLetivo, horario.ano_letivo_id)
        if (
            ano is None
            or ano.escola_id != escola_id
            or data_aula < ano.data_inicio
            or data_aula > ano.data_fim
        ):
            return MotorFrequenciaEscolar._erro(
                "A data está fora do ano letivo da aula."
            )

        existente = (
            db.session.execute(
                db.select(AulaRealizada).where(
                    AulaRealizada.horario_aula_id == horario.id,
                    AulaRealizada.data_aula == data_aula,
                    AulaRealizada.arquivado_em.is_(None),
                )
            )
            .scalars()
            .first()
        )
        if existente:
            return {
                "sucesso": True,
                "mensagem": "A chamada desta aula já existe.",
                "objeto": existente,
            }

        aula = AulaRealizada(
            escola_id=escola_id,
            ano_letivo_id=horario.ano_letivo_id,
            horario_aula_id=horario.id,
            oferta_turma_id=horario.oferta_turma_id,
            oferta_turma_disciplina_id=horario.oferta_turma_disciplina_id,
            turma_id=horario.turma_id,
            professor_id=horario.professor_id,
            data_aula=data_aula,
            hora_inicio=horario.hora_inicio,
            hora_fim=horario.hora_fim,
            estado="aberta",
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(aula)
            db.session.flush()
            MotorFrequenciaEscolar._auditar(
                aula=aula, acao="abertura", utilizador=utilizador,
                estado_anterior=None, estado_novo="aberta",
                motivo="Chamada criada a partir do horário escolar.",
            )

            matriculas = (
                db.session.execute(
                    db.select(Matricula).where(
                        Matricula.escola_id == escola_id,
                        Matricula.ano_letivo_id == horario.ano_letivo_id,
                        Matricula.turma_id == horario.turma_id,
                        Matricula.estado == "ativa",
                    ).order_by(Matricula.aluno_id.asc())
                )
                .scalars()
                .all()
            )

            for matricula in matriculas:
                db.session.add(
                    FrequenciaAluno(
                        escola_id=escola_id,
                        aula_realizada_id=aula.id,
                        matricula_id=matricula.id,
                        aluno_id=matricula.aluno_id,
                        situacao="presente",
                        registado_por_id=utilizador.id,
                    )
                )

            db.session.commit()
            return {
                "sucesso": True,
                "mensagem": f"Chamada aberta com {len(matriculas)} aluno(s).",
                "objeto": aula,
            }
        except IntegrityError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("A chamada desta aula já foi criada.")
        except SQLAlchemyError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("Não foi possível abrir a chamada.")

    @staticmethod
    def obter_aula(*, escola_id, aula_id):
        aula = db.session.get(AulaRealizada, aula_id)
        if aula is None or aula.escola_id != escola_id or aula.arquivado_em is not None:
            return None
        return aula

    @staticmethod
    def pode_operar_aula(*, escola_id, aula, utilizador):
        if aula is None or aula.escola_id != escola_id:
            return False
        professor = MotorFrequenciaEscolar.professor_do_utilizador(
            escola_id=escola_id,
            utilizador=utilizador,
        )
        return bool(professor and aula.professor_id == professor.id)

    @staticmethod
    def guardar_frequencia(*, escola_id, aula_id, dados, utilizador):
        aula = MotorFrequenciaEscolar.obter_aula(escola_id=escola_id, aula_id=aula_id)
        if aula is None:
            return MotorFrequenciaEscolar._erro("Aula inválida.")
        if not MotorFrequenciaEscolar.pode_operar_aula(
            escola_id=escola_id, aula=aula, utilizador=utilizador
        ):
            return MotorFrequenciaEscolar._erro(
                "Apenas o professor responsável pode alterar esta chamada."
            )
        if aula.estado == "fechada":
            return MotorFrequenciaEscolar._erro(
                "A chamada está fechada e não pode ser alterada."
            )

        validas = {"presente", "falta"}
        try:
            for freq in aula.frequencias:
                # Uma falta formalmente justificada pela Direção não pode
                # ser desfeita pelo professor durante a chamada.
                if freq.situacao == "falta_justificada":
                    continue
                situacao = str(dados.get(f"situacao_{freq.id}") or "").strip()
                if situacao not in validas:
                    return MotorFrequenciaEscolar._erro(
                        f"Situação inválida para {freq.aluno.nome_completo}."
                    )
                freq.situacao = situacao
                freq.observacoes = (
                    str(dados.get(f"observacao_{freq.id}") or "").strip() or None
                )
                freq.registado_por_id = utilizador.id
                freq.justificado_por_id = None
                freq.justificado_em = None

            aula.conteudo_lecionado = (
                str(dados.get("conteudo_lecionado") or "").strip() or None
            )
            aula.observacoes = str(dados.get("observacoes") or "").strip() or None
            aula.atualizado_em = datetime.now(timezone.utc)
            db.session.commit()
            return {"sucesso": True, "mensagem": "Frequência guardada com sucesso."}
        except SQLAlchemyError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("Não foi possível guardar a frequência.")

    @staticmethod
    def pode_justificar(utilizador):
        return bool(
            utilizador
            and not MotorFrequenciaEscolar.e_professor(utilizador)
            and utilizador.possui_permissao("ACADEMICO_GERIR")
        )

    @staticmethod
    def justificar_falta(*, escola_id, frequencia_id, dados, utilizador):
        if not MotorFrequenciaEscolar.pode_justificar(utilizador):
            return MotorFrequenciaEscolar._erro(
                "Apenas a Direção/gestão académica pode validar justificações."
            )
        freq = db.session.get(FrequenciaAluno, frequencia_id)
        if freq is None or freq.escola_id != escola_id:
            return MotorFrequenciaEscolar._erro("Registo de frequência inválido.")
        if freq.situacao == "presente":
            return MotorFrequenciaEscolar._erro("Uma presença não pode ser justificada como falta.")
        motivo = str(dados.get("motivo") or "").strip()
        if not motivo:
            return MotorFrequenciaEscolar._erro("Informe o motivo da justificação.")
        try:
            # Cancela a justificação aprovada anterior, caso exista.
            for j in freq.justificativas:
                if j.estado == "aprovada":
                    j.estado = "cancelada"
                    j.cancelado_em = datetime.now(timezone.utc)
            j = JustificativaFalta(
                escola_id=escola_id,
                frequencia_aluno_id=freq.id,
                motivo=motivo,
                descricao=str(dados.get("descricao") or "").strip() or None,
                documento_referencia=str(dados.get("documento_referencia") or "").strip() or None,
                estado="aprovada",
                registado_por_id=utilizador.id,
                analisado_por_id=utilizador.id,
                analisado_em=datetime.now(timezone.utc),
            )
            db.session.add(j)
            freq.situacao = "falta_justificada"
            freq.justificado_por_id = utilizador.id
            freq.justificado_em = datetime.now(timezone.utc)
            db.session.commit()
            return {"sucesso": True, "mensagem": "Falta justificada formalmente."}
        except SQLAlchemyError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("Não foi possível registar a justificação.")

    @staticmethod
    def reverter_justificacao(*, escola_id, frequencia_id, utilizador):
        if not MotorFrequenciaEscolar.pode_justificar(utilizador):
            return MotorFrequenciaEscolar._erro("Sem permissão para reverter justificações.")
        freq = db.session.get(FrequenciaAluno, frequencia_id)
        if freq is None or freq.escola_id != escola_id:
            return MotorFrequenciaEscolar._erro("Registo de frequência inválido.")
        try:
            for j in freq.justificativas:
                if j.estado == "aprovada":
                    j.estado = "cancelada"
                    j.cancelado_em = datetime.now(timezone.utc)
            if freq.situacao == "falta_justificada":
                freq.situacao = "falta"
            freq.justificado_por_id = None
            freq.justificado_em = None
            MotorFrequenciaEscolar._auditar(
                aula=freq.aula_realizada, acao="reversao_justificacao", utilizador=utilizador,
                estado_anterior="falta_justificada", estado_novo="falta",
                motivo="Justificação revertida pela Direção.",
                detalhes={"frequencia_id": freq.id, "aluno_id": freq.aluno_id},
            )
            db.session.commit()
            return {"sucesso": True, "mensagem": "Justificação revertida; a falta voltou a ser não justificada."}
        except SQLAlchemyError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("Não foi possível reverter a justificação.")

    @staticmethod
    def fechar_aula(*, escola_id, aula_id, utilizador):
        aula = MotorFrequenciaEscolar.obter_aula(escola_id=escola_id, aula_id=aula_id)
        if aula is None:
            return MotorFrequenciaEscolar._erro("Aula inválida.")
        if not MotorFrequenciaEscolar.pode_operar_aula(
            escola_id=escola_id, aula=aula, utilizador=utilizador
        ):
            return MotorFrequenciaEscolar._erro(
                "Apenas o professor responsável pode fechar esta chamada."
            )
        if aula.estado == "fechada":
            return {"sucesso": True, "mensagem": "A chamada já está fechada."}
        try:
            anterior = aula.estado
            aula.estado = "fechada"
            aula.fechado_por_id = utilizador.id
            aula.fechado_em = datetime.now(timezone.utc)
            MotorFrequenciaEscolar._auditar(
                aula=aula, acao="fecho", utilizador=utilizador,
                estado_anterior=anterior, estado_novo="fechada",
                motivo="Chamada encerrada pelo professor responsável.",
            )
            db.session.commit()
            return {"sucesso": True, "mensagem": "Chamada fechada com sucesso."}
        except SQLAlchemyError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("Não foi possível fechar a chamada.")

    @staticmethod
    def listar_aulas(*, escola_id, utilizador, data_inicio=None, data_fim=None):
        consulta = db.select(AulaRealizada).where(
            AulaRealizada.escola_id == escola_id,
            AulaRealizada.arquivado_em.is_(None),
        )
        if MotorFrequenciaEscolar.e_professor(utilizador):
            professor = MotorFrequenciaEscolar.professor_do_utilizador(
                escola_id=escola_id, utilizador=utilizador
            )
            if professor is None:
                return []
            consulta = consulta.where(AulaRealizada.professor_id == professor.id)
        if data_inicio:
            consulta = consulta.where(AulaRealizada.data_aula >= data_inicio)
        if data_fim:
            consulta = consulta.where(AulaRealizada.data_aula <= data_fim)
        return (
            db.session.execute(
                consulta.order_by(
                    AulaRealizada.data_aula.desc(),
                    AulaRealizada.hora_inicio.asc(),
                )
            ).scalars().all()
        )

    @staticmethod
    def resumo(*, escola_id, utilizador, periodo_id=None):
        periodo = db.session.get(PeriodoLetivo, periodo_id) if periodo_id else None
        inicio = periodo.data_inicio if periodo else None
        fim = periodo.data_fim if periodo else None
        aulas = MotorFrequenciaEscolar.listar_aulas(
            escola_id=escola_id, utilizador=utilizador, data_inicio=inicio, data_fim=fim
        )
        totais = {"aulas": len(aulas), "presencas": 0, "faltas": 0, "justificadas": 0}
        por_aluno = {}
        por_disciplina = {}
        for aula in aulas:
            item = aula.oferta_turma_disciplina
            regra = item.matriz_disciplina if item is not None else None
            minimo = float(getattr(regra, "frequencia_minima_percentual", 75) or 75)
            conta_just = bool(getattr(regra, "faltas_justificadas_contam_limite", True))
            aplica = bool(getattr(regra, "reprova_por_frequencia", True))
            for freq in aula.frequencias:
                if freq.situacao == "presente": totais["presencas"] += 1
                elif freq.situacao == "falta": totais["faltas"] += 1
                elif freq.situacao == "falta_justificada": totais["justificadas"] += 1
                row = por_aluno.setdefault(freq.aluno_id, {"aluno": freq.aluno, "presencas": 0, "faltas": 0, "justificadas": 0, "total": 0})
                row["total"] += 1
                if freq.situacao == "presente": row["presencas"] += 1
                elif freq.situacao == "falta": row["faltas"] += 1
                else: row["justificadas"] += 1

                chave=(freq.matricula_id, aula.oferta_turma_disciplina_id)
                d=por_disciplina.setdefault(chave,{
                    "aluno":freq.aluno,"matricula":freq.matricula,"item":item,
                    "presencas":0,"faltas":0,"justificadas":0,"total":0,
                    "minimo":minimo,"aplica":aplica,"conta_justificadas":conta_just,
                })
                d["total"]+=1
                if freq.situacao=="presente": d["presencas"]+=1
                elif freq.situacao=="falta": d["faltas"]+=1
                else: d["justificadas"]+=1

        disciplinas=[]
        for d in por_disciplina.values():
            faltas_limite=d["faltas"]+(d["justificadas"] if d["conta_justificadas"] else 0)
            freq_pct=100.0 if d["total"]==0 else max(0.0, ((d["total"]-faltas_limite)/d["total"])*100.0)
            d["frequencia_percentual"]=round(freq_pct,1)
            if not d["aplica"]:
                d["estado"]="informativo"
            elif freq_pct < d["minimo"]:
                d["estado"]="abaixo_minimo"
            elif freq_pct < min(100.0,d["minimo"]+5):
                d["estado"]="atencao"
            else:
                d["estado"]="regular"
            disciplinas.append(d)
        disciplinas.sort(key=lambda r:(r["aluno"].nome_completo, r["item"].disciplina.nome if r["item"] else ""))
        return {"totais": totais, "alunos": list(por_aluno.values()), "disciplinas": disciplinas, "periodo": periodo}

    @staticmethod
    def reabrir_aula(*, escola_id, aula_id, motivo, utilizador):
        """Direção reabre uma chamada fechada para correção auditada."""
        if MotorFrequenciaEscolar.e_professor(utilizador) or not utilizador.possui_permissao("ACADEMICO_GERIR"):
            return MotorFrequenciaEscolar._erro("Apenas a Direção com permissão académica pode reabrir chamadas.")
        aula = MotorFrequenciaEscolar.obter_aula(escola_id=escola_id, aula_id=aula_id)
        if aula is None:
            return MotorFrequenciaEscolar._erro("Chamada inválida.")
        if aula.estado != "fechada":
            return MotorFrequenciaEscolar._erro("Somente chamadas fechadas podem ser reabertas.")
        motivo = str(motivo or "").strip()
        if len(motivo) < 5:
            return MotorFrequenciaEscolar._erro("Informe o motivo da reabertura.")
        try:
            aula.estado = "aberta"
            aula.fechado_por_id = None
            aula.fechado_em = None
            MotorFrequenciaEscolar._auditar(
                aula=aula, acao="reabertura", utilizador=utilizador,
                estado_anterior="fechada", estado_novo="aberta", motivo=motivo,
            )
            db.session.commit()
            return {"sucesso": True, "mensagem": "Chamada reaberta. O professor responsável já pode efetuar a correção."}
        except SQLAlchemyError:
            db.session.rollback()
            return MotorFrequenciaEscolar._erro("Não foi possível reabrir a chamada.")

    @staticmethod
    def filtros_relatorio(*, escola_id, utilizador):
        aulas = MotorFrequenciaEscolar.listar_aulas(escola_id=escola_id, utilizador=utilizador)
        turmas = {}
        disciplinas = {}
        alunos = {}
        for aula in aulas:
            if aula.turma:
                turmas[aula.turma.id] = aula.turma
            item = aula.oferta_turma_disciplina
            if item and item.disciplina:
                disciplinas[item.disciplina.id] = item.disciplina
            for f in aula.frequencias:
                alunos[f.aluno.id] = f.aluno
        return {
            "turmas": sorted(turmas.values(), key=lambda x: x.nome),
            "disciplinas": sorted(disciplinas.values(), key=lambda x: x.nome),
            "alunos": sorted(alunos.values(), key=lambda x: x.nome_completo),
        }

    @staticmethod
    def relatorio_assiduidade(*, escola_id, utilizador, periodo_id=None, mes=None, turma_id=None, disciplina_id=None, aluno_id=None):
        periodo = db.session.get(PeriodoLetivo, periodo_id) if periodo_id else None
        inicio = periodo.data_inicio if periodo else None
        fim = periodo.data_fim if periodo else None
        aulas = MotorFrequenciaEscolar.listar_aulas(
            escola_id=escola_id, utilizador=utilizador, data_inicio=inicio, data_fim=fim
        )
        if mes:
            try:
                ano, numero_mes = [int(v) for v in str(mes).split('-', 1)]
                aulas = [a for a in aulas if a.data_aula.year == ano and a.data_aula.month == numero_mes]
            except (ValueError, TypeError):
                pass
        if turma_id:
            aulas = [a for a in aulas if a.turma_id == int(turma_id)]
        if disciplina_id:
            aulas = [a for a in aulas if a.oferta_turma_disciplina and a.oferta_turma_disciplina.disciplina_id == int(disciplina_id)]

        linhas = {}
        pendentes = []
        for aula in aulas:
            item = aula.oferta_turma_disciplina
            regra = item.matriz_disciplina if item else None
            minimo = float(getattr(regra, "frequencia_minima_percentual", 75) or 75)
            aplica = bool(getattr(regra, "reprova_por_frequencia", True))
            conta_just = bool(getattr(regra, "faltas_justificadas_contam_limite", True))
            for f in aula.frequencias:
                if aluno_id and f.aluno_id != int(aluno_id):
                    continue
                chave=(f.matricula_id, aula.oferta_turma_disciplina_id)
                r=linhas.setdefault(chave,{
                    "aluno":f.aluno, "matricula":f.matricula, "turma":aula.turma, "item":item,
                    "total":0, "presencas":0, "faltas":0, "justificadas":0,
                    "minimo":minimo, "aplica":aplica, "conta_justificadas":conta_just,
                })
                r["total"] += 1
                if f.situacao == "presente": r["presencas"] += 1
                elif f.situacao == "falta":
                    r["faltas"] += 1
                    pendentes.append({"frequencia":f, "aula":aula})
                else: r["justificadas"] += 1

        resultado=[]
        for r in linhas.values():
            faltas_limite=r["faltas"]+(r["justificadas"] if r["conta_justificadas"] else 0)
            pct=100.0 if r["total"] == 0 else max(0.0, ((r["total"]-faltas_limite)/r["total"])*100.0)
            r["frequencia_percentual"] = round(pct,1)
            if not r["aplica"]: r["estado"] = "informativo"
            elif pct < r["minimo"]: r["estado"] = "abaixo_minimo"
            elif pct < min(100.0, r["minimo"]+5): r["estado"] = "atencao"
            else: r["estado"] = "regular"
            resultado.append(r)
        resultado.sort(key=lambda r:(r["turma"].nome if r["turma"] else "", r["aluno"].nome_completo, r["item"].disciplina.nome if r["item"] else ""))
        totais={
            "aulas":len(aulas),
            "registos":sum(r["total"] for r in resultado),
            "presencas":sum(r["presencas"] for r in resultado),
            "faltas":sum(r["faltas"] for r in resultado),
            "justificadas":sum(r["justificadas"] for r in resultado),
            "pendentes":len(pendentes),
            "alertas":sum(1 for r in resultado if r["estado"] in {"atencao","abaixo_minimo"}),
        }
        return {"linhas":resultado, "pendentes":pendentes, "totais":totais, "periodo":periodo, "aulas":aulas}

