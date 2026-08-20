from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.extensions import db
from app.models import CatalogoDisciplina, Disciplina, DisciplinaCatalogoEscola

class CatalogoDisciplinasService:
    CATALOGO_INICIAL = (
        ("LP", "Língua Portuguesa", "Português", "Línguas"),
        ("MAT", "Matemática", "Matemática", "Ciências Exatas"),
        ("FIS", "Física", "Física", "Ciências Exatas"),
        ("QUI", "Química", "Química", "Ciências Exatas"),
        ("BIO", "Biologia", "Biologia", "Ciências da Vida"),
        ("GEO", "Geografia", "Geografia", "Ciências Humanas"),
        ("HIS", "História", "História", "Ciências Humanas"),
        ("FIL", "Filosofia", "Filosofia", "Ciências Humanas"),
        ("SOC", "Sociologia", "Sociologia", "Ciências Humanas"),
        ("PSI", "Psicologia", "Psicologia", "Ciências Humanas"),
        ("ING", "Língua Inglesa", "Inglês", "Línguas"),
        ("FRA", "Língua Francesa", "Francês", "Línguas"),
        ("INF", "Informática", "Informática", "Tecnologia"),
        ("TIC", "Tecnologias de Informação e Comunicação", "TIC", "Tecnologia"),
        ("EDF", "Educação Física", "Ed. Física", "Formação Geral"),
        ("EMC", "Educação Moral e Cívica", "EMC", "Formação Geral"),
        ("ART", "Educação Artística", "Ed. Artística", "Artes"),
        ("DES", "Desenho", "Desenho", "Artes"),
        ("GEOLOG", "Geologia", "Geologia", "Ciências da Vida"),
    )

    @staticmethod
    def texto(valor):
        if valor is None:
            return None
        valor = str(valor).strip()
        return valor or None

    @staticmethod
    def garantir_catalogo_inicial():
        existentes = set(
            db.session.execute(
                db.select(CatalogoDisciplina.codigo)
            ).scalars().all()
        )

        criadas = 0

        try:
            for posicao, item in enumerate(
                CatalogoDisciplinasService.CATALOGO_INICIAL,
                start=1,
            ):
                codigo, nome, nome_curto, grupo = item

                if codigo in existentes:
                    continue

                db.session.add(
                    CatalogoDisciplina(
                        codigo=codigo,
                        nome=nome,
                        nome_curto=nome_curto,
                        grupo=grupo,
                        ordem=posicao * 10,
                        estado="ativo",
                        e_sistema=True,
                    )
                )
                criadas += 1

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Catálogo base preparado com sucesso.",
                "quantidade_criada": criadas,
            }

        except SQLAlchemyError:
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": "Não foi possível preparar o catálogo base.",
            }

    @staticmethod
    def listar_catalogo(*, escola_id, pesquisa=None, grupo=None):
        consulta = db.select(CatalogoDisciplina).where(
            CatalogoDisciplina.estado == "ativo",
            CatalogoDisciplina.arquivado_em.is_(None),
        )

        pesquisa = CatalogoDisciplinasService.texto(pesquisa)
        grupo = CatalogoDisciplinasService.texto(grupo)

        if pesquisa:
            termo = f"%{pesquisa}%"
            consulta = consulta.where(
                db.or_(
                    CatalogoDisciplina.codigo.ilike(termo),
                    CatalogoDisciplina.nome.ilike(termo),
                    CatalogoDisciplina.nome_curto.ilike(termo),
                )
            )

        if grupo:
            consulta = consulta.where(
                CatalogoDisciplina.grupo == grupo
            )

        catalogo = db.session.execute(
            consulta.order_by(
                CatalogoDisciplina.grupo.asc(),
                CatalogoDisciplina.ordem.asc(),
                CatalogoDisciplina.nome.asc(),
            )
        ).scalars().all()

        importados = {
            item.catalogo_disciplina_id
            for item in db.session.execute(
                db.select(DisciplinaCatalogoEscola).where(
                    DisciplinaCatalogoEscola.escola_id == escola_id
                )
            ).scalars().all()
        }

        return catalogo, importados

    @staticmethod
    def importar(*, escola_id, catalogo_ids, utilizador):
        ids = []
        for valor in catalogo_ids:
            try:
                ids.append(int(valor))
            except (TypeError, ValueError):
                pass

        ids = sorted(set(ids))

        if not ids:
            return {
                "sucesso": False,
                "mensagem": "Selecione pelo menos uma disciplina.",
            }

        catalogo = db.session.execute(
            db.select(CatalogoDisciplina).where(
                CatalogoDisciplina.id.in_(ids),
                CatalogoDisciplina.estado == "ativo",
                CatalogoDisciplina.arquivado_em.is_(None),
            )
        ).scalars().all()

        ja_importados = {
            item.catalogo_disciplina_id
            for item in db.session.execute(
                db.select(DisciplinaCatalogoEscola).where(
                    DisciplinaCatalogoEscola.escola_id == escola_id,
                    DisciplinaCatalogoEscola.catalogo_disciplina_id.in_(ids),
                )
            ).scalars().all()
        }

        criadas = 0
        ignoradas = 0

        try:
            for item in catalogo:
                if item.id in ja_importados:
                    ignoradas += 1
                    continue

                existente = db.session.execute(
                    db.select(Disciplina).where(
                        Disciplina.escola_id == escola_id,
                        Disciplina.codigo == item.codigo,
                    )
                ).scalar_one_or_none()

                if existente is None:
                    disciplina = Disciplina(
                        escola_id=escola_id,
                        codigo=item.codigo,
                        nome=item.nome,
                        nome_curto=item.nome_curto,
                        area=item.grupo,
                        componente=None,
                        cor=None,
                        descricao=item.descricao,
                        ordem=item.ordem,
                        estado="ativo",
                        e_sistema=False,
                        criado_por_id=utilizador.id,
                    )
                    db.session.add(disciplina)
                    db.session.flush()
                else:
                    disciplina = existente

                db.session.add(
                    DisciplinaCatalogoEscola(
                        escola_id=escola_id,
                        catalogo_disciplina_id=item.id,
                        disciplina_id=disciplina.id,
                        criado_por_id=utilizador.id,
                    )
                )
                criadas += 1

            db.session.commit()

            return {
                "sucesso": True,
                "mensagem": "Disciplinas adicionadas ao catálogo da escola com sucesso.",
                "quantidade_criada": criadas,
                "quantidade_ignorada": ignoradas,
            }

        except (IntegrityError, SQLAlchemyError):
            db.session.rollback()
            return {
                "sucesso": False,
                "mensagem": "Não foi possível importar as disciplinas selecionadas.",
            }
