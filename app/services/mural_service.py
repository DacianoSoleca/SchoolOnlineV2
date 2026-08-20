from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models import MuralPublicacao, MuralComentario, MuralReacao, MuralAnexo, Matricula


class MuralService:
    EMOJIS = {"👍", "❤️", "👏", "🎉", "💡"}

    @staticmethod
    def listar(escola_id, utilizador_id, perfil_codigo):
        consulta = db.select(MuralPublicacao).where(
            MuralPublicacao.escola_id == escola_id,
            MuralPublicacao.estado == "ativo",
        )
        if str(perfil_codigo or "").upper() == "ALUNO":
            # O portal já está isolado por escola. Nesta primeira versão, posts de escola são sempre visíveis;
            # posts de turma são filtrados adicionalmente na rota do portal pela matrícula do aluno.
            consulta = consulta.where(MuralPublicacao.publico.in_(["escola", "turma"]))
        return db.session.execute(
            consulta.order_by(MuralPublicacao.fixada.desc(), MuralPublicacao.criado_em.desc(), MuralPublicacao.id.desc())
        ).scalars().all()

    @staticmethod
    def criar(escola_id, autor_id, titulo, conteudo, publico="escola", turma_id=None, anexo_dados=None, commit=True):
        conteudo = (conteudo or "").strip()
        titulo = (titulo or "").strip()
        publico = (publico or "escola").strip().lower()
        if not conteudo:
            return {"sucesso": False, "mensagem": "Escreva o conteúdo da publicação."}
        if publico not in {"escola", "turma"}:
            publico = "escola"
        if publico == "turma" and not turma_id:
            return {"sucesso": False, "mensagem": "Selecione a turma da publicação."}
        try:
            item = MuralPublicacao(escola_id=escola_id, autor_id=autor_id, titulo=titulo[:180] or None, conteudo=conteudo, publico=publico, turma_id=turma_id)
            db.session.add(item)
            db.session.flush()
            if anexo_dados:
                db.session.add(MuralAnexo(publicacao_id=item.id, nome_original=anexo_dados["nome_original"], nome_guardado=anexo_dados["nome_guardado"], caminho=anexo_dados["caminho"], mime_type=anexo_dados.get("mime_type"), tamanho_bytes=anexo_dados.get("tamanho_bytes"), tipo=anexo_dados.get("tipo") or "arquivo"))
            if commit: db.session.commit()
            return {"sucesso": True, "mensagem": "Publicação criada.", "publicacao": item}
        except SQLAlchemyError:
            db.session.rollback()
            return {"sucesso": False, "mensagem": "Não foi possível criar a publicação."}

    @staticmethod
    def obter(escola_id, publicacao_id):
        return db.session.execute(db.select(MuralPublicacao).where(MuralPublicacao.id == publicacao_id, MuralPublicacao.escola_id == escola_id, MuralPublicacao.estado == "ativo")).scalar_one_or_none()

    @staticmethod
    def comentar(escola_id, publicacao_id, utilizador_id, conteudo, commit=True):
        publicacao = MuralService.obter(escola_id, publicacao_id)
        conteudo = (conteudo or "").strip()
        if not publicacao or not conteudo:
            return {"sucesso": False, "mensagem": "Comentário inválido."}
        db.session.add(MuralComentario(publicacao_id=publicacao.id, utilizador_id=utilizador_id, conteudo=conteudo))
        if commit: db.session.commit()
        return {"sucesso": True, "mensagem": "Comentário publicado."}

    @staticmethod
    def reagir(escola_id, publicacao_id, utilizador_id, emoji, commit=True):
        publicacao = MuralService.obter(escola_id, publicacao_id)
        if not publicacao or emoji not in MuralService.EMOJIS:
            return {"sucesso": False, "mensagem": "Reação inválida."}
        atual = db.session.execute(db.select(MuralReacao).where(MuralReacao.publicacao_id == publicacao.id, MuralReacao.utilizador_id == utilizador_id)).scalar_one_or_none()
        if atual and atual.emoji == emoji:
            db.session.delete(atual)
        elif atual:
            atual.emoji = emoji
        else:
            db.session.add(MuralReacao(publicacao_id=publicacao.id, utilizador_id=utilizador_id, emoji=emoji))
        if commit: db.session.commit()
        return {"sucesso": True, "mensagem": "Reação atualizada."}

    @staticmethod
    def remover(escola_id, publicacao_id, utilizador_id, pode_moderar=False, commit=True):
        item = MuralService.obter(escola_id, publicacao_id)
        if not item or (item.autor_id != utilizador_id and not pode_moderar):
            return {"sucesso": False, "mensagem": "Sem permissão para remover esta publicação."}
        item.estado = "removido"
        if commit: db.session.commit()
        return {"sucesso": True, "mensagem": "Publicação removida."}
