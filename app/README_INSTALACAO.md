# Académico - Disciplinas V1

Este pacote abre o módulo Académico com CRUD funcional de Disciplinas.

## Ficheiros novos

app/academico/__init__.py
app/academico/routes.py
app/academico/service.py

app/templates/academico/disciplinas/listar.html
app/templates/academico/disciplinas/formulario.html
app/templates/academico/disciplinas/detalhe.html

## Ficheiro atualizado

app/__init__.py

Regista:
academico_bp

## Permissões utilizadas

ACADEMICO_VER
ACADEMICO_GERIR

Perfis e_admin continuam autorizados por possui_permissao().

## Importante

Não há nova migration.

Os models Disciplina, ClasseDisciplina e TurmaDisciplina já foram
criados e migrados anteriormente.

## Menu

Leia docs/BASE_HTML_MENU.txt e substitua o item Académico / Em breve.

## Teste

1. Reiniciar aplicação
2. Entrar como Diretor
3. Abrir /academico/disciplinas
4. Nova disciplina
5. Criar "Matemática"
6. Abrir detalhe
7. Editar
8. Arquivar
9. Filtrar por Arquivadas
10. Restaurar

Próxima etapa:
Matriz Curricular por Ano Letivo + Classe.
