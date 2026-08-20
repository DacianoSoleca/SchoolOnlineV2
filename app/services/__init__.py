"""
Camada central de serviços da aplicação.

As rotas recebem os pedidos.
Os serviços concentram regras de negócio,
validações, transações e auditoria.
"""

from app.services.acesso_escolar_service import (
    AcessoEscolarService,
)
from app.services.adesao_service import AdesaoService
from app.services.assinatura_service import AssinaturaService
from app.services.auditoria_service import AuditoriaService
from app.services.auth_service import AuthService
from app.services.consumo_recursos_service import (
    ConsumoRecursosService,
)
from app.services.escola_service import EscolaService
from app.services.financeiro_plataforma_service import (
    FinanceiroPlataformaService,
)
from app.services.licenca_service import LicencaService
from app.services.onboarding_service import OnboardingService
from app.services.pagamento_plataforma_service import (
    PagamentoPlataformaService,
)
from app.services.plano_service import PlanoService
from app.services.plataforma_service import PlataformaService
from app.services.localizacao_service import (
    LocalizacaoService,
)
from app.services.localizacao_sync_service import (
    LocalizacaoSyncService,
)
from app.services.configuracao_escola_service import (
    ConfiguracaoEscolaService,
)
from app.services.academico import AnoLetivoService

from app.services.servico_escola_service import (
    ServicoEscolaService,
)

from app.services.funcionario_service import (
    FuncionarioService,
)

from app.services.estrutura_organizacional_service import (
    EstruturaOrganizacionalService,
)

from app.services.perfil_escolar_service import (
    PerfilEscolarService,
)

from app.services.gestao_funcionarios_service import (
    GestaoFuncionariosService,
)

from app.services.permissoes_funcionarios_service import (
    PermissoesFuncionariosService,
)

from app.services.estrutura_academica_service import (
    EstruturaAcademicaService,
)

from app.services.aluno_service import (
    AlunoService,
)

from app.services.permissoes_alunos_service import (
    PermissoesAlunosService,
)

from app.services.matricula_service import (
    MatriculaService,
)

from app.services.permissoes_matriculas_service import (
    PermissoesMatriculasService,
)

from app.services.motor_financeiro_escolar import (
    MotorFinanceiroEscolar,
)
from app.services.motor_academico import MotorAcademico

from app.services.catalogo_disciplinas import CatalogoDisciplinasService

__all__ = [
    "AcessoEscolarService",
    "AdesaoService",
    "AssinaturaService",
    "AuditoriaService",
    "AuthService",
    "ConsumoRecursosService",
    "EscolaService",
    "FinanceiroPlataformaService",
    "LicencaService",
    "OnboardingService",
    "PagamentoPlataformaService",
    "PlanoService",
    "PlataformaService",
    "LocalizacaoService",
    "LocalizacaoSyncService",
    "ConfiguracaoEscolaService",
    "AnoLetivoService",
    "ServicoEscolaService",
    "FuncionarioService",
    "EstruturaOrganizacionalService",
    "PerfilEscolarService",
    "GestaoFuncionariosService",
    "PermissoesFuncionariosService",
    "EstruturaAcademicaService",
    "AlunoService",
    "PermissoesAlunosService",
    "MatriculaService",
    "PermissoesMatriculasService",
    "MotorFinanceiroEscolar",
    "MotorAcademico",
    "MotorPagamentoEscolar",
    "PermissoesFinanceiroEscolarService",
]
from app.services.motor_pagamento_escolar import (
    MotorPagamentoEscolar,
)
from app.services.permissoes_financeiro_escolar_service import (
    PermissoesFinanceiroEscolarService,
)
