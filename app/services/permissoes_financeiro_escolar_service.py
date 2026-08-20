from flask import current_app
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Perfil, Permissao


class PermissoesFinanceiroEscolarService:
    """Catálogo e matriz inicial de permissões do Financeiro Escolar."""

    MODULO = "FINANCEIRO_ESCOLAR"

    PERMISSOES = (
        {"codigo": "FINANCEIRO_VER", "nome": "Ver financeiro escolar", "descricao": "Permite consultar dashboard, cobranças, inadimplência e movimentos financeiros."},
        {"codigo": "FINANCEIRO_RECEBER", "nome": "Registar pagamentos escolares", "descricao": "Permite registar pagamentos nas cobranças dos alunos."},
        {"codigo": "FINANCEIRO_RECIBO", "nome": "Emitir recibos escolares", "descricao": "Permite consultar e imprimir recibos de pagamentos escolares."},
        {"codigo": "FINANCEIRO_RELATORIOS", "nome": "Consultar relatórios financeiros", "descricao": "Permite consultar caixa, inadimplência e relatórios de faturação e cobrança."},
        {"codigo": "FINANCEIRO_ESTORNAR", "nome": "Estornar pagamentos escolares", "descricao": "Permite estornar pagamentos confirmados. É uma permissão financeira crítica."},
    )

    MATRIZ_PADRAO = {
        "FINANCEIRO": {"FINANCEIRO_VER", "FINANCEIRO_RECEBER", "FINANCEIRO_RECIBO", "FINANCEIRO_RELATORIOS"},
        "SUBDIRETOR": {"FINANCEIRO_VER", "FINANCEIRO_RELATORIOS"},
    }

    @staticmethod
    def obter_permissao(codigo):
        return db.session.execute(db.select(Permissao).where(Permissao.codigo == codigo)).scalar_one_or_none()

    @staticmethod
    def criar_catalogo(*, commit=True):
        try:
            criadas = 0
            existentes = 0
            for dados in PermissoesFinanceiroEscolarService.PERMISSOES:
                permissao = PermissoesFinanceiroEscolarService.obter_permissao(dados["codigo"])
                if permissao:
                    existentes += 1
                    permissao.nome = dados["nome"]
                    permissao.modulo = PermissoesFinanceiroEscolarService.MODULO
                    permissao.descricao = dados["descricao"]
                    permissao.estado = True
                    continue
                permissao = Permissao(codigo=dados["codigo"], nome=dados["nome"], modulo=PermissoesFinanceiroEscolarService.MODULO, descricao=dados["descricao"], estado=True)
                db.session.add(permissao)
                criadas += 1
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "criadas": criadas, "existentes": existentes, "mensagem": "Permissões do Financeiro Escolar preparadas com sucesso."}
        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception("Erro ao criar permissões do Financeiro Escolar: %s", erro)
            return {"sucesso": False, "mensagem": "Não foi possível preparar as permissões do Financeiro Escolar."}

    @staticmethod
    def aplicar_matriz_escola(*, escola_id, commit=True):
        try:
            resultado = PermissoesFinanceiroEscolarService.criar_catalogo(commit=False)
            if not resultado["sucesso"]:
                return resultado
            perfis = db.session.execute(db.select(Perfil).where(Perfil.escola_id == escola_id, Perfil.e_global.is_(False), Perfil.estado == "ativo")).scalars().all()
            permissoes = {p.codigo: p for p in db.session.execute(db.select(Permissao).where(Permissao.modulo == PermissoesFinanceiroEscolarService.MODULO, Permissao.estado.is_(True))).scalars().all()}
            atribuicoes = 0
            for perfil in perfis:
                if perfil.e_admin:
                    continue
                codigos = PermissoesFinanceiroEscolarService.MATRIZ_PADRAO.get(perfil.codigo, set())
                for codigo in codigos:
                    permissao = permissoes.get(codigo)
                    if permissao is None or permissao in perfil.permissoes:
                        continue
                    perfil.permissoes.append(permissao)
                    atribuicoes += 1
            db.session.flush()
            if commit:
                db.session.commit()
            return {"sucesso": True, "atribuicoes": atribuicoes, "mensagem": "Matriz de permissões financeiras aplicada com sucesso."}
        except (IntegrityError, SQLAlchemyError) as erro:
            db.session.rollback()
            current_app.logger.exception("Erro ao aplicar matriz financeira: %s", erro)
            return {"sucesso": False, "mensagem": "Não foi possível aplicar a matriz de permissões financeiras."}
        except Exception as erro:
            db.session.rollback()
            current_app.logger.exception("Erro inesperado na matriz financeira: %s", erro)
            return {"sucesso": False, "mensagem": "Ocorreu um erro inesperado ao configurar as permissões financeiras."}
