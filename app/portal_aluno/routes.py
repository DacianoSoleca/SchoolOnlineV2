from decimal import Decimal

from flask import (
    abort,
    flash,
    jsonify,
    send_file,
    send_file,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
)

from app.extensions import db
from app.models import (
    AlocacaoPagamentoEscolar,
    Aluno,
    CobrancaAluno,
    EstornoPagamentoEscolar,
    Matricula,
    PagamentoEscolar,
    ParcelaCobranca,
    MuralPublicacao,
    MuralAnexo,
)
from app.portal_aluno import portal_aluno_bp
from app.services.portal_notificacoes_service import PortalNotificacoesService
from app.services.portal_academico_service import (
    PortalAcademicoService,
)
from app.services.motor_regularidade_financeira import (
    MotorRegularidadeFinanceira,
)
from app.services.mensagem_service import (
    MensagemService,
)
from app.services.mural_service import MuralService
from app.services.mensagem_storage_service import (
    MensagemStorageService,
)
from app.services.mensagem_grupo_service import (
    MensagemGrupoService,
)
from app.models import (
    MensagemAnexo,
    MensagemGrupoAnexo,
)


def _perfil_aluno_valido():
    perfil = getattr(
        current_user,
        "perfil",
        None,
    )

    return bool(
        perfil
        and getattr(
            perfil,
            "codigo",
            None,
        )
        == "ALUNO"
        and getattr(
            perfil,
            "estado",
            None,
        )
        == "ativo"
        and not bool(
            getattr(
                perfil,
                "e_global",
                False,
            )
        )
    )


def _obter_aluno_atual():
    """
    Resolve sempre o aluno através do utilizador autenticado.

    O Portal do Aluno não recebe aluno_id pela URL.
    """

    return (
        db.session.execute(
            db.select(Aluno).where(
                Aluno.utilizador_id
                == current_user.id,
                Aluno.escola_id
                == current_user.escola_id,
            )
        )
        .scalar_one_or_none()
    )


def _contexto_aluno():
    if not _perfil_aluno_valido():
        abort(403)

    aluno = _obter_aluno_atual()

    if aluno is None:
        abort(403)

    return aluno


def _listar_matriculas(
    aluno,
):
    return (
        db.session.execute(
            db.select(Matricula)
            .where(
                Matricula.escola_id
                == current_user.escola_id,
                Matricula.aluno_id
                == aluno.id,
            )
            .order_by(
                Matricula.data_matricula.desc(),
                Matricula.id.desc(),
            )
        )
        .scalars()
        .all()
    )


def _listar_cobrancas(
    aluno,
    *,
    estado=None,
    pesquisa=None,
):
    stmt = (
        db.select(
            CobrancaAluno
        )
        .where(
            CobrancaAluno.escola_id
            == current_user.escola_id,
            CobrancaAluno.aluno_id
            == aluno.id,
        )
    )

    if estado:
        stmt = stmt.where(
            CobrancaAluno.estado
            == estado
        )

    pesquisa = (
        pesquisa
        or ""
    ).strip()

    if pesquisa:
        termo = (
            f"%{pesquisa}%"
        )

        stmt = stmt.where(
            db.or_(
                CobrancaAluno.servico_nome.ilike(
                    termo
                ),
                CobrancaAluno.referencia.ilike(
                    termo
                ),
                CobrancaAluno.codigo.ilike(
                    termo
                ),
            )
        )

    return (
        db.session.execute(
            stmt.order_by(
                CobrancaAluno.data_emissao.desc(),
                CobrancaAluno.id.desc(),
            )
        )
        .scalars()
        .all()
    )


def _resumo_financeiro(
    cobrancas,
):
    cobrancas_validas = [
        cobranca
        for cobranca in cobrancas
        if cobranca.estado
        != "cancelada"
    ]

    total_cobrado = sum(
        (
            cobranca.valor_total
            or Decimal("0.00")
        )
        for cobranca in cobrancas_validas
    )

    total_pago = sum(
        (
            cobranca.valor_pago
            or Decimal("0.00")
        )
        for cobranca in cobrancas_validas
    )

    total_pendente = sum(
        (
            cobranca.saldo
            or Decimal("0.00")
        )
        for cobranca in cobrancas_validas
    )

    pendentes = sum(
        1
        for cobranca in cobrancas_validas
        if cobranca.estado
        in {
            "pendente",
            "parcial",
        }
    )

    pagas = sum(
        1
        for cobranca in cobrancas_validas
        if cobranca.estado
        == "paga"
    )

    moeda = (
        cobrancas_validas[0].moeda
        if cobrancas_validas
        else "AOA"
    )

    return {
        "total_cobrado": total_cobrado,
        "total_pago": total_pago,
        "total_pendente": total_pendente,
        "pendentes": pendentes,
        "pagas": pagas,
        "total": len(
            cobrancas_validas
        ),
        "moeda": moeda,
    }


def _pagamentos_da_cobranca(
    *,
    aluno,
    cobranca,
):
    """
    Obtém pagamentos que possuem pelo menos uma alocação
    numa parcela da cobrança atual.
    """

    pagamentos = (
        db.session.execute(
            db.select(
                PagamentoEscolar
            )
            .join(
                AlocacaoPagamentoEscolar,
                AlocacaoPagamentoEscolar.pagamento_id
                == PagamentoEscolar.id,
            )
            .join(
                ParcelaCobranca,
                ParcelaCobranca.id
                == AlocacaoPagamentoEscolar.parcela_id,
            )
            .where(
                PagamentoEscolar.escola_id
                == current_user.escola_id,
                PagamentoEscolar.aluno_id
                == aluno.id,
                ParcelaCobranca.cobranca_id
                == cobranca.id,
            )
            .distinct()
            .order_by(
                PagamentoEscolar.data_pagamento.desc(),
                PagamentoEscolar.id.desc(),
            )
        )
        .scalars()
        .all()
    )

    return pagamentos


def _alocacoes_pagamento_na_cobranca(
    *,
    pagamento,
    cobranca,
):
    return (
        db.session.execute(
            db.select(
                AlocacaoPagamentoEscolar
            )
            .join(
                ParcelaCobranca,
                ParcelaCobranca.id
                == AlocacaoPagamentoEscolar.parcela_id,
            )
            .where(
                AlocacaoPagamentoEscolar.escola_id
                == current_user.escola_id,
                AlocacaoPagamentoEscolar.pagamento_id
                == pagamento.id,
                ParcelaCobranca.cobranca_id
                == cobranca.id,
            )
            .order_by(
                ParcelaCobranca.numero.asc()
            )
        )
        .scalars()
        .all()
    )


def _obter_pagamento_do_aluno(
    *,
    aluno,
    pagamento_id,
):
    return (
        db.session.execute(
            db.select(
                PagamentoEscolar
            ).where(
                PagamentoEscolar.id
                == pagamento_id,
                PagamentoEscolar.escola_id
                == current_user.escola_id,
                PagamentoEscolar.aluno_id
                == aluno.id,
            )
        )
        .scalar_one_or_none()
    )

# ============================================================
# CONTEXTO GLOBAL DO PORTAL DO ALUNO
# ============================================================

@portal_aluno_bp.context_processor
def contexto_global_portal_aluno():
    """
    Disponibiliza variáveis comuns para todos os templates
    pertencentes ao Portal do Aluno.

    Assim o menu lateral consegue mostrar o número de
    notificações não lidas em qualquer página do portal.
    """

    if not current_user.is_authenticated:
        return {
            "total_notificacoes_nao_lidas": 0,
        }

    escola_id = getattr(
        current_user,
        "escola_id",
        None,
    )

    utilizador_id = getattr(
        current_user,
        "id",
        None,
    )

    if (
        escola_id is None
        or utilizador_id is None
    ):
        return {
            "total_notificacoes_nao_lidas": 0,
        }

    total_nao_lidas = (
        PortalNotificacoesService
        .contar_nao_lidas(
            escola_id=escola_id,
            utilizador_id=utilizador_id,
        )
    )

    return {
        "total_notificacoes_nao_lidas": (
            total_nao_lidas
        ),
    }


@portal_aluno_bp.route("/")
@login_required
def dashboard():
    aluno = _contexto_aluno()

    matriculas = _listar_matriculas(
        aluno
    )

    matricula_atual = (
        matriculas[0]
        if matriculas
        else None
    )

    cobrancas = _listar_cobrancas(
        aluno
    )

    return render_template(
        "portal_aluno/dashboard.html",
        aluno=aluno,
        escola=current_user.escola,
        matricula_atual=matricula_atual,
        matriculas=matriculas,
        cobrancas=cobrancas[:5],
        resumo_financeiro=(
            _resumo_financeiro(
                cobrancas
            )
        ),
    )


@portal_aluno_bp.route(
    "/financeiro"
)
@login_required
def financeiro():
    aluno = _contexto_aluno()

    filtros = {
        "q": request.args.get(
            "q",
            "",
        ),
        "estado": request.args.get(
            "estado",
            "",
        ),
    }

    todas_cobrancas = (
        _listar_cobrancas(
            aluno
        )
    )

    cobrancas = (
        _listar_cobrancas(
            aluno,
            estado=(
                filtros["estado"]
                or None
            ),
            pesquisa=(
                filtros["q"]
                or None
            ),
        )
    )

    pagamentos = (
        db.session.execute(
            db.select(
                PagamentoEscolar
            )
            .where(
                PagamentoEscolar.escola_id
                == current_user.escola_id,
                PagamentoEscolar.aluno_id
                == aluno.id,
            )
            .order_by(
                PagamentoEscolar.data_pagamento.desc(),
                PagamentoEscolar.id.desc(),
            )
        )
        .scalars()
        .all()
    )

    return render_template(
        "portal_aluno/financeiro.html",
        aluno=aluno,
        escola=current_user.escola,
        cobrancas=cobrancas,
        pagamentos=pagamentos,
        resumo=(
            _resumo_financeiro(
                todas_cobrancas
            )
        ),
        filtros=filtros,
    )


@portal_aluno_bp.route(
    "/financeiro/cobrancas/<int:cobranca_id>"
)
@login_required
def detalhe_cobranca(
    cobranca_id,
):
    aluno = _contexto_aluno()

    cobranca = (
        db.session.execute(
            db.select(
                CobrancaAluno
            ).where(
                CobrancaAluno.id
                == cobranca_id,
                CobrancaAluno.escola_id
                == current_user.escola_id,
                CobrancaAluno.aluno_id
                == aluno.id,
            )
        )
        .scalar_one_or_none()
    )

    if cobranca is None:
        abort(404)

    parcelas = (
        db.session.execute(
            db.select(
                ParcelaCobranca
            )
            .where(
                ParcelaCobranca.escola_id
                == current_user.escola_id,
                ParcelaCobranca.cobranca_id
                == cobranca.id,
            )
            .order_by(
                ParcelaCobranca.numero.asc()
            )
        )
        .scalars()
        .all()
    )

    pagamentos = (
        _pagamentos_da_cobranca(
            aluno=aluno,
            cobranca=cobranca,
        )
    )

    pagamentos_detalhados = []

    for pagamento in pagamentos:
        alocacoes = (
            _alocacoes_pagamento_na_cobranca(
                pagamento=pagamento,
                cobranca=cobranca,
            )
        )

        valor_aplicado = sum(
            (
                alocacao.valor
                or Decimal("0.00")
            )
            for alocacao in alocacoes
        )

        pagamentos_detalhados.append(
            {
                "pagamento": pagamento,
                "alocacoes": alocacoes,
                "valor_aplicado": valor_aplicado,
            }
        )

    return render_template(
        "portal_aluno/detalhe_cobranca.html",
        aluno=aluno,
        escola=current_user.escola,
        cobranca=cobranca,
        parcelas=parcelas,
        pagamentos=pagamentos_detalhados,
    )


@portal_aluno_bp.route(
    "/financeiro/recibos/<int:pagamento_id>"
)
@login_required
def recibo_pagamento(
    pagamento_id,
):
    aluno = _contexto_aluno()

    pagamento = (
        _obter_pagamento_do_aluno(
            aluno=aluno,
            pagamento_id=pagamento_id,
        )
    )

    if pagamento is None:
        abort(404)

    alocacoes = (
        db.session.execute(
            db.select(
                AlocacaoPagamentoEscolar
            )
            .where(
                AlocacaoPagamentoEscolar.escola_id
                == current_user.escola_id,
                AlocacaoPagamentoEscolar.pagamento_id
                == pagamento.id,
            )
            .order_by(
                AlocacaoPagamentoEscolar.id.asc()
            )
        )
        .scalars()
        .all()
    )

    estornos = (
        db.session.execute(
            db.select(
                EstornoPagamentoEscolar
            )
            .where(
                EstornoPagamentoEscolar.escola_id
                == current_user.escola_id,
                EstornoPagamentoEscolar.pagamento_id
                == pagamento.id,
            )
            .order_by(
                EstornoPagamentoEscolar.criado_em.desc()
            )
        )
        .scalars()
        .all()
    )

    return render_template(
        "portal_aluno/recibo.html",
        aluno=aluno,
        escola=current_user.escola,
        pagamento=pagamento,
        alocacoes=alocacoes,
        estornos=estornos,
    )

# ============================================================
# LISTAR NOTIFICAÇÕES
# ============================================================

@portal_aluno_bp.route(
    "/notificacoes"
)
@login_required
def notificacoes():
    aluno = _contexto_aluno()

    notificacoes = (
        PortalNotificacoesService
        .listar(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            limite=100,
        )
    )

    return render_template(
        "portal_aluno/notificacoes.html",
        aluno=aluno,
        escola=current_user.escola,
        notificacoes=notificacoes,
        total_nao_lidas=(
            PortalNotificacoesService
            .contar_nao_lidas(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
            )
        ),
    )


# ============================================================
# MARCAR UMA COMO LIDA
# ============================================================

@portal_aluno_bp.route(
    "/notificacoes/<int:notificacao_id>/ler",
    methods=["POST"],
)
@login_required
def marcar_notificacao_lida(
    notificacao_id,
):

    notificacao = (
        PortalNotificacoesService
        .obter(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            notificacao_id=notificacao_id,
        )
    )

    if notificacao is None:
        abort(404)

    resultado = (
        PortalNotificacoesService
        .marcar_lida(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            notificacao_id=notificacao_id,
            commit=True,
        )
    )

    if not resultado["sucesso"]:
        flash(
            "Não foi possível atualizar a notificação.",
            "danger",
        )

    return redirect(
        url_for(
            "portal_aluno.notificacoes"
        )
    )


# ============================================================
# MARCAR TODAS COMO LIDAS
# ============================================================

@portal_aluno_bp.route(
    "/notificacoes/ler-todas",
    methods=["POST"],
)
@login_required
def marcar_todas_notificacoes_lidas():

    resultado = (
        PortalNotificacoesService
        .marcar_todas_lidas(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            commit=True,
        )
    )

    if resultado["sucesso"]:
        flash(
            (
                f"{resultado['alteradas']} "
                "notificação(ões) marcada(s) como lida(s)."
            ),
            "success",
        )
    else:
        flash(
            "Não foi possível atualizar as notificações.",
            "danger",
        )

    return redirect(
        url_for(
            "portal_aluno.notificacoes"
        )
    )




# ============================================================
# PORTAL ACADÉMICO
# ============================================================

def _documento_bloqueado_portal(resultado):
    """
    Normaliza diferentes formatos possíveis devolvidos pelo
    MotorRegularidadeFinanceira sem acoplar o Portal a uma única
    chave interna do motor.
    """

    if not isinstance(resultado, dict):
        return False

    if "bloqueado" in resultado:
        return bool(
            resultado.get(
                "bloqueado"
            )
        )

    if "impedido" in resultado:
        return bool(
            resultado.get(
                "impedido"
            )
        )

    if "permitido" in resultado:
        return not bool(
            resultado.get(
                "permitido"
            )
        )

    return False


@portal_aluno_bp.route(
    "/academico"
)
@login_required
def academico():
    aluno = _contexto_aluno()

    matricula_id = request.args.get(
        "matricula_id",
        type=int,
    )

    painel = (
        PortalAcademicoService
        .montar(
            escola_id=current_user.escola_id,
            aluno_id=aluno.id,
            matricula_id=matricula_id,
        )
    )

    bloqueio_financeiro = (
        MotorRegularidadeFinanceira
        .verificar_documento(
            escola_id=current_user.escola_id,
            aluno_id=aluno.id,
            tipo_documento="boletim",
        )
    )

    return render_template(
        "portal_aluno/academico.html",
        escola=current_user.escola,
        aluno=aluno,
        painel=painel,
        bloqueio_financeiro=(
            bloqueio_financeiro
        ),
        documento_bloqueado=(
            _documento_bloqueado_portal(
                bloqueio_financeiro
            )
        ),
    )


@portal_aluno_bp.route(
    "/academico/boletim/<int:periodo_id>"
)
@login_required
def boletim_academico(
    periodo_id,
):
    aluno = _contexto_aluno()

    matricula_id = request.args.get(
        "matricula_id",
        type=int,
    )

    painel = (
        PortalAcademicoService
        .montar(
            escola_id=current_user.escola_id,
            aluno_id=aluno.id,
            matricula_id=matricula_id,
        )
    )

    if painel.get(
        "matricula"
    ) is None:
        abort(404)

    bloqueio_financeiro = (
        MotorRegularidadeFinanceira
        .verificar_documento(
            escola_id=current_user.escola_id,
            aluno_id=aluno.id,
            tipo_documento="boletim",
        )
    )

    if _documento_bloqueado_portal(
        bloqueio_financeiro
    ):
        flash(
            (
                "O boletim está temporariamente "
                "indisponível devido à situação "
                "financeira da matrícula."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "portal_aluno.academico",
                matricula_id=(
                    painel[
                        "matricula"
                    ].id
                ),
            )
        )

    bloco = next(
        (
            item
            for item
            in painel.get(
                "periodos_detalhados",
                [],
            )
            if item[
                "periodo"
            ].id
            == periodo_id
        ),
        None,
    )

    if bloco is None:
        abort(404)

    return render_template(
        "portal_aluno/boletim_academico.html",
        escola=current_user.escola,
        aluno=aluno,
        painel=painel,
        bloco=bloco,
    )



# ============================================================
# PORTAL DO ALUNO - CHAT PROFISSIONAL V33
# ============================================================

def _render_chat_portal(
    *,
    conversa_id=None,
):
    aluno = _contexto_aluno()

    pesquisa = request.args.get(
        "q",
        "",
    ).strip()

    caixa = request.args.get(
        "caixa",
        "todas",
    ).strip().lower()

    if caixa not in {
        "todas",
        "entrada",
        "enviadas",
    }:
        caixa = "todas"

    conversas = (
        MensagemService
        .listar_conversas(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            caixa=caixa,
            pesquisa=pesquisa,
        )
    )

    conversa = None

    if conversa_id is not None:
        conversa = (
            MensagemService
            .conversa(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
                conversa_id=conversa_id,
                marcar_lida=True,
                commit=True,
            )
        )

        if conversa is None:
            abort(404)

        conversa["outro_iniciais"] = (
            MensagemService
            .iniciais_utilizador(
                conversa.get("outro")
            )
        )

    return render_template(
        "portal_aluno/chat_mensagens.html",
        escola=current_user.escola,
        aluno=aluno,
        conversas=conversas,
        conversa=conversa,
        pesquisa=pesquisa,
        caixa=caixa,
    )


@portal_aluno_bp.route(
    "/mensagens"
)
@login_required
def mensagens_portal():
    return _render_chat_portal()


@portal_aluno_bp.route(
    "/mensagens/conversa/<int:conversa_id>"
)
@login_required
def conversa_mensagem_portal(
    conversa_id,
):
    return _render_chat_portal(
        conversa_id=conversa_id,
    )


@portal_aluno_bp.route(
    "/mensagens/nova",
    methods=["GET", "POST"],
)
@login_required
def nova_mensagem_portal():
    aluno = _contexto_aluno()

    destinatarios = (
        MensagemService
        .destinatarios_institucionais(
            escola_id=current_user.escola_id,
            excluir_utilizador_id=current_user.id,
        )
    )

    if request.method == "POST":
        resultado = (
            MensagemService
            .criar(
                escola_id=current_user.escola_id,
                remetente_id=current_user.id,
                destinatario_id=(
                    request.form.get(
                        "destinatario_id",
                        type=int,
                    )
                ),
                assunto=request.form.get(
                    "assunto"
                ),
                conteudo=request.form.get(
                    "conteudo"
                ),
                commit=True,
            )
        )

        flash(
            resultado["mensagem"],
            (
                "success"
                if resultado["sucesso"]
                else "danger"
            ),
        )

        if resultado["sucesso"]:
            return redirect(
                url_for(
                    "portal_aluno.conversa_mensagem_portal",
                    conversa_id=(
                        resultado[
                            "conversa_id"
                        ]
                    ),
                )
            )

    return render_template(
        "portal_aluno/nova_mensagem.html",
        escola=current_user.escola,
        aluno=aluno,
        destinatarios=destinatarios,
    )


@portal_aluno_bp.route(
    "/mensagens/conversa/<int:conversa_id>/responder",
    methods=["POST"],
)
@login_required
def responder_mensagem_portal(
    conversa_id,
):
    _contexto_aluno()

    conteudo = (
        request.form.get(
            "conteudo"
        )
        or ""
    ).strip()

    mensagem_pai_id = request.form.get(
        "mensagem_pai_id",
        type=int,
    )

    ficheiro = request.files.get(
        "anexo"
    )

    if (
        not conteudo
        and (
            ficheiro is None
            or not ficheiro.filename
        )
    ):
        flash(
            "Escreva uma mensagem ou selecione um anexo.",
            "warning",
        )
        return redirect(
            url_for(
                "portal_aluno.conversa_mensagem_portal",
                conversa_id=conversa_id,
            )
        )

    texto_envio = (
        conteudo
        if conteudo
        else "Anexo"
    )

    if mensagem_pai_id:
        resultado = (
            MensagemService
            .responder_especifica(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
                conversa_id=conversa_id,
                mensagem_pai_id=mensagem_pai_id,
                conteudo=texto_envio,
                commit=True,
            )
        )
    else:
        resultado = (
            MensagemService
            .responder(
                escola_id=current_user.escola_id,
                utilizador_id=current_user.id,
                conversa_id=conversa_id,
                conteudo=texto_envio,
                commit=True,
            )
        )

    if (
        resultado["sucesso"]
        and ficheiro is not None
        and ficheiro.filename
    ):
        guardado = (
            MensagemStorageService
            .guardar(
                ficheiro
            )
        )

        if guardado["sucesso"]:
            registo = (
                MensagemService
                .adicionar_anexo(
                    mensagem=resultado[
                        "objeto"
                    ],
                    nome_original=guardado[
                        "nome_original"
                    ],
                    nome_guardado=guardado[
                        "nome_guardado"
                    ],
                    caminho=guardado[
                        "caminho"
                    ],
                    mime_type=guardado[
                        "mime_type"
                    ],
                    tamanho_bytes=guardado[
                        "tamanho_bytes"
                    ],
                    tipo=guardado[
                        "tipo"
                    ],
                    commit=True,
                )
            )

            if not registo["sucesso"]:
                flash(
                    registo["mensagem"],
                    "warning",
                )
        else:
            flash(
                guardado["mensagem"],
                "warning",
            )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "portal_aluno.conversa_mensagem_portal",
            conversa_id=conversa_id,
        )
    )


@portal_aluno_bp.route(
    "/mensagens/conversa/<int:conversa_id>/arquivar",
    methods=["POST"],
)
@login_required
def arquivar_mensagem_portal(
    conversa_id,
):
    _contexto_aluno()

    resultado = (
        MensagemService
        .arquivar_conversa(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            conversa_id=conversa_id,
            commit=True,
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        ),
    )

    return redirect(
        url_for(
            "portal_aluno.mensagens_portal"
        )
    )


@portal_aluno_bp.route(
    "/mensagens/conversa/<int:conversa_id>/dados"
)
@login_required
def dados_mensagem_portal(
    conversa_id,
):
    _contexto_aluno()

    dados = (
        MensagemService
        .conversa_serializada(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            conversa_id=conversa_id,
            marcar_lida=True,
            commit=True,
        )
    )

    if dados is None:
        abort(404)

    return jsonify(dados)



@portal_aluno_bp.route(
    "/mensagens/mensagem/<int:mensagem_id>/reagir",
    methods=["POST"],
)
@login_required
def reagir_mensagem_portal(
    mensagem_id,
):
    _contexto_aluno()

    resultado = (
        MensagemService
        .reagir(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
            mensagem_id=mensagem_id,
            emoji=request.form.get(
                "emoji"
            ),
            commit=True,
        )
    )

    return jsonify(
        resultado
    )


@portal_aluno_bp.route(
    "/mensagens/anexo/<int:anexo_id>"
)
@login_required
def baixar_anexo_portal(
    anexo_id,
):
    _contexto_aluno()

    anexo = db.session.get(
        MensagemAnexo,
        anexo_id,
    )

    if anexo is None:
        abort(404)

    mensagem = anexo.mensagem

    if (
        mensagem.escola_id
        != current_user.escola_id
        or current_user.id
        not in {
            mensagem.remetente_id,
            mensagem.destinatario_id,
        }
    ):
        abort(404)

    return send_file(
        anexo.caminho,
        as_attachment=(
            anexo.tipo
            == "arquivo"
        ),
        download_name=(
            anexo.nome_original
        ),
    )



# ============================================================
# V35 - GRUPOS NO PORTAL DO ALUNO
# ============================================================

@portal_aluno_bp.route("/mensagens/grupos")
@login_required
def grupos_portal():
    aluno = _contexto_aluno()
    return render_template(
        "portal_aluno/grupos.html",
        escola=current_user.escola,
        aluno=aluno,
        grupos=MensagemGrupoService.listar_grupos(
            escola_id=current_user.escola_id,
            utilizador_id=current_user.id,
        ),
    )


@portal_aluno_bp.route("/mensagens/grupos/<int:grupo_id>")
@login_required
def grupo_chat_portal(grupo_id):
    aluno = _contexto_aluno()
    dados = MensagemGrupoService.mensagens_do_grupo(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
        marcar_lida=True,
        commit=True,
    )
    if dados is None:
        abort(404)

    return render_template(
        "portal_aluno/grupo_chat.html",
        escola=current_user.escola,
        aluno=aluno,
        grupo=dados["grupo"],
        mensagens=dados["mensagens"],
    )


@portal_aluno_bp.route("/mensagens/grupos/<int:grupo_id>/enviar", methods=["POST"])
@login_required
def grupo_enviar_portal(grupo_id):
    _contexto_aluno()
    conteudo = (request.form.get("conteudo") or "").strip()
    ficheiro = request.files.get("anexo")

    if not conteudo and (ficheiro is None or not ficheiro.filename):
        flash("Escreva uma mensagem ou selecione um anexo.", "warning")
        return redirect(url_for("portal_aluno.grupo_chat_portal", grupo_id=grupo_id))

    resultado = MensagemGrupoService.enviar(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
        conteudo=conteudo or "Anexo",
        mensagem_pai_id=request.form.get("mensagem_pai_id", type=int),
        commit=True,
    )

    if resultado["sucesso"] and ficheiro is not None and ficheiro.filename:
        guardado = MensagemStorageService.guardar(ficheiro)
        if guardado["sucesso"]:
            MensagemGrupoService.adicionar_anexo(
                mensagem=resultado["objeto"],
                dados=guardado,
                commit=True,
            )
        else:
            flash(guardado["mensagem"], "warning")

    flash(
        resultado["mensagem"],
        "success" if resultado["sucesso"] else "danger",
    )
    return redirect(url_for("portal_aluno.grupo_chat_portal", grupo_id=grupo_id))


@portal_aluno_bp.route(
    "/mensagens/grupos/<int:grupo_id>/mensagem/<int:mensagem_id>/reagir",
    methods=["POST"],
)
@login_required
def grupo_reagir_portal(grupo_id, mensagem_id):
    _contexto_aluno()
    return jsonify(
        MensagemGrupoService.reagir(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
            utilizador_id=current_user.id,
            mensagem_id=mensagem_id,
            emoji=request.form.get("emoji"),
            commit=True,
        )
    )


@portal_aluno_bp.route("/mensagens/grupos/<int:grupo_id>/dados")
@login_required
def grupo_dados_portal(grupo_id):
    _contexto_aluno()
    dados = MensagemGrupoService.serializar(
        escola_id=current_user.escola_id,
        grupo_id=grupo_id,
        utilizador_id=current_user.id,
    )
    if dados is None:
        abort(404)
    return jsonify(dados)


@portal_aluno_bp.route("/mensagens/grupos/anexo/<int:anexo_id>")
@login_required
def grupo_baixar_anexo_portal(anexo_id):
    _contexto_aluno()
    anexo = db.session.get(MensagemGrupoAnexo, anexo_id)
    if anexo is None:
        abort(404)

    mensagem = anexo.mensagem
    grupo = MensagemGrupoService.obter_grupo(
        escola_id=current_user.escola_id,
        grupo_id=mensagem.grupo_id,
        utilizador_id=current_user.id,
    )
    if grupo is None:
        abort(404)

    return send_file(
        anexo.caminho,
        as_attachment=(anexo.tipo == "arquivo"),
        download_name=anexo.nome_original,
    )



@portal_aluno_bp.route(
    "/mensagens/grupos/<int:grupo_id>/imagem"
)
@login_required
def grupo_imagem_portal(
    grupo_id,
):
    _contexto_aluno()

    grupo = (
        MensagemGrupoService
        .obter_grupo(
            escola_id=current_user.escola_id,
            grupo_id=grupo_id,
            utilizador_id=current_user.id,
        )
    )

    if (
        grupo is None
        or not grupo.imagem_caminho
    ):
        abort(404)

    return send_file(
        grupo.imagem_caminho,
        mimetype=grupo.imagem_mime_type,
        as_attachment=False,
    )



def _mural_publicacao_visivel_aluno(publicacao_id, aluno):
    item = MuralService.obter(current_user.escola_id, publicacao_id)
    if item is None:
        return None
    if item.publico == "escola":
        return item
    if item.publico != "turma" or item.turma_id is None:
        return None
    matricula_id = db.session.execute(
        db.select(Matricula.id).where(
            Matricula.escola_id == current_user.escola_id,
            Matricula.aluno_id == aluno.id,
            Matricula.turma_id == item.turma_id,
        )
    ).scalar_one_or_none()
    return item if matricula_id is not None else None

@portal_aluno_bp.route("/mural")
@login_required
def mural_portal():
    aluno = _contexto_aluno()
    turma_ids = set(db.session.execute(
        db.select(Matricula.turma_id).where(
            Matricula.escola_id == current_user.escola_id,
            Matricula.aluno_id == aluno.id,
            Matricula.turma_id.is_not(None),
        )
    ).scalars().all())
    consulta = db.select(MuralPublicacao).where(
        MuralPublicacao.escola_id == current_user.escola_id,
        MuralPublicacao.estado == "ativo",
        db.or_(
            MuralPublicacao.publico == "escola",
            db.and_(MuralPublicacao.publico == "turma", MuralPublicacao.turma_id.in_(turma_ids)) if turma_ids else db.false(),
        ),
    ).order_by(MuralPublicacao.fixada.desc(), MuralPublicacao.criado_em.desc(), MuralPublicacao.id.desc())
    publicacoes = db.session.execute(consulta).scalars().all()
    return render_template("portal_aluno/mural.html", escola=current_user.escola, aluno=aluno, publicacoes=publicacoes)


@portal_aluno_bp.route("/mural/<int:publicacao_id>/comentar", methods=["POST"])
@login_required
def mural_comentar_portal(publicacao_id):
    aluno = _contexto_aluno()
    if _mural_publicacao_visivel_aluno(publicacao_id, aluno) is None:
        abort(404)
    resultado = MuralService.comentar(current_user.escola_id, publicacao_id, current_user.id, request.form.get("conteudo"))
    flash(resultado["mensagem"], "success" if resultado["sucesso"] else "danger")
    return redirect(url_for("portal_aluno.mural_portal") + f"#publicacao-{publicacao_id}")


@portal_aluno_bp.route("/mural/<int:publicacao_id>/reagir", methods=["POST"])
@login_required
def mural_reagir_portal(publicacao_id):
    aluno = _contexto_aluno()
    if _mural_publicacao_visivel_aluno(publicacao_id, aluno) is None:
        abort(404)
    MuralService.reagir(current_user.escola_id, publicacao_id, current_user.id, request.form.get("emoji"))
    return redirect(url_for("portal_aluno.mural_portal") + f"#publicacao-{publicacao_id}")


@portal_aluno_bp.route("/mural/anexo/<int:anexo_id>")
@login_required
def mural_anexo_portal(anexo_id):
    aluno = _contexto_aluno()
    item = db.session.execute(db.select(MuralAnexo).where(MuralAnexo.id == anexo_id)).scalar_one_or_none()
    if item is None or item.publicacao.escola_id != current_user.escola_id or item.publicacao.estado != "ativo":
        abort(404)
    if item.publicacao.publico == "turma":
        permitido = db.session.execute(db.select(Matricula.id).where(Matricula.escola_id == current_user.escola_id, Matricula.aluno_id == aluno.id, Matricula.turma_id == item.publicacao.turma_id)).scalar_one_or_none()
        if permitido is None: abort(404)
    return send_file(item.caminho, mimetype=item.mime_type, download_name=item.nome_original, as_attachment=item.tipo != "imagem")
