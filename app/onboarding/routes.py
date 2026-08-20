from flask import (
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from flask_login import (
    current_user,
    login_required,
)

from app.onboarding import onboarding_bp

from app.services import (
    AcessoEscolarService,
    AnoLetivoService,
    ConfiguracaoEscolaService,
    EstruturaOrganizacionalService,
    FuncionarioService,
    LocalizacaoService,
    OnboardingService,
    ServicoEscolaService,
)

from app.models import Departamento
from app.extensions import db


def diretor_required_onboarding():
    """
    Validação auxiliar usada pelas etapas
    administrativas do onboarding.

    Retorna True apenas para Diretor escolar.
    """

    if not current_user.is_authenticated:
        return False

    if current_user.e_superadmin:
        return False

    if not current_user.escola_id:
        return False

    perfil = getattr(
        current_user,
        "perfil",
        None,
    )

    if perfil is None:
        return False

    return (
        str(
            perfil.codigo or ""
        ).strip().upper()
        == "DIRETOR"
    )


def validar_contexto_onboarding():
    """
    Valida as condições básicas para acesso
    às etapas do onboarding.

    Retorna:
        None -> acesso pode continuar.
        Response -> redirecionamento necessário.
    """

    if current_user.e_superadmin:
        return redirect(
            url_for(
                "plataforma.dashboard"
            )
        )

    if not current_user.escola_id:

        flash(
            (
                "O utilizador não está "
                "associado a uma escola."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    if current_user.deve_alterar_password:

        return redirect(
            url_for(
                "auth.alterar_password"
            )
        )

    return None


@onboarding_bp.route("/")
@login_required
def dashboard():

    redirecionamento = (
        validar_contexto_onboarding()
    )

    if redirecionamento is not None:
        return redirecionamento

    resultado = (
        OnboardingService
        .obter_resumo(
            current_user.escola_id
        )
    )

    if not resultado["sucesso"]:

        flash(
            resultado["mensagem"],
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    if resultado["concluido"]:

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    return render_template(
        "onboarding/dashboard.html",
        onboarding=resultado[
            "onboarding"
        ],
        etapas=resultado[
            "etapas"
        ],
        etapa_atual=resultado[
            "etapa_atual"
        ],
        progresso=resultado[
            "progresso"
        ],
        escola=current_user.escola,
    )


@onboarding_bp.route(
    "/dados-escola",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def dados_escola():

    redirecionamento = (
        validar_contexto_onboarding()
    )

    if redirecionamento is not None:
        return redirecionamento

    if not diretor_required_onboarding():

        flash(
            (
                "Apenas o Diretor pode "
                "configurar os dados "
                "institucionais da escola."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    resumo = (
        OnboardingService
        .obter_resumo(
            current_user.escola_id
        )
    )

    if not resumo["sucesso"]:

        flash(
            resumo["mensagem"],
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    etapa_atual = resumo.get(
        "etapa_atual"
    )

    if (
        etapa_atual is not None
        and etapa_atual.codigo
        != "DADOS_ESCOLA"
    ):

        flash(
            (
                "Conclua primeiro a etapa "
                f"'{etapa_atual.nome}'."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    escola = current_user.escola

    resultado_provincias = (
        LocalizacaoService
        .listar_provincias_ativas()
    )

    provincias = (
        resultado_provincias[
            "provincias"
        ]
        if resultado_provincias[
            "sucesso"
        ]
        else []
    )

    municipios = []

    if escola.provincia_id:

        resultado_municipios = (
            LocalizacaoService
            .listar_municipios_provincia(
                escola.provincia_id
            )
        )

        if resultado_municipios[
            "sucesso"
        ]:
            municipios = (
                resultado_municipios[
                    "municipios"
                ]
            )

    if request.method == "POST":

        dados = {
            "nome": request.form.get(
                "nome",
                "",
            ),
            "nome_curto": request.form.get(
                "nome_curto",
                "",
            ),
            "nif": request.form.get(
                "nif",
                "",
            ),
            "email": request.form.get(
                "email",
                "",
            ),
            "telefone": request.form.get(
                "telefone",
                "",
            ),
            "telefone_alternativo": (
                request.form.get(
                    "telefone_alternativo",
                    "",
                )
            ),
            "website": request.form.get(
                "website",
                "",
            ),
            "pais": request.form.get(
                "pais",
                "Angola",
            ),
            "provincia_id": (
                request.form.get(
                    "provincia_id",
                    "",
                )
            ),
            "municipio_id": (
                request.form.get(
                    "municipio_id",
                    "",
                )
            ),
            "endereco": request.form.get(
                "endereco",
                "",
            ),
            "slogan": request.form.get(
                "slogan",
                "",
            ),
            "cor_primaria": (
                request.form.get(
                    "cor_primaria",
                    "",
                )
            ),
            "cor_secundaria": (
                request.form.get(
                    "cor_secundaria",
                    "",
                )
            ),
        }

        resultado = (
            ConfiguracaoEscolaService
            .atualizar_dados_institucionais(
                utilizador=current_user,
                dados=dados,
            )
        )

        if not resultado[
            "sucesso"
        ]:

            flash(
                resultado["mensagem"],
                "danger",
            )

            provincia_id = (
                dados["provincia_id"]
            )

            try:
                provincia_id = int(
                    provincia_id
                )

            except (
                TypeError,
                ValueError,
            ):
                provincia_id = None

            municipios = []

            if provincia_id:

                resultado_municipios = (
                    LocalizacaoService
                    .listar_municipios_provincia(
                        provincia_id
                    )
                )

                if resultado_municipios[
                    "sucesso"
                ]:
                    municipios = (
                        resultado_municipios[
                            "municipios"
                        ]
                    )

            return render_template(
                "onboarding/dados_escola.html",
                escola=escola,
                provincias=provincias,
                municipios=municipios,
                dados=dados,
                progresso=resumo[
                    "progresso"
                ],
            )

        flash(
            (
                "Dados institucionais "
                "configurados com sucesso. "
                f"Progresso: "
                f"{resultado['progresso']}%."
            ),
            "success",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    dados = {
        "nome": escola.nome or "",
        "nome_curto": (
            escola.nome_curto or ""
        ),
        "nif": escola.nif or "",
        "email": escola.email or "",
        "telefone": (
            escola.telefone or ""
        ),
        "telefone_alternativo": (
            escola.telefone_alternativo
            or ""
        ),
        "website": (
            escola.website or ""
        ),
        "pais": (
            escola.pais or "Angola"
        ),
        "provincia_id": (
            escola.provincia_id or ""
        ),
        "municipio_id": (
            escola.municipio_id or ""
        ),
        "endereco": (
            escola.endereco or ""
        ),
        "slogan": (
            escola.slogan or ""
        ),
        "cor_primaria": (
            escola.cor_primaria
            or "#0d6efd"
        ),
        "cor_secundaria": (
            escola.cor_secundaria
            or "#6c757d"
        ),
    }

    return render_template(
        "onboarding/dados_escola.html",
        escola=escola,
        provincias=provincias,
        municipios=municipios,
        dados=dados,
        progresso=resumo[
            "progresso"
        ],
    )


@onboarding_bp.route(
    "/ano-letivo",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def ano_letivo():

    redirecionamento = (
        validar_contexto_onboarding()
    )

    if redirecionamento is not None:
        return redirecionamento

    if not diretor_required_onboarding():

        flash(
            (
                "Apenas o Diretor pode "
                "configurar o ano letivo "
                "durante o onboarding."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    resumo = (
        OnboardingService
        .obter_resumo(
            current_user.escola_id
        )
    )

    if not resumo["sucesso"]:

        flash(
            resumo["mensagem"],
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    if resumo.get(
        "concluido"
    ):

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    etapa_atual = resumo.get(
        "etapa_atual"
    )

    if (
        etapa_atual is not None
        and etapa_atual.codigo
        != "ANO_LETIVO"
    ):

        flash(
            (
                "Conclua primeiro a etapa "
                f"'{etapa_atual.nome}'."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    dados = {
        "data_inicio": "",
        "data_fim": "",
        "tipo_calendario": (
            "trimestral"
        ),
    }

    if request.method == "POST":

        dados = {
            "data_inicio": (
                request.form.get(
                    "data_inicio",
                    "",
                )
            ),
            "data_fim": (
                request.form.get(
                    "data_fim",
                    "",
                )
            ),
            "tipo_calendario": (
                request.form.get(
                    "tipo_calendario",
                    "trimestral",
                )
            ),
        }

        resultado = (
            AnoLetivoService.criar(
                escola=current_user.escola,
                utilizador=current_user,
                data_inicio=dados[
                    "data_inicio"
                ],
                data_fim=dados[
                    "data_fim"
                ],
                tipo_calendario=dados[
                    "tipo_calendario"
                ],
            )
        )

        if not resultado[
            "sucesso"
        ]:

            flash(
                resultado["mensagem"],
                "danger",
            )

            return render_template(
                "onboarding/ano_letivo.html",
                onboarding=resumo.get(
                    "onboarding"
                ),
                etapa_atual=resumo.get(
                    "etapa_atual"
                ),
                progresso=resumo.get(
                    "progresso"
                ),
                escola=current_user.escola,
                dados=dados,
            )

        flash(
            (
                resultado["mensagem"]
                + (
                    (
                        f" Progresso: "
                        f"{resultado['progresso']}%."
                    )
                    if resultado.get(
                        "progresso"
                    )
                    is not None
                    else ""
                )
            ),
            "success",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    return render_template(
        "onboarding/ano_letivo.html",
        onboarding=resumo.get(
            "onboarding"
        ),
        etapa_atual=resumo.get(
            "etapa_atual"
        ),
        progresso=resumo.get(
            "progresso"
        ),
        escola=current_user.escola,
        dados=dados,
    )

@onboarding_bp.route(
    "/servicos",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def servicos():

    redirecionamento = (
        validar_contexto_onboarding()
    )

    if redirecionamento is not None:
        return redirecionamento

    if not diretor_required_onboarding():

        flash(
            (
                "Apenas o Diretor pode "
                "configurar os serviços "
                "durante o onboarding."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    resumo = (
        OnboardingService
        .obter_resumo(
            current_user.escola_id
        )
    )

    if not resumo["sucesso"]:

        flash(
            resumo["mensagem"],
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    if resumo.get(
        "concluido"
    ):

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    etapa_atual = resumo.get(
        "etapa_atual"
    )

    if (
        etapa_atual is not None
        and etapa_atual.codigo
        != "SERVICOS"
    ):

        flash(
            (
                "Conclua primeiro a etapa "
                f"'{etapa_atual.nome}'."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    escola = current_user.escola

    dados = {
        "codigo": "",
        "nome": "",
        "descricao": "",
        "categoria": "propina",
        "tipo_cobranca": "recorrente",
        "periodicidade": "mensal",
        "valor": "",
        "moeda": "AOA",
        "obrigatorio": False,
        "permite_desconto": True,
        "permite_isencao": True,
        "aplica_multa": False,
        "gera_divida": True,
    }

    if request.method == "POST":

        acao = request.form.get(
            "acao",
            "criar",
        )

        # =====================================================
        # CONCLUIR ETAPA
        # =====================================================

        if acao == "concluir":

            resultado = (
                ServicoEscolaService
                .concluir_onboarding(
                    escola=escola,
                    utilizador=current_user,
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
                        "onboarding.dashboard"
                    )
                )

        # =====================================================
        # CRIAR SERVIÇO
        # =====================================================

        elif acao == "criar":

            dados = {
                "codigo": request.form.get(
                    "codigo",
                    "",
                ),
                "nome": request.form.get(
                    "nome",
                    "",
                ),
                "descricao": request.form.get(
                    "descricao",
                    "",
                ),
                "categoria": request.form.get(
                    "categoria",
                    "outro",
                ),
                "tipo_cobranca": request.form.get(
                    "tipo_cobranca",
                    "unica",
                ),
                "periodicidade": request.form.get(
                    "periodicidade",
                    "nenhuma",
                ),
                "valor": request.form.get(
                    "valor",
                    "",
                ),
                "moeda": request.form.get(
                    "moeda",
                    "AOA",
                ),
                "obrigatorio": (
                    request.form.get(
                        "obrigatorio"
                    )
                    == "1"
                ),
                "permite_desconto": (
                    request.form.get(
                        "permite_desconto"
                    )
                    == "1"
                ),
                "permite_isencao": (
                    request.form.get(
                        "permite_isencao"
                    )
                    == "1"
                ),
                "aplica_multa": (
                    request.form.get(
                        "aplica_multa"
                    )
                    == "1"
                ),
                "gera_divida": (
                    request.form.get(
                        "gera_divida"
                    )
                    == "1"
                ),
            }

            resultado = (
                ServicoEscolaService
                .criar(
                    escola=escola,
                    utilizador=current_user,
                    dados=dados,
                    concluir_onboarding=False,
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
                        "onboarding.servicos"
                    )
                )

    servicos_escola = (
        ServicoEscolaService
        .listar(
            escola.id
        )
    )

    total_ativos = sum(
        1
        for servico
        in servicos_escola
        if servico.estado == "ativo"
    )

    return render_template(
        "onboarding/servicos.html",
        escola=escola,
        onboarding=resumo.get(
            "onboarding"
        ),
        etapa_atual=resumo.get(
            "etapa_atual"
        ),
        progresso=resumo.get(
            "progresso"
        ),
        servicos=servicos_escola,
        total_ativos=total_ativos,
        dados=dados,
    )

@onboarding_bp.route(
    "/funcionarios",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def funcionarios():

    redirecionamento = (
        validar_contexto_onboarding()
    )

    if redirecionamento is not None:
        return redirecionamento

    if not diretor_required_onboarding():

        flash(
            (
                "Apenas o Diretor pode "
                "cadastrar funcionários "
                "durante o onboarding."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    resumo = (
        OnboardingService
        .obter_resumo(
            current_user.escola_id
        )
    )

    if not resumo["sucesso"]:

        flash(
            resumo["mensagem"],
            "danger",
        )

        return redirect(
            url_for(
                "onboarding.bloqueado"
            )
        )

    if resumo.get(
        "concluido"
    ):

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    etapa_atual = resumo.get(
        "etapa_atual"
    )

    if (
        etapa_atual is not None
        and etapa_atual.codigo
        != "FUNCIONARIOS"
    ):

        flash(
            (
                "Conclua primeiro a etapa "
                f"'{etapa_atual.nome}'."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    escola = current_user.escola

    # =========================================================
    # GARANTIR ESTRUTURA ORGANIZACIONAL
    # =========================================================

    departamentos = (
        FuncionarioService
        .listar_departamentos(
            escola.id
        )
    )

    if not departamentos:

        resultado_estrutura = (
            EstruturaOrganizacionalService
            .criar_catalogo_inicial(
                escola=escola,
                utilizador=current_user,
            )
        )

        if not resultado_estrutura[
            "sucesso"
        ]:

            flash(
                resultado_estrutura[
                    "mensagem"
                ],
                "danger",
            )

            return redirect(
                url_for(
                    "onboarding.dashboard"
                )
            )

        departamentos = (
            FuncionarioService
            .listar_departamentos(
                escola.id
            )
        )

    # =========================================================
    # PROVÍNCIAS
    # =========================================================

    resultado_provincias = (
        LocalizacaoService
        .listar_provincias_ativas()
    )

    provincias = (
        resultado_provincias[
            "provincias"
        ]
        if resultado_provincias[
            "sucesso"
        ]
        else []
    )

    # =========================================================
    # PERFIS
    # =========================================================

    perfis = (
        FuncionarioService
        .listar_perfis_escola(
            escola.id
        )
    )

    # =========================================================
    # DADOS PADRÃO
    # =========================================================

    dados_funcionario = {
        "nome": "",
        "sobrenome": "",
        "tipo_documento": "BI",
        "numero_documento": "",
        "nif": "",
        "numero_seguranca_social": "",
        "data_nascimento": "",
        "sexo": "",
        "estado_civil": "",
        "nacionalidade": "Angolana",
        "naturalidade": "",
        "email": "",
        "telefone": "",
        "telefone_alternativo": "",
        "contacto_emergencia_nome": "",
        "contacto_emergencia_parentesco": "",
        "contacto_emergencia_telefone": "",
        "pais": "Angola",
        "provincia_id": "",
        "municipio_id": "",
        "endereco": "",
        "categoria_profissional": "",
        "especialidade": "",
        "habilitacao_academica": "",
        "instituicao_formacao": "",
        "ano_conclusao_formacao": "",
        "observacoes": "",
    }

    dados_vinculo = {
        "departamento_id": "",
        "cargo_id": "",
        "funcao_id": "",
        "tipo_vinculo": "contrato",
        "numero_contrato": "",
        "data_admissao": "",
        "data_inicio": "",
        "data_fim": "",
        "periodo_experimental_ate": "",
        "regime_trabalho": "tempo_integral",
        "carga_horaria_semanal": "",
        "salario_base": "",
        "moeda": "AOA",
        "observacoes_vinculo": "",
    }

    criar_acesso = False
    perfil_id = ""

    municipios = []
    cargos = []
    funcoes = []

    credenciais = None

    # =========================================================
    # POST
    # =========================================================

    if request.method == "POST":

        acao = request.form.get(
            "acao",
            "criar",
        )

        # =====================================================
        # CONCLUIR ONBOARDING
        # =====================================================

        if acao == "concluir":

            resultado = (
                FuncionarioService
                .concluir_onboarding(
                    escola=escola,
                    utilizador=current_user,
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

            if resultado[
                "sucesso"
            ]:

                return redirect(
                    url_for(
                        "main.dashboard"
                    )
                )

        # =====================================================
        # CRIAR FUNCIONÁRIO
        # =====================================================

        elif acao == "criar":

            dados_funcionario = {
                "nome": request.form.get(
                    "nome",
                    "",
                ),
                "sobrenome": request.form.get(
                    "sobrenome",
                    "",
                ),
                "tipo_documento": request.form.get(
                    "tipo_documento",
                    "",
                ),
                "numero_documento": request.form.get(
                    "numero_documento",
                    "",
                ),
                "nif": request.form.get(
                    "nif",
                    "",
                ),
                "numero_seguranca_social": request.form.get(
                    "numero_seguranca_social",
                    "",
                ),
                "data_nascimento": request.form.get(
                    "data_nascimento",
                    "",
                ),
                "sexo": request.form.get(
                    "sexo",
                    "",
                ),
                "estado_civil": request.form.get(
                    "estado_civil",
                    "",
                ),
                "nacionalidade": request.form.get(
                    "nacionalidade",
                    "Angolana",
                ),
                "naturalidade": request.form.get(
                    "naturalidade",
                    "",
                ),
                "email": request.form.get(
                    "email",
                    "",
                ),
                "telefone": request.form.get(
                    "telefone",
                    "",
                ),
                "telefone_alternativo": request.form.get(
                    "telefone_alternativo",
                    "",
                ),
                "contacto_emergencia_nome": request.form.get(
                    "contacto_emergencia_nome",
                    "",
                ),
                "contacto_emergencia_parentesco": request.form.get(
                    "contacto_emergencia_parentesco",
                    "",
                ),
                "contacto_emergencia_telefone": request.form.get(
                    "contacto_emergencia_telefone",
                    "",
                ),
                "pais": request.form.get(
                    "pais",
                    "Angola",
                ),
                "provincia_id": request.form.get(
                    "provincia_id",
                    "",
                ),
                "municipio_id": request.form.get(
                    "municipio_id",
                    "",
                ),
                "endereco": request.form.get(
                    "endereco",
                    "",
                ),
                "categoria_profissional": request.form.get(
                    "categoria_profissional",
                    "",
                ),
                "especialidade": request.form.get(
                    "especialidade",
                    "",
                ),
                "habilitacao_academica": request.form.get(
                    "habilitacao_academica",
                    "",
                ),
                "instituicao_formacao": request.form.get(
                    "instituicao_formacao",
                    "",
                ),
                "ano_conclusao_formacao": request.form.get(
                    "ano_conclusao_formacao",
                    "",
                ),
                "observacoes": request.form.get(
                    "observacoes",
                    "",
                ),
            }

            dados_vinculo = {
                "departamento_id": request.form.get(
                    "departamento_id",
                    "",
                ),
                "cargo_id": request.form.get(
                    "cargo_id",
                    "",
                ),
                "funcao_id": request.form.get(
                    "funcao_id",
                    "",
                ),
                "tipo_vinculo": request.form.get(
                    "tipo_vinculo",
                    "contrato",
                ),
                "numero_contrato": request.form.get(
                    "numero_contrato",
                    "",
                ),
                "data_admissao": request.form.get(
                    "data_admissao",
                    "",
                ),
                "data_inicio": request.form.get(
                    "data_inicio",
                    "",
                ),
                "data_fim": request.form.get(
                    "data_fim",
                    "",
                ),
                "periodo_experimental_ate": request.form.get(
                    "periodo_experimental_ate",
                    "",
                ),
                "regime_trabalho": request.form.get(
                    "regime_trabalho",
                    "",
                ),
                "carga_horaria_semanal": request.form.get(
                    "carga_horaria_semanal",
                    "",
                ),
                "salario_base": request.form.get(
                    "salario_base",
                    "",
                ),
                "moeda": request.form.get(
                    "moeda",
                    "AOA",
                ),
                "observacoes_vinculo": request.form.get(
                    "observacoes_vinculo",
                    "",
                ),
            }

            criar_acesso = (
                request.form.get(
                    "criar_acesso"
                )
                == "1"
            )

            perfil_id = request.form.get(
                "perfil_id",
                "",
            )

            resultado = (
                FuncionarioService
                .criar(
                    escola=escola,
                    utilizador=current_user,
                    dados_funcionario=(
                        dados_funcionario
                    ),
                    dados_vinculo=(
                        dados_vinculo
                    ),
                    criar_acesso=(
                        criar_acesso
                    ),
                    perfil_id=(
                        perfil_id
                    ),
                )
            )

            if not resultado[
                "sucesso"
            ]:

                flash(
                    resultado[
                        "mensagem"
                    ],
                    "danger",
                )

            else:

                flash(
                    resultado[
                        "mensagem"
                    ],
                    "success",
                )

                if resultado.get(
                    "criou_acesso"
                ):

                    funcionario_criado = (
                        resultado[
                            "funcionario"
                        ]
                    )

                    utilizador_criado = (
                        resultado.get(
                            "utilizador"
                        )
                    )

                    vinculo_criado = (
                        resultado.get(
                            "vinculo"
                        )
                    )

                    credenciais = {
                        "funcionario_id": (
                            funcionario_criado.id
                        ),
                        "codigo_funcionario": (
                            funcionario_criado.codigo
                        ),
                        "nome": (
                            funcionario_criado.nome_completo
                        ),
                        "username": (
                            resultado[
                                "username"
                            ]
                        ),
                        "password": (
                            resultado[
                                "password_provisoria"
                            ]
                        ),
                        "email": (
                            funcionario_criado.email
                            or ""
                        ),
                        "telefone": (
                            funcionario_criado.telefone
                            or ""
                        ),
                        "perfil": (
                            utilizador_criado.perfil.nome
                            if (
                                utilizador_criado
                                and utilizador_criado.perfil
                            )
                            else ""
                        ),
                        "departamento": (
                            vinculo_criado.departamento.nome
                            if (
                                vinculo_criado
                                and vinculo_criado.departamento
                            )
                            else ""
                        ),
                        "cargo": (
                            vinculo_criado.cargo.nome
                            if (
                                vinculo_criado
                                and vinculo_criado.cargo
                            )
                            else ""
                        ),
                        "funcao": (
                            vinculo_criado.funcao.nome
                            if (
                                vinculo_criado
                                and vinculo_criado.funcao
                            )
                            else ""
                        ),
                    }

                    session[
                        "credenciais_funcionario"
                    ] = credenciais

                    # Limpa o formulário depois
                    # de uma criação bem-sucedida.
                    dados_funcionario = {
                        chave: ""
                        for chave
                        in dados_funcionario
                    }

                    dados_funcionario[
                        "tipo_documento"
                    ] = "BI"

                    dados_funcionario[
                        "nacionalidade"
                    ] = "Angolana"

                    dados_funcionario[
                        "pais"
                    ] = "Angola"

                    dados_vinculo = {
                        "departamento_id": "",
                        "cargo_id": "",
                        "funcao_id": "",
                        "tipo_vinculo": "contrato",
                        "numero_contrato": "",
                        "data_admissao": "",
                        "data_inicio": "",
                        "data_fim": "",
                        "periodo_experimental_ate": "",
                        "regime_trabalho": "tempo_integral",
                        "carga_horaria_semanal": "",
                        "salario_base": "",
                        "moeda": "AOA",
                        "observacoes_vinculo": "",
                    }

                    criar_acesso = False
                    perfil_id = ""

                else:

                    return redirect(
                        url_for(
                            "onboarding.funcionarios"
                        )
                    )

    # =========================================================
    # MUNICÍPIOS
    # =========================================================

    provincia_id_atual = (
        dados_funcionario.get(
            "provincia_id"
        )
    )

    try:

        provincia_id_atual = int(
            provincia_id_atual
        )

    except (
        TypeError,
        ValueError,
    ):

        provincia_id_atual = None

    if provincia_id_atual:

        resultado_municipios = (
            LocalizacaoService
            .listar_municipios_provincia(
                provincia_id_atual
            )
        )

        if resultado_municipios[
            "sucesso"
        ]:

            municipios = (
                resultado_municipios[
                    "municipios"
                ]
            )

    # =========================================================
    # CARGOS/FUNÇÕES APÓS ERRO NO POST
    # =========================================================

    departamento_id_atual = (
        dados_vinculo.get(
            "departamento_id"
        )
    )

    try:

        departamento_id_atual = int(
            departamento_id_atual
        )

    except (
        TypeError,
        ValueError,
    ):

        departamento_id_atual = None

    if departamento_id_atual:

        cargos = (
            FuncionarioService
            .listar_cargos(
                escola.id,
                departamento_id=(
                    departamento_id_atual
                ),
            )
        )

        funcoes = (
            FuncionarioService
            .listar_funcoes(
                escola.id,
                departamento_id=(
                    departamento_id_atual
                ),
            )
        )

    # =========================================================
    # FUNCIONÁRIOS
    # =========================================================

    funcionarios_escola = (
        FuncionarioService
        .listar(
            escola.id
        )
    )

    total_ativos = sum(
        1
        for funcionario
        in funcionarios_escola
        if funcionario.estado
        == "ativo"
    )

    return render_template(
        "onboarding/funcionarios.html",
        escola=escola,
        onboarding=resumo.get(
            "onboarding"
        ),
        etapa_atual=resumo.get(
            "etapa_atual"
        ),
        progresso=resumo.get(
            "progresso"
        ),
        funcionarios=(
            funcionarios_escola
        ),
        total_ativos=(
            total_ativos
        ),
        provincias=(
            provincias
        ),
        municipios=(
            municipios
        ),
        departamentos=(
            departamentos
        ),
        cargos=(
            cargos
        ),
        funcoes=(
            funcoes
        ),
        perfis=(
            perfis
        ),
        dados_funcionario=(
            dados_funcionario
        ),
        dados_vinculo=(
            dados_vinculo
        ),
        criar_acesso=(
            criar_acesso
        ),
        perfil_id=(
            perfil_id
        ),
        credenciais=(
            credenciais
        ),
    )


# =============================================================
# CREDENCIAIS DO FUNCIONÁRIO
# =============================================================

@onboarding_bp.route(
    "/funcionarios/credenciais",
    methods=[
        "GET",
    ],
)
@login_required
def credenciais_funcionario():

    if (
        current_user.e_superadmin
        or not current_user.escola_id
    ):

        flash(
            (
                "Esta ficha de credenciais "
                "está disponível apenas para "
                "utilizadores escolares."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    credenciais = session.get(
        "credenciais_funcionario"
    )

    if not credenciais:

        flash(
            (
                "Não existem credenciais "
                "provisórias disponíveis "
                "para impressão."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "onboarding.funcionarios"
            )
        )

    return render_template(
        "onboarding/credenciais_funcionario.html",
        escola=current_user.escola,
        credenciais=credenciais,
    )


@onboarding_bp.route(
    "/funcionarios/credenciais/fechar",
    methods=[
        "POST",
    ],
)
@login_required
def fechar_credenciais_funcionario():

    session.pop(
        "credenciais_funcionario",
        None,
    )

    return redirect(
        url_for(
            "onboarding.funcionarios"
        )
    )


@onboarding_bp.route(
    "/api/estrutura/cargos"
)
@login_required
def api_cargos_departamento():

    if (
        current_user.e_superadmin
        or not current_user.escola_id
    ):

        return jsonify(
            {
                "sucesso": False,
                "dados": [],
            }
        ), 403

    departamento_id = request.args.get(
        "departamento_id",
        type=int,
    )

    if not departamento_id:

        return jsonify(
            {
                "sucesso": True,
                "dados": [],
            }
        )

    departamento = db.session.get(
        Departamento,
        departamento_id,
    )

    if (
        departamento is None
        or departamento.escola_id
        != current_user.escola_id
        or departamento.estado
        != "ativo"
    ):

        return jsonify(
            {
                "sucesso": False,
                "dados": [],
                "mensagem": (
                    "Departamento inválido."
                ),
            }
        ), 400

    cargos = (
        FuncionarioService
        .listar_cargos(
            current_user.escola_id,
            departamento_id=(
                departamento_id
            ),
        )
    )

    return jsonify(
        {
            "sucesso": True,
            "dados": [
                {
                    "id": cargo.id,
                    "codigo": cargo.codigo,
                    "nome": cargo.nome,
                }
                for cargo in cargos
            ],
        }
    )


@onboarding_bp.route(
    "/api/estrutura/funcoes"
)
@login_required
def api_funcoes_departamento():

    if (
        current_user.e_superadmin
        or not current_user.escola_id
    ):

        return jsonify(
            {
                "sucesso": False,
                "dados": [],
            }
        ), 403

    departamento_id = request.args.get(
        "departamento_id",
        type=int,
    )

    if not departamento_id:

        return jsonify(
            {
                "sucesso": True,
                "dados": [],
            }
        )

    departamento = db.session.get(
        Departamento,
        departamento_id,
    )

    if (
        departamento is None
        or departamento.escola_id
        != current_user.escola_id
        or departamento.estado
        != "ativo"
    ):

        return jsonify(
            {
                "sucesso": False,
                "dados": [],
                "mensagem": (
                    "Departamento inválido."
                ),
            }
        ), 400

    funcoes = (
        FuncionarioService
        .listar_funcoes(
            current_user.escola_id,
            departamento_id=(
                departamento_id
            ),
        )
    )

    return jsonify(
        {
            "sucesso": True,
            "dados": [
                {
                    "id": funcao.id,
                    "codigo": funcao.codigo,
                    "nome": funcao.nome,
                }
                for funcao in funcoes
            ],
        }
    )

@onboarding_bp.route(
    "/api/estrutura/perfil-sugerido"
)
@login_required
def api_perfil_sugerido():

    if (
        current_user.e_superadmin
        or not current_user.escola_id
    ):

        return jsonify(
            {
                "sucesso": False,
                "mensagem": (
                    "A sugestão de perfil está disponível "
                    "apenas para utilizadores escolares."
                ),
                "dados": None,
            }
        ), 403

    cargo_id = request.args.get(
        "cargo_id",
        type=int,
    )

    funcao_id = request.args.get(
        "funcao_id",
        type=int,
    )

    resultado = (
        FuncionarioService
        .sugerir_perfil_acesso(
            escola_id=current_user.escola_id,
            cargo_id=cargo_id,
            funcao_id=funcao_id,
        )
    )

    perfil = resultado.get(
        "perfil"
    )

    return jsonify(
        {
            "sucesso": True,
            "dados": {
                "perfil_id": (
                    perfil.id
                    if perfil is not None
                    else None
                ),
                "perfil_codigo": resultado.get(
                    "perfil_codigo"
                ),
                "perfil_nome": resultado.get(
                    "perfil_nome"
                ),
                "origem": resultado.get(
                    "origem"
                ),
            },
        }
    )


@onboarding_bp.route(
    "/bloqueado"
)
@login_required
def bloqueado():

    resultado = (
        AcessoEscolarService
        .avaliar(
            current_user
        )
    )

    if resultado["permitido"]:

        if current_user.e_superadmin:

            return redirect(
                url_for(
                    "plataforma.dashboard"
                )
            )

        return redirect(
            url_for(
                "main.dashboard"
            )
        )

    if (
        resultado["destino"]
        == (
            AcessoEscolarService
            .DESTINO_ALTERAR_PASSWORD
        )
    ):

        return redirect(
            url_for(
                "auth.alterar_password"
            )
        )

    if (
        resultado["destino"]
        == (
            AcessoEscolarService
            .DESTINO_ONBOARDING
        )
    ):

        return redirect(
            url_for(
                "onboarding.dashboard"
            )
        )

    return render_template(
        "onboarding/bloqueado.html",
        resultado=resultado,
        escola=getattr(
            current_user,
            "escola",
            None,
        ),
    )