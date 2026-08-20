from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import (
    AnoLetivo,
    AreaFormacao,
    CicloEnsino,
    CicloClasse,
    Classe,
    Curso,
    Disciplina,
    Funcionario,
    MatrizCurricular,
    MatrizCurricularDisciplina,
    OfertaClasse,
    OfertaTurma,
    OfertaTurmaDisciplina,
    SubsistemaEnsino,
    Turma,
)


class NucleoAcademicoService:

    @staticmethod
    def texto(valor):
        if valor is None:
            return None
        valor = str(valor).strip()
        return valor or None

    @staticmethod
    def inteiro(valor):
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def decimal(valor):
        if valor in (None, ''):
            return None
        try:
            return Decimal(str(valor)).quantize(Decimal('0.01'))
        except (InvalidOperation, TypeError, ValueError):
            return None

    @staticmethod
    def _guardar(objeto, mensagem):
        try:
            db.session.add(objeto)
            db.session.commit()
            return {'sucesso': True, 'mensagem': mensagem, 'objeto': objeto}
        except IntegrityError:
            db.session.rollback()
            return {
                'sucesso': False,
                'mensagem': 'Ja existe um registo com o mesmo codigo ou nome neste contexto.',
            }
        except SQLAlchemyError:
            db.session.rollback()
            return {'sucesso': False, 'mensagem': 'Nao foi possivel guardar o registo.'}

    @staticmethod
    def _commit(mensagem):
        try:
            db.session.commit()
            return {'sucesso': True, 'mensagem': mensagem}
        except IntegrityError:
            db.session.rollback()
            return {
                'sucesso': False,
                'mensagem': 'Nao foi possivel concluir a operacao por conflito de dados.',
            }
        except SQLAlchemyError:
            db.session.rollback()
            return {'sucesso': False, 'mensagem': 'Nao foi possivel concluir a operacao.'}

    @staticmethod
    def _mesma_escola(objeto, escola_id):
        return bool(objeto and objeto.escola_id == escola_id)

    @staticmethod
    def anos_letivos(escola_id):
        return db.session.execute(
            db.select(AnoLetivo).where(
                AnoLetivo.escola_id == escola_id,
                AnoLetivo.arquivado_em.is_(None),
            ).order_by(AnoLetivo.data_inicio.desc(), AnoLetivo.id.desc())
        ).scalars().all()

    @staticmethod
    def classes(escola_id):
        return db.session.execute(
            db.select(Classe).where(
                Classe.escola_id == escola_id,
                Classe.arquivado_em.is_(None),
                Classe.estado == 'ativo',
            ).order_by(Classe.ordem.asc(), Classe.nome.asc())
        ).scalars().all()

    @staticmethod
    def disciplinas(escola_id):
        return db.session.execute(
            db.select(Disciplina).where(
                Disciplina.escola_id == escola_id,
                Disciplina.arquivado_em.is_(None),
                Disciplina.estado == 'ativo',
            ).order_by(
                Disciplina.area.asc(),
                Disciplina.ordem.asc(),
                Disciplina.nome.asc(),
            )
        ).scalars().all()

    @staticmethod
    def funcionarios(escola_id):
        return db.session.execute(
            db.select(Funcionario).where(
                Funcionario.escola_id == escola_id,
                Funcionario.estado == 'ativo',
            ).order_by(Funcionario.nome_completo.asc())
        ).scalars().all()

    @staticmethod
    def turmas(escola_id):
        return db.session.execute(
            db.select(Turma).where(
                Turma.escola_id == escola_id,
                Turma.arquivado_em.is_(None),
                Turma.estado == 'ativo',
            ).order_by(Turma.ano_letivo_id.desc(), Turma.ordem.asc(), Turma.nome.asc())
        ).scalars().all()

    @staticmethod
    def subsistemas(escola_id):
        return db.session.execute(
            db.select(SubsistemaEnsino).where(
                SubsistemaEnsino.escola_id == escola_id,
                SubsistemaEnsino.arquivado_em.is_(None),
            ).order_by(SubsistemaEnsino.ordem.asc(), SubsistemaEnsino.nome.asc())
        ).scalars().all()

    @staticmethod
    def ciclos(escola_id):
        return db.session.execute(
            db.select(CicloEnsino).where(
                CicloEnsino.escola_id == escola_id,
                CicloEnsino.arquivado_em.is_(None),
            ).order_by(CicloEnsino.subsistema_id.asc(), CicloEnsino.ordem.asc(), CicloEnsino.nome.asc())
        ).scalars().all()

    @staticmethod
    def areas(escola_id):
        return db.session.execute(
            db.select(AreaFormacao).where(
                AreaFormacao.escola_id == escola_id,
                AreaFormacao.arquivado_em.is_(None),
            ).order_by(AreaFormacao.subsistema_id.asc(), AreaFormacao.ordem.asc(), AreaFormacao.nome.asc())
        ).scalars().all()

    @staticmethod
    def cursos(escola_id):
        return db.session.execute(
            db.select(Curso).where(
                Curso.escola_id == escola_id,
                Curso.arquivado_em.is_(None),
            ).order_by(Curso.subsistema_id.asc(), Curso.ordem.asc(), Curso.nome.asc())
        ).scalars().all()

    @staticmethod
    def ofertas_classes(escola_id):
        return db.session.execute(
            db.select(OfertaClasse).where(
                OfertaClasse.escola_id == escola_id,
                OfertaClasse.arquivado_em.is_(None),
            ).order_by(OfertaClasse.ano_letivo_id.desc(), OfertaClasse.ordem.asc(), OfertaClasse.nome.asc())
        ).scalars().all()

    @staticmethod
    def matrizes(escola_id):
        return db.session.execute(
            db.select(MatrizCurricular).where(
                MatrizCurricular.escola_id == escola_id,
                MatrizCurricular.arquivado_em.is_(None),
            ).order_by(MatrizCurricular.ano_letivo_id.desc(), MatrizCurricular.criado_em.desc())
        ).scalars().all()

    @staticmethod
    def obter_subsistema(*, escola_id, item_id):
        obj = db.session.get(SubsistemaEnsino, item_id)
        return obj if NucleoAcademicoService._mesma_escola(obj, escola_id) else None

    @staticmethod
    def obter_ciclo(*, escola_id, item_id):
        obj = db.session.get(CicloEnsino, item_id)
        return obj if NucleoAcademicoService._mesma_escola(obj, escola_id) else None

    @staticmethod
    def obter_area(*, escola_id, item_id):
        obj = db.session.get(AreaFormacao, item_id)
        return obj if NucleoAcademicoService._mesma_escola(obj, escola_id) else None

    @staticmethod
    def obter_curso(*, escola_id, item_id):
        obj = db.session.get(Curso, item_id)
        return obj if NucleoAcademicoService._mesma_escola(obj, escola_id) else None

    @staticmethod
    def criar_subsistema(*, escola_id, dados, utilizador):
        codigo = NucleoAcademicoService.texto(dados.get('codigo'))
        nome = NucleoAcademicoService.texto(dados.get('nome'))
        if not codigo or not nome:
            return {'sucesso': False, 'mensagem': 'Codigo e nome sao obrigatorios.'}
        obj = SubsistemaEnsino(
            escola_id=escola_id,
            codigo=codigo,
            nome=nome,
            descricao=NucleoAcademicoService.texto(dados.get('descricao')),
            ordem=NucleoAcademicoService.inteiro(dados.get('ordem')) or 0,
            estado='ativo',
            criado_por_id=utilizador.id,
        )
        return NucleoAcademicoService._guardar(obj, 'Subsistema criado com sucesso.')

    @staticmethod
    def atualizar_subsistema(*, objeto, dados):
        codigo = NucleoAcademicoService.texto(dados.get('codigo'))
        nome = NucleoAcademicoService.texto(dados.get('nome'))
        if not codigo or not nome:
            return {'sucesso': False, 'mensagem': 'Codigo e nome sao obrigatorios.'}
        objeto.codigo = codigo
        objeto.nome = nome
        objeto.descricao = NucleoAcademicoService.texto(dados.get('descricao'))
        objeto.ordem = NucleoAcademicoService.inteiro(dados.get('ordem')) or 0
        return NucleoAcademicoService._commit('Subsistema atualizado com sucesso.')

    @staticmethod
    def arquivar_subsistema(*, objeto):
        if objeto.e_sistema:
            return {'sucesso': False, 'mensagem': 'Este subsistema e protegido pelo sistema.'}
        tem_dependencias = (
            db.session.execute(db.select(CicloEnsino.id).where(CicloEnsino.subsistema_id == objeto.id, CicloEnsino.arquivado_em.is_(None))).first()
            or db.session.execute(db.select(AreaFormacao.id).where(AreaFormacao.subsistema_id == objeto.id, AreaFormacao.arquivado_em.is_(None))).first()
            or db.session.execute(db.select(Curso.id).where(Curso.subsistema_id == objeto.id, Curso.arquivado_em.is_(None))).first()
            or db.session.execute(db.select(OfertaClasse.id).where(OfertaClasse.subsistema_id == objeto.id, OfertaClasse.arquivado_em.is_(None))).first()
        )
        if tem_dependencias:
            return {'sucesso': False, 'mensagem': 'O subsistema possui estruturas ativas dependentes. Arquive-as primeiro.'}
        objeto.estado = 'inativo'
        objeto.arquivado_em = datetime.now(timezone.utc)
        return NucleoAcademicoService._commit('Subsistema arquivado com sucesso.')

    @staticmethod
    def criar_ciclo(*, escola_id, dados, utilizador):
        subsistema = NucleoAcademicoService.obter_subsistema(
            escola_id=escola_id,
            item_id=NucleoAcademicoService.inteiro(dados.get('subsistema_id')),
        )
        if subsistema is None or subsistema.arquivado_em is not None:
            return {'sucesso': False, 'mensagem': 'Subsistema invalido.'}
        codigo = NucleoAcademicoService.texto(dados.get('codigo'))
        nome = NucleoAcademicoService.texto(dados.get('nome'))
        if not codigo or not nome:
            return {'sucesso': False, 'mensagem': 'Codigo e nome sao obrigatorios.'}
        obj = CicloEnsino(
            escola_id=escola_id,
            subsistema_id=subsistema.id,
            codigo=codigo,
            nome=nome,
            descricao=NucleoAcademicoService.texto(dados.get('descricao')),
            ordem=NucleoAcademicoService.inteiro(dados.get('ordem')) or 0,
            estado='ativo',
            criado_por_id=utilizador.id,
        )
        return NucleoAcademicoService._guardar(obj, 'Ciclo criado com sucesso.')

    @staticmethod
    def atualizar_ciclo(*, escola_id, objeto, dados):
        subsistema = NucleoAcademicoService.obter_subsistema(
            escola_id=escola_id,
            item_id=NucleoAcademicoService.inteiro(dados.get('subsistema_id')),
        )
        if subsistema is None or subsistema.arquivado_em is not None:
            return {'sucesso': False, 'mensagem': 'Subsistema invalido.'}
        if objeto.ofertas_classes and objeto.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'O subsistema do ciclo nao pode ser alterado porque o ciclo ja e usado em ofertas de classe.'}
        codigo = NucleoAcademicoService.texto(dados.get('codigo'))
        nome = NucleoAcademicoService.texto(dados.get('nome'))
        if not codigo or not nome:
            return {'sucesso': False, 'mensagem': 'Codigo e nome sao obrigatorios.'}
        objeto.subsistema_id = subsistema.id
        objeto.codigo = codigo
        objeto.nome = nome
        objeto.descricao = NucleoAcademicoService.texto(dados.get('descricao'))
        objeto.ordem = NucleoAcademicoService.inteiro(dados.get('ordem')) or 0
        return NucleoAcademicoService._commit('Ciclo atualizado com sucesso.')

    @staticmethod
    def arquivar_ciclo(*, objeto):
        if objeto.e_sistema:
            return {'sucesso': False, 'mensagem': 'Este ciclo e protegido pelo sistema.'}
        tem_dependencias = (
            db.session.execute(db.select(AreaFormacao.id).where(AreaFormacao.ciclo_id == objeto.id, AreaFormacao.arquivado_em.is_(None))).first()
            or db.session.execute(db.select(Curso.id).where(Curso.ciclo_id == objeto.id, Curso.arquivado_em.is_(None))).first()
            or db.session.execute(db.select(OfertaClasse.id).where(OfertaClasse.ciclo_id == objeto.id, OfertaClasse.arquivado_em.is_(None))).first()
        )
        if tem_dependencias:
            return {'sucesso': False, 'mensagem': 'O ciclo possui estruturas ativas dependentes. Arquive-as primeiro.'}
        objeto.estado = 'inativo'
        objeto.arquivado_em = datetime.now(timezone.utc)
        return NucleoAcademicoService._commit('Ciclo arquivado com sucesso.')

    @staticmethod
    def criar_area(*, escola_id, dados, utilizador):
        subsistema = NucleoAcademicoService.obter_subsistema(
            escola_id=escola_id,
            item_id=NucleoAcademicoService.inteiro(dados.get('subsistema_id')),
        )
        if subsistema is None or subsistema.arquivado_em is not None:
            return {'sucesso': False, 'mensagem': 'Subsistema invalido.'}
        ciclo_id = NucleoAcademicoService.inteiro(dados.get('ciclo_id'))
        ciclo = NucleoAcademicoService.obter_ciclo(escola_id=escola_id, item_id=ciclo_id) if ciclo_id else None
        if ciclo and ciclo.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'O ciclo nao pertence ao subsistema selecionado.'}
        codigo = NucleoAcademicoService.texto(dados.get('codigo'))
        nome = NucleoAcademicoService.texto(dados.get('nome'))
        if not codigo or not nome:
            return {'sucesso': False, 'mensagem': 'Codigo e nome sao obrigatorios.'}
        obj = AreaFormacao(
            escola_id=escola_id,
            subsistema_id=subsistema.id,
            ciclo_id=ciclo.id if ciclo else None,
            codigo=codigo,
            nome=nome,
            tipo=NucleoAcademicoService.texto(dados.get('tipo')) or 'area_formacao',
            descricao=NucleoAcademicoService.texto(dados.get('descricao')),
            ordem=NucleoAcademicoService.inteiro(dados.get('ordem')) or 0,
            estado='ativo',
            criado_por_id=utilizador.id,
        )
        return NucleoAcademicoService._guardar(obj, 'Area criada com sucesso.')

    @staticmethod
    def atualizar_area(*, escola_id, objeto, dados):
        subsistema = NucleoAcademicoService.obter_subsistema(
            escola_id=escola_id,
            item_id=NucleoAcademicoService.inteiro(dados.get('subsistema_id')),
        )
        if subsistema is None:
            return {'sucesso': False, 'mensagem': 'Subsistema invalido.'}
        ciclo_id = NucleoAcademicoService.inteiro(dados.get('ciclo_id'))
        ciclo = NucleoAcademicoService.obter_ciclo(escola_id=escola_id, item_id=ciclo_id) if ciclo_id else None
        if ciclo and ciclo.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'O ciclo nao pertence ao subsistema.'}
        if (objeto.ofertas_classes or objeto.cursos) and objeto.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'O subsistema da area nao pode ser alterado porque ela ja esta em uso.'}
        objeto.subsistema_id = subsistema.id
        objeto.ciclo_id = ciclo.id if ciclo else None
        objeto.codigo = NucleoAcademicoService.texto(dados.get('codigo')) or objeto.codigo
        objeto.nome = NucleoAcademicoService.texto(dados.get('nome')) or objeto.nome
        objeto.tipo = NucleoAcademicoService.texto(dados.get('tipo')) or 'area_formacao'
        objeto.descricao = NucleoAcademicoService.texto(dados.get('descricao'))
        objeto.ordem = NucleoAcademicoService.inteiro(dados.get('ordem')) or 0
        return NucleoAcademicoService._commit('Area atualizada com sucesso.')

    @staticmethod
    def arquivar_area(*, objeto):
        if objeto.e_sistema:
            return {'sucesso': False, 'mensagem': 'Esta area e protegida pelo sistema.'}
        tem_dependencias = (
            db.session.execute(db.select(Curso.id).where(Curso.area_id == objeto.id, Curso.arquivado_em.is_(None))).first()
            or db.session.execute(db.select(OfertaClasse.id).where(OfertaClasse.area_id == objeto.id, OfertaClasse.arquivado_em.is_(None))).first()
        )
        if tem_dependencias:
            return {'sucesso': False, 'mensagem': 'A area possui estruturas ativas dependentes. Arquive-as primeiro.'}
        objeto.estado = 'inativo'
        objeto.arquivado_em = datetime.now(timezone.utc)
        return NucleoAcademicoService._commit('Area arquivada com sucesso.')

    @staticmethod
    def criar_curso(*, escola_id, dados, utilizador):
        subsistema = NucleoAcademicoService.obter_subsistema(
            escola_id=escola_id,
            item_id=NucleoAcademicoService.inteiro(dados.get('subsistema_id')),
        )
        if subsistema is None or subsistema.arquivado_em is not None:
            return {'sucesso': False, 'mensagem': 'Subsistema invalido.'}
        ciclo_id = NucleoAcademicoService.inteiro(dados.get('ciclo_id'))
        area_id = NucleoAcademicoService.inteiro(dados.get('area_id'))
        ciclo = NucleoAcademicoService.obter_ciclo(escola_id=escola_id, item_id=ciclo_id) if ciclo_id else None
        area = NucleoAcademicoService.obter_area(escola_id=escola_id, item_id=area_id) if area_id else None
        if ciclo and ciclo.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'Ciclo invalido para o subsistema.'}
        if area and area.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'Area invalida para o subsistema.'}
        codigo = NucleoAcademicoService.texto(dados.get('codigo'))
        nome = NucleoAcademicoService.texto(dados.get('nome'))
        if not codigo or not nome:
            return {'sucesso': False, 'mensagem': 'Codigo e nome sao obrigatorios.'}
        obj = Curso(
            escola_id=escola_id,
            subsistema_id=subsistema.id,
            ciclo_id=ciclo.id if ciclo else None,
            area_id=area.id if area else None,
            codigo=codigo,
            nome=nome,
            nome_curto=NucleoAcademicoService.texto(dados.get('nome_curto')),
            tipo=NucleoAcademicoService.texto(dados.get('tipo')) or 'curso',
            modalidade=NucleoAcademicoService.texto(dados.get('modalidade')),
            duracao_anos=NucleoAcademicoService.inteiro(dados.get('duracao_anos')),
            carga_horaria_total=NucleoAcademicoService.decimal(dados.get('carga_horaria_total')),
            nivel_qualificacao=NucleoAcademicoService.texto(dados.get('nivel_qualificacao')),
            habilitacao_saida=NucleoAcademicoService.texto(dados.get('habilitacao_saida')),
            descricao=NucleoAcademicoService.texto(dados.get('descricao')),
            ordem=NucleoAcademicoService.inteiro(dados.get('ordem')) or 0,
            estado='ativo',
            criado_por_id=utilizador.id,
        )
        return NucleoAcademicoService._guardar(obj, 'Curso criado com sucesso.')

    @staticmethod
    def atualizar_curso(*, escola_id, objeto, dados):
        subsistema = NucleoAcademicoService.obter_subsistema(
            escola_id=escola_id,
            item_id=NucleoAcademicoService.inteiro(dados.get('subsistema_id')),
        )
        if subsistema is None:
            return {'sucesso': False, 'mensagem': 'Subsistema invalido.'}
        ciclo_id = NucleoAcademicoService.inteiro(dados.get('ciclo_id'))
        area_id = NucleoAcademicoService.inteiro(dados.get('area_id'))
        ciclo = NucleoAcademicoService.obter_ciclo(escola_id=escola_id, item_id=ciclo_id) if ciclo_id else None
        area = NucleoAcademicoService.obter_area(escola_id=escola_id, item_id=area_id) if area_id else None
        if ciclo and ciclo.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'Ciclo invalido para o subsistema.'}
        if area and area.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'Area invalida para o subsistema.'}
        if objeto.ofertas_classes and objeto.subsistema_id != subsistema.id:
            return {'sucesso': False, 'mensagem': 'O subsistema do curso nao pode ser alterado porque o curso ja esta em uso.'}
        objeto.subsistema_id = subsistema.id
        objeto.ciclo_id = ciclo.id if ciclo else None
        objeto.area_id = area.id if area else None
        objeto.codigo = NucleoAcademicoService.texto(dados.get('codigo')) or objeto.codigo
        objeto.nome = NucleoAcademicoService.texto(dados.get('nome')) or objeto.nome
        objeto.nome_curto = NucleoAcademicoService.texto(dados.get('nome_curto'))
        objeto.tipo = NucleoAcademicoService.texto(dados.get('tipo')) or 'curso'
        objeto.modalidade = NucleoAcademicoService.texto(dados.get('modalidade'))
        objeto.duracao_anos = NucleoAcademicoService.inteiro(dados.get('duracao_anos'))
        objeto.carga_horaria_total = NucleoAcademicoService.decimal(dados.get('carga_horaria_total'))
        objeto.nivel_qualificacao = NucleoAcademicoService.texto(dados.get('nivel_qualificacao'))
        objeto.habilitacao_saida = NucleoAcademicoService.texto(dados.get('habilitacao_saida'))
        objeto.descricao = NucleoAcademicoService.texto(dados.get('descricao'))
        objeto.ordem = NucleoAcademicoService.inteiro(dados.get('ordem')) or 0
        return NucleoAcademicoService._commit('Curso atualizado com sucesso.')

    @staticmethod
    def arquivar_curso(*, objeto):
        if objeto.e_sistema:
            return {'sucesso': False, 'mensagem': 'Este curso e protegido pelo sistema.'}
        dependencia = db.session.execute(
            db.select(OfertaClasse.id).where(
                OfertaClasse.curso_id == objeto.id,
                OfertaClasse.arquivado_em.is_(None),
            )
        ).first()
        if dependencia:
            return {'sucesso': False, 'mensagem': 'O curso esta associado a ofertas de classe. Arquive essas ofertas primeiro.'}
        objeto.estado = 'inativo'
        objeto.arquivado_em = datetime.now(timezone.utc)
        return NucleoAcademicoService._commit('Curso arquivado com sucesso.')

    # =========================================================
    # ENQUADRAMENTO CLASSE -> CICLO
    # =========================================================

    @staticmethod
    def ciclos_classes(escola_id):
        return (
            db.session.execute(
                db.select(CicloClasse)
                .where(
                    CicloClasse.escola_id == escola_id,
                    CicloClasse.estado == "ativo",
                )
                .order_by(
                    CicloClasse.ciclo_id.asc(),
                    CicloClasse.ordem.asc(),
                    CicloClasse.classe_id.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def sincronizar_classes_ciclo(*, escola_id, ciclo_id, classes_ids, utilizador):
        ciclo = db.session.get(CicloEnsino, ciclo_id)
        if (
            ciclo is None
            or ciclo.escola_id != escola_id
            or ciclo.arquivado_em is not None
        ):
            return {"sucesso": False, "mensagem": "Ciclo inválido."}

        ids = []
        for valor in classes_ids:
            item_id = NucleoAcademicoService.inteiro(valor)
            if item_id:
                ids.append(item_id)
        ids = sorted(set(ids))

        if ids:
            validas = set(
                db.session.execute(
                    db.select(Classe.id).where(
                        Classe.id.in_(ids),
                        Classe.escola_id == escola_id,
                        Classe.estado == "ativo",
                        Classe.arquivado_em.is_(None),
                    )
                ).scalars().all()
            )
            if validas != set(ids):
                return {
                    "sucesso": False,
                    "mensagem": "Uma ou mais classes selecionadas não pertencem à escola.",
                }

        existentes = (
            db.session.execute(
                db.select(CicloClasse).where(
                    CicloClasse.escola_id == escola_id,
                    CicloClasse.ciclo_id == ciclo.id,
                )
            ).scalars().all()
        )
        por_classe = {item.classe_id: item for item in existentes}

        try:
            for item in existentes:
                if item.classe_id not in ids:
                    item.estado = "inativo"

            ordem = 10
            for classe_id in ids:
                item = por_classe.get(classe_id)
                if item is None:
                    item = CicloClasse(
                        escola_id=escola_id,
                        ciclo_id=ciclo.id,
                        classe_id=classe_id,
                        ordem=ordem,
                        estado="ativo",
                        criado_por_id=utilizador.id,
                    )
                    db.session.add(item)
                else:
                    item.estado = "ativo"
                    item.ordem = ordem
                ordem += 10

            db.session.commit()
            return {"sucesso": True, "mensagem": "Classes do ciclo atualizadas com sucesso."}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível atualizar as classes do ciclo."}

    @staticmethod
    def _areas_validas_para_ciclo(*, escola_id, subsistema_id, ciclo_id):
        return (
            db.session.execute(
                db.select(AreaFormacao).where(
                    AreaFormacao.escola_id == escola_id,
                    AreaFormacao.subsistema_id == subsistema_id,
                    AreaFormacao.estado == "ativo",
                    AreaFormacao.arquivado_em.is_(None),
                    db.or_(
                        AreaFormacao.ciclo_id.is_(None),
                        AreaFormacao.ciclo_id == ciclo_id,
                    ),
                ).order_by(AreaFormacao.ordem.asc(), AreaFormacao.nome.asc())
            ).scalars().all()
        )

    @staticmethod
    def _cursos_validos_para_contexto(*, escola_id, subsistema_id, ciclo_id, area_id):
        consulta = db.select(Curso).where(
            Curso.escola_id == escola_id,
            Curso.subsistema_id == subsistema_id,
            Curso.estado == "ativo",
            Curso.arquivado_em.is_(None),
            db.or_(Curso.ciclo_id.is_(None), Curso.ciclo_id == ciclo_id),
        )
        if area_id:
            consulta = consulta.where(db.or_(Curso.area_id.is_(None), Curso.area_id == area_id))
        else:
            consulta = consulta.where(Curso.area_id.is_(None))
        return db.session.execute(
            consulta.order_by(Curso.ordem.asc(), Curso.nome.asc())
        ).scalars().all()

    @staticmethod
    def criar_oferta_classe(*, escola_id, dados, utilizador):
        ano_id = NucleoAcademicoService.inteiro(dados.get("ano_letivo_id"))
        subsistema_id = NucleoAcademicoService.inteiro(dados.get("subsistema_id"))
        ciclo_id = NucleoAcademicoService.inteiro(dados.get("ciclo_id"))
        area_id = NucleoAcademicoService.inteiro(dados.get("area_id"))
        curso_id = NucleoAcademicoService.inteiro(dados.get("curso_id"))
        classe_id = NucleoAcademicoService.inteiro(dados.get("classe_id"))

        ano = db.session.get(AnoLetivo, ano_id)
        if ano is None or ano.escola_id != escola_id or ano.arquivado_em is not None:
            return {"sucesso": False, "mensagem": "Ano letivo inválido."}

        subsistema = db.session.get(SubsistemaEnsino, subsistema_id)
        if (
            subsistema is None
            or subsistema.escola_id != escola_id
            or subsistema.arquivado_em is not None
            or subsistema.estado != "ativo"
        ):
            return {"sucesso": False, "mensagem": "Subsistema inválido."}

        if not ciclo_id:
            return {"sucesso": False, "mensagem": "Selecione o ciclo de ensino."}

        ciclo = db.session.get(CicloEnsino, ciclo_id)
        if (
            ciclo is None
            or ciclo.escola_id != escola_id
            or ciclo.subsistema_id != subsistema.id
            or ciclo.arquivado_em is not None
            or ciclo.estado != "ativo"
        ):
            return {
                "sucesso": False,
                "mensagem": "O ciclo selecionado não pertence ao subsistema escolhido.",
            }

        areas_validas = NucleoAcademicoService._areas_validas_para_ciclo(
            escola_id=escola_id,
            subsistema_id=subsistema.id,
            ciclo_id=ciclo.id,
        )
        areas_ids = {item.id for item in areas_validas}
        area = None
        if areas_validas:
            if not area_id:
                return {"sucesso": False, "mensagem": "Selecione a área de formação aplicável a este ciclo."}
            if area_id not in areas_ids:
                return {"sucesso": False, "mensagem": "A área selecionada não pertence ao ciclo/subsistema escolhido."}
            area = db.session.get(AreaFormacao, area_id)
        elif area_id:
            return {"sucesso": False, "mensagem": "Este ciclo não utiliza área de formação neste contexto."}

        cursos_validos = NucleoAcademicoService._cursos_validos_para_contexto(
            escola_id=escola_id,
            subsistema_id=subsistema.id,
            ciclo_id=ciclo.id,
            area_id=area.id if area else None,
        )
        cursos_ids = {item.id for item in cursos_validos}
        curso = None
        if cursos_validos:
            if not curso_id:
                return {"sucesso": False, "mensagem": "Selecione o curso aplicável a este contexto."}
            if curso_id not in cursos_ids:
                return {"sucesso": False, "mensagem": "O curso selecionado não pertence ao contexto académico escolhido."}
            curso = db.session.get(Curso, curso_id)
        elif curso_id:
            return {"sucesso": False, "mensagem": "Este contexto não utiliza curso."}

        classe = db.session.get(Classe, classe_id)
        if (
            classe is None
            or classe.escola_id != escola_id
            or classe.estado != "ativo"
            or classe.arquivado_em is not None
        ):
            return {"sucesso": False, "mensagem": "Classe inválida."}

        enquadramento = db.session.execute(
            db.select(CicloClasse).where(
                CicloClasse.escola_id == escola_id,
                CicloClasse.ciclo_id == ciclo.id,
                CicloClasse.classe_id == classe.id,
                CicloClasse.estado == "ativo",
            )
        ).scalar_one_or_none()

        if enquadramento is None:
            return {
                "sucesso": False,
                "mensagem": (
                    f"A classe {classe.nome} não pertence ao ciclo {ciclo.nome}. "
                    "Configure primeiro as classes permitidas para esse ciclo."
                ),
            }

        codigo = NucleoAcademicoService.texto(dados.get("codigo"))
        nome = NucleoAcademicoService.texto(dados.get("nome"))
        if not codigo or not nome:
            return {"sucesso": False, "mensagem": "Código e nome são obrigatórios."}

        obj = OfertaClasse(
            escola_id=escola_id,
            ano_letivo_id=ano.id,
            classe_id=classe.id,
            subsistema_id=subsistema.id,
            ciclo_id=ciclo.id,
            area_id=area.id if area else None,
            curso_id=curso.id if curso else None,
            codigo=codigo,
            nome=nome,
            descricao=NucleoAcademicoService.texto(dados.get("descricao")),
            ordem=NucleoAcademicoService.inteiro(dados.get("ordem")) or 0,
            estado="ativo",
            permite_matriculas=(dados.get("permite_matriculas") == "1"),
            criado_por_id=utilizador.id,
        )
        return NucleoAcademicoService._guardar(obj, "Oferta de classe criada com sucesso.")

    # =========================================================
    # MATRIZ CURRICULAR V2
    # =========================================================

    @staticmethod
    def abrir_ou_criar_matriz_oferta(
        *,
        escola_id,
        oferta_id,
        utilizador,
    ):
        """
        Entrada oficial OfertaClasse -> MatrizCurricular.

        Regras:
        - se existir rascunho da oferta, abre o rascunho;
        - se não houver rascunho mas existir matriz principal publicada,
          abre a matriz publicada;
        - se ainda não existir nenhuma matriz, cria um rascunho;
        - nunca cria duplicados ao repetir o clique.
        """

        oferta = db.session.get(
            OfertaClasse,
            oferta_id,
        )

        if (
            oferta is None
            or oferta.escola_id != escola_id
            or oferta.arquivado_em is not None
            or oferta.estado != "ativo"
        ):
            return {
                "sucesso": False,
                "mensagem": "Oferta de classe inválida.",
            }

        rascunho = (
            db.session.execute(
                db.select(MatrizCurricular)
                .where(
                    MatrizCurricular.escola_id == escola_id,
                    MatrizCurricular.oferta_classe_id == oferta.id,
                    MatrizCurricular.estado == "rascunho",
                    MatrizCurricular.arquivado_em.is_(None),
                )
                .order_by(
                    MatrizCurricular.criado_em.desc(),
                    MatrizCurricular.id.desc(),
                )
            )
            .scalars()
            .first()
        )

        if rascunho is not None:
            return {
                "sucesso": True,
                "mensagem": "Rascunho da matriz aberto.",
                "objeto": rascunho,
                "criou": False,
            }

        principal = (
            db.session.execute(
                db.select(MatrizCurricular)
                .where(
                    MatrizCurricular.escola_id == escola_id,
                    MatrizCurricular.oferta_classe_id == oferta.id,
                    MatrizCurricular.principal.is_(True),
                    MatrizCurricular.arquivado_em.is_(None),
                )
                .order_by(
                    MatrizCurricular.publicado_em.desc(),
                    MatrizCurricular.id.desc(),
                )
            )
            .scalars()
            .first()
        )

        if principal is not None:
            return {
                "sucesso": True,
                "mensagem": "Matriz curricular publicada aberta.",
                "objeto": principal,
                "criou": False,
            }

        quantidade = (
            db.session.execute(
                db.select(db.func.count(MatrizCurricular.id))
                .where(
                    MatrizCurricular.escola_id == escola_id,
                    MatrizCurricular.oferta_classe_id == oferta.id,
                )
            )
            .scalar_one()
        )

        versao_numero = int(quantidade or 0) + 1

        codigo_base = (
            NucleoAcademicoService.texto(oferta.codigo)
            or f"OFERTA-{oferta.id}"
        )

        codigo = (
            f"MC-{codigo_base}-V{versao_numero}"
        )[:80]

        nome = (
            f"Matriz Curricular — {oferta.nome}"
        )[:180]

        matriz = MatrizCurricular(
            escola_id=escola_id,
            ano_letivo_id=oferta.ano_letivo_id,
            oferta_classe_id=oferta.id,
            codigo=codigo,
            nome=nome,
            versao=str(versao_numero),
            descricao=(
                "Matriz curricular criada a partir da "
                "Oferta de Classe."
            ),
            semanas_letivas=40,
            carga_horaria_semanal=Decimal("0.00"),
            carga_horaria_anual=Decimal("0.00"),
            estado="rascunho",
            principal=False,
            criado_por_id=utilizador.id,
        )

        resultado = NucleoAcademicoService._guardar(
            matriz,
            "Rascunho da matriz curricular criado com sucesso.",
        )

        if resultado["sucesso"]:
            resultado["criou"] = True

        return resultado

    @staticmethod
    def criar_matriz(*, escola_id, dados, utilizador):
        oferta_id = NucleoAcademicoService.inteiro(
            dados.get("oferta_classe_id")
        )

        oferta = db.session.get(
            OfertaClasse,
            oferta_id,
        )

        if (
            oferta is None
            or oferta.escola_id != escola_id
            or oferta.arquivado_em is not None
            or oferta.estado != "ativo"
        ):
            return {
                "sucesso": False,
                "mensagem": "Oferta de classe inválida.",
            }

        codigo = NucleoAcademicoService.texto(
            dados.get("codigo")
        )

        nome = NucleoAcademicoService.texto(
            dados.get("nome")
        )

        if not codigo or not nome:
            return {
                "sucesso": False,
                "mensagem": (
                    "Código e nome são obrigatórios."
                ),
            }

        obj = MatrizCurricular(
            escola_id=escola_id,
            ano_letivo_id=oferta.ano_letivo_id,
            oferta_classe_id=oferta.id,
            codigo=codigo,
            nome=nome,
            versao=NucleoAcademicoService.texto(
                dados.get("versao")
            ),
            descricao=NucleoAcademicoService.texto(
                dados.get("descricao")
            ),
            semanas_letivas=(
                NucleoAcademicoService.inteiro(
                    dados.get("semanas_letivas")
                )
                or 40
            ),
            carga_horaria_semanal=Decimal("0.00"),
            carga_horaria_anual=Decimal("0.00"),
            estado="rascunho",
            principal=False,
            criado_por_id=utilizador.id,
        )

        return NucleoAcademicoService._guardar(
            obj,
            "Matriz curricular criada com sucesso.",
        )

    @staticmethod
    def obter_matriz(*, escola_id, matriz_id):
        return (
            db.session.execute(
                db.select(
                    MatrizCurricular
                ).where(
                    MatrizCurricular.id
                    == matriz_id,
                    MatrizCurricular.escola_id
                    == escola_id,
                    MatrizCurricular.arquivado_em
                    .is_(None),
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def disciplinas_disponiveis_matriz(
        *,
        escola_id,
        matriz,
    ):
        """
        Retorna apenas disciplinas ativas do catálogo
        escolar que ainda não pertencem à matriz.
        """

        existentes = {
            item.disciplina_id
            for item in matriz.disciplinas
            if (
                item.arquivado_em is None
                and item.estado == "ativo"
            )
        }

        return (
            db.session.execute(
                db.select(
                    Disciplina
                ).where(
                    Disciplina.escola_id == escola_id,
                    Disciplina.estado == "ativo",
                    Disciplina.arquivado_em.is_(None),
                    Disciplina.id.not_in(existentes)
                    if existentes
                    else db.true(),
                )
                .order_by(
                    Disciplina.area.asc(),
                    Disciplina.ordem.asc(),
                    Disciplina.nome.asc(),
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _proxima_ordem_matriz(matriz):
        ordens = [
            item.ordem or 0
            for item in matriz.disciplinas
            if (
                item.arquivado_em is None
                and item.estado == "ativo"
            )
        ]

        if not ordens:
            return 10

        return max(ordens) + 10

    @staticmethod
    def adicionar_disciplinas_matriz(
        *,
        escola_id,
        matriz,
        disciplinas_ids,
        dados,
        utilizador,
    ):
        """Adiciona disciplinas com carga/regras próprias por disciplina."""
        if matriz.estado != "rascunho":
            return {"sucesso": False, "mensagem": "Apenas matrizes em rascunho podem receber disciplinas."}

        ids = sorted({
            item_id for valor in disciplinas_ids
            if (item_id := NucleoAcademicoService.inteiro(valor))
        })
        if not ids:
            return {"sucesso": False, "mensagem": "Selecione pelo menos uma disciplina."}

        disciplinas = db.session.execute(
            db.select(Disciplina).where(
                Disciplina.id.in_(ids),
                Disciplina.escola_id == escola_id,
                Disciplina.estado == "ativo",
                Disciplina.arquivado_em.is_(None),
            ).order_by(Disciplina.area.asc(), Disciplina.ordem.asc(), Disciplina.nome.asc())
        ).scalars().all()

        if {d.id for d in disciplinas} != set(ids):
            return {"sucesso": False, "mensagem": "Uma ou mais disciplinas selecionadas não pertencem ao catálogo ativo da escola."}

        existentes = {item.disciplina_id for item in matriz.disciplinas if item.arquivado_em is None}
        ordem = NucleoAcademicoService._proxima_ordem_matriz(matriz)
        criadas = 0
        ignoradas = 0

        try:
            for disciplina in disciplinas:
                if disciplina.id in existentes:
                    ignoradas += 1
                    continue

                prefixo = f"disciplinas[{disciplina.id}]"
                natureza = NucleoAcademicoService.texto(dados.get(f"{prefixo}[natureza]")) or "obrigatoria"
                componente = NucleoAcademicoService.texto(dados.get(f"{prefixo}[componente]"))
                aulas_semanais = NucleoAcademicoService.inteiro(dados.get(f"{prefixo}[aulas_semanais]"))
                duracao_aula_minutos = NucleoAcademicoService.inteiro(dados.get(f"{prefixo}[duracao_aula_minutos]"))
                coeficiente = NucleoAcademicoService.decimal(dados.get(f"{prefixo}[coeficiente]")) or Decimal("1.00")
                nota_maxima = NucleoAcademicoService.decimal(dados.get(f"{prefixo}[nota_maxima]")) or Decimal("20.00")
                nota_minima = NucleoAcademicoService.decimal(dados.get(f"{prefixo}[nota_minima_aprovacao]")) or Decimal("10.00")

                if aulas_semanais is None or aulas_semanais <= 0:
                    return {"sucesso": False, "mensagem": f"Informe as aulas semanais de {disciplina.nome}."}
                if duracao_aula_minutos is None or duracao_aula_minutos <= 0:
                    return {"sucesso": False, "mensagem": f"Informe a duração da aula de {disciplina.nome}."}
                if coeficiente <= 0:
                    return {"sucesso": False, "mensagem": f"O coeficiente de {disciplina.nome} deve ser superior a zero."}
                if nota_maxima <= 0 or nota_minima < 0 or nota_minima > nota_maxima:
                    return {"sucesso": False, "mensagem": f"A escala de avaliação de {disciplina.nome} é inválida."}

                item = MatrizCurricularDisciplina(
                    escola_id=escola_id,
                    matriz_id=matriz.id,
                    disciplina_id=disciplina.id,
                    codigo=f"{matriz.codigo}-{disciplina.codigo}",
                    componente=componente,
                    natureza=natureza,
                    obrigatoria=(natureza == "obrigatoria"),
                    carga_horaria_semanal=None,
                    carga_horaria_anual=None,
                    aulas_semanais=aulas_semanais,
                    duracao_aula_minutos=duracao_aula_minutos,
                    coeficiente=coeficiente,
                    nota_maxima=nota_maxima,
                    nota_minima_aprovacao=nota_minima,
                    frequencia_minima_percentual=Decimal("75.00"),
                    reprova_por_frequencia=True,
                    faltas_justificadas_contam_limite=True,
                    permite_exame=(dados.get(f"{prefixo}[permite_exame]") == "1"),
                    permite_recurso=(dados.get(f"{prefixo}[permite_recurso]") == "1"),
                    permite_dispensa=(dados.get(f"{prefixo}[permite_dispensa]") == "1"),
                    conta_media_geral=(dados.get(f"{prefixo}[conta_media_geral]") == "1"),
                    ordem=ordem,
                    estado="ativo",
                    criado_por_id=utilizador.id,
                )
                db.session.add(item)
                ordem += 10
                criadas += 1

            db.session.flush()
            NucleoAcademicoService._recalcular_totais_matriz(matriz)
            db.session.commit()
            return {
                "sucesso": True,
                "mensagem": "Disciplinas adicionadas à matriz com cargas horárias individuais.",
                "quantidade_criada": criadas,
                "quantidade_ignorada": ignoradas,
            }
        except (IntegrityError, SQLAlchemyError):
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível adicionar as disciplinas à matriz."}

    @staticmethod
    def obter_item_matriz(
        *,
        escola_id,
        matriz,
        item_id,
    ):
        return (
            db.session.execute(
                db.select(
                    MatrizCurricularDisciplina
                ).where(
                    MatrizCurricularDisciplina.id
                    == item_id,
                    MatrizCurricularDisciplina.escola_id
                    == escola_id,
                    MatrizCurricularDisciplina.matriz_id
                    == matriz.id,
                    MatrizCurricularDisciplina.arquivado_em
                    .is_(None),
                )
            )
            .scalar_one_or_none()
        )

    @staticmethod
    def atualizar_item_matriz(
        *,
        matriz,
        item,
        dados,
    ):
        """
        Atualiza somente regras curriculares.
        Nunca altera a disciplina ligada ao item.
        """

        if matriz.estado != "rascunho":
            return {
                "sucesso": False,
                "mensagem": (
                    "Uma matriz publicada não pode "
                    "ser alterada diretamente."
                ),
            }

        coeficiente = (
            NucleoAcademicoService.decimal(
                dados.get("coeficiente")
            )
            or Decimal("1.00")
        )

        nota_maxima = (
            NucleoAcademicoService.decimal(
                dados.get("nota_maxima")
            )
            or Decimal("20.00")
        )

        nota_minima = (
            NucleoAcademicoService.decimal(
                dados.get(
                    "nota_minima_aprovacao"
                )
            )
            or Decimal("10.00")
        )

        frequencia_minima = (
            NucleoAcademicoService.decimal(
                dados.get("frequencia_minima_percentual")
            )
            or Decimal("75.00")
        )

        if frequencia_minima < 0 or frequencia_minima > 100:
            return {
                "sucesso": False,
                "mensagem": "A frequência mínima deve estar entre 0 e 100%.",
            }

        if coeficiente <= 0:
            return {
                "sucesso": False,
                "mensagem": (
                    "O coeficiente deve ser "
                    "superior a zero."
                ),
            }

        if nota_maxima <= 0:
            return {
                "sucesso": False,
                "mensagem": (
                    "A nota máxima deve ser "
                    "superior a zero."
                ),
            }

        if nota_minima < 0:
            return {
                "sucesso": False,
                "mensagem": (
                    "A nota mínima não pode ser negativa."
                ),
            }

        if nota_minima > nota_maxima:
            return {
                "sucesso": False,
                "mensagem": (
                    "A nota mínima não pode ser "
                    "superior à nota máxima."
                ),
            }

        natureza = (
            NucleoAcademicoService.texto(
                dados.get("natureza")
            )
            or "obrigatoria"
        )

        aulas_semanais = (
            NucleoAcademicoService.inteiro(
                dados.get("aulas_semanais")
            )
        )

        duracao_aula_minutos = (
            NucleoAcademicoService.inteiro(
                dados.get("duracao_aula_minutos")
            )
        )

        if (
            aulas_semanais is not None
            and aulas_semanais < 0
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A quantidade de aulas semanais "
                    "não pode ser negativa."
                ),
            }

        if (
            duracao_aula_minutos is not None
            and duracao_aula_minutos <= 0
        ):
            return {
                "sucesso": False,
                "mensagem": (
                    "A duração da aula deve ser "
                    "superior a zero."
                ),
            }

        item.componente = (
            NucleoAcademicoService.texto(
                dados.get("componente")
            )
        )

        item.natureza = natureza

        item.obrigatoria = (
            natureza == "obrigatoria"
        )


        item.aulas_semanais = aulas_semanais

        item.duracao_aula_minutos = (
            duracao_aula_minutos
        )

        item.coeficiente = coeficiente
        item.nota_maxima = nota_maxima

        item.nota_minima_aprovacao = (
            nota_minima
        )

        item.frequencia_minima_percentual = frequencia_minima
        item.reprova_por_frequencia = (
            dados.get("reprova_por_frequencia") == "1"
        )
        item.faltas_justificadas_contam_limite = (
            dados.get("faltas_justificadas_contam_limite") == "1"
        )

        item.permite_exame = (
            dados.get("permite_exame")
            == "1"
        )

        item.permite_recurso = (
            dados.get("permite_recurso")
            == "1"
        )

        item.permite_dispensa = (
            dados.get("permite_dispensa")
            == "1"
        )

        item.conta_media_geral = (
            dados.get("conta_media_geral")
            == "1"
        )

        item.ordem = (
            NucleoAcademicoService.inteiro(
                dados.get("ordem")
            )
            or 0
        )

        try:
            (
                NucleoAcademicoService
                ._recalcular_totais_matriz(
                    matriz
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Regra curricular atualizada "
                    "com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar "
                    "a disciplina da matriz."
                ),
            }

    @staticmethod
    def remover_item_matriz(
        *,
        matriz,
        item,
    ):
        """
        Exclusão física é permitida somente enquanto
        a matriz ainda é rascunho e sem histórico
        operacional associado.
        """

        if matriz.estado != "rascunho":
            return {
                "sucesso": False,
                "mensagem": (
                    "Uma matriz publicada não pode "
                    "ser alterada diretamente."
                ),
            }

        if item.ofertas_turmas:
            return {
                "sucesso": False,
                "mensagem": (
                    "Esta disciplina já foi aplicada "
                    "a uma turma e não pode ser removida."
                ),
            }

        try:
            db.session.delete(item)
            db.session.flush()

            (
                NucleoAcademicoService
                ._recalcular_totais_matriz(
                    matriz
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Disciplina removida da matriz."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível remover "
                    "a disciplina da matriz."
                ),
            }

    @staticmethod
    def _calcular_cargas_item(
        *,
        item,
        semanas_letivas,
    ):
        """
        Congela as cargas derivadas de uma disciplina.

        semanal = aulas_semanais * minutos_aula / 60
        anual = semanal * semanas_letivas
        """

        aulas = item.aulas_semanais
        minutos = item.duracao_aula_minutos

        if (
            aulas is None
            or minutos is None
            or aulas < 0
            or minutos <= 0
        ):
            item.carga_horaria_semanal = None
            item.carga_horaria_anual = None
            return False

        semanal = (
            Decimal(aulas)
            * Decimal(minutos)
            / Decimal("60")
        ).quantize(
            Decimal("0.01")
        )

        anual = (
            semanal
            * Decimal(semanas_letivas)
        ).quantize(
            Decimal("0.01")
        )

        item.carga_horaria_semanal = semanal
        item.carga_horaria_anual = anual
        return True

    @staticmethod
    def _recalcular_totais_matriz(matriz):
        """
        Recalcula as cargas de cada item e os totais da matriz.
        """

        semanas = matriz.semanas_letivas or 40

        if semanas <= 0:
            semanas = 40
            matriz.semanas_letivas = 40

        carga_semanal = Decimal("0.00")
        carga_anual = Decimal("0.00")
        incompletas = 0

        for item in matriz.disciplinas:
            if (
                item.arquivado_em is not None
                or item.estado != "ativo"
            ):
                continue

            calculada = (
                NucleoAcademicoService
                ._calcular_cargas_item(
                    item=item,
                    semanas_letivas=semanas,
                )
            )

            if not calculada:
                incompletas += 1
                continue

            carga_semanal += Decimal(
                item.carga_horaria_semanal
            )
            carga_anual += Decimal(
                item.carga_horaria_anual
            )

        matriz.carga_horaria_semanal = (
            carga_semanal.quantize(
                Decimal("0.01")
            )
        )

        matriz.carga_horaria_anual = (
            carga_anual.quantize(
                Decimal("0.01")
            )
        )

        return incompletas

    @staticmethod
    def atualizar_regime_avaliacao(
        *,
        matriz,
        regime_avaliacao_periodo,
        casas_decimais_media,
    ):
        regimes = {
            "mac_npp_npt",
            "mac_npt",
            "ponderada",
        }

        regime = str(
            regime_avaliacao_periodo or ""
        ).strip().lower()

        casas = (
            NucleoAcademicoService.inteiro(
                casas_decimais_media
            )
        )

        if regime not in regimes:
            return {
                "sucesso": False,
                "mensagem": "Regime de avaliação inválido.",
            }

        if casas is None or casas < 0 or casas > 4:
            return {
                "sucesso": False,
                "mensagem": (
                    "As casas decimais devem estar entre 0 e 4."
                ),
            }

        matriz.regime_avaliacao_periodo = regime
        matriz.casas_decimais_media = casas

        try:
            db.session.commit()
            return {
                "sucesso": True,
                "mensagem": (
                    "Regime de avaliação da matriz atualizado com sucesso."
                ),
            }
        except SQLAlchemyError:
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar o regime de avaliação."
                ),
            }

    @staticmethod
    def atualizar_semanas_letivas(
        *,
        matriz,
        semanas_letivas,
    ):
        semanas = (
            NucleoAcademicoService.inteiro(
                semanas_letivas
            )
        )

        if semanas is None or semanas <= 0:
            return {
                "sucesso": False,
                "mensagem": (
                    "Informe uma quantidade válida "
                    "de semanas letivas."
                ),
            }

        matriz.semanas_letivas = semanas

        try:
            incompletas = (
                NucleoAcademicoService
                ._recalcular_totais_matriz(
                    matriz
                )
            )

            db.session.commit()

            mensagem = (
                "Semanas letivas e cargas "
                "recalculadas com sucesso."
            )

            if incompletas:
                mensagem += (
                    f" {incompletas} disciplina(s) "
                    "ainda não possuem aulas/semana "
                    "e duração da aula completas."
                )

            return {
                "sucesso": True,
                "mensagem": mensagem,
            }

        except SQLAlchemyError:
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível atualizar "
                    "as semanas letivas."
                ),
            }

    @staticmethod
    def recalcular_cargas_matriz(
        *,
        matriz,
    ):
        """
        Operação idempotente que recalcula somente
        valores derivados. Pode ser usada em matriz publicada.
        """

        try:
            incompletas = (
                NucleoAcademicoService
                ._recalcular_totais_matriz(
                    matriz
                )
            )

            db.session.commit()

            mensagem = (
                "Cargas horárias recalculadas "
                "com sucesso."
            )

            if incompletas:
                mensagem += (
                    f" {incompletas} disciplina(s) "
                    "ficaram sem carga calculada por "
                    "falta de aulas/semana ou minutos/aula."
                )

            return {
                "sucesso": True,
                "mensagem": mensagem,
            }

        except SQLAlchemyError:
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível recalcular "
                    "as cargas horárias."
                ),
            }


    @staticmethod
    def publicar_matriz(
        *,
        matriz,
        utilizador,
    ):
        """
        Publica e congela a matriz.

        Depois da publicação, alterações curriculares
        deverão ser feitas numa nova versão da matriz.
        """

        if matriz.estado == "publicada":
            return {
                "sucesso": True,
                "mensagem": (
                    "A matriz curricular já está publicada."
                ),
            }

        if matriz.estado != "rascunho":
            return {
                "sucesso": False,
                "mensagem": (
                    "Somente uma matriz em rascunho "
                    "pode ser publicada."
                ),
            }

        itens = [
            item
            for item in matriz.disciplinas
            if (
                item.arquivado_em is None
                and item.estado == "ativo"
            )
        ]

        if not itens:
            return {
                "sucesso": False,
                "mensagem": (
                    "Adicione pelo menos uma disciplina "
                    "antes de publicar a matriz."
                ),
            }

        for item in itens:

            if (
                item.nota_minima_aprovacao
                > item.nota_maxima
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        f"A disciplina "
                        f"{item.disciplina.nome} "
                        f"possui escala de avaliação "
                        f"inválida."
                    ),
                }

            if (
                item.coeficiente is None
                or item.coeficiente <= 0
            ):
                return {
                    "sucesso": False,
                    "mensagem": (
                        f"A disciplina "
                        f"{item.disciplina.nome} "
                        f"possui coeficiente inválido."
                    ),
                }

        try:
            outras = (
                db.session.execute(
                    db.select(
                        MatrizCurricular
                    ).where(
                        MatrizCurricular.escola_id
                        == matriz.escola_id,
                        MatrizCurricular.oferta_classe_id
                        == matriz.oferta_classe_id,
                        MatrizCurricular.id
                        != matriz.id,
                        MatrizCurricular.principal
                        .is_(True),
                    )
                )
                .scalars()
                .all()
            )

            for outra in outras:
                outra.principal = False

            (
                NucleoAcademicoService
                ._recalcular_totais_matriz(
                    matriz
                )
            )

            matriz.estado = "publicada"
            matriz.principal = True

            matriz.publicado_por_id = (
                utilizador.id
            )

            matriz.publicado_em = (
                datetime.now(
                    timezone.utc
                )
            )

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": (
                    "Matriz curricular publicada "
                    "com sucesso."
                ),
            }

        except SQLAlchemyError:
            db.session.rollback()

            return {
                "sucesso": False,
                "mensagem": (
                    "Não foi possível publicar a matriz."
                ),
            }

    @staticmethod
    def oferta_turma_por_turma(*, escola_id, turma_id):
        return db.session.execute(
            db.select(OfertaTurma).where(
                OfertaTurma.escola_id == escola_id,
                OfertaTurma.turma_id == turma_id,
                OfertaTurma.arquivado_em.is_(None),
            )
        ).scalar_one_or_none()

    @staticmethod
    def oferta_disciplina(*, escola_id, oferta_disciplina_id):
        return db.session.execute(
            db.select(OfertaTurmaDisciplina).where(
                OfertaTurmaDisciplina.id == oferta_disciplina_id,
                OfertaTurmaDisciplina.escola_id == escola_id,
            )
        ).scalar_one_or_none()
