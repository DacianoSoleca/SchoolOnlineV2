from flask import (
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from flask_login import current_user

from app.decorators import superadmin_required
from app.plataforma import plataforma_bp
from app.services import (
    AdesaoService,
    PlanoService,
    PlataformaService,
)


# ============================================================
# CATÁLOGO OFICIAL DE RECURSOS DOS PLANOS
# ============================================================
#
# REGRA:
# Todos estes recursos são gravados em recursos_plano.
#
# Recursos quantitativos:
# - possuem sempre um valor.
#
# Recursos booleanos:
# - possuem sempre registo;
# - valor = true ou false.
#
# Assim nunca teremos uma licença ambígua por ausência
# de configuração.
# ============================================================

RECURSOS_PADRAO = [
    {
        "codigo": "LIMITE_PROFESSORES",
        "nome": "Limite de professores",
        "descricao": (
            "Número máximo de professores ativos permitidos "
            "pela licença."
        ),
        "tipo_valor": "inteiro",
        "tipo_controle": "quantidade_atual",
        "periodicidade": "assinatura",
        "unidade": "professores",
        "valor_padrao": "20",
        "categoria": "limites",
    },
    {
        "codigo": "LIMITE_FUNCIONARIOS",
        "nome": "Limite de funcionários",
        "descricao": (
            "Número máximo de funcionários ativos permitidos "
            "pela licença."
        ),
        "tipo_valor": "inteiro",
        "tipo_controle": "quantidade_atual",
        "periodicidade": "assinatura",
        "unidade": "funcionários",
        "valor_padrao": "15",
        "categoria": "limites",
    },
    {
        "codigo": "LIMITE_TURMAS",
        "nome": "Limite de turmas",
        "descricao": (
            "Número máximo de turmas ativas permitidas "
            "pela licença."
        ),
        "tipo_valor": "inteiro",
        "tipo_controle": "quantidade_atual",
        "periodicidade": "assinatura",
        "unidade": "turmas",
        "valor_padrao": "10",
        "categoria": "limites",
    },
    {
        "codigo": "ARMAZENAMENTO_MB",
        "nome": "Armazenamento",
        "descricao": (
            "Capacidade máxima de armazenamento destinada "
            "à escola."
        ),
        "tipo_valor": "decimal",
        "tipo_controle": "armazenamento",
        "periodicidade": "assinatura",
        "unidade": "MB",
        "valor_padrao": "5120",
        "categoria": "consumo",
    },
    {
        "codigo": "SMS_MENSAIS",
        "nome": "SMS mensais",
        "descricao": (
            "Quantidade máxima de SMS disponíveis "
            "em cada mês."
        ),
        "tipo_valor": "inteiro",
        "tipo_controle": "consumo_periodico",
        "periodicidade": "mensal",
        "unidade": "SMS",
        "valor_padrao": "500",
        "categoria": "consumo",
    },
    {
        "codigo": "EMAILS_MENSAIS",
        "nome": "E-mails mensais",
        "descricao": (
            "Quantidade máxima de e-mails enviados "
            "em cada mês."
        ),
        "tipo_valor": "inteiro",
        "tipo_controle": "consumo_periodico",
        "periodicidade": "mensal",
        "unidade": "e-mails",
        "valor_padrao": "2000",
        "categoria": "consumo",
    },
    {
        "codigo": "MODULO_FINANCEIRO",
        "nome": "Módulo Financeiro",
        "descricao": (
            "Permite acesso ao módulo financeiro da escola."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "true",
        "categoria": "modulos",
    },
    {
        "codigo": "MODULO_RH",
        "nome": "Recursos Humanos",
        "descricao": (
            "Permite acesso ao módulo de Recursos Humanos."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "true",
        "categoria": "modulos",
    },
    {
        "codigo": "MODULO_BIBLIOTECA",
        "nome": "Biblioteca",
        "descricao": (
            "Permite acesso ao módulo de Biblioteca."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "false",
        "categoria": "modulos",
    },
    {
        "codigo": "MODULO_TRANSPORTE",
        "nome": "Transporte Escolar",
        "descricao": (
            "Permite acesso ao módulo de Transporte Escolar."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "false",
        "categoria": "modulos",
    },
    {
        "codigo": "PORTAL_ALUNO",
        "nome": "Portal do Aluno",
        "descricao": (
            "Permite aos alunos utilizarem o portal próprio."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "true",
        "categoria": "portais",
    },
    {
        "codigo": "PORTAL_ENCARREGADO",
        "nome": "Portal do Encarregado",
        "descricao": (
            "Permite aos encarregados de educação "
            "utilizarem o portal próprio."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "true",
        "categoria": "portais",
    },
    {
        "codigo": "APP_MOBILE",
        "nome": "Aplicação Mobile",
        "descricao": (
            "Permite acesso à aplicação móvel."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "false",
        "categoria": "integracoes",
    },
    {
        "codigo": "ACESSO_API",
        "nome": "Acesso à API",
        "descricao": (
            "Permite utilização da API da plataforma."
        ),
        "tipo_valor": "booleano",
        "tipo_controle": "funcionalidade",
        "periodicidade": "nenhuma",
        "unidade": None,
        "valor_padrao": "false",
        "categoria": "integracoes",
    },
]


# ============================================================
# FUNÇÕES AUXILIARES DOS PLANOS
# ============================================================


def extrair_dados_plano():

    return {
        "codigo": request.form.get(
            "codigo",
            ""
        ),
        "nome": request.form.get(
            "nome",
            ""
        ),
        "descricao": request.form.get(
            "descricao",
            ""
        ),
        "limite_alunos": request.form.get(
            "limite_alunos",
            ""
        ),
        "duracao_dias": request.form.get(
            "duracao_dias",
            "30"
        ),
        "carencia_dias": request.form.get(
            "carencia_dias",
            "0"
        ),
        "valor": request.form.get(
            "valor",
            "0"
        ),
        "moeda": request.form.get(
            "moeda",
            "AOA"
        ),
        "destaque": request.form.get(
            "destaque",
            ""
        ),
        "ordem_exibicao": request.form.get(
            "ordem_exibicao",
            "0"
        ),
    }


def extrair_recursos_formulario():
    """
    Extrai TODOS os recursos.

    Nenhum recurso do catálogo oficial é ignorado.

    Recursos booleanos:
        checkbox marcado   -> true
        checkbox desmarcado -> false

    Recursos numéricos:
        sempre possuem valor.
    """

    recursos = []

    for recurso_padrao in RECURSOS_PADRAO:

        codigo = recurso_padrao["codigo"]

        prefixo = f"recurso_{codigo}"

        if recurso_padrao["tipo_valor"] == "booleano":

            valor = (
                "true"
                if request.form.get(
                    f"{prefixo}_valor"
                ) == "1"
                else "false"
            )

        else:

            valor = request.form.get(
                f"{prefixo}_valor",
                recurso_padrao["valor_padrao"],
            )

            if valor is None or str(valor).strip() == "":
                valor = recurso_padrao["valor_padrao"]

        permite_excedente = (
            request.form.get(
                f"{prefixo}_permite_excedente"
            )
            == "1"
        )

        valor_excedente = request.form.get(
            f"{prefixo}_valor_excedente",
            ""
        )

        recursos.append(
            {
                "codigo": codigo,
                "nome": recurso_padrao["nome"],
                "descricao": recurso_padrao[
                    "descricao"
                ],
                "tipo_valor": recurso_padrao[
                    "tipo_valor"
                ],
                "tipo_controle": recurso_padrao[
                    "tipo_controle"
                ],
                "periodicidade": recurso_padrao[
                    "periodicidade"
                ],
                "unidade": recurso_padrao[
                    "unidade"
                ],
                "valor": valor,
                "permite_excedente": (
                    permite_excedente
                ),
                "valor_excedente": (
                    valor_excedente
                ),
            }
        )

    return recursos


def construir_valores_recursos(
    plano=None,
):
    """
    Prepara os valores usados pelo formulário.

    Se o plano já possuir recurso gravado,
    utiliza o valor do banco.

    Caso contrário, utiliza o padrão oficial.
    """

    valores = {}

    recursos_existentes = {}

    if plano is not None:

        for recurso in plano.recursos:

            recursos_existentes[
                recurso.codigo
            ] = recurso

    for recurso_padrao in RECURSOS_PADRAO:

        codigo = recurso_padrao["codigo"]

        recurso_existente = (
            recursos_existentes.get(
                codigo
            )
        )

        if recurso_existente is not None:

            if (
                recurso_existente.tipo_valor
                == "booleano"
            ):

                ativo = (
                    recurso_existente.obter_valor()
                    is True
                )

            else:

                ativo = True

            valores[codigo] = {
                "ativo": ativo,
                "valor": recurso_existente.valor,
                "permite_excedente": (
                    recurso_existente
                    .permite_excedente
                ),
                "valor_excedente": (
                    recurso_existente
                    .valor_excedente
                ),
            }

        else:

            valor_padrao = recurso_padrao[
                "valor_padrao"
            ]

            if (
                recurso_padrao["tipo_valor"]
                == "booleano"
            ):

                ativo = (
                    str(valor_padrao)
                    .lower()
                    == "true"
                )

            else:

                ativo = True

            valores[codigo] = {
                "ativo": ativo,
                "valor": valor_padrao,
                "permite_excedente": False,
                "valor_excedente": None,
            }

    return valores


# ============================================================
# DASHBOARD
# ============================================================


@plataforma_bp.route("/dashboard")
@superadmin_required
def dashboard():

    resultado = (
        PlataformaService.obter_dashboard()
    )

    if not resultado["sucesso"]:

        flash(
            resultado["mensagem"],
            "danger"
        )

    return render_template(
        "plataforma/dashboard.html",
        total_escolas=resultado[
            "total_escolas"
        ],
        escolas_ativas=resultado[
            "escolas_ativas"
        ],
        escolas_inativas=resultado[
            "escolas_inativas"
        ],
        total_utilizadores_escolares=resultado[
            "total_utilizadores_escolares"
        ],
        escolas_recentes=resultado[
            "escolas_recentes"
        ],
    )


# ============================================================
# PLANOS
# ============================================================


@plataforma_bp.route("/planos")
@superadmin_required
def listar_planos():

    pesquisa = request.args.get(
        "pesquisa",
        ""
    )

    estado = request.args.get(
        "estado",
        ""
    )

    resultado = PlanoService.listar_planos(
        pesquisa=pesquisa,
        estado=estado,
    )

    if not resultado["sucesso"]:

        flash(
            resultado["mensagem"],
            "danger"
        )

    return render_template(
        "plataforma/planos/listar.html",
        planos=resultado["planos"],
        total=resultado["total"],
        pesquisa=pesquisa,
        estado=estado,
    )


@plataforma_bp.route(
    "/planos/criar",
    methods=["GET", "POST"],
)
@superadmin_required
def criar_plano():

    dados_plano = {
        "codigo": "",
        "nome": "",
        "descricao": "",
        "limite_alunos": "100",
        "duracao_dias": "30",
        "carencia_dias": "7",
        "valor": "50000",
        "moeda": "AOA",
        "destaque": True,
        "ordem_exibicao": "0",
    }

    valores_recursos = (
        construir_valores_recursos()
    )

    if request.method == "POST":

        dados_plano = (
            extrair_dados_plano()
        )

        recursos = (
            extrair_recursos_formulario()
        )

        resultado = PlanoService.criar_plano(
            superadmin=current_user,
            dados_plano=dados_plano,
            recursos=recursos,
        )

        if not resultado["sucesso"]:

            flash(
                resultado["mensagem"],
                "danger"
            )

            valores_recursos = (
                construir_valores_recursos()
            )

            for recurso_padrao in RECURSOS_PADRAO:

                codigo = recurso_padrao[
                    "codigo"
                ]

                prefixo = (
                    f"recurso_{codigo}"
                )

                if (
                    recurso_padrao["tipo_valor"]
                    == "booleano"
                ):

                    valores_recursos[
                        codigo
                    ]["ativo"] = (
                        request.form.get(
                            f"{prefixo}_valor"
                        )
                        == "1"
                    )

                else:

                    valores_recursos[
                        codigo
                    ]["valor"] = (
                        request.form.get(
                            f"{prefixo}_valor",
                            recurso_padrao[
                                "valor_padrao"
                            ],
                        )
                    )

                    valores_recursos[
                        codigo
                    ][
                        "permite_excedente"
                    ] = (
                        request.form.get(
                            f"{prefixo}_permite_excedente"
                        )
                        == "1"
                    )

                    valores_recursos[
                        codigo
                    ][
                        "valor_excedente"
                    ] = request.form.get(
                        f"{prefixo}_valor_excedente",
                        "",
                    )

            return render_template(
                "plataforma/planos/formulario.html",
                modo="criar",
                dados_plano=dados_plano,
                recursos_padrao=RECURSOS_PADRAO,
                valores_recursos=valores_recursos,
                plano=None,
            )

        flash(
            resultado["mensagem"],
            "success"
        )

        return redirect(
            url_for(
                "plataforma.detalhes_plano",
                plano_id=resultado[
                    "plano_id"
                ],
            )
        )

    return render_template(
        "plataforma/planos/formulario.html",
        modo="criar",
        dados_plano=dados_plano,
        recursos_padrao=RECURSOS_PADRAO,
        valores_recursos=valores_recursos,
        plano=None,
    )


@plataforma_bp.route(
    "/planos/<int:plano_id>/editar",
    methods=["GET", "POST"],
)
@superadmin_required
def editar_plano(plano_id):

    plano = PlanoService.obter_plano(
        plano_id
    )

    if plano is None:

        flash(
            "Plano não encontrado.",
            "danger"
        )

        return redirect(
            url_for(
                "plataforma.listar_planos"
            )
        )

    dados_plano = {
        "codigo": plano.codigo,
        "nome": plano.nome,
        "descricao": (
            plano.descricao or ""
        ),
        "limite_alunos": (
            plano.limite_alunos
        ),
        "duracao_dias": (
            plano.duracao_dias
        ),
        "carencia_dias": (
            plano.carencia_dias
        ),
        "valor": plano.valor,
        "moeda": plano.moeda,
        "destaque": plano.destaque,
        "ordem_exibicao": (
            plano.ordem_exibicao
        ),
    }

    valores_recursos = (
        construir_valores_recursos(
            plano
        )
    )

    if request.method == "POST":

        dados_plano = (
            extrair_dados_plano()
        )

        recursos = (
            extrair_recursos_formulario()
        )

        resultado = (
            PlanoService.atualizar_plano(
                superadmin=current_user,
                plano_id=plano.id,
                dados_plano=dados_plano,
                recursos=recursos,
            )
        )

        if not resultado["sucesso"]:

            flash(
                resultado["mensagem"],
                "danger"
            )

            return render_template(
                "plataforma/planos/formulario.html",
                modo="editar",
                dados_plano=dados_plano,
                recursos_padrao=RECURSOS_PADRAO,
                valores_recursos=(
                    valores_recursos
                ),
                plano=plano,
            )

        flash(
            resultado["mensagem"],
            "success"
        )

        return redirect(
            url_for(
                "plataforma.detalhes_plano",
                plano_id=plano.id,
            )
        )

    return render_template(
        "plataforma/planos/formulario.html",
        modo="editar",
        dados_plano=dados_plano,
        recursos_padrao=RECURSOS_PADRAO,
        valores_recursos=valores_recursos,
        plano=plano,
    )


@plataforma_bp.route(
    "/planos/<int:plano_id>/detalhes"
)
@superadmin_required
def detalhes_plano(plano_id):

    plano = PlanoService.obter_plano(
        plano_id
    )

    if plano is None:

        flash(
            "Plano não encontrado.",
            "danger"
        )

        return redirect(
            url_for(
                "plataforma.listar_planos"
            )
        )

    return render_template(
        "plataforma/planos/detalhes.html",
        plano=plano,
    )


@plataforma_bp.route(
    "/planos/<int:plano_id>/alterar-estado",
    methods=["POST"],
)
@superadmin_required
def alterar_estado_plano(plano_id):

    novo_estado = request.form.get(
        "estado",
        ""
    )

    resultado = PlanoService.alterar_estado(
        superadmin=current_user,
        plano_id=plano_id,
        novo_estado=novo_estado,
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        )
    )

    return redirect(
        request.referrer
        or url_for(
            "plataforma.listar_planos"
        )
    )


# ============================================================
# ESCOLAS
# ============================================================


@plataforma_bp.route("/escolas")
@superadmin_required
def listar_escolas():

    pesquisa = request.args.get(
        "pesquisa",
        ""
    ).strip()

    estado = request.args.get(
        "estado",
        ""
    ).strip()

    resultado = (
        PlataformaService.listar_escolas(
            pesquisa=pesquisa,
            estado=estado,
        )
    )

    if not resultado["sucesso"]:

        flash(
            resultado["mensagem"],
            "danger"
        )

    return render_template(
        "plataforma/escolas/listar.html",
        escolas=resultado["escolas"],
        total=resultado["total"],
        pesquisa=pesquisa,
        estado=estado,
    )


@plataforma_bp.route(
    "/escolas/criar",
    methods=["GET", "POST"],
)
@superadmin_required
def criar_escola():

    flash(
        (
            "A escola não pode ser criada diretamente. "
            "Crie uma adesão, confirme o pagamento "
            "e depois efetue a ativação."
        ),
        "warning"
    )

    return redirect(
        url_for(
            "plataforma.criar_adesao"
        )
    )


# ============================================================
# ADESÕES
# ============================================================


@plataforma_bp.route("/adesoes")
@superadmin_required
def listar_adesoes():

    pesquisa = request.args.get(
        "pesquisa",
        ""
    )

    estado = request.args.get(
        "estado",
        ""
    )

    resultado = (
        AdesaoService.listar_adesoes(
            pesquisa=pesquisa,
            estado=estado,
        )
    )

    if not resultado["sucesso"]:

        flash(
            resultado["mensagem"],
            "danger"
        )

    return render_template(
        "plataforma/adesoes/listar.html",
        adesoes=resultado["adesoes"],
        total=resultado["total"],
        pesquisa=pesquisa,
        estado=estado,
    )


@plataforma_bp.route(
    "/adesoes/criar",
    methods=["GET", "POST"],
)
@superadmin_required
def criar_adesao():

    planos = (
        AdesaoService.listar_planos_ativos()
    )

    dados = {
        "plano_id": "",
        "nome_escola": "",
        "nome_curto": "",
        "codigo_proposto": "",
        "nif": "",
        "email_escola": "",
        "telefone_escola": "",
        "telefone_alternativo": "",
        "endereco": "",
        "municipio": "",
        "provincia": "",
        "pais": "Angola",
        "diretor_nome": "",
        "diretor_apelido": "",
        "diretor_username": "",
        "diretor_email": "",
        "diretor_telefone": "",
    }

    if request.method == "POST":

        dados = {
            "plano_id": request.form.get(
                "plano_id",
                ""
            ),
            "nome_escola": request.form.get(
                "nome_escola",
                ""
            ),
            "nome_curto": request.form.get(
                "nome_curto",
                ""
            ),
            "codigo_proposto": request.form.get(
                "codigo_proposto",
                ""
            ),
            "nif": request.form.get(
                "nif",
                ""
            ),
            "email_escola": request.form.get(
                "email_escola",
                ""
            ),
            "telefone_escola": request.form.get(
                "telefone_escola",
                ""
            ),
            "telefone_alternativo": request.form.get(
                "telefone_alternativo",
                ""
            ),
            "endereco": request.form.get(
                "endereco",
                ""
            ),
            "municipio": request.form.get(
                "municipio",
                ""
            ),
            "provincia": request.form.get(
                "provincia",
                ""
            ),
            "pais": request.form.get(
                "pais",
                "Angola"
            ),
            "diretor_nome": request.form.get(
                "diretor_nome",
                ""
            ),
            "diretor_apelido": request.form.get(
                "diretor_apelido",
                ""
            ),
            "diretor_username": request.form.get(
                "diretor_username",
                ""
            ),
            "diretor_email": request.form.get(
                "diretor_email",
                ""
            ),
            "diretor_telefone": request.form.get(
                "diretor_telefone",
                ""
            ),
            "diretor_password": request.form.get(
                "diretor_password",
                ""
            ),
        }

        confirmar_password = (
            request.form.get(
                "diretor_confirmar_password",
                ""
            )
        )

        if (
            dados["diretor_password"]
            != confirmar_password
        ):

            flash(
                (
                    "A confirmação da palavra-passe "
                    "do Diretor não corresponde."
                ),
                "danger"
            )

            return render_template(
                "plataforma/adesoes/criar.html",
                planos=planos,
                dados=dados,
            )

        try:

            plano_id = int(
                dados["plano_id"]
            )

        except (
            TypeError,
            ValueError,
        ):

            flash(
                "Selecione um plano válido.",
                "danger"
            )

            return render_template(
                "plataforma/adesoes/criar.html",
                planos=planos,
                dados=dados,
            )

        resultado = (
            AdesaoService.criar_adesao(
                superadmin=current_user,
                plano_id=plano_id,
                dados=dados,
            )
        )

        if not resultado["sucesso"]:

            flash(
                resultado["mensagem"],
                "danger"
            )

            return render_template(
                "plataforma/adesoes/criar.html",
                planos=planos,
                dados=dados,
            )

        flash(
            resultado["mensagem"],
            "success"
        )

        return redirect(
            url_for(
                "plataforma.detalhes_adesao",
                adesao_id=resultado[
                    "adesao_id"
                ],
            )
        )

    return render_template(
        "plataforma/adesoes/criar.html",
        planos=planos,
        dados=dados,
    )


@plataforma_bp.route(
    "/adesoes/<int:adesao_id>"
)
@superadmin_required
def detalhes_adesao(adesao_id):

    adesao = (
        AdesaoService.obter_adesao(
            adesao_id
        )
    )

    if adesao is None:

        flash(
            "Adesão não encontrada.",
            "danger"
        )

        return redirect(
            url_for(
                "plataforma.listar_adesoes"
            )
        )

    return render_template(
        "plataforma/adesoes/detalhes.html",
        adesao=adesao,
    )


@plataforma_bp.route(
    "/adesoes/<int:adesao_id>/cancelar",
    methods=["POST"],
)
@superadmin_required
def cancelar_adesao(adesao_id):

    motivo = request.form.get(
        "motivo",
        ""
    )

    resultado = (
        AdesaoService.cancelar_adesao(
            superadmin=current_user,
            adesao_id=adesao_id,
            motivo=motivo,
        )
    )

    flash(
        resultado["mensagem"],
        (
            "success"
            if resultado["sucesso"]
            else "danger"
        )
    )

    return redirect(
        url_for(
            "plataforma.detalhes_adesao",
            adesao_id=adesao_id,
        )
    )