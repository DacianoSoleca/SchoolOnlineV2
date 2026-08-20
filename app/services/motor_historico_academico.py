from decimal import Decimal

from app.extensions import db
from app.models import (
    EncerramentoAcademico,
    Matricula,
    MediaPeriodoDisciplina,
    OfertaTurma,
    OfertaTurmaDisciplina,
    PeriodoLetivo,
)


class MotorHistoricoAcademico:
    """
    Consolida o percurso académico de um aluno sem duplicar dados.

    Fontes oficiais:
    - Matricula: vínculo do aluno ao ano/classe/turma;
    - EncerramentoAcademico: decisão anual oficial;
    - MediaPeriodoDisciplina: resultados trimestrais congelados/calculados;
    - OfertaTurmaDisciplina: contexto curricular da disciplina.
    """

    @staticmethod
    def _erro(mensagem):
        return {
            "sucesso": False,
            "mensagem": mensagem,
        }

    @staticmethod
    def listar_alunos_com_historico(*, escola_id):
        from app.models import Aluno

        ids = (
            db.session.execute(
                db.select(Matricula.aluno_id)
                .where(
                    Matricula.escola_id == escola_id,
                )
                .distinct()
            )
            .scalars()
            .all()
        )

        if not ids:
            return []

        return (
            db.session.execute(
                db.select(Aluno)
                .where(
                    Aluno.escola_id == escola_id,
                    Aluno.id.in_(ids),
                )
                .order_by(
                    Aluno.nome_completo.asc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _oferta_da_matricula(*, escola_id, matricula):
        if not matricula.turma_id:
            return None

        return (
            db.session.execute(
                db.select(OfertaTurma).where(
                    OfertaTurma.escola_id == escola_id,
                    OfertaTurma.ano_letivo_id == matricula.ano_letivo_id,
                    OfertaTurma.turma_id == matricula.turma_id,
                )
            )
            .scalars()
            .first()
        )

    @staticmethod
    def _disciplinas_ano(*, escola_id, matricula):
        oferta = MotorHistoricoAcademico._oferta_da_matricula(
            escola_id=escola_id,
            matricula=matricula,
        )

        if oferta is None:
            return []

        disciplinas = (
            db.session.execute(
                db.select(OfertaTurmaDisciplina)
                .where(
                    OfertaTurmaDisciplina.escola_id == escola_id,
                    OfertaTurmaDisciplina.oferta_turma_id == oferta.id,
                )
                .order_by(
                    OfertaTurmaDisciplina.ordem.asc(),
                    OfertaTurmaDisciplina.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        periodos = (
            db.session.execute(
                db.select(PeriodoLetivo)
                .where(
                    PeriodoLetivo.ano_letivo_id == matricula.ano_letivo_id,
                )
            )
            .scalars()
            .all()
        )

        periodos = sorted(
            periodos,
            key=lambda p: (
                getattr(p, "ordem", 0) or 0,
                p.id,
            ),
        )

        medias = (
            db.session.execute(
                db.select(MediaPeriodoDisciplina)
                .where(
                    MediaPeriodoDisciplina.escola_id == escola_id,
                    MediaPeriodoDisciplina.matricula_id == matricula.id,
                    MediaPeriodoDisciplina.oferta_turma_disciplina_id.in_(
                        [d.id for d in disciplinas] or [-1]
                    ),
                    MediaPeriodoDisciplina.periodo_letivo_id.in_(
                        [p.id for p in periodos] or [-1]
                    ),
                )
            )
            .scalars()
            .all()
        )

        mapa = {
            (
                m.oferta_turma_disciplina_id,
                m.periodo_letivo_id,
            ): m
            for m in medias
        }

        linhas = []

        for disciplina in disciplinas:
            valores = []
            por_periodo = []

            for periodo in periodos:
                reg = mapa.get(
                    (
                        disciplina.id,
                        periodo.id,
                    )
                )

                media = (
                    reg.media
                    if reg is not None
                    else None
                )

                por_periodo.append(
                    {
                        "periodo": periodo,
                        "registro": reg,
                        "media": media,
                    }
                )

                if media is not None:
                    valores.append(
                        Decimal(str(media))
                    )

            media_final = None

            if (
                periodos
                and len(valores) == len(periodos)
            ):
                media_final = (
                    sum(
                        valores,
                        Decimal("0"),
                    )
                    / Decimal(
                        str(len(valores))
                    )
                ).quantize(
                    Decimal("0.01")
                )

            regra = disciplina.matriz_disciplina
            minima = Decimal(
                str(
                    getattr(
                        regra,
                        "nota_minima_aprovacao",
                        10,
                    )
                    or 10
                )
            )

            situacao = "incompleto"

            if media_final is not None:
                situacao = (
                    "aprovado"
                    if media_final >= minima
                    else "reprovado"
                )

            linhas.append(
                {
                    "oferta_disciplina": disciplina,
                    "disciplina": disciplina.disciplina,
                    "periodos": por_periodo,
                    "media_final": media_final,
                    "situacao": situacao,
                }
            )

        return linhas

    @staticmethod
    def obter(*, escola_id, aluno_id):
        from app.models import Aluno

        aluno = db.session.get(
            Aluno,
            aluno_id,
        )

        if (
            aluno is None
            or aluno.escola_id != escola_id
        ):
            return MotorHistoricoAcademico._erro(
                "Aluno não encontrado."
            )

        matriculas = (
            db.session.execute(
                db.select(Matricula)
                .where(
                    Matricula.escola_id == escola_id,
                    Matricula.aluno_id == aluno.id,
                )
                .order_by(
                    Matricula.ano_letivo_id.asc(),
                    Matricula.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        encerramentos = (
            db.session.execute(
                db.select(EncerramentoAcademico)
                .where(
                    EncerramentoAcademico.escola_id == escola_id,
                    EncerramentoAcademico.aluno_id == aluno.id,
                )
            )
            .scalars()
            .all()
        )

        mapa_encerramentos = {
            e.matricula_id: e
            for e in encerramentos
        }

        anos = []

        for matricula in matriculas:
            encerramento = mapa_encerramentos.get(
                matricula.id
            )

            anos.append(
                {
                    "matricula": matricula,
                    "ano_letivo": matricula.ano_letivo,
                    "classe": matricula.classe,
                    "turma": matricula.turma,
                    "encerramento": encerramento,
                    "resultado_final": (
                        encerramento.resultado_final
                        if encerramento is not None
                        else (
                            matricula.situacao_academica
                            or matricula.estado
                        )
                    ),
                    "situacao_final": (
                        encerramento.situacao_final
                        if encerramento is not None
                        else (
                            matricula.situacao_academica
                            or matricula.estado
                        )
                    ),
                    "disciplinas": (
                        MotorHistoricoAcademico
                        ._disciplinas_ano(
                            escola_id=escola_id,
                            matricula=matricula,
                        )
                    ),
                }
            )

        return {
            "sucesso": True,
            "mensagem": "Histórico académico carregado.",
            "aluno": aluno,
            "anos": anos,
        }
