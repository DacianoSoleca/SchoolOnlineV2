from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    AnoLetivo,
    Classe,
    EncerramentoAcademico,
    Matricula,
    OfertaClasse,
    OfertaTurma,
    OfertaTurmaDisciplina,
    ResultadoRecurso,
)


class MotorEncerramentoAcademico:
    """
    Motor de encerramento anual.

    Regras:
    - uma matrícula só pode ser encerrada uma vez;
    - matrícula deve estar ativa;
    - ano letivo precisa estar finalizado;
    - resultado anual precisa estar completo;
    - "recurso" não encerra a matrícula definitivamente;
    - aprovação pode preparar nova matrícula no ano seguinte;
    - reprovação pode preparar repetição da mesma classe;
    - não cria financeiro automaticamente.
    """

    @staticmethod
    def _erro(mensagem):
        return {
            "sucesso": False,
            "mensagem": mensagem,
        }

    @staticmethod
    def _texto(valor):
        return str(valor or "").strip()

    @staticmethod
    def _classe_numero(classe):
        if classe is None:
            return None

        for atributo in (
            "ordem",
            "numero",
            "nivel",
        ):
            valor = getattr(
                classe,
                atributo,
                None,
            )
            if isinstance(valor, int):
                return valor

        texto = " ".join(
            [
                str(
                    getattr(
                        classe,
                        "codigo",
                        "",
                    )
                    or ""
                ),
                str(
                    getattr(
                        classe,
                        "nome",
                        "",
                    )
                    or ""
                ),
            ]
        )

        numero = ""
        for caractere in texto:
            if caractere.isdigit():
                numero += caractere
            elif numero:
                break

        try:
            return int(numero) if numero else None
        except ValueError:
            return None

    @staticmethod
    def _oferta_atual_matricula(
        *,
        escola_id,
        matricula,
    ):
        """
        Obtém a OfertaTurma/OfertaClasse que contextualiza a matrícula.

        Não usa apenas a classe da matrícula, porque a mesma Classe pode
        existir em subsistemas, áreas ou cursos diferentes.
        """
        if matricula is None or not matricula.turma_id:
            return None, None

        oferta_turma = (
            db.session.execute(
                db.select(OfertaTurma).where(
                    OfertaTurma.escola_id == escola_id,
                    OfertaTurma.ano_letivo_id == matricula.ano_letivo_id,
                    OfertaTurma.turma_id == matricula.turma_id,
                    OfertaTurma.estado == "ativo",
                    OfertaTurma.arquivado_em.is_(None),
                )
            )
            .scalars()
            .first()
        )

        if oferta_turma is None:
            return None, None

        return oferta_turma, oferta_turma.oferta_classe

    @staticmethod
    def _mesmo_percurso(oferta_origem, oferta_destino):
        """
        Verifica se duas OfertasClasse pertencem ao mesmo percurso.

        Regras:
        - subsistema deve ser o mesmo;
        - se o percurso atual já possui curso, o curso deve permanecer;
        - se já possui área, a área deve permanecer;
        - o ciclo NÃO é exigido, permitindo passagem legítima entre ciclos
          do mesmo subsistema/percurso.
        """
        if oferta_origem is None or oferta_destino is None:
            return False

        if oferta_origem.subsistema_id != oferta_destino.subsistema_id:
            return False

        if (
            oferta_origem.curso_id is not None
            and oferta_destino.curso_id != oferta_origem.curso_id
        ):
            return False

        if (
            oferta_origem.area_id is not None
            and oferta_destino.area_id != oferta_origem.area_id
        ):
            return False

        return True

    @staticmethod
    def _nivel_classe(classe):
        if classe is None:
            return None

        nivel = getattr(classe, "nivel", None)
        try:
            if nivel is not None:
                return int(nivel)
        except (TypeError, ValueError):
            pass

        return MotorEncerramentoAcademico._classe_numero(classe)

    @staticmethod
    def _destino_aprovado(
        *,
        escola_id,
        matricula,
        proximo_ano,
    ):
        """
        Determina a progressão sem saltar entre percursos académicos.

        Retorna:
        - promovido: existe uma única oferta seguinte válida;
        - aguardando_oferta: há classe seguinte no percurso, mas o próximo
          ano ainda não possui uma oferta compatível;
        - destino_ambiguo: o próximo ano possui mais de uma oferta possível;
        - concluinte: não existe classe superior conhecida no mesmo percurso.
        """
        oferta_turma_atual, oferta_atual = (
            MotorEncerramentoAcademico._oferta_atual_matricula(
                escola_id=escola_id,
                matricula=matricula,
            )
        )

        if oferta_atual is None:
            return {
                "codigo": "sem_contexto",
                "mensagem": (
                    "A matrícula não possui uma OfertaClasse operacional "
                    "que permita determinar a progressão académica."
                ),
                "proxima_classe": None,
                "oferta_destino": None,
                "candidatos": [],
            }

        nivel_atual = MotorEncerramentoAcademico._nivel_classe(
            oferta_atual.classe
        )

        if nivel_atual is None:
            return {
                "codigo": "sem_contexto",
                "mensagem": (
                    "A classe atual não possui nível/ordem suficiente para "
                    "determinar a progressão académica."
                ),
                "proxima_classe": None,
                "oferta_destino": None,
                "candidatos": [],
            }

        # Catálogo histórico/estrutural do mesmo percurso. Serve para
        # distinguir "concluinte" de "próximo ano ainda não configurado".
        ofertas_percurso = (
            db.session.execute(
                db.select(OfertaClasse).where(
                    OfertaClasse.escola_id == escola_id,
                    OfertaClasse.estado == "ativo",
                    OfertaClasse.arquivado_em.is_(None),
                )
            )
            .scalars()
            .all()
        )

        superiores = []
        for oferta in ofertas_percurso:
            if not MotorEncerramentoAcademico._mesmo_percurso(
                oferta_atual,
                oferta,
            ):
                continue

            nivel = MotorEncerramentoAcademico._nivel_classe(oferta.classe)
            if nivel is not None and nivel > nivel_atual:
                superiores.append((nivel, oferta))

        if not superiores:
            return {
                "codigo": "concluinte",
                "mensagem": (
                    "Não existe classe superior conhecida no mesmo percurso. "
                    "O aluno conclui este percurso académico."
                ),
                "proxima_classe": None,
                "oferta_destino": None,
                "candidatos": [],
            }

        proximo_nivel = min(nivel for nivel, _ in superiores)

        if proximo_ano is None:
            return {
                "codigo": "aguardando_ano",
                "mensagem": (
                    "Existe classe seguinte, mas o próximo ano letivo ainda "
                    "não está configurado."
                ),
                "proxima_classe": None,
                "oferta_destino": None,
                "candidatos": [],
            }

        candidatas = []
        for nivel, oferta in superiores:
            if nivel != proximo_nivel:
                continue
            if oferta.ano_letivo_id != proximo_ano.id:
                continue
            if not getattr(oferta, "permite_matriculas", True):
                continue
            candidatas.append(oferta)

        # Evita duplicidades históricas para a mesma classe no mesmo percurso.
        unicas = {}
        for oferta in candidatas:
            chave = (
                oferta.classe_id,
                oferta.subsistema_id,
                oferta.area_id,
                oferta.curso_id,
            )
            unicas[chave] = oferta
        candidatas = list(unicas.values())

        if not candidatas:
            classe_referencia = next(
                oferta.classe
                for nivel, oferta in superiores
                if nivel == proximo_nivel
            )
            return {
                "codigo": "aguardando_oferta",
                "mensagem": (
                    f"A próxima classe é {classe_referencia.nome}, mas o "
                    "próximo ano letivo ainda não possui uma oferta académica "
                    "compatível com o percurso atual."
                ),
                "proxima_classe": classe_referencia,
                "oferta_destino": None,
                "candidatos": [],
            }

        if len(candidatas) > 1:
            return {
                "codigo": "destino_ambiguo",
                "mensagem": (
                    "Existem várias ofertas académicas possíveis para a "
                    "próxima classe. A Direção deve definir o percurso antes "
                    "de preparar a nova matrícula."
                ),
                "proxima_classe": candidatas[0].classe,
                "oferta_destino": None,
                "candidatos": candidatas,
            }

        destino = candidatas[0]
        return {
            "codigo": "promovido",
            "mensagem": (
                f"Progressão preparada para {destino.classe.nome} no ano "
                f"letivo {proximo_ano.nome}."
            ),
            "proxima_classe": destino.classe,
            "oferta_destino": destino,
            "candidatos": candidatas,
        }

    @staticmethod
    def _destino_reprovado(
        *,
        escola_id,
        matricula,
        proximo_ano,
    ):
        """Determina a repetição da mesma classe no mesmo percurso."""
        _, oferta_atual = MotorEncerramentoAcademico._oferta_atual_matricula(
            escola_id=escola_id,
            matricula=matricula,
        )

        if oferta_atual is None:
            return {
                "codigo": "sem_contexto",
                "mensagem": "Não foi possível determinar o percurso atual.",
                "proxima_classe": matricula.classe,
                "oferta_destino": None,
                "candidatos": [],
            }

        if proximo_ano is None:
            return {
                "codigo": "aguardando_ano",
                "mensagem": (
                    "O aluno repetirá a mesma classe, mas o próximo ano "
                    "letivo ainda não está configurado."
                ),
                "proxima_classe": matricula.classe,
                "oferta_destino": None,
                "candidatos": [],
            }

        candidatas = (
            db.session.execute(
                db.select(OfertaClasse).where(
                    OfertaClasse.escola_id == escola_id,
                    OfertaClasse.ano_letivo_id == proximo_ano.id,
                    OfertaClasse.classe_id == matricula.classe_id,
                    OfertaClasse.estado == "ativo",
                    OfertaClasse.arquivado_em.is_(None),
                )
            )
            .scalars()
            .all()
        )
        candidatas = [
            oferta
            for oferta in candidatas
            if MotorEncerramentoAcademico._mesmo_percurso(
                oferta_atual,
                oferta,
            )
            and getattr(oferta, "permite_matriculas", True)
        ]

        if not candidatas:
            return {
                "codigo": "aguardando_oferta",
                "mensagem": (
                    "O aluno repetirá a mesma classe, mas ainda não existe "
                    "oferta compatível no próximo ano letivo."
                ),
                "proxima_classe": matricula.classe,
                "oferta_destino": None,
                "candidatos": [],
            }

        if len(candidatas) > 1:
            return {
                "codigo": "destino_ambiguo",
                "mensagem": (
                    "Existem várias ofertas possíveis para a repetição. "
                    "A Direção deve definir o percurso antes da nova matrícula."
                ),
                "proxima_classe": matricula.classe,
                "oferta_destino": None,
                "candidatos": candidatas,
            }

        return {
            "codigo": "repetente",
            "mensagem": (
                f"Repetição preparada para {matricula.classe.nome} no ano "
                f"letivo {proximo_ano.nome}."
            ),
            "proxima_classe": matricula.classe,
            "oferta_destino": candidatas[0],
            "candidatos": candidatas,
        }

    @staticmethod
    def _proximo_ano(
        *,
        escola_id,
        ano_atual,
    ):
        anos = (
            db.session.execute(
                db.select(
                    AnoLetivo
                ).where(
                    AnoLetivo.escola_id
                    == escola_id,
                    AnoLetivo.id
                    != ano_atual.id,
                )
            )
            .scalars()
            .all()
        )

        posteriores = []

        for ano in anos:
            inicio = getattr(
                ano,
                "data_inicio",
                None,
            )

            if (
                inicio
                and ano_atual.data_fim
                and inicio > ano_atual.data_fim
            ):
                posteriores.append(
                    (
                        inicio,
                        ano.id,
                        ano,
                    )
                )

        if posteriores:
            posteriores.sort(
                key=lambda item: (
                    item[0],
                    item[1],
                )
            )
            return posteriores[0][2]

        return None

    @staticmethod
    def _resultado_anual(
        *,
        escola_id,
        matricula,
        utilizador,
    ):
        """
        Obtém o resultado anual exclusivamente através do
        MotorMediasEscolares, que é a fonte oficial das regras.
        """
        from app.services.motor_medias_escolares import (
            MotorMediasEscolares,
        )

        metodo = getattr(
            MotorMediasEscolares,
            "resultado_anual_aluno",
            None,
        )

        if not callable(metodo):
            return {
                "sucesso": False,
                "mensagem": (
                    "O Motor de Médias instalado não possui "
                    "resultado_anual_aluno(). Instale a correção V18.1."
                ),
            }

        return metodo(
            escola_id=escola_id,
            matricula_id=matricula.id,
            utilizador=utilizador,
        )


    @staticmethod
    def recursos_da_matricula(*, escola_id, matricula_id, utilizador):
        bruto = MotorEncerramentoAcademico._resultado_anual(
            escola_id=escola_id,
            matricula=db.session.get(Matricula, matricula_id),
            utilizador=utilizador,
        )
        if not isinstance(bruto, dict) or bruto.get("sucesso") is False:
            return bruto

        negativos = [
            d for d in (bruto.get("detalhes") or [])
            if d.get("situacao") == "reprovado"
        ]
        existentes = (
            db.session.execute(
                db.select(ResultadoRecurso).where(
                    ResultadoRecurso.escola_id == escola_id,
                    ResultadoRecurso.matricula_id == matricula_id,
                )
            ).scalars().all()
        )
        mapa = {r.oferta_turma_disciplina_id: r for r in existentes}
        itens = []
        for detalhe in negativos:
            oferta_id = detalhe.get("oferta_turma_disciplina_id")
            oferta = db.session.get(OfertaTurmaDisciplina, oferta_id) if oferta_id else None
            regra = getattr(oferta, "matriz_disciplina", None) if oferta else None
            registro = mapa.get(oferta_id)
            itens.append({
                "detalhe": detalhe,
                "oferta": oferta,
                "registro": registro,
                "nota_maxima": getattr(regra, "nota_maxima", 20) if regra else 20,
                "nota_minima": getattr(regra, "nota_minima_aprovacao", 10) if regra else 10,
            })
        return {
            "sucesso": True,
            "resultado_original": bruto.get("resultado_final"),
            "itens": itens,
        }

    @staticmethod
    def lancar_resultado_recurso(
        *, escola_id, matricula_id, oferta_turma_disciplina_id,
        nota, utilizador, observacoes=None,
    ):
        matricula = db.session.get(Matricula, matricula_id)
        oferta = db.session.get(OfertaTurmaDisciplina, oferta_turma_disciplina_id)
        if (
            matricula is None or oferta is None
            or matricula.escola_id != escola_id
            or oferta.escola_id != escola_id
            or matricula.ano_letivo_id != oferta.ano_letivo_id
        ):
            return MotorEncerramentoAcademico._erro("Contexto de recurso inválido.")

        analise_base = MotorEncerramentoAcademico._resultado_anual(
            escola_id=escola_id, matricula=matricula, utilizador=utilizador
        )
        if not isinstance(analise_base, dict) or analise_base.get("resultado_final") != "recurso":
            return MotorEncerramentoAcademico._erro(
                "A matrícula não está atualmente elegível para Recurso."
            )

        permitidas = {
            d.get("oferta_turma_disciplina_id")
            for d in (analise_base.get("detalhes") or [])
            if d.get("situacao") == "reprovado"
        }
        if oferta.id not in permitidas:
            return MotorEncerramentoAcademico._erro(
                "Esta disciplina não pertence ao conjunto de disciplinas em Recurso."
            )

        regra = oferta.matriz_disciplina
        nota_maxima = Decimal(str(getattr(regra, "nota_maxima", 20) or 20))
        minima = Decimal(str(getattr(regra, "nota_minima_aprovacao", 10) or 10))
        try:
            nota_d = Decimal(str(nota))
        except Exception:
            return MotorEncerramentoAcademico._erro("Nota de recurso inválida.")
        if nota_d < 0 or nota_d > nota_maxima:
            return MotorEncerramentoAcademico._erro(
                f"A nota deve estar entre 0 e {nota_maxima}."
            )

        registro = (
            db.session.execute(
                db.select(ResultadoRecurso).where(
                    ResultadoRecurso.matricula_id == matricula.id,
                    ResultadoRecurso.oferta_turma_disciplina_id == oferta.id,
                )
            ).scalars().first()
        )
        if registro is None:
            registro = ResultadoRecurso(
                escola_id=escola_id,
                ano_letivo_id=matricula.ano_letivo_id,
                matricula_id=matricula.id,
                oferta_turma_disciplina_id=oferta.id,
                disciplina_id=oferta.disciplina_id,
            )
            db.session.add(registro)

        registro.nota_recurso = nota_d
        registro.nota_maxima = nota_maxima
        registro.nota_minima_aprovacao = minima
        registro.resultado = "aprovado" if nota_d >= minima else "reprovado"
        registro.observacoes = MotorEncerramentoAcademico._texto(observacoes) or None
        registro.lancado_por_id = utilizador.id
        registro.lancado_em = datetime.now(timezone.utc)
        try:
            db.session.commit()
            return {"sucesso": True, "mensagem": "Resultado de recurso guardado.", "objeto": registro}
        except SQLAlchemyError:
            db.session.rollback()
            return MotorEncerramentoAcademico._erro("Não foi possível guardar o resultado de recurso.")

    @staticmethod
    def _resolver_pos_recurso(*, escola_id, matricula_id, bruto):
        if bruto.get("resultado_final") != "recurso":
            return bruto.get("resultado_final")
        negativos = [
            d for d in (bruto.get("detalhes") or [])
            if d.get("situacao") == "reprovado"
        ]
        if not negativos:
            return "recurso"
        ids = [d.get("oferta_turma_disciplina_id") for d in negativos if d.get("oferta_turma_disciplina_id")]
        regs = (
            db.session.execute(
                db.select(ResultadoRecurso).where(
                    ResultadoRecurso.escola_id == escola_id,
                    ResultadoRecurso.matricula_id == matricula_id,
                    ResultadoRecurso.oferta_turma_disciplina_id.in_(ids or [-1]),
                )
            ).scalars().all()
        )
        mapa = {r.oferta_turma_disciplina_id: r for r in regs}
        if any(i not in mapa or mapa[i].nota_recurso is None for i in ids):
            return "recurso"
        if any(mapa[i].resultado != "aprovado" for i in ids):
            return "reprovado"
        return "aprovado"

    @staticmethod
    def _normalizar_resultado(
        resultado,
    ):
        if resultado is None:
            return None

        if isinstance(
            resultado,
            str,
        ):
            chave = resultado

        elif isinstance(
            resultado,
            dict,
        ):
            if (
                resultado.get("sucesso")
                is False
            ):
                return resultado

            chave = (
                resultado.get(
                    "resultado_final"
                )
                or resultado.get(
                    "resultado"
                )
                or resultado.get(
                    "situacao"
                )
                or resultado.get(
                    "estado"
                )
            )

        else:
            chave = (
                getattr(
                    resultado,
                    "resultado_final",
                    None,
                )
                or getattr(
                    resultado,
                    "resultado",
                    None,
                )
                or getattr(
                    resultado,
                    "situacao",
                    None,
                )
            )

        chave = (
            str(chave or "")
            .strip()
            .lower()
            .replace(" ", "_")
        )

        mapa = {
            "aprovado": "aprovado",
            "aprovada": "aprovado",
            "transita": "aprovado",
            "transitou": "aprovado",

            "reprovado": "reprovado",
            "reprovada": "reprovado",
            "nao_transita": "reprovado",
            "não_transita": "reprovado",

            "recurso": "recurso",
            "exame_recurso": "recurso",

            "transita_pendente": (
                "transita_pendente"
            ),
            "aprovado_com_pendencia": (
                "transita_pendente"
            ),
            "transita_com_pendencia": (
                "transita_pendente"
            ),

            "incompleto": "incompleto",
            "pendente": "incompleto",
        }

        return mapa.get(
            chave,
            chave or None,
        )

    @staticmethod
    def analisar(
        *,
        escola_id,
        matricula_id,
        utilizador,
    ):
        matricula = db.session.get(
            Matricula,
            matricula_id,
        )

        if (
            matricula is None
            or matricula.escola_id
            != escola_id
        ):
            return MotorEncerramentoAcademico._erro(
                "Matrícula não encontrada."
            )

        existente = (
            db.session.execute(
                db.select(
                    EncerramentoAcademico
                ).where(
                    EncerramentoAcademico
                    .matricula_id
                    == matricula.id,
                )
            )
            .scalars()
            .first()
        )

        if existente:
            return {
                "sucesso": True,
                "mensagem": (
                    "A matrícula já possui "
                    "encerramento académico."
                ),
                "encerramento": existente,
                "ja_encerrado": True,
            }

        if matricula.estado != "ativa":
            return MotorEncerramentoAcademico._erro(
                "Apenas matrículas ativas podem "
                "ser encerradas academicamente."
            )

        ano = matricula.ano_letivo

        if ano is None:
            return MotorEncerramentoAcademico._erro(
                "A matrícula não possui ano letivo."
            )

        if (
            ano.data_fim
            and date.today()
            < ano.data_fim
        ):
            return MotorEncerramentoAcademico._erro(
                (
                    "O ano letivo ainda não terminou. "
                    f"Data final configurada: "
                    f"{ano.data_fim.strftime('%d/%m/%Y')}."
                )
            )

        bruto = (
            MotorEncerramentoAcademico
            ._resultado_anual(
                escola_id=escola_id,
                matricula=matricula,
                utilizador=utilizador,
            )
        )

        if (
            isinstance(
                bruto,
                dict,
            )
            and bruto.get("sucesso")
            is False
        ):
            return bruto

        final = (
            MotorEncerramentoAcademico
            ._normalizar_resultado(
                bruto
            )
        )

        if isinstance(bruto, dict) and final == "recurso":
            final = MotorEncerramentoAcademico._resolver_pos_recurso(
                escola_id=escola_id,
                matricula_id=matricula.id,
                bruto=bruto,
            )

        if final in {
            None,
            "",
            "incompleto",
        }:
            return MotorEncerramentoAcademico._erro(
                "O resultado anual ainda está incompleto."
            )

        proximo_ano = (
            MotorEncerramentoAcademico
            ._proximo_ano(
                escola_id=escola_id,
                ano_atual=ano,
            )
        )

        destino = {
            "codigo": "bloqueado_recurso",
            "mensagem": "Aguardando resultado definitivo do recurso.",
            "proxima_classe": None,
            "oferta_destino": None,
            "candidatos": [],
        }

        if final in {"aprovado", "transita_pendente"}:
            destino = MotorEncerramentoAcademico._destino_aprovado(
                escola_id=escola_id,
                matricula=matricula,
                proximo_ano=proximo_ano,
            )
        elif final == "reprovado":
            destino = MotorEncerramentoAcademico._destino_reprovado(
                escola_id=escola_id,
                matricula=matricula,
                proximo_ano=proximo_ano,
            )

        proxima_classe = destino.get("proxima_classe")

        resumo = {}

        if isinstance(
            bruto,
            dict,
        ):
            resumo = bruto

        return {
            "sucesso": True,
            "mensagem": "Resultado anual analisado.",
            "matricula": matricula,
            "resultado_bruto": bruto,
            "resultado_final": final,
            "proximo_ano": proximo_ano,
            "proxima_classe": proxima_classe,
            "destino_academico": destino.get("codigo"),
            "destino_mensagem": destino.get("mensagem"),
            "oferta_destino": destino.get("oferta_destino"),
            "candidatos_destino": destino.get("candidatos") or [],
            "ja_encerrado": False,
            "resumo": resumo,
        }

    @staticmethod
    def encerrar(
        *,
        escola_id,
        matricula_id,
        utilizador,
        observacoes=None,
        preparar_proxima_matricula=False,
        turma_id=None,
    ):
        analise = (
            MotorEncerramentoAcademico
            .analisar(
                escola_id=escola_id,
                matricula_id=matricula_id,
                utilizador=utilizador,
            )
        )

        if not analise["sucesso"]:
            return analise

        if analise.get("ja_encerrado"):
            return {
                "sucesso": True,
                "mensagem": (
                    "A matrícula já estava encerrada."
                ),
                "encerramento": analise[
                    "encerramento"
                ],
            }

        matricula = analise["matricula"]
        resultado = analise["resultado_final"]

        if resultado == "recurso":
            return MotorEncerramentoAcademico._erro(
                (
                    "O aluno está em Recurso. "
                    "A matrícula não pode ser encerrada "
                    "definitivamente antes do resultado "
                    "do exame de recurso."
                )
            )

        proximo_ano = analise["proximo_ano"]
        proxima_classe = analise[
            "proxima_classe"
        ]
        destino_academico = analise.get("destino_academico")
        oferta_destino = analise.get("oferta_destino")

        if preparar_proxima_matricula:
            if destino_academico == "concluinte":
                return MotorEncerramentoAcademico._erro(
                    "Aluno concluinte: não existe nova matrícula escolar a preparar."
                )

            if proximo_ano is None:
                return MotorEncerramentoAcademico._erro(
                    "Não existe próximo ano letivo configurado."
                )

            if destino_academico in {
                "aguardando_ano",
                "aguardando_oferta",
                "destino_ambiguo",
                "sem_contexto",
            }:
                return MotorEncerramentoAcademico._erro(
                    analise.get("destino_mensagem")
                    or "O destino académico ainda não está pronto para matrícula."
                )

            if proxima_classe is None or oferta_destino is None:
                return MotorEncerramentoAcademico._erro(
                    "Não foi possível determinar uma oferta académica válida para a nova matrícula."
                )

        bruto = analise.get(
            "resultado_bruto"
        )

        if isinstance(bruto, dict):
            total = int(
                bruto.get(
                    "total_disciplinas",
                    0,
                )
                or 0
            )
            positivas = int(
                bruto.get(
                    "disciplinas_positivas",
                    bruto.get(
                        "positivas",
                        0,
                    ),
                )
                or 0
            )
            negativas = int(
                bruto.get(
                    "disciplinas_negativas",
                    bruto.get(
                        "negativas",
                        0,
                    ),
                )
                or 0
            )
            incompletas = int(
                bruto.get(
                    "disciplinas_incompletas",
                    bruto.get(
                        "incompletas",
                        0,
                    ),
                )
                or 0
            )
        else:
            total = positivas = negativas = incompletas = 0

        situacoes = {
            "aprovado": "aprovado",
            "reprovado": "reprovado",
            "transita_pendente": "transita_com_pendencia",
        }

        situacao_final = situacoes.get(resultado, resultado)
        if destino_academico == "concluinte":
            situacao_final = "concluinte"
        elif destino_academico == "repetente":
            situacao_final = "repetente"
        elif destino_academico == "promovido":
            situacao_final = (
                "promovido_com_pendencia"
                if resultado == "transita_pendente"
                else "promovido"
            )

        try:
            encerramento = (
                EncerramentoAcademico(
                    escola_id=escola_id,
                    ano_letivo_id=(
                        matricula.ano_letivo_id
                    ),
                    matricula_id=matricula.id,
                    aluno_id=matricula.aluno_id,
                    turma_id=matricula.turma_id,
                    classe_id=matricula.classe_id,
                    resultado_final=resultado,
                    situacao_final=situacao_final,
                    total_disciplinas=total,
                    disciplinas_positivas=positivas,
                    disciplinas_negativas=negativas,
                    disciplinas_incompletas=incompletas,
                    detalhes_resultado=(
                        bruto
                        if isinstance(
                            bruto,
                            dict,
                        )
                        else None
                    ),
                    proximo_ano_letivo_id=(
                        proximo_ano.id
                        if proximo_ano
                        else None
                    ),
                    proxima_classe_id=(
                        proxima_classe.id
                        if proxima_classe
                        else None
                    ),
                    observacoes=(
                        MotorEncerramentoAcademico
                        ._texto(
                            observacoes
                        )
                        or None
                    ),
                    encerrado_por_id=(
                        utilizador.id
                    ),
                )
            )

            db.session.add(
                encerramento
            )

            # Fechar a matrícula atual.
            matricula.estado = "concluida"
            matricula.situacao_academica = situacao_final
            matricula.concluida_em = (
                datetime.now(
                    timezone.utc
                )
            )
            matricula.data_fim = date.today()

            nova_matricula = None

            if preparar_proxima_matricula:
                # Evita duplicar matrícula.
                existente = (
                    db.session.execute(
                        db.select(
                            Matricula
                        ).where(
                            Matricula.escola_id
                            == escola_id,
                            Matricula.aluno_id
                            == matricula.aluno_id,
                            Matricula.ano_letivo_id
                            == proximo_ano.id,
                        )
                    )
                    .scalars()
                    .first()
                )

                if existente:
                    nova_matricula = existente

                else:
                    numero = (
                        f"{proximo_ano.id}-"
                        f"{matricula.aluno_id}-"
                        f"{proxima_classe.id}"
                    )

                    nova_matricula = Matricula(
                        escola_id=escola_id,
                        aluno_id=matricula.aluno_id,
                        ano_letivo_id=proximo_ano.id,
                        classe_id=proxima_classe.id,
                        turma_id=(
                            int(turma_id)
                            if turma_id
                            else None
                        ),
                        numero_matricula=numero,
                        data_matricula=date.today(),
                        estado="ativa",
                        situacao_academica="matriculado",
                        observacoes=(
                            "Preparada pelo Motor de Encerramento Académico. "
                            f"Destino: {destino_academico}. "
                            f"OfertaClasse de referência: {oferta_destino.id}."
                        ),
                        criado_por_id=utilizador.id,
                    )

                    db.session.add(
                        nova_matricula
                    )
                    db.session.flush()

                encerramento.nova_matricula_id = (
                    nova_matricula.id
                )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Encerramento académico concluído "
                    "com sucesso."
                ),
                "encerramento": encerramento,
                "nova_matricula": nova_matricula,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorEncerramentoAcademico._erro(
                "A matrícula já possui encerramento académico."
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorEncerramentoAcademico._erro(
                "Não foi possível concluir o encerramento académico."
            )
