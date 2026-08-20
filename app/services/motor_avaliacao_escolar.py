from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    AnoLetivo,
    Avaliacao,
    FechoNotasPeriodo,
    Funcionario,
    HorarioAula,
    Matricula,
    NotaAluno,
    OfertaTurmaDisciplina,
    PeriodoLetivo,
    TipoAvaliacao,
)


class MotorAvaliacaoEscolar:
    """
    Motor de avaliações e notas.

    Regras centrais:
    - Diretor configura Tipos de Avaliação e consulta resultados;
    - Professor cria avaliações e lança notas somente nas disciplinas
      que lhe estão atribuídas em OfertaTurmaDisciplina;
    - uma avaliação só pode ser marcada numa data pertencente ao
      período letivo e num dia semanal em que a disciplina tenha aula;
    - sábado/domingo só são aceites se existir HorarioAula ativo para
      aquela disciplina nesse dia (exceção escolar explicitamente
      configurada no horário);
    - nota máxima vem da Matriz Curricular;
    - apenas alunos com matrícula ativa na turma entram no lançamento;
    - uma nota por matrícula/avaliação;
    - período fechado bloqueia alterações.
    """

    PERFIL_DIRETOR = "DIRETOR"
    PERFIL_PROFESSOR = "PROFESSOR"

    @staticmethod
    def _erro(mensagem):
        return {
            "sucesso": False,
            "mensagem": mensagem,
        }

    @staticmethod
    def _inteiro(valor):
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _decimal(valor):
        try:
            return Decimal(str(valor))
        except (
            InvalidOperation,
            TypeError,
            ValueError,
        ):
            return None

    @staticmethod
    def _perfil_codigo(utilizador):
        perfil = getattr(utilizador, "perfil", None)
        return str(
            getattr(perfil, "codigo", "") or ""
        ).strip().upper()

    @staticmethod
    def e_professor(utilizador):
        return (
            MotorAvaliacaoEscolar._perfil_codigo(utilizador)
            == MotorAvaliacaoEscolar.PERFIL_PROFESSOR
        )

    @staticmethod
    def e_diretor(utilizador):
        return (
            MotorAvaliacaoEscolar._perfil_codigo(utilizador)
            == MotorAvaliacaoEscolar.PERFIL_DIRETOR
        )

    @staticmethod
    def pode_monitorar(utilizador):
        """
        Diretor e demais perfis com ACADEMICO_VER podem consultar.
        Professor também pode entrar no núcleo, mas vê apenas as suas
        próprias atribuições/avaliações.
        """
        if MotorAvaliacaoEscolar.e_professor(utilizador):
            return True

        return bool(
            utilizador
            and utilizador.possui_permissao("ACADEMICO_VER")
        )

    @staticmethod
    def pode_gerir_tipos(utilizador):
        """Tipos de avaliação são configuração da Direção."""
        return MotorAvaliacaoEscolar.e_diretor(utilizador)

    @staticmethod
    def funcionario_do_utilizador(
        *,
        escola_id,
        utilizador,
    ):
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
    def professor_do_utilizador(
        *,
        escola_id,
        utilizador,
    ):
        if not MotorAvaliacaoEscolar.e_professor(utilizador):
            return None

        return MotorAvaliacaoEscolar.funcionario_do_utilizador(
            escola_id=escola_id,
            utilizador=utilizador,
        )

    # =========================================================
    # TIPOS DE AVALIAÇÃO
    # =========================================================

    @staticmethod
    def listar_tipos(
        *,
        escola_id,
        apenas_ativos=True,
    ):
        consulta = db.select(TipoAvaliacao).where(
            TipoAvaliacao.escola_id == escola_id,
            TipoAvaliacao.arquivado_em.is_(None),
        )

        if apenas_ativos:
            consulta = consulta.where(
                TipoAvaliacao.estado == "ativo"
            )

        return (
            db.session.execute(
                consulta.order_by(
                    TipoAvaliacao.ordem.asc(),
                    TipoAvaliacao.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def criar_tipo(
        *,
        escola_id,
        dados,
        utilizador,
    ):
        if not MotorAvaliacaoEscolar.pode_gerir_tipos(utilizador):
            return MotorAvaliacaoEscolar._erro(
                "Apenas o Diretor pode configurar tipos de avaliação."
            )

        codigo = str(
            dados.get("codigo") or ""
        ).strip().upper()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        peso = MotorAvaliacaoEscolar._decimal(
            dados.get("peso_percentual")
        )

        if not codigo or not nome:
            return MotorAvaliacaoEscolar._erro(
                "Informe código e nome do tipo de avaliação."
            )

        if peso is None or peso <= 0 or peso > 100:
            return MotorAvaliacaoEscolar._erro(
                "O peso deve estar entre 0 e 100."
            )

        tipo = TipoAvaliacao(
            escola_id=escola_id,
            codigo=codigo,
            nome=nome,
            peso_percentual=peso,
            ordem=(
                MotorAvaliacaoEscolar._inteiro(
                    dados.get("ordem")
                )
                or 0
            ),
            estado="ativo",
            observacoes=(
                str(
                    dados.get("observacoes") or ""
                ).strip()
                or None
            ),
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(tipo)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Tipo de avaliação criado com sucesso.",
                "objeto": tipo,
            }

        except IntegrityError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Já existe um tipo com este código ou nome."
            )

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível criar o tipo de avaliação."
            )

    @staticmethod
    def atualizar_tipo(
        *,
        escola_id,
        tipo_id,
        dados,
        utilizador,
    ):
        if not MotorAvaliacaoEscolar.pode_gerir_tipos(utilizador):
            return MotorAvaliacaoEscolar._erro(
                "Apenas o Diretor pode editar tipos de avaliação."
            )

        tipo = db.session.get(TipoAvaliacao, tipo_id)

        if (
            tipo is None
            or tipo.escola_id != escola_id
            or tipo.arquivado_em is not None
        ):
            return MotorAvaliacaoEscolar._erro(
                "Tipo de avaliação inválido."
            )

        codigo = str(
            dados.get("codigo") or ""
        ).strip().upper()
        nome = str(
            dados.get("nome") or ""
        ).strip()
        peso = MotorAvaliacaoEscolar._decimal(
            dados.get("peso_percentual")
        )
        ordem = MotorAvaliacaoEscolar._inteiro(
            dados.get("ordem")
        )

        if not codigo or not nome:
            return MotorAvaliacaoEscolar._erro(
                "Informe código e nome do tipo de avaliação."
            )

        if peso is None or peso <= 0 or peso > 100:
            return MotorAvaliacaoEscolar._erro(
                "O peso deve estar entre 0 e 100."
            )

        try:
            tipo.codigo = codigo
            tipo.nome = nome
            tipo.peso_percentual = peso
            tipo.ordem = ordem or 0
            tipo.observacoes = (
                str(
                    dados.get("observacoes") or ""
                ).strip()
                or None
            )
            tipo.atualizado_em = datetime.now(timezone.utc)

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Tipo de avaliação atualizado com sucesso.",
            }

        except IntegrityError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Já existe outro tipo com este código ou nome."
            )

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível atualizar o tipo de avaliação."
            )

    @staticmethod
    def alterar_estado_tipo(
        *,
        escola_id,
        tipo_id,
        utilizador,
    ):
        if not MotorAvaliacaoEscolar.pode_gerir_tipos(utilizador):
            return MotorAvaliacaoEscolar._erro(
                "Apenas o Diretor pode alterar tipos de avaliação."
            )

        tipo = db.session.get(TipoAvaliacao, tipo_id)

        if (
            tipo is None
            or tipo.escola_id != escola_id
            or tipo.arquivado_em is not None
        ):
            return MotorAvaliacaoEscolar._erro(
                "Tipo de avaliação inválido."
            )

        try:
            tipo.estado = (
                "inativo"
                if tipo.estado == "ativo"
                else "ativo"
            )
            tipo.atualizado_em = datetime.now(timezone.utc)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Tipo de avaliação ativado."
                    if tipo.estado == "ativo"
                    else "Tipo de avaliação inativado."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível alterar o estado do tipo de avaliação."
            )

    # =========================================================
    # CONTEXTO DO PROFESSOR
    # =========================================================

    @staticmethod
    def disciplinas_operacionais(
        *,
        escola_id,
        utilizador=None,
    ):
        consulta = db.select(OfertaTurmaDisciplina).where(
            OfertaTurmaDisciplina.escola_id == escola_id,
            OfertaTurmaDisciplina.estado == "ativo",
            OfertaTurmaDisciplina.arquivado_em.is_(None),
        )

        if utilizador is not None and MotorAvaliacaoEscolar.e_professor(utilizador):
            funcionario = MotorAvaliacaoEscolar.professor_do_utilizador(
                escola_id=escola_id,
                utilizador=utilizador,
            )

            if funcionario is None:
                return []

            consulta = consulta.where(
                OfertaTurmaDisciplina.professor_id == funcionario.id
            )

        return (
            db.session.execute(
                consulta.order_by(
                    OfertaTurmaDisciplina.ano_letivo_id.desc(),
                    OfertaTurmaDisciplina.oferta_turma_id.asc(),
                    OfertaTurmaDisciplina.ordem.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def dias_aula_por_disciplina(
        *,
        escola_id,
        itens,
    ):
        ids = [item.id for item in itens]

        if not ids:
            return {}

        horarios = (
            db.session.execute(
                db.select(HorarioAula).where(
                    HorarioAula.escola_id == escola_id,
                    HorarioAula.oferta_turma_disciplina_id.in_(ids),
                    HorarioAula.estado == "ativo",
                    HorarioAula.arquivado_em.is_(None),
                )
            )
            .scalars()
            .all()
        )

        resultado = {item_id: set() for item_id in ids}

        for horario in horarios:
            resultado.setdefault(
                horario.oferta_turma_disciplina_id,
                set(),
            ).add(horario.dia_semana)

        return {
            item_id: sorted(dias)
            for item_id, dias in resultado.items()
        }

    @staticmethod
    def periodos(
        *,
        escola_id,
    ):
        return (
            db.session.execute(
                db.select(PeriodoLetivo)
                .join(
                    AnoLetivo,
                    AnoLetivo.id == PeriodoLetivo.ano_letivo_id,
                )
                .where(
                    AnoLetivo.escola_id == escola_id,
                )
                .order_by(
                    PeriodoLetivo.ano_letivo_id.desc(),
                    PeriodoLetivo.ordem.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _validar_professor_da_disciplina(
        *,
        escola_id,
        item,
        utilizador,
    ):
        if not MotorAvaliacaoEscolar.e_professor(utilizador):
            return (
                False,
                "A criação e o lançamento de avaliações são exclusivos do Professor.",
            )

        funcionario = MotorAvaliacaoEscolar.professor_do_utilizador(
            escola_id=escola_id,
            utilizador=utilizador,
        )

        if funcionario is None:
            return (
                False,
                "A sua conta de Professor não está ligada a um funcionário ativo.",
            )

        if item.professor_id != funcionario.id:
            return (
                False,
                "Esta disciplina não está atribuída ao professor autenticado.",
            )

        return True, None

    @staticmethod
    def _validar_data_avaliacao(
        *,
        escola_id,
        item,
        periodo,
        data_avaliacao,
    ):
        if not (
            periodo.data_inicio
            <= data_avaliacao
            <= periodo.data_fim
        ):
            return (
                False,
                (
                    "A data da avaliação deve estar dentro do período letivo "
                    f"({periodo.data_inicio.strftime('%d/%m/%Y')} a "
                    f"{periodo.data_fim.strftime('%d/%m/%Y')})."
                ),
            )

        dia_semana = data_avaliacao.isoweekday()

        existe_aula = (
            db.session.execute(
                db.select(HorarioAula.id).where(
                    HorarioAula.escola_id == escola_id,
                    HorarioAula.ano_letivo_id == item.ano_letivo_id,
                    HorarioAula.oferta_turma_disciplina_id == item.id,
                    HorarioAula.dia_semana == dia_semana,
                    HorarioAula.estado == "ativo",
                    HorarioAula.arquivado_em.is_(None),
                )
            )
            .first()
            is not None
        )

        if not existe_aula:
            nomes = {
                1: "segunda-feira",
                2: "terça-feira",
                3: "quarta-feira",
                4: "quinta-feira",
                5: "sexta-feira",
                6: "sábado",
                7: "domingo",
            }

            return (
                False,
                (
                    f"Não existe aula desta disciplina na "
                    f"{nomes.get(dia_semana, 'data selecionada')}. "
                    "A avaliação só pode ser marcada num dia em que a "
                    "disciplina tenha aula no horário escolar."
                ),
            )

        return True, None

    # =========================================================
    # AVALIAÇÕES
    # =========================================================

    @staticmethod
    def criar_avaliacao(
        *,
        escola_id,
        dados,
        utilizador,
    ):
        item_id = MotorAvaliacaoEscolar._inteiro(
            dados.get("oferta_turma_disciplina_id")
        )
        periodo_id = MotorAvaliacaoEscolar._inteiro(
            dados.get("periodo_letivo_id")
        )
        tipo_id = MotorAvaliacaoEscolar._inteiro(
            dados.get("tipo_avaliacao_id")
        )

        item = db.session.get(OfertaTurmaDisciplina, item_id)
        periodo = db.session.get(PeriodoLetivo, periodo_id)
        tipo = db.session.get(TipoAvaliacao, tipo_id)

        if (
            item is None
            or item.escola_id != escola_id
            or item.estado != "ativo"
            or item.arquivado_em is not None
        ):
            return MotorAvaliacaoEscolar._erro(
                "Disciplina da turma inválida."
            )

        autorizado, mensagem = (
            MotorAvaliacaoEscolar._validar_professor_da_disciplina(
                escola_id=escola_id,
                item=item,
                utilizador=utilizador,
            )
        )

        if not autorizado:
            return MotorAvaliacaoEscolar._erro(mensagem)

        ano_periodo = (
            db.session.get(AnoLetivo, periodo.ano_letivo_id)
            if periodo is not None
            else None
        )

        if (
            periodo is None
            or ano_periodo is None
            or ano_periodo.escola_id != escola_id
            or periodo.ano_letivo_id != item.ano_letivo_id
        ):
            return MotorAvaliacaoEscolar._erro(
                "Período letivo incompatível com a turma."
            )

        if (
            tipo is None
            or tipo.escola_id != escola_id
            or not tipo.esta_ativo
        ):
            return MotorAvaliacaoEscolar._erro(
                "Tipo de avaliação inválido ou inativo."
            )

        matriz_item = item.matriz_disciplina

        if matriz_item is None:
            return MotorAvaliacaoEscolar._erro(
                "A disciplina não possui regra curricular."
            )

        try:
            data_avaliacao = datetime.strptime(
                dados.get("data_avaliacao"),
                "%Y-%m-%d",
            ).date()
        except (TypeError, ValueError):
            return MotorAvaliacaoEscolar._erro(
                "Informe uma data de avaliação válida."
            )

        data_valida, mensagem = (
            MotorAvaliacaoEscolar._validar_data_avaliacao(
                escola_id=escola_id,
                item=item,
                periodo=periodo,
                data_avaliacao=data_avaliacao,
            )
        )

        if not data_valida:
            return MotorAvaliacaoEscolar._erro(mensagem)

        codigo = str(
            dados.get("codigo") or ""
        ).strip().upper()
        nome = str(
            dados.get("nome") or ""
        ).strip()

        if not codigo or not nome:
            return MotorAvaliacaoEscolar._erro(
                "Informe código e nome da avaliação."
            )

        peso = MotorAvaliacaoEscolar._decimal(
            dados.get("peso_percentual")
        )

        if peso is None:
            peso = tipo.peso_percentual

        if peso <= 0 or peso > 100:
            return MotorAvaliacaoEscolar._erro(
                "O peso da avaliação deve estar entre 0 e 100."
            )

        avaliacao = Avaliacao(
            escola_id=escola_id,
            ano_letivo_id=item.ano_letivo_id,
            periodo_letivo_id=periodo.id,
            oferta_turma_disciplina_id=item.id,
            tipo_avaliacao_id=tipo.id,
            codigo=codigo,
            nome=nome,
            data_avaliacao=data_avaliacao,
            nota_maxima=matriz_item.nota_maxima,
            peso_percentual=peso,
            estado="rascunho",
            observacoes=(
                str(
                    dados.get("observacoes") or ""
                ).strip()
                or None
            ),
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(avaliacao)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Avaliação criada com sucesso.",
                "objeto": avaliacao,
            }

        except IntegrityError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Já existe uma avaliação com este código no ano letivo."
            )

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível criar a avaliação."
            )

    @staticmethod
    def listar_avaliacoes(
        *,
        escola_id,
        utilizador=None,
    ):
        consulta = db.select(Avaliacao).where(
            Avaliacao.escola_id == escola_id,
            Avaliacao.arquivado_em.is_(None),
        )

        if utilizador is not None and MotorAvaliacaoEscolar.e_professor(utilizador):
            funcionario = MotorAvaliacaoEscolar.professor_do_utilizador(
                escola_id=escola_id,
                utilizador=utilizador,
            )

            if funcionario is None:
                return []

            consulta = consulta.join(
                OfertaTurmaDisciplina,
                OfertaTurmaDisciplina.id
                == Avaliacao.oferta_turma_disciplina_id,
            ).where(
                OfertaTurmaDisciplina.professor_id == funcionario.id
            )

        return (
            db.session.execute(
                consulta.order_by(
                    Avaliacao.data_avaliacao.desc(),
                    Avaliacao.id.desc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def pode_operar_avaliacao(
        *,
        escola_id,
        avaliacao,
        utilizador,
    ):
        if (
            avaliacao is None
            or avaliacao.escola_id != escola_id
            or avaliacao.arquivado_em is not None
        ):
            return False

        item = avaliacao.oferta_turma_disciplina

        autorizado, _ = (
            MotorAvaliacaoEscolar._validar_professor_da_disciplina(
                escola_id=escola_id,
                item=item,
                utilizador=utilizador,
            )
        )

        return autorizado

    @staticmethod
    def alunos_da_avaliacao(
        *,
        escola_id,
        avaliacao,
    ):
        turma = (
            avaliacao
            .oferta_turma_disciplina
            .oferta_turma
            .turma
        )

        return (
            db.session.execute(
                db.select(Matricula).where(
                    Matricula.escola_id == escola_id,
                    Matricula.ano_letivo_id == avaliacao.ano_letivo_id,
                    Matricula.turma_id == turma.id,
                    Matricula.estado == "ativa",
                ).order_by(
                    Matricula.aluno_id.asc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def periodo_fechado(
        *,
        avaliacao,
    ):
        return (
            db.session.execute(
                db.select(FechoNotasPeriodo.id).where(
                    FechoNotasPeriodo.periodo_letivo_id
                    == avaliacao.periodo_letivo_id,
                    FechoNotasPeriodo.oferta_turma_disciplina_id
                    == avaliacao.oferta_turma_disciplina_id,
                    FechoNotasPeriodo.estado == "fechado",
                )
            )
            .first()
            is not None
        )

    # =========================================================
    # NOTAS
    # =========================================================

    @staticmethod
    def lancar_notas(
        *,
        escola_id,
        avaliacao_id,
        dados,
        utilizador,
    ):
        avaliacao = db.session.get(Avaliacao, avaliacao_id)

        if (
            avaliacao is None
            or avaliacao.escola_id != escola_id
            or avaliacao.arquivado_em is not None
        ):
            return MotorAvaliacaoEscolar._erro(
                "Avaliação inválida."
            )

        if not MotorAvaliacaoEscolar.pode_operar_avaliacao(
            escola_id=escola_id,
            avaliacao=avaliacao,
            utilizador=utilizador,
        ):
            return MotorAvaliacaoEscolar._erro(
                "Somente o professor responsável pela disciplina pode lançar notas."
            )

        if MotorAvaliacaoEscolar.periodo_fechado(
            avaliacao=avaliacao
        ):
            return MotorAvaliacaoEscolar._erro(
                "As notas deste período já estão fechadas."
            )

        matriculas = MotorAvaliacaoEscolar.alunos_da_avaliacao(
            escola_id=escola_id,
            avaliacao=avaliacao,
        )

        try:
            for matricula in matriculas:
                chave = f"nota_{matricula.id}"

                ausente = (
                    dados.get(f"ausente_{matricula.id}")
                    == "1"
                )
                justificada = (
                    dados.get(f"justificada_{matricula.id}")
                    == "1"
                )
                valor_texto = (
                    dados.get(chave) or ""
                ).strip()

                nota = None

                if not ausente:
                    if not valor_texto:
                        continue

                    nota = MotorAvaliacaoEscolar._decimal(
                        valor_texto
                    )

                    if (
                        nota is None
                        or nota < 0
                        or nota > avaliacao.nota_maxima
                    ):
                        db.session.rollback()
                        return MotorAvaliacaoEscolar._erro(
                            (
                                f"Nota inválida para "
                                f"{matricula.aluno.nome_completo}. "
                                f"A escala é de 0 a "
                                f"{avaliacao.nota_maxima}."
                            )
                        )

                existente = (
                    db.session.execute(
                        db.select(NotaAluno).where(
                            NotaAluno.avaliacao_id == avaliacao.id,
                            NotaAluno.matricula_id == matricula.id,
                        )
                    )
                    .scalars()
                    .first()
                )

                if existente is None:
                    existente = NotaAluno(
                        escola_id=escola_id,
                        avaliacao_id=avaliacao.id,
                        matricula_id=matricula.id,
                        aluno_id=matricula.aluno_id,
                        lancado_por_id=utilizador.id,
                    )
                    db.session.add(existente)

                existente.nota = nota
                existente.ausente = ausente
                existente.justificada = (
                    justificada if ausente else False
                )
                existente.estado = "lancada"
                existente.lancado_por_id = utilizador.id
                existente.atualizado_em = datetime.now(timezone.utc)

            db.session.commit()

            if avaliacao.estado == "publicada":
                from app.services.motor_medias_escolares import (
                    MotorMediasEscolares,
                )
                MotorMediasEscolares.recalcular_apos_avaliacao(
                    avaliacao=avaliacao,
                    utilizador=utilizador,
                )

            return {
                "sucesso": True,
                "mensagem": "Notas guardadas com sucesso.",
            }

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível guardar as notas."
            )

    @staticmethod
    def publicar_avaliacao(
        *,
        escola_id,
        avaliacao_id,
        utilizador,
    ):
        avaliacao = db.session.get(Avaliacao, avaliacao_id)

        if (
            avaliacao is None
            or avaliacao.escola_id != escola_id
        ):
            return MotorAvaliacaoEscolar._erro(
                "Avaliação inválida."
            )

        if not MotorAvaliacaoEscolar.pode_operar_avaliacao(
            escola_id=escola_id,
            avaliacao=avaliacao,
            utilizador=utilizador,
        ):
            return MotorAvaliacaoEscolar._erro(
                "Somente o professor responsável pode publicar esta avaliação."
            )

        try:
            avaliacao.estado = "publicada"
            avaliacao.publicado_por_id = utilizador.id
            avaliacao.publicado_em = datetime.now(timezone.utc)
            db.session.commit()

            from app.services.motor_medias_escolares import (
                MotorMediasEscolares,
            )
            MotorMediasEscolares.recalcular_apos_avaliacao(
                avaliacao=avaliacao,
                utilizador=utilizador,
            )

            return {
                "sucesso": True,
                "mensagem": (
                    "Avaliação publicada e resultados trimestrais atualizados."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível publicar a avaliação."
            )

    @staticmethod
    def fechar_periodo(
        *,
        escola_id,
        avaliacao_id,
        utilizador,
    ):
        avaliacao = db.session.get(Avaliacao, avaliacao_id)

        if (
            avaliacao is None
            or avaliacao.escola_id != escola_id
        ):
            return MotorAvaliacaoEscolar._erro(
                "Avaliação inválida."
            )

        if not MotorAvaliacaoEscolar.pode_operar_avaliacao(
            escola_id=escola_id,
            avaliacao=avaliacao,
            utilizador=utilizador,
        ):
            return MotorAvaliacaoEscolar._erro(
                "Somente o professor responsável pode fechar as notas desta disciplina."
            )

        existente = (
            db.session.execute(
                db.select(FechoNotasPeriodo).where(
                    FechoNotasPeriodo.periodo_letivo_id
                    == avaliacao.periodo_letivo_id,
                    FechoNotasPeriodo.oferta_turma_disciplina_id
                    == avaliacao.oferta_turma_disciplina_id,
                )
            )
            .scalars()
            .first()
        )

        if existente:
            return MotorAvaliacaoEscolar._erro(
                "Este período já está fechado para a disciplina."
            )

        from app.services.motor_medias_escolares import (
            MotorMediasEscolares,
        )
        recalculo = MotorMediasEscolares.calcular_turma_disciplina(
            escola_id=escola_id,
            periodo_id=avaliacao.periodo_letivo_id,
            oferta_disciplina_id=avaliacao.oferta_turma_disciplina_id,
            utilizador=utilizador,
        )

        if not recalculo["sucesso"]:
            return recalculo

        fecho = FechoNotasPeriodo(
            escola_id=escola_id,
            ano_letivo_id=avaliacao.ano_letivo_id,
            periodo_letivo_id=avaliacao.periodo_letivo_id,
            oferta_turma_disciplina_id=(
                avaliacao.oferta_turma_disciplina_id
            ),
            estado="fechado",
            fechado_por_id=utilizador.id,
        )

        try:
            db.session.add(fecho)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Período fechado para esta disciplina.",
            }

        except SQLAlchemyError:
            db.session.rollback()
            return MotorAvaliacaoEscolar._erro(
                "Não foi possível fechar o período."
            )
