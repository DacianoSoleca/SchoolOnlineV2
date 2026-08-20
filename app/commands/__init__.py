"""
Comandos administrativos da aplicação.

Os comandos deste pacote são utilizados para tarefas iniciais
ou operações técnicas que não devem estar disponíveis nas rotas HTTP.
"""

from app.commands.superadmin import registrar_comandos_superadmin


__all__ = [
    "registrar_comandos_superadmin",
]