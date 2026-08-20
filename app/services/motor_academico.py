from datetime import datetime, timezone

from sqlalchemy.exc import (
    IntegrityError,
    SQLAlchemyError,
)

from app.extensions import db
from app.models import (
    Cargo,
    Funcao,
    Funcionario,
    MatrizCurricular,
    Sala,
    OfertaClasse,
    OfertaTurma,
    OfertaTurmaDisciplina,
    Turma,
    VinculoFuncionario,
)


class MotorAcademico:
    """
    Motor operacional académico.

    Responsabilidades desta versão:
    - aplicar uma MatrizCurricular publicada a uma Turma;
    - criar a OfertaTurma de forma idempotente;
    - materializar automaticamente as disciplinas da matriz;
    - nunca permitir escolha manual de disciplinas da turma;
    - associar/remover professor em OfertaTurmaDisciplina.

    A MatrizCurricular permanece como fonte das regras curriculares.
    A OfertaTurmaDisciplina é a representação operacional da disciplina
    naquela turma.
    """

    @staticmethod
    def _inteiro(valor):
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _erro(mensagem):
        return {
            "sucesso": False,
            "mensagem": mensagem,
        }

    @staticmethod
    def _obter_turma(
        *,
        escola_id,
        turma_id,
    ):
        turma = db.session.get(
            Turma,
            turma_id,
        )

        if (
            turma is None
            or turma.escola_id != escola_id
            or turma.arquivado_em is not None
            or turma.estado != "ativo"
        ):
            return None

        return turma

    @staticmethod
    def _obter_oferta_classe(
        *,
        escola_id,
        oferta_classe_id,
    ):
        oferta = db.session.get(
            OfertaClasse,
            oferta_classe_id,
        )

        if (
            oferta is None
            or oferta.escola_id != escola_id
            or oferta.arquivado_em is not None
            or oferta.estado != "ativo"
        ):
            return None

        return oferta

    @staticmethod
    def _obter_matriz_publicada(
        *,
        escola_id,
        matriz_curricular_id,
    ):
        matriz = db.session.get(
            MatrizCurricular,
            matriz_curricular_id,
        )

        if (
            matriz is None
            or matriz.escola_id != escola_id
            or matriz.arquivado_em is not None
            or matriz.estado != "publicada"
        ):
            return None

        return matriz

    @staticmethod
    def _validar_contexto(
        *,
        turma,
        oferta,
        matriz,
    ):
        """
        Valida a cadeia operacional:

        Turma
          -> mesmo ano e classe da OfertaClasse
          -> Matriz publicada pertencente à OfertaClasse
        """

        if (
            turma.ano_letivo_id
            != oferta.ano_letivo_id
        ):
            return (
                "A oferta selecionada pertence a "
                "outro ano letivo."
            )

        if (
            turma.classe_id
            != oferta.classe_id
        ):
            return (
                "A oferta selecionada não pertence "
                "à classe desta turma."
            )

        if (
            matriz.ano_letivo_id
            != turma.ano_letivo_id
        ):
            return (
                "A matriz curricular pertence a "
                "outro ano letivo."
            )

        if (
            matriz.oferta_classe_id
            != oferta.id
        ):
            return (
                "A matriz curricular não pertence "
                "à Oferta de Classe selecionada."
            )

        return None

    @staticmethod
    def _obter_oferta_turma(
        *,
        escola_id,
        turma_id,
    ):
        return (
            db.session.execute(
                db.select(
                    OfertaTurma
                ).where(
                    OfertaTurma.escola_id
                    == escola_id,
                    OfertaTurma.turma_id
                    == turma_id,
                    OfertaTurma.arquivado_em
                    .is_(None),
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def _normalizar(texto):
        import unicodedata

        valor = str(
            texto or ""
        ).strip().lower()

        return "".join(
            caractere
            for caractere
            in unicodedata.normalize(
                "NFD",
                valor,
            )
            if unicodedata.category(
                caractere
            ) != "Mn"
        )

    @staticmethod
    def _vinculo_e_docente(vinculo):
        """
        Enquanto Cargo/Funcao não possuem flag estrutural e_docente,
        identifica docência pelos catálogos institucionais existentes.

        Aceita:
        - cargo Professor / Professor(a)
        - cargo cujo código contenha PROFESSOR
        - função Docência
        - função cuja categoria seja Docência/Docente
        """

        if (
            vinculo is None
            or vinculo.estado != "ativo"
        ):
            return False

        cargo = vinculo.cargo
        funcao = vinculo.funcao

        if cargo and cargo.estado == "ativo":
            codigo = (
                MotorAcademico
                ._normalizar(
                    cargo.codigo
                )
            )
            nome = (
                MotorAcademico
                ._normalizar(
                    cargo.nome
                )
            )

            if (
                "professor" in codigo
                or "professor" in nome
                or "docente" in codigo
                or "docente" in nome
            ):
                return True

        if funcao and funcao.estado == "ativo":
            codigo = (
                MotorAcademico
                ._normalizar(
                    funcao.codigo
                )
            )
            nome = (
                MotorAcademico
                ._normalizar(
                    funcao.nome
                )
            )
            categoria = (
                MotorAcademico
                ._normalizar(
                    funcao.categoria
                )
            )

            termos = {
                codigo,
                nome,
                categoria,
            }

            if any(
                (
                    "docencia" in termo
                    or "docente" in termo
                    or "professor" in termo
                )
                for termo in termos
            ):
                return True

        return False

    @staticmethod
    def listar_professores_ativos(
        *,
        escola_id,
    ):
        """
        Retorna apenas funcionários ativos com vínculo docente ativo.
        """

        funcionarios = (
            db.session.execute(
                db.select(
                    Funcionario
                ).where(
                    Funcionario.escola_id
                    == escola_id,
                    Funcionario.estado
                    == "ativo",
                    Funcionario.arquivado_em
                    .is_(None),
                ).order_by(
                    Funcionario.nome_completo
                    .asc()
                )
            )
            .scalars()
            .all()
        )

        return [
            funcionario
            for funcionario in funcionarios
            if (
                MotorAcademico
                ._vinculo_e_docente(
                    funcionario.vinculo_atual
                )
            )
        ]

    @staticmethod
    def listar_salas_ativas(
        *,
        escola_id,
    ):
        return (
            db.session.execute(
                db.select(
                    Sala
                ).where(
                    Sala.escola_id
                    == escola_id,
                    Sala.estado == "ativo",
                    Sala.arquivado_em
                    .is_(None),
                ).order_by(
                    Sala.nome.asc()
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def criar_sala(
        *,
        escola_id,
        dados,
        utilizador,
    ):
        codigo = str(
            dados.get("codigo") or ""
        ).strip()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        if not codigo:
            return MotorAcademico._erro(
                "Informe o código da sala."
            )

        if not nome:
            return MotorAcademico._erro(
                "Informe o nome da sala."
            )

        capacidade = (
            MotorAcademico._inteiro(
                dados.get("capacidade")
            )
        )

        if (
            capacidade is not None
            and capacidade <= 0
        ):
            return MotorAcademico._erro(
                "A capacidade da sala deve ser superior a zero."
            )

        existente = (
            db.session.execute(
                db.select(
                    Sala
                ).where(
                    Sala.escola_id
                    == escola_id,
                    db.or_(
                        Sala.codigo
                        == codigo,
                        Sala.nome
                        == nome,
                    ),
                )
            )
            .scalars()
            .first()
        )

        if existente:
            return MotorAcademico._erro(
                "Já existe uma sala com este código ou nome."
            )

        sala = Sala(
            escola_id=escola_id,
            codigo=codigo,
            nome=nome,
            bloco=(
                str(
                    dados.get("bloco")
                    or ""
                ).strip()
                or None
            ),
            localizacao=(
                str(
                    dados.get(
                        "localizacao"
                    )
                    or ""
                ).strip()
                or None
            ),
            capacidade=capacidade,
            estado="ativo",
            observacoes=(
                str(
                    dados.get(
                        "observacoes"
                    )
                    or ""
                ).strip()
                or None
            ),
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(sala)
            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Sala criada com sucesso."
                ),
                "objeto": sala,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Já existe uma sala com este código ou nome."
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível criar a sala."
            )

    @staticmethod
    def _sala_ocupada(
        *,
        escola_id,
        ano_letivo_id,
        sala_id,
        turno,
        ignorar_turma_id=None,
    ):
        if (
            sala_id is None
            or not turno
        ):
            return False

        consulta = (
            db.select(
                Turma.id
            ).where(
                Turma.escola_id
                == escola_id,
                Turma.ano_letivo_id
                == ano_letivo_id,
                Turma.sala_id
                == sala_id,
                Turma.turno
                == turno,
                Turma.estado
                == "ativo",
                Turma.arquivado_em
                .is_(None),
            )
        )

        if ignorar_turma_id:
            consulta = (
                consulta.where(
                    Turma.id
                    != ignorar_turma_id
                )
            )

        return (
            db.session.execute(
                consulta
            ).first()
            is not None
        )

    @staticmethod
    def criar_turma_por_oferta(
        *,
        escola_id,
        oferta_classe_id,
        dados,
        utilizador,
    ):
        """
        Cria uma Turma a partir de uma OfertaClasse válida.

        O contexto académico não é escolhido novamente:
        - ano_letivo_id vem da OfertaClasse;
        - classe_id vem da OfertaClasse.

        O utilizador informa apenas dados operacionais da turma.
        """

        oferta_classe_id = (
            MotorAcademico._inteiro(
                oferta_classe_id
            )
        )

        oferta = (
            MotorAcademico
            ._obter_oferta_classe(
                escola_id=escola_id,
                oferta_classe_id=(
                    oferta_classe_id
                ),
            )
        )

        if oferta is None:
            return MotorAcademico._erro(
                "Oferta de Classe inválida."
            )

        codigo = str(
            dados.get("codigo") or ""
        ).strip()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        if not codigo:
            return MotorAcademico._erro(
                "Informe o código da turma."
            )

        if not nome:
            return MotorAcademico._erro(
                "Informe o nome da turma."
            )

        turno = str(
            dados.get("turno") or ""
        ).strip() or None

        sala_id = (
            MotorAcademico._inteiro(
                dados.get("sala_id")
            )
        )

        sala = None

        if sala_id:
            sala = db.session.get(
                Sala,
                sala_id,
            )

            if (
                sala is None
                or sala.escola_id != escola_id
                or not sala.esta_ativa
            ):
                return MotorAcademico._erro(
                    "Sala inválida."
                )

        descricao = str(
            dados.get("descricao") or ""
        ).strip() or None

        capacidade = (
            MotorAcademico._inteiro(
                dados.get("capacidade")
            )
        )

        if (
            capacidade is not None
            and capacidade <= 0
        ):
            return MotorAcademico._erro(
                "A capacidade deve ser superior a zero."
            )

        diretor_turma_id = (
            MotorAcademico._inteiro(
                dados.get("diretor_turma_id")
            )
        )

        diretor = None

        if diretor_turma_id:
            diretor = db.session.get(
                Funcionario,
                diretor_turma_id,
            )

            if (
                diretor is None
                or diretor.escola_id != escola_id
                or diretor.estado != "ativo"
                or diretor.arquivado_em is not None
            ):
                return MotorAcademico._erro(
                    "Diretor de Turma inválido."
                )

            if not (
                MotorAcademico
                ._vinculo_e_docente(
                    diretor.vinculo_atual
                )
            ):
                return MotorAcademico._erro(
                    (
                        "O Diretor de Turma deve ser "
                        "um funcionário com vínculo docente ativo."
                    )
                )

        if (
            sala
            and turno
            and MotorAcademico._sala_ocupada(
                escola_id=escola_id,
                ano_letivo_id=(
                    oferta.ano_letivo_id
                ),
                sala_id=sala.id,
                turno=turno,
            )
        ):
            return MotorAcademico._erro(
                (
                    f"A sala {sala.nome} já está ocupada "
                    f"no turno {turno} neste ano letivo."
                )
            )

        if (
            sala
            and sala.capacidade
            and capacidade
            and capacidade > sala.capacidade
        ):
            return MotorAcademico._erro(
                (
                    f"A capacidade informada ({capacidade}) "
                    f"é superior à capacidade da sala "
                    f"({sala.capacidade})."
                )
            )

        # Proteção explícita antes das constraints do banco.
        codigo_existente = (
            db.session.execute(
                db.select(
                    Turma.id
                ).where(
                    Turma.escola_id
                    == escola_id,
                    Turma.ano_letivo_id
                    == oferta.ano_letivo_id,
                    Turma.codigo
                    == codigo,
                )
            )
            .first()
        )

        if codigo_existente:
            return MotorAcademico._erro(
                (
                    "Já existe uma turma com este código "
                    "neste ano letivo."
                )
            )

        nome_existente = (
            db.session.execute(
                db.select(
                    Turma.id
                ).where(
                    Turma.escola_id
                    == escola_id,
                    Turma.ano_letivo_id
                    == oferta.ano_letivo_id,
                    Turma.nome
                    == nome,
                )
            )
            .first()
        )

        if nome_existente:
            return MotorAcademico._erro(
                (
                    "Já existe uma turma com este nome "
                    "neste ano letivo."
                )
            )

        turma = Turma(
            escola_id=escola_id,
            ano_letivo_id=(
                oferta.ano_letivo_id
            ),
            classe_id=(
                oferta.classe_id
            ),
            codigo=codigo,
            nome=nome,
            descricao=descricao,
            turno=turno,
            sala_id=(
                sala.id
                if sala
                else None
            ),
            capacidade=capacidade,
            diretor_turma_id=(
                diretor.id
                if diretor
                else None
            ),
            ordem=(
                MotorAcademico._inteiro(
                    dados.get("ordem")
                )
                or 0
            ),
            estado="ativo",
            criado_por_id=utilizador.id,
        )

        try:
            db.session.add(
                turma
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Turma criada com sucesso."
                ),
                "objeto": turma,
                "oferta_classe": oferta,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorAcademico._erro(
                (
                    "Não foi possível criar a turma "
                    "por conflito de código ou nome."
                )
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível criar a turma."
            )

    @staticmethod
    def obter_sala(
        *,
        escola_id,
        sala_id,
    ):
        sala_id = (
            MotorAcademico._inteiro(
                sala_id
            )
        )

        if sala_id is None:
            return None

        sala = db.session.get(
            Sala,
            sala_id,
        )

        if (
            sala is None
            or sala.escola_id != escola_id
        ):
            return None

        return sala

    @staticmethod
    def atualizar_sala(
        *,
        escola_id,
        sala_id,
        dados,
    ):
        sala = (
            MotorAcademico.obter_sala(
                escola_id=escola_id,
                sala_id=sala_id,
            )
        )

        if (
            sala is None
            or sala.arquivado_em is not None
        ):
            return MotorAcademico._erro(
                "Sala inválida."
            )

        codigo = str(
            dados.get("codigo") or ""
        ).strip()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        if not codigo:
            return MotorAcademico._erro(
                "Informe o código da sala."
            )

        if not nome:
            return MotorAcademico._erro(
                "Informe o nome da sala."
            )

        capacidade = (
            MotorAcademico._inteiro(
                dados.get("capacidade")
            )
        )

        if (
            capacidade is not None
            and capacidade <= 0
        ):
            return MotorAcademico._erro(
                "A capacidade da sala deve ser superior a zero."
            )

        conflito = (
            db.session.execute(
                db.select(
                    Sala.id
                ).where(
                    Sala.escola_id
                    == escola_id,
                    Sala.id != sala.id,
                    db.or_(
                        Sala.codigo == codigo,
                        Sala.nome == nome,
                    ),
                )
            )
            .first()
        )

        if conflito:
            return MotorAcademico._erro(
                "Já existe outra sala com este código ou nome."
            )

        if capacidade is not None:
            turma_excede = (
                db.session.execute(
                    db.select(
                        Turma
                    ).where(
                        Turma.escola_id
                        == escola_id,
                        Turma.sala_id
                        == sala.id,
                        Turma.estado
                        == "ativo",
                        Turma.arquivado_em
                        .is_(None),
                        Turma.capacidade
                        .is_not(None),
                        Turma.capacidade
                        > capacidade,
                    )
                )
                .scalars()
                .first()
            )

            if turma_excede:
                return MotorAcademico._erro(
                    (
                        f"A sala não pode ter capacidade "
                        f"{capacidade}, pois a turma "
                        f"{turma_excede.nome} está configurada "
                        f"para {turma_excede.capacidade} alunos."
                    )
                )

        try:
            sala.codigo = codigo
            sala.nome = nome
            sala.capacidade = capacidade
            sala.bloco = (
                str(
                    dados.get("bloco")
                    or ""
                ).strip()
                or None
            )
            sala.localizacao = (
                str(
                    dados.get(
                        "localizacao"
                    )
                    or ""
                ).strip()
                or None
            )
            sala.observacoes = (
                str(
                    dados.get(
                        "observacoes"
                    )
                    or ""
                ).strip()
                or None
            )
            sala.atualizado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Sala atualizada com sucesso."
                ),
                "objeto": sala,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Já existe outra sala com este código ou nome."
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível atualizar a sala."
            )

    @staticmethod
    def arquivar_sala(
        *,
        escola_id,
        sala_id,
    ):
        sala = (
            MotorAcademico.obter_sala(
                escola_id=escola_id,
                sala_id=sala_id,
            )
        )

        if (
            sala is None
            or sala.arquivado_em is not None
        ):
            return MotorAcademico._erro(
                "Sala inválida."
            )

        turma_ativa = (
            db.session.execute(
                db.select(
                    Turma
                ).where(
                    Turma.escola_id
                    == escola_id,
                    Turma.sala_id
                    == sala.id,
                    Turma.estado
                    == "ativo",
                    Turma.arquivado_em
                    .is_(None),
                )
            )
            .scalars()
            .first()
        )

        if turma_ativa:
            return MotorAcademico._erro(
                (
                    f"A sala está em uso pela turma "
                    f"{turma_ativa.nome}. "
                    f"Reatribua ou arquive essa turma primeiro."
                )
            )

        try:
            sala.estado = "arquivado"
            sala.arquivado_em = (
                datetime.now(
                    timezone.utc
                )
            )
            sala.atualizado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Sala arquivada com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível arquivar a sala."
            )

    @staticmethod
    def atualizar_turma(
        *,
        escola_id,
        turma_id,
        dados,
    ):
        turma = (
            MotorAcademico._obter_turma(
                escola_id=escola_id,
                turma_id=turma_id,
            )
        )

        if turma is None:
            return MotorAcademico._erro(
                "Turma inválida."
            )

        codigo = str(
            dados.get("codigo") or ""
        ).strip()

        nome = str(
            dados.get("nome") or ""
        ).strip()

        if not codigo:
            return MotorAcademico._erro(
                "Informe o código da turma."
            )

        if not nome:
            return MotorAcademico._erro(
                "Informe o nome da turma."
            )

        turno = str(
            dados.get("turno") or ""
        ).strip() or None

        capacidade = (
            MotorAcademico._inteiro(
                dados.get("capacidade")
            )
        )

        if (
            capacidade is not None
            and capacidade <= 0
        ):
            return MotorAcademico._erro(
                "A capacidade deve ser superior a zero."
            )

        sala_id = (
            MotorAcademico._inteiro(
                dados.get("sala_id")
            )
        )

        sala = None

        if sala_id:
            sala = (
                MotorAcademico.obter_sala(
                    escola_id=escola_id,
                    sala_id=sala_id,
                )
            )

            if (
                sala is None
                or not sala.esta_ativa
            ):
                return MotorAcademico._erro(
                    "Sala inválida."
                )

            if (
                turno
                and MotorAcademico
                ._sala_ocupada(
                    escola_id=escola_id,
                    ano_letivo_id=(
                        turma.ano_letivo_id
                    ),
                    sala_id=sala.id,
                    turno=turno,
                    ignorar_turma_id=(
                        turma.id
                    ),
                )
            ):
                return MotorAcademico._erro(
                    (
                        f"A sala {sala.nome} já está "
                        f"ocupada no turno {turno} "
                        f"neste ano letivo."
                    )
                )

            if (
                sala.capacidade
                and capacidade
                and capacidade
                > sala.capacidade
            ):
                return MotorAcademico._erro(
                    (
                        f"A capacidade informada ({capacidade}) "
                        f"é superior à capacidade da sala "
                        f"({sala.capacidade})."
                    )
                )

        diretor_turma_id = (
            MotorAcademico._inteiro(
                dados.get("diretor_turma_id")
            )
        )

        diretor = None

        if diretor_turma_id:
            diretor = db.session.get(
                Funcionario,
                diretor_turma_id,
            )

            if (
                diretor is None
                or diretor.escola_id
                != escola_id
                or diretor.estado
                != "ativo"
                or diretor.arquivado_em
                is not None
                or not (
                    MotorAcademico
                    ._vinculo_e_docente(
                        diretor.vinculo_atual
                    )
                )
            ):
                return MotorAcademico._erro(
                    (
                        "O Diretor de Turma deve ser "
                        "um funcionário com vínculo docente ativo."
                    )
                )

        conflito_codigo = (
            db.session.execute(
                db.select(
                    Turma.id
                ).where(
                    Turma.escola_id
                    == escola_id,
                    Turma.ano_letivo_id
                    == turma.ano_letivo_id,
                    Turma.id != turma.id,
                    Turma.codigo == codigo,
                )
            )
            .first()
        )

        if conflito_codigo:
            return MotorAcademico._erro(
                (
                    "Já existe outra turma com este código "
                    "neste ano letivo."
                )
            )

        conflito_nome = (
            db.session.execute(
                db.select(
                    Turma.id
                ).where(
                    Turma.escola_id
                    == escola_id,
                    Turma.ano_letivo_id
                    == turma.ano_letivo_id,
                    Turma.id != turma.id,
                    Turma.nome == nome,
                )
            )
            .first()
        )

        if conflito_nome:
            return MotorAcademico._erro(
                (
                    "Já existe outra turma com este nome "
                    "neste ano letivo."
                )
            )

        try:
            turma.codigo = codigo
            turma.nome = nome
            turma.turno = turno
            turma.sala_id = (
                sala.id
                if sala
                else None
            )
            turma.capacidade = capacidade
            turma.diretor_turma_id = (
                diretor.id
                if diretor
                else None
            )
            turma.descricao = (
                str(
                    dados.get("descricao")
                    or ""
                ).strip()
                or None
            )
            turma.ordem = (
                MotorAcademico._inteiro(
                    dados.get("ordem")
                )
                or 0
            )
            turma.atualizado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Turma atualizada com sucesso."
                ),
                "objeto": turma,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorAcademico._erro(
                (
                    "Não foi possível atualizar a turma "
                    "por conflito de código ou nome."
                )
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível atualizar a turma."
            )

    @staticmethod
    def arquivar_turma(
        *,
        escola_id,
        turma_id,
    ):
        turma = (
            MotorAcademico._obter_turma(
                escola_id=escola_id,
                turma_id=turma_id,
            )
        )

        if turma is None:
            return MotorAcademico._erro(
                "Turma inválida."
            )

        agora = datetime.now(
            timezone.utc
        )

        try:
            for oferta_turma in (
                turma.ofertas_academicas
                or []
            ):
                if (
                    oferta_turma.arquivado_em
                    is not None
                ):
                    continue

                for item in (
                    oferta_turma.disciplinas
                    or []
                ):
                    if (
                        item.arquivado_em
                        is None
                    ):
                        item.estado = "arquivado"
                        item.arquivado_em = agora
                        item.atualizado_em = agora

                oferta_turma.estado = (
                    "arquivado"
                )
                oferta_turma.arquivado_em = (
                    agora
                )
                oferta_turma.atualizado_em = (
                    agora
                )

            turma.estado = "arquivado"
            turma.arquivado_em = agora
            turma.atualizado_em = agora

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Turma arquivada com sucesso. "
                    "O histórico académico foi preservado."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível arquivar a turma."
            )

    @staticmethod
    def sincronizar_oferta_turma(
        *,
        escola_id,
        turma_id,
        oferta_classe_id,
        matriz_curricular_id,
        utilizador,
    ):
        """
        Aplica uma matriz publicada à turma.

        É idempotente:
        - se a OfertaTurma ainda não existe, cria;
        - se já existe com o mesmo contexto, reutiliza;
        - cria apenas disciplinas operacionais faltantes;
        - nunca duplica OfertaTurmaDisciplina.

        Uma OfertaTurma já existente não pode ser trocada para
        outra OfertaClasse/Matriz por esta operação, para preservar
        o histórico académico.
        """

        oferta_classe_id = (
            MotorAcademico._inteiro(
                oferta_classe_id
            )
        )

        matriz_curricular_id = (
            MotorAcademico._inteiro(
                matriz_curricular_id
            )
        )

        turma = MotorAcademico._obter_turma(
            escola_id=escola_id,
            turma_id=turma_id,
        )

        if turma is None:
            return MotorAcademico._erro(
                "Turma inválida."
            )

        oferta = (
            MotorAcademico
            ._obter_oferta_classe(
                escola_id=escola_id,
                oferta_classe_id=(
                    oferta_classe_id
                ),
            )
        )

        if oferta is None:
            return MotorAcademico._erro(
                "Oferta de Classe inválida."
            )

        matriz = (
            MotorAcademico
            ._obter_matriz_publicada(
                escola_id=escola_id,
                matriz_curricular_id=(
                    matriz_curricular_id
                ),
            )
        )

        if matriz is None:
            return MotorAcademico._erro(
                "Selecione uma Matriz Curricular publicada."
            )

        erro_contexto = (
            MotorAcademico
            ._validar_contexto(
                turma=turma,
                oferta=oferta,
                matriz=matriz,
            )
        )

        if erro_contexto:
            return MotorAcademico._erro(
                erro_contexto
            )

        itens_matriz = [
            item
            for item in matriz.disciplinas
            if (
                item.arquivado_em is None
                and item.estado == "ativo"
            )
        ]

        if not itens_matriz:
            return MotorAcademico._erro(
                "A matriz publicada não possui "
                "disciplinas ativas."
            )

        # Uma matriz publicada deve possuir carga operacional
        # completa por disciplina.
        for item in itens_matriz:

            if (
                item.aulas_semanais is None
                or item.aulas_semanais <= 0
            ):
                return MotorAcademico._erro(
                    (
                        f"A disciplina "
                        f"{item.disciplina.nome} "
                        f"não possui aulas semanais válidas."
                    )
                )

            if (
                item.duracao_aula_minutos is None
                or item.duracao_aula_minutos <= 0
            ):
                return MotorAcademico._erro(
                    (
                        f"A disciplina "
                        f"{item.disciplina.nome} "
                        f"não possui duração da aula válida."
                    )
                )

            if (
                item.carga_horaria_semanal
                is None
            ):
                return MotorAcademico._erro(
                    (
                        f"A disciplina "
                        f"{item.disciplina.nome} "
                        f"não possui carga semanal calculada. "
                        f"Recalcule a matriz primeiro."
                    )
                )

        oferta_turma = (
            MotorAcademico
            ._obter_oferta_turma(
                escola_id=escola_id,
                turma_id=turma.id,
            )
        )

        try:
            if oferta_turma is None:

                codigo = (
                    f"OT-{turma.codigo}-"
                    f"{oferta.codigo}"
                )[:120]

                nome = (
                    f"{turma.nome} — "
                    f"{oferta.nome}"
                )[:180]

                oferta_turma = OfertaTurma(
                    escola_id=escola_id,
                    ano_letivo_id=(
                        turma.ano_letivo_id
                    ),
                    turma_id=turma.id,
                    oferta_classe_id=(
                        oferta.id
                    ),
                    matriz_curricular_id=(
                        matriz.id
                    ),
                    codigo=codigo,
                    nome=nome,
                    estado="ativo",
                    data_inicio=(
                        turma.ano_letivo.data_inicio
                        if turma.ano_letivo
                        else None
                    ),
                    data_fim=(
                        turma.ano_letivo.data_fim
                        if turma.ano_letivo
                        else None
                    ),
                    criado_por_id=utilizador.id,
                )

                db.session.add(
                    oferta_turma
                )

                db.session.flush()

            else:
                if (
                    oferta_turma.oferta_classe_id
                    != oferta.id
                ):
                    return MotorAcademico._erro(
                        (
                            "Esta turma já possui uma "
                            "Oferta de Classe aplicada. "
                            "Não é permitido trocar o "
                            "contexto por sincronização."
                        )
                    )

                if (
                    oferta_turma.matriz_curricular_id
                    != matriz.id
                ):
                    return MotorAcademico._erro(
                        (
                            "Esta turma já possui outra "
                            "Matriz Curricular aplicada. "
                            "Crie um fluxo de alteração "
                            "curricular/versionamento antes "
                            "de substituir a matriz."
                        )
                    )

            existentes = {
                item.matriz_disciplina_id
                for item
                in oferta_turma.disciplinas
                if item.arquivado_em is None
            }

            criadas = 0
            ignoradas = 0

            for item_matriz in itens_matriz:

                if (
                    item_matriz.id
                    in existentes
                ):
                    ignoradas += 1
                    continue

                codigo_disciplina = (
                    f"{oferta_turma.codigo}-"
                    f"{item_matriz.disciplina.codigo}"
                )[:140]

                oferta_disciplina = (
                    OfertaTurmaDisciplina(
                        escola_id=escola_id,
                        ano_letivo_id=(
                            turma.ano_letivo_id
                        ),
                        oferta_turma_id=(
                            oferta_turma.id
                        ),
                        matriz_disciplina_id=(
                            item_matriz.id
                        ),
                        disciplina_id=(
                            item_matriz.disciplina_id
                        ),
                        professor_id=None,
                        codigo=(
                            codigo_disciplina
                        ),
                        carga_horaria_semanal=(
                            item_matriz
                            .carga_horaria_semanal
                        ),
                        aulas_semanais=(
                            item_matriz
                            .aulas_semanais
                        ),
                        duracao_aula_minutos=(
                            item_matriz
                            .duracao_aula_minutos
                        ),
                        ordem=(
                            item_matriz.ordem
                            or 0
                        ),
                        estado="ativo",
                        data_inicio=(
                            oferta_turma.data_inicio
                        ),
                        data_fim=(
                            oferta_turma.data_fim
                        ),
                        criado_por_id=(
                            utilizador.id
                        ),
                    )
                )

                db.session.add(
                    oferta_disciplina
                )

                criadas += 1

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Matriz curricular aplicada "
                    "à turma com sucesso."
                ),
                "objeto": oferta_turma,
                "quantidade_criada": criadas,
                "quantidade_ignorada": ignoradas,
            }

        except IntegrityError:
            db.session.rollback()

            return MotorAcademico._erro(
                (
                    "Não foi possível sincronizar a turma "
                    "porque já existe um vínculo académico "
                    "com o mesmo código/contexto."
                )
            )

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível aplicar a matriz à turma."
            )

    @staticmethod
    def _obter_oferta_disciplina(
        *,
        escola_id,
        oferta_turma_disciplina_id,
    ):
        return (
            db.session.execute(
                db.select(
                    OfertaTurmaDisciplina
                ).where(
                    OfertaTurmaDisciplina.id
                    == oferta_turma_disciplina_id,
                    OfertaTurmaDisciplina.escola_id
                    == escola_id,
                    OfertaTurmaDisciplina.arquivado_em
                    .is_(None),
                    OfertaTurmaDisciplina.estado
                    == "ativo",
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def associar_professor(
        *,
        escola_id,
        oferta_turma_disciplina_id,
        professor_id,
        utilizador,
    ):
        """
        Associa um funcionário ativo da mesma escola
        à disciplina operacional da turma.
        """

        item = (
            MotorAcademico
            ._obter_oferta_disciplina(
                escola_id=escola_id,
                oferta_turma_disciplina_id=(
                    oferta_turma_disciplina_id
                ),
            )
        )

        if item is None:
            return MotorAcademico._erro(
                "Disciplina da turma inválida."
            )

        professor_id = (
            MotorAcademico._inteiro(
                professor_id
            )
        )

        professor = db.session.get(
            Funcionario,
            professor_id,
        )

        if (
            professor is None
            or professor.escola_id != escola_id
            or professor.estado != "ativo"
        ):
            return MotorAcademico._erro(
                "Professor/funcionário inválido."
            )

        try:
            item.professor_id = (
                professor.id
            )

            item.atualizado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Professor associado à "
                    "disciplina com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível associar o professor."
            )

    @staticmethod
    def remover_professor(
        *,
        escola_id,
        oferta_turma_disciplina_id,
        utilizador,
    ):
        item = (
            MotorAcademico
            ._obter_oferta_disciplina(
                escola_id=escola_id,
                oferta_turma_disciplina_id=(
                    oferta_turma_disciplina_id
                ),
            )
        )

        if item is None:
            return MotorAcademico._erro(
                "Disciplina da turma inválida."
            )

        try:
            item.professor_id = None

            item.atualizado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Professor removido da "
                    "disciplina com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return MotorAcademico._erro(
                "Não foi possível remover o professor."
            )
