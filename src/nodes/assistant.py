import re
from contextlib import AsyncExitStack

from langchain.agents import create_agent
from langchain_core.messages import SystemMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from src.llm import llm
from src.mcp.config import MCP_CONFIG
from src.prompts.assistant import SYSTEM_PROMPT
from src.rag.tool import consultar_livro_visualizacao
from src.schemas import AgentState

# Exposição somente-leitura para o servidor MCP da comunidade (evita alteração de skills/dados)
FERRAMENTAS_FILESYSTEM_PERMITIDAS = {
    "read_file",
    "read_text_file",
    "list_directory",
    "search_files",
    "get_file_info",
    "directory_tree",
}


def _detectar_skills_lidas(mensagens: list) -> list[str]:
    """Identifica quais skills (pastas em src/skills/) foram efetivamente lidas sob demanda no turno."""
    lidas: list[str] = []
    for msg in mensagens:
        tool_calls = getattr(msg, "tool_calls", None) or []
        for tc in tool_calls:
            if tc.get("name") in {"read_file", "read_text_file", "read_multiple_files"}:
                args_str = str(tc.get("args", "")).replace("\\", "/")
                for nome_skill in re.findall(r"skills/([^/'\"\s]+)/SKILL\.md", args_str):
                    if nome_skill not in lidas:
                        lidas.append(nome_skill)
    return lidas


async def assistente_node(state: AgentState, **kwargs) -> dict:
    client = MultiServerMCPClient(MCP_CONFIG)

    async with AsyncExitStack() as stack:
        ferramentas_mcp = []
        for nome_servidor in MCP_CONFIG:
            sessao = await stack.enter_async_context(client.session(nome_servidor))
            tools_servidor = await load_mcp_tools(sessao)
            if nome_servidor == "filesystem":
                tools_servidor = [
                    t for t in tools_servidor if t.name in FERRAMENTAS_FILESYSTEM_PERMITIDAS
                ]
            ferramentas_mcp.extend(tools_servidor)

        ferramentas = ferramentas_mcp + [consultar_livro_visualizacao]
        agente = create_agent(llm, ferramentas)
        catalogo_skills = state.get("skill_catalog", "")

        mensagem_sistema = SystemMessage(
            content=SYSTEM_PROMPT.format(skill_catalog=catalogo_skills)
        )
        mensagens_com_sistema = [mensagem_sistema] + list(state["messages"])
        resultado = await agente.ainvoke({"messages": mensagens_com_sistema})

        novas_mensagens = resultado["messages"][len(mensagens_com_sistema):]
        skills_carregadas = _detectar_skills_lidas(novas_mensagens)
        return {"messages": novas_mensagens, "active_skills": skills_carregadas}
