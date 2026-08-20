from flask import has_request_context, request

from app.extensions import db
from app.models import Auditoria


class AuditoriaService:
    """
    Serviço central de auditoria.

    Este serviço apenas adiciona o registo à sessão.
    O commit deve ser feito pelo serviço responsável pela operação principal.
    """

    @staticmethod
    def registar(
        *,
        utilizador=None,
        escola=None,
        utilizador_id=None,
        escola_id=None,
        acao,
        modulo,
        entidade=None,
        entidade_id=None,
        descricao=None,
        dados_anteriores=None,
        dados_novos=None,
        sucesso=True,
        mensagem_erro=None,
        endereco_ip=None,
        user_agent=None,
        metodo_http=None,
        rota=None,
    ):
        """
        Adiciona um registo de auditoria à transação atual.

        Pode receber objetos `utilizador` e `escola` ou diretamente
        os respetivos identificadores.
        """

        if utilizador is not None:
            utilizador_id = utilizador.id

        if escola is not None:
            escola_id = escola.id

        if has_request_context():

            if endereco_ip is None:
                endereco_ip = request.headers.get(
                    "X-Forwarded-For",
                    request.remote_addr
                )

                if endereco_ip and "," in endereco_ip:
                    endereco_ip = endereco_ip.split(",")[0].strip()

            if user_agent is None:
                user_agent = request.user_agent.string

            if metodo_http is None:
                metodo_http = request.method

            if rota is None:
                rota = request.path

        auditoria = Auditoria(
            escola_id=escola_id,
            utilizador_id=utilizador_id,
            acao=str(acao).strip().upper(),
            modulo=str(modulo).strip().upper(),
            entidade=(
                str(entidade).strip()
                if entidade
                else None
            ),
            entidade_id=entidade_id,
            descricao=(
                str(descricao).strip()
                if descricao
                else None
            ),
            dados_anteriores=dados_anteriores,
            dados_novos=dados_novos,
            endereco_ip=endereco_ip,
            user_agent=user_agent,
            metodo_http=metodo_http,
            rota=rota,
            sucesso=bool(sucesso),
            mensagem_erro=mensagem_erro,
        )

        db.session.add(auditoria)

        return auditoria