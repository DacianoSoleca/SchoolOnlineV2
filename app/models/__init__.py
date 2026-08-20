from app.models.escolas import Escola

from app.models.permissoes import (
    Permissao,
    perfil_permissoes,
)

from app.models.perfis import Perfil
from app.models.utilizadores import Utilizador
from app.models.auditorias import Auditoria

from app.models.planos import Plano
from app.models.recursos_plano import RecursoPlano

from app.models.adesoes_plataforma import (
    AdesaoPlataforma,
)

from app.models.pagamentos_plataforma import (
    PagamentoPlataforma,
)

from app.models.assinaturas_escolas import (
    AssinaturaEscola,
)

from app.models.historico_assinaturas import (
    HistoricoAssinatura,
)

from app.models.licencas_escolas import (
    LicencaEscola,
)

from app.models.historico_licencas import (
    HistoricoLicenca,
)

from app.models.consumos_recursos import (
    ConsumoRecurso,
)

from app.models.movimentos_consumo_recursos import (
    MovimentoConsumoRecurso,
)

from app.models.onboarding import (
    OnboardingEscola,
    OnboardingEtapa,
)

from app.models.servicos_escola import (
    ServicoEscola,
)

from app.models.funcionarios import (
    Funcionario,
)

from app.models.vinculos_funcionarios import (
    VinculoFuncionario,
)

from app.models.departamentos import (
    Departamento,
)

from app.models.cargos import (
    Cargo,
)

from app.models.funcoes import (
    Funcao,
)

from app.models.cobrancas_alunos import (
    CobrancaAluno,
)

from app.models.parcelas_cobrancas import (
    ParcelaCobranca,
)

from app.models.aluno import Aluno
from app.models.aluno_servico import AlunoServico

from app.models.encarregado_educacao import (
    EncarregadoEducacao,
)

from app.models.aluno_encarregado import (
    AlunoEncarregado,
)

# =========================================================
# ACADÉMICO BASE
# =========================================================

from app.models.classes import Classe
from app.models.turmas import Turma
from app.models.matriculas import Matricula

from app.models.anos_letivos import AnoLetivo
from app.models.periodos_letivos import PeriodoLetivo

# =========================================================
# FINANCEIRO ESCOLAR
# =========================================================

from app.models.pagamentos_escolares import (
    PagamentoEscolar,
)

from app.models.alocacoes_pagamentos_escolares import (
    AlocacaoPagamentoEscolar,
)

from app.models.estornos_pagamentos_escolares import (
    EstornoPagamentoEscolar,
)

# =========================================================
# LOCALIZAÇÃO
# =========================================================

from app.models.provincias import Provincia
from app.models.municipios import Municipio

# =========================================================
# NÚCLEO ACADÉMICO
# =========================================================

from app.models.disciplina import (
    Disciplina,
)

from app.models.classe_disciplina import (
    ClasseDisciplina,
)

from app.models.turma_disciplina import (
    TurmaDisciplina,
)

from app.models.subsistema_ensino import (
    SubsistemaEnsino,
)

from app.models.ciclo_ensino import (
    CicloEnsino,
)

from app.models.area_formacao import (
    AreaFormacao,
)

from app.models.curso import (
    Curso,
)

from app.models.oferta_classe import (
    OfertaClasse,
)

from app.models.matriz_curricular import (
    MatrizCurricular,
)

from app.models.matriz_curricular_disciplina import (
    MatrizCurricularDisciplina,
)

from app.models.oferta_turma import (
    OfertaTurma,
)

from app.models.oferta_turma_disciplina import (
    OfertaTurmaDisciplina,
)

from app.models.catalogo_disciplina import (
    CatalogoDisciplina,
)
from app.models.disciplina_catalogo_escola import (
    DisciplinaCatalogoEscola,
)
from app.models.ciclo_classe import CicloClasse
from app.models.salas import Sala
from app.models.turnos_escolares import TurnoEscolar
from app.models.horarios_aulas import HorarioAula
from app.models.tipos_avaliacoes import TipoAvaliacao
from app.models.avaliacoes import Avaliacao
from app.models.notas_alunos import NotaAluno
from app.models.fechos_notas_periodos import FechoNotasPeriodo
from app.models.medias_periodos_disciplinas import (
    MediaPeriodoDisciplina,
)
from app.models.aulas_realizadas import AulaRealizada
from app.models.frequencias_alunos import FrequenciaAluno
from app.models.justificativas_faltas import JustificativaFalta
from app.models.historicos_chamadas import HistoricoChamada
from app.models.resultados_recursos import ResultadoRecurso
from app.models.encerramentos_academicos import (
    EncerramentoAcademico,
)
from app.models.politica_financeira_escola import (
    PoliticaFinanceiraEscola,
)
from app.models.multa_propina import (
    MultaPropina,
)
from app.models.notificacao_financeira import (
    NotificacaoFinanceira,
)

# =========================================================
# COMUNICAÇÃO V32
# =========================================================

from app.models.mensagem import (
    Mensagem,
)



from app.models.mensagem_anexo import (
    MensagemAnexo,
)
from app.models.mensagem_reacao import (
    MensagemReacao,
)


from app.models.mensagem_grupo import MensagemGrupo
from app.models.mensagem_grupo_membro import MensagemGrupoMembro
from app.models.mensagem_grupo_item import MensagemGrupoItem
from app.models.mensagem_grupo_leitura import MensagemGrupoLeitura
from app.models.mensagem_grupo_anexo import MensagemGrupoAnexo
from app.models.mensagem_grupo_reacao import MensagemGrupoReacao
from app.models.mural_publicacao import MuralPublicacao
from app.models.mural_comentario import MuralComentario
from app.models.mural_reacao import MuralReacao
from app.models.mural_anexo import MuralAnexo

__all__ = [
    # Plataforma
    "Escola",
    "Perfil",
    "Permissao",
    "perfil_permissoes",
    "Utilizador",
    "Auditoria",

    "Plano",
    "RecursoPlano",

    "AdesaoPlataforma",
    "PagamentoPlataforma",
    "AssinaturaEscola",
    "HistoricoAssinatura",

    "LicencaEscola",
    "HistoricoLicenca",

    "ConsumoRecurso",
    "MovimentoConsumoRecurso",

    "OnboardingEscola",
    "OnboardingEtapa",

    # Localização
    "Provincia",
    "Municipio",

    # Estrutura escolar
    "AnoLetivo",
    "PeriodoLetivo",

    "ServicoEscola",

    "Funcionario",
    "VinculoFuncionario",
    "Departamento",
    "Cargo",
    "Funcao",

    # Alunos
    "Aluno",
    "AlunoServico",
    "EncarregadoEducacao",
    "AlunoEncarregado",

    # Académico existente
    "Classe",
    "Turma",
    "Matricula",

    # Financeiro escolar
    "CobrancaAluno",
    "ParcelaCobranca",
    "PagamentoEscolar",
    "AlocacaoPagamentoEscolar",
    "EstornoPagamentoEscolar",
    "PoliticaFinanceiraEscola",
    "MultaPropina",
    "NotificacaoFinanceira",

    # Núcleo académico
    "Disciplina",
    "ClasseDisciplina",
    "TurmaDisciplina",

    "SubsistemaEnsino",
    "CicloEnsino",
    "AreaFormacao",
    "Curso",

    "OfertaClasse",

    "MatrizCurricular",
    "MatrizCurricularDisciplina",

    "OfertaTurma",
    "OfertaTurmaDisciplina",
    "CatalogoDisciplina",
    "DisciplinaCatalogoEscola",
    "CicloClasse",
    "Sala",
    "TurnoEscolar",
    "HorarioAula",
    "TipoAvaliacao",
    "Avaliacao",
    "NotaAluno",
    "FechoNotasPeriodo",
    "MediaPeriodoDisciplina",
    "AulaRealizada",
    "FrequenciaAluno",
    "JustificativaFalta",
    "HistoricoChamada",
    "EncerramentoAcademico",
    "ResultadoRecurso",

    # Comunicação
    "Mensagem",
    "MensagemAnexo",
    "MensagemReacao",
    "MensagemGrupo",
    "MensagemGrupoMembro",
    "MensagemGrupoItem",
    "MensagemGrupoLeitura",
    "MensagemGrupoAnexo",
    "MensagemGrupoReacao",
    "MuralPublicacao",
    "MuralComentario",
    "MuralReacao",
    "MuralAnexo",
]
