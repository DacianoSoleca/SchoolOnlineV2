from datetime import (
    datetime,
    timedelta,
    timezone,
)

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    HorarioAula,
    OfertaTurma,
    OfertaTurmaDisciplina,
    Sala,
    TurnoEscolar,
    Turma,
)


class MotorHorarioEscolar:
    """
    Motor permanente do horário escolar semanal.

    Uma entrada de HorarioAula representa um tempo/aula.
    A duração vem de OfertaTurmaDisciplina.duracao_aula_minutos.
    """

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
        except (
            TypeError,
            ValueError,
        ):
            return None

    @staticmethod
    def _hora(valor):
        try:
            return datetime.strptime(
                str(valor),
                "%H:%M",
            ).time()
        except (
            TypeError,
            ValueError,
        ):
            return None

    @staticmethod
    def _somar_minutos(
        hora,
        minutos,
    ):
        base = datetime.combine(
            datetime.today(),
            hora,
        )

        return (
            base
            + timedelta(
                minutes=minutos
            )
        ).time()

    @staticmethod
    def listar_turnos(
        *,
        escola_id,
    ):
        return (
            db.session.execute(
                db.select(
                    TurnoEscolar
                ).where(
                    TurnoEscolar.escola_id
                    == escola_id,
                    TurnoEscolar.arquivado_em
                    .is_(None),
                ).order_by(
                    TurnoEscolar.ordem.asc(),
                    TurnoEscolar.hora_inicio.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def criar_turno(
        *,
        escola_id,
        dados,
        utilizador,
    ):
        codigo = str(
            dados.get("codigo") or ""
        ).strip().lower()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        hora_inicio = (
            MotorHorarioEscolar._hora(
                dados.get("hora_inicio")
            )
        )

        hora_fim = (
            MotorHorarioEscolar._hora(
                dados.get("hora_fim")
            )
        )

        if not codigo:
            return MotorHorarioEscolar._erro(
                "Informe o código do turno."
            )

        if not nome:
            return MotorHorarioEscolar._erro(
                "Informe o nome do turno."
            )

        if (
            hora_inicio is None
            or hora_fim is None
            or hora_fim <= hora_inicio
        ):
            return MotorHorarioEscolar._erro(
                "Informe uma janela horária válida."
            )

        existente = (
            db.session.execute(
                db.select(
                    TurnoEscolar.id
                ).where(
                    TurnoEscolar.escola_id
                    == escola_id,
                    db.or_(
                        TurnoEscolar.codigo
                        == codigo,
                        TurnoEscolar.nome
                        == nome,
                    ),
                )
            )
            .first()
        )

        if existente:
            return MotorHorarioEscolar._erro(
                "Já existe um turno com este código ou nome."
            )

        turno = TurnoEscolar(
            escola_id=escola_id,
            codigo=codigo,
            nome=nome,
            hora_inicio=hora_inicio,
            hora_fim=hora_fim,
            ordem=(
                MotorHorarioEscolar._inteiro(
                    dados.get("ordem")
                )
                or 0
            ),
            estado="ativo",
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(turno)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Turno criado com sucesso."
                ),
                "objeto": turno,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorHorarioEscolar._erro(
                "Já existe um turno com este código ou nome."
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorHorarioEscolar._erro(
                "Não foi possível criar o turno."
            )

    @staticmethod
    def atualizar_turno(
        *,
        escola_id,
        turno_id,
        dados,
    ):
        turno = db.session.get(
            TurnoEscolar,
            turno_id,
        )

        if (
            turno is None
            or turno.escola_id
            != escola_id
            or turno.arquivado_em
            is not None
        ):
            return MotorHorarioEscolar._erro(
                "Turno inválido."
            )

        codigo = str(
            dados.get("codigo") or ""
        ).strip().lower()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        hora_inicio = (
            MotorHorarioEscolar._hora(
                dados.get("hora_inicio")
            )
        )

        hora_fim = (
            MotorHorarioEscolar._hora(
                dados.get("hora_fim")
            )
        )

        if (
            not codigo
            or not nome
            or hora_inicio is None
            or hora_fim is None
            or hora_fim <= hora_inicio
        ):
            return MotorHorarioEscolar._erro(
                "Dados do turno inválidos."
            )

        # Não permitir reduzir o turno de forma a deixar
        # aulas existentes fora da janela.
        conflito_aula = (
            db.session.execute(
                db.select(
                    HorarioAula
                )
                .join(
                    Turma,
                    Turma.id
                    == HorarioAula.turma_id,
                )
                .where(
                    HorarioAula.escola_id
                    == escola_id,
                    HorarioAula.estado
                    == "ativo",
                    HorarioAula.arquivado_em
                    .is_(None),
                    Turma.turno
                    == turno.codigo,
                    db.or_(
                        HorarioAula.hora_inicio
                        < hora_inicio,
                        HorarioAula.hora_fim
                        > hora_fim,
                    ),
                )
            )
            .scalars()
            .first()
        )

        if conflito_aula:
            return MotorHorarioEscolar._erro(
                (
                    "Existem aulas ativas fora da nova "
                    "janela horária pretendida."
                )
            )

        try:
            turno.codigo = codigo
            turno.nome = nome
            turno.hora_inicio = hora_inicio
            turno.hora_fim = hora_fim
            turno.ordem = (
                MotorHorarioEscolar._inteiro(
                    dados.get("ordem")
                )
                or 0
            )
            turno.atualizado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Turno atualizado com sucesso."
                ),
            }

        except IntegrityError:
            db.session.rollback()

            return MotorHorarioEscolar._erro(
                "Já existe outro turno com este código ou nome."
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorHorarioEscolar._erro(
                "Não foi possível atualizar o turno."
            )

    @staticmethod
    def disciplinas_operacionais(
        *,
        escola_id,
    ):
        return (
            db.session.execute(
                db.select(
                    OfertaTurmaDisciplina
                )
                .join(
                    OfertaTurma,
                    OfertaTurma.id
                    == OfertaTurmaDisciplina
                    .oferta_turma_id,
                )
                .where(
                    OfertaTurmaDisciplina.escola_id
                    == escola_id,
                    OfertaTurmaDisciplina.estado
                    == "ativo",
                    OfertaTurmaDisciplina.arquivado_em
                    .is_(None),
                    OfertaTurma.estado
                    == "ativo",
                    OfertaTurma.arquivado_em
                    .is_(None),
                )
                .order_by(
                    OfertaTurmaDisciplina
                    .ano_letivo_id.asc(),
                    OfertaTurmaDisciplina
                    .oferta_turma_id.asc(),
                    OfertaTurmaDisciplina
                    .ordem.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def listar_horarios(
        *,
        escola_id,
        turma_id=None,
    ):
        consulta = (
            db.select(
                HorarioAula
            ).where(
                HorarioAula.escola_id
                == escola_id,
                HorarioAula.arquivado_em
                .is_(None),
                HorarioAula.estado
                == "ativo",
            )
        )

        if turma_id:
            consulta = consulta.where(
                HorarioAula.turma_id
                == turma_id
            )

        return (
            db.session.execute(
                consulta.order_by(
                    HorarioAula.turma_id.asc(),
                    HorarioAula.dia_semana.asc(),
                    HorarioAula.hora_inicio.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _tem_sobreposicao(
        *,
        escola_id,
        ano_letivo_id,
        dia_semana,
        hora_inicio,
        hora_fim,
        turma_id=None,
        professor_id=None,
        sala_id=None,
        ignorar_horario_id=None,
    ):
        consulta = (
            db.select(
                HorarioAula
            ).where(
                HorarioAula.escola_id
                == escola_id,
                HorarioAula.ano_letivo_id
                == ano_letivo_id,
                HorarioAula.dia_semana
                == dia_semana,
                HorarioAula.estado
                == "ativo",
                HorarioAula.arquivado_em
                .is_(None),
                HorarioAula.hora_inicio
                < hora_fim,
                HorarioAula.hora_fim
                > hora_inicio,
            )
        )

        if ignorar_horario_id:
            consulta = consulta.where(
                HorarioAula.id
                != ignorar_horario_id
            )

        filtros_recursos = []

        if turma_id:
            filtros_recursos.append(
                HorarioAula.turma_id
                == turma_id
            )

        if professor_id:
            filtros_recursos.append(
                HorarioAula.professor_id
                == professor_id
            )

        if sala_id:
            filtros_recursos.append(
                HorarioAula.sala_id
                == sala_id
            )

        if not filtros_recursos:
            return None

        consulta = consulta.where(
            db.or_(
                *filtros_recursos
            )
        )

        return (
            db.session.execute(
                consulta
            )
            .scalars()
            .first()
        )

    @staticmethod
    def criar_aula(
        *,
        escola_id,
        oferta_turma_disciplina_id,
        dia_semana,
        hora_inicio,
        hora_fim,
        observacoes,
        utilizador,
    ):
        item_id = (
            MotorHorarioEscolar._inteiro(
                oferta_turma_disciplina_id
            )
        )

        dia = (
            MotorHorarioEscolar._inteiro(
                dia_semana
            )
        )

        inicio = (
            MotorHorarioEscolar._hora(
                hora_inicio
            )
        )

        fim = (
            MotorHorarioEscolar._hora(
                hora_fim
            )
        )

        if (
            item_id is None
            or dia is None
            or dia < 1
            or dia > 7
            or inicio is None
            or fim is None
            or fim <= inicio
        ):
            return MotorHorarioEscolar._erro(
                "Dados do horário inválidos."
            )

        item = db.session.get(
            OfertaTurmaDisciplina,
            item_id,
        )

        if (
            item is None
            or item.escola_id != escola_id
            or item.estado != "ativo"
            or item.arquivado_em is not None
        ):
            return MotorHorarioEscolar._erro(
                "Disciplina operacional inválida."
            )

        oferta_turma = item.oferta_turma

        if (
            oferta_turma is None
            or oferta_turma.estado != "ativo"
            or oferta_turma.arquivado_em
            is not None
        ):
            return MotorHorarioEscolar._erro(
                "A turma não possui plano académico ativo."
            )

        turma = oferta_turma.turma

        if (
            turma is None
            or turma.estado != "ativo"
            or turma.arquivado_em
            is not None
        ):
            return MotorHorarioEscolar._erro(
                "Turma inválida."
            )

        if not turma.turno:
            return MotorHorarioEscolar._erro(
                "Defina primeiro o turno da turma."
            )

        turno = (
            db.session.execute(
                db.select(
                    TurnoEscolar
                ).where(
                    TurnoEscolar.escola_id
                    == escola_id,
                    TurnoEscolar.codigo
                    == turma.turno,
                    TurnoEscolar.estado
                    == "ativo",
                    TurnoEscolar.arquivado_em
                    .is_(None),
                )
            )
            .scalars()
            .first()
        )

        if turno is None:
            return MotorHorarioEscolar._erro(
                (
                    f"Configure a janela do turno "
                    f"'{turma.turno}' antes de criar aulas."
                )
            )

        if (
            item.duracao_aula_minutos is None
            or item.duracao_aula_minutos <= 0
        ):
            return MotorHorarioEscolar._erro(
                (
                    "A disciplina não possui duração "
                    "de aula válida na matriz."
                )
            )

        inicio_dt = datetime.combine(
            datetime.today(),
            inicio,
        )

        fim_dt = datetime.combine(
            datetime.today(),
            fim,
        )

        duracao_real = int(
            (
                fim_dt
                - inicio_dt
            ).total_seconds()
            // 60
        )

        if (
            duracao_real
            != item.duracao_aula_minutos
        ):
            return MotorHorarioEscolar._erro(
                (
                    f"O intervalo informado possui "
                    f"{duracao_real} minuto(s), mas esta "
                    f"disciplina está configurada para "
                    f"{item.duracao_aula_minutos} minuto(s) "
                    f"por aula na Matriz Curricular."
                )
            )

        if (
            inicio < turno.hora_inicio
            or fim > turno.hora_fim
        ):
            return MotorHorarioEscolar._erro(
                (
                    f"A aula deve ocorrer entre "
                    f"{turno.hora_inicio.strftime('%H:%M')} "
                    f"e {turno.hora_fim.strftime('%H:%M')}."
                )
            )

        if not item.professor_id:
            return MotorHorarioEscolar._erro(
                (
                    "Associe primeiro um professor "
                    "à disciplina da turma."
                )
            )

        if not turma.sala_id:
            return MotorHorarioEscolar._erro(
                "Associe primeiro uma sala à turma."
            )

        # Cada registo representa uma aula/tempo.
        quantidade_atual = (
            db.session.execute(
                db.select(
                    db.func.count(
                        HorarioAula.id
                    )
                ).where(
                    HorarioAula.escola_id
                    == escola_id,
                    HorarioAula.oferta_turma_disciplina_id
                    == item.id,
                    HorarioAula.estado
                    == "ativo",
                    HorarioAula.arquivado_em
                    .is_(None),
                )
            )
            .scalar()
            or 0
        )

        if (
            item.aulas_semanais is not None
            and quantidade_atual
            >= item.aulas_semanais
        ):
            return MotorHorarioEscolar._erro(
                (
                    f"A disciplina já possui as "
                    f"{item.aulas_semanais} aulas semanais "
                    f"previstas na matriz."
                )
            )

        conflito = (
            MotorHorarioEscolar
            ._tem_sobreposicao(
                escola_id=escola_id,
                ano_letivo_id=(
                    item.ano_letivo_id
                ),
                dia_semana=dia,
                hora_inicio=inicio,
                hora_fim=fim,
                turma_id=turma.id,
                professor_id=(
                    item.professor_id
                ),
                sala_id=turma.sala_id,
            )
        )

        if conflito:
            if (
                conflito.turma_id
                == turma.id
            ):
                recurso = (
                    "A turma já possui uma aula "
                    "nesse intervalo."
                )
            elif (
                conflito.professor_id
                == item.professor_id
            ):
                recurso = (
                    "O professor já possui outra aula "
                    "nesse intervalo."
                )
            else:
                recurso = (
                    "A sala já está ocupada "
                    "nesse intervalo."
                )

            return MotorHorarioEscolar._erro(
                recurso
            )

        horario = HorarioAula(
            escola_id=escola_id,
            ano_letivo_id=(
                item.ano_letivo_id
            ),
            oferta_turma_id=(
                item.oferta_turma_id
            ),
            oferta_turma_disciplina_id=(
                item.id
            ),
            turma_id=turma.id,
            professor_id=(
                item.professor_id
            ),
            sala_id=turma.sala_id,
            dia_semana=dia,
            hora_inicio=inicio,
            hora_fim=fim,
            estado="ativo",
            observacoes=(
                str(
                    observacoes or ""
                ).strip()
                or None
            ),
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(horario)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Aula adicionada ao horário com sucesso."
                ),
                "objeto": horario,
            }

        except SQLAlchemyError:
            db.session.rollback()

            return MotorHorarioEscolar._erro(
                "Não foi possível adicionar a aula."
            )

    @staticmethod
    def arquivar_aula(
        *,
        escola_id,
        horario_id,
    ):
        horario = db.session.get(
            HorarioAula,
            horario_id,
        )

        if (
            horario is None
            or horario.escola_id
            != escola_id
            or horario.arquivado_em
            is not None
        ):
            return MotorHorarioEscolar._erro(
                "Horário inválido."
            )

        try:
            horario.estado = "arquivado"
            horario.arquivado_em = (
                datetime.now(
                    timezone.utc
                )
            )
            horario.atualizado_em = (
                horario.arquivado_em
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Aula removida do horário."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return MotorHorarioEscolar._erro(
                "Não foi possível remover a aula."
            )
