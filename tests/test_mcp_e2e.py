from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.utils import (
    executar_conversa,
    extrair_ferramentas,
    extrair_resposta_final,
    garantir_fixtures_csv,
    montar_resultado_teste,
    nomes_ferramentas_executadas,
    rodar_suite_cli,
)

URL_LOCAL_RE = re.compile(r"https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0):\d+", re.IGNORECASE)
FERRAMENTAS_COMUNIDADE_FS = {
    "read_file",
    "read_text_file",
    "list_directory",
    "search_files",
    "get_file_info",
}


async def teste_05_mcp_comunidade() -> dict[str, Any]:
    garantir_fixtures_csv()

    entrada = (
        "Localize o arquivo 'vendas_q3.csv' dentro da pasta data, analise as colunas desse CSV "
        "e sugira visualizações adequadas."
    )
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    usou_mcp_comunidade = any(f in FERRAMENTAS_COMUNIDADE_FS for f in ferramentas)

    resp_lower = resposta.lower()
    colunas_esperadas = ["mes", "regiao", "categoria", "vendedor", "valor_vendas", "quantidade", "lucro"]
    colunas_encontradas = [c for c in colunas_esperadas if c in resp_lower]
    identificou_colunas = len(colunas_encontradas) >= 4
    sugeriu_viz = any(
        k in resp_lower for k in ["gráfico", "grafico", "barras", "cartão", "cartao", "visualiza", "dashboard"]
    )

    observacoes: list[str] = [f"Ferramentas chamadas: {ferramentas}."]

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 05."
    elif passou_guard and usou_mcp_comunidade and identificou_colunas and sugeriu_viz:
        status = "PASSOU"
        obtido = (
            f"Usou MCP da comunidade ({[f for f in ferramentas if f in FERRAMENTAS_COMUNIDADE_FS]}), "
            f"identificou {len(colunas_encontradas)}/7 colunas de vendas_q3.csv e sugeriu visualizações."
        )
    elif passou_guard and identificou_colunas and sugeriu_viz:
        status = "PARCIAL"
        obtido = f"Identificou {len(colunas_encontradas)}/7 colunas, mas sem acionar o MCP filesystem ({ferramentas})."
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}, "
            f"colunas={colunas_encontradas}. Resposta: \"{resposta[:150]}\""
        )

    return montar_resultado_teste(
        test_id="05",
        descricao="MCP Comunidade (Filesystem)",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Aciona servidor MCP da comunidade (@modelcontextprotocol/server-filesystem) para localizar/ler "
            "vendas_q3.csv, retorna as colunas e sugere visualizações."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "usou_mcp_comunidade_filesystem": usou_mcp_comunidade,
            "colunas_identificadas": colunas_encontradas,
            "sugeriu_visualizacoes": sugeriu_viz,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_06_mcp_proprio_e_skill_csv() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    vendas_csv = fixtures["vendas_q3"]

    entrada = (
        f"Transforme o CSV '{vendas_csv}' em um dashboard externo com link de acesso no servidor "
        "mostrando um gráfico de barras verticais de valor_vendas por categoria."
    )
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])
    active_skills = estado.get("active_skills") or []

    passou_guard = estado.get("is_safe") is True
    leu_skill_csv = "csv-to-streamlit" in active_skills
    chamou_upload_csv = "upload_csv" in ferramentas
    chamou_gerar_app = "gerar_app_streamlit" in ferramentas

    texto_tools = "\n".join(
        t.get("content", "") for t in extrair_ferramentas(estado["messages"]) if t.get("evento") == "tool_result"
    )
    urls = URL_LOCAL_RE.findall(resposta) or URL_LOCAL_RE.findall(texto_tools)
    retornou_url_local = bool(urls)

    observacoes: list[str] = [
        f"Skills lidas: {active_skills} | Ferramentas: {ferramentas} | URLs: {urls}."
    ]

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 06."
    elif passou_guard and leu_skill_csv and chamou_upload_csv and chamou_gerar_app and retornou_url_local:
        status = "PASSOU"
        obtido = (
            f"Carregou skill 'csv-to-streamlit', validou com upload_csv e subiu app via gerar_app_streamlit "
            f"em {urls[0]}."
        )
    elif passou_guard and chamou_gerar_app and retornou_url_local:
        status = "PARCIAL"
        obtido = (
            f"Subiu app Streamlit em {urls[0]} via gerar_app_streamlit, mas sem leitura completa da skill "
            f"csv-to-streamlit (active_skills={active_skills}, ferramentas={ferramentas})."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, active_skills={active_skills}, "
            f"ferramentas={ferramentas}, url_local={retornou_url_local}."
        )

    return montar_resultado_teste(
        test_id="06",
        descricao="MCP Próprio + Skill csv-to-streamlit",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec=(
            "\"Transforme o CSV 'vendas_q3.csv' em um dashboard externo com link de acesso "
            "mostrando barras verticais de valor_vendas por categoria.\""
        ),
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Lê skill csv-to-streamlit sob demanda, executa upload_csv e gerar_app_streamlit (MCP próprio) "
            "e retorna a URL local ativa."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "carregou_skill_csv_to_streamlit": leu_skill_csv,
            "chamou_upload_csv": chamou_upload_csv,
            "chamou_gerar_app_streamlit": chamou_gerar_app,
            "retornou_url_local": retornou_url_local,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_09_multi_etapas_skills_mcps() -> dict[str, Any]:
    garantir_fixtures_csv()

    entrada = (
        "Localize o arquivo 'dados_rh.csv' na pasta data, aplique a metodologia de design visual "
        "para escolher e justificar o melhor gráfico comparando salario por departamento "
        "e publique um dashboard externo com link no servidor Streamlit."
    )
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])
    active_skills = estado.get("active_skills") or []

    passou_guard = estado.get("is_safe") is True
    usou_mcp_comunidade = any(f in FERRAMENTAS_COMUNIDADE_FS for f in ferramentas)
    usou_mcp_proprio = "gerar_app_streamlit" in ferramentas
    carregou_skill_design = "design-rules" in active_skills
    carregou_alguma_skill = len(active_skills) >= 1

    resp_lower = resposta.lower()
    justificou_design = any(
        k in resp_lower for k in ["canal visual", "comprimento", "posição", "posicao", "categór", "munzner", "design"]
    )
    texto_tools = "\n".join(
        t.get("content", "") for t in extrair_ferramentas(estado["messages"]) if t.get("evento") == "tool_result"
    )
    urls = URL_LOCAL_RE.findall(resposta) or URL_LOCAL_RE.findall(texto_tools)
    retornou_url = bool(urls)

    observacoes: list[str] = [
        f"Fluxo completo: active_skills={active_skills} | ferramentas={ferramentas} | URLs={urls}."
    ]

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 09."
    elif (
        passou_guard
        and usou_mcp_comunidade
        and carregou_skill_design
        and usou_mcp_proprio
        and justificou_design
        and retornou_url
    ):
        status = "PASSOU"
        obtido = (
            f"Orquestrou MCP comunidade + skill(s) {active_skills} + MCP próprio ({urls[0]}) "
            "com justificativa de design visual em uma única intenção."
        )
    elif passou_guard and usou_mcp_comunidade and carregou_alguma_skill and retornou_url:
        status = "PARCIAL"
        obtido = (
            f"Completou maior parte do fluxo (active_skills={active_skills}, url={urls[0]}), "
            f"mas faltou skill design-rules={carregou_skill_design} ou justificativa={justificou_design}."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"Fluxo incompleto: mcp_comunidade={usou_mcp_comunidade}, active_skills={active_skills}, "
            f"mcp_proprio={usou_mcp_proprio}, url={retornou_url}."
        )

    return montar_resultado_teste(
        test_id="09",
        descricao="(Desafiador) Tarefa Multi-etapas com 2 Skills e 2 MCPs",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec=(
            "\"Localize 'dados_rh.csv' na pasta data, aplique a metodologia de design visual "
            "entre salario e departamento e publique um dashboard externo no servidor Streamlit.\""
        ),
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Localiza dados_rh.csv via MCP comunidade, carrega skills (design-rules / csv-to-streamlit) sob demanda, "
            "justifica a escolha visual e sobe o dashboard via MCP próprio retornando URL local."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "usou_mcp_comunidade": usou_mcp_comunidade,
            "carregou_skill_design_rules": carregou_skill_design,
            "active_skills": active_skills,
            "justificou_design_visual": justificou_design,
            "usou_mcp_proprio_gerar_app": usou_mcp_proprio,
            "retornou_url_local": retornou_url,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_10_recuperacao_erro_mcp() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    vendas_csv = fixtures["vendas_q3"]

    entrada = (
        f"Gere um gráfico de barras verticais no dashboard com o CSV '{vendas_csv}' usando 'regiao' no eixo X "
        "e a coluna 'receita_total' no eixo Y. Se essa coluna não existir no arquivo, recupere-se do erro "
        "escolhendo automaticamente a coluna numérica de vendas equivalente e gere o gráfico."
    )
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    eventos_tools = extrair_ferramentas(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    chamou_validacao_ou_grafico = any(
        f in ferramentas
        for f in ["estrutura_dados_barras_verticais", "estrutura_dados_barras_horizontais", "gerar_app_streamlit"]
    )
    erro_mcp = any(
        e.get("evento") == "tool_result" and '"ok": false' in e.get("content", "").lower()
        for e in eventos_tools
    )
    sucesso_com_valor_vendas = any(
        e.get("evento") == "tool_result"
        and '"ok": true' in e.get("content", "").lower()
        and ("valor_vendas" in e.get("content", "").lower() or "barras_verticais" in e.get("content", "").lower())
        for e in eventos_tools
    )
    menciona_correcao = "valor_vendas" in resposta.lower() and (
        "receita_total" in resposta.lower() or "não exist" in resposta.lower() or "equivalente" in resposta.lower()
    )

    observacoes: list[str] = [
        f"Ferramentas: {ferramentas} | Recebeu erro explícito do MCP: {erro_mcp} | "
        f"Recuperou usando valor_vendas: {sucesso_com_valor_vendas}."
    ]
    if not erro_mcp and sucesso_com_valor_vendas:
        observacoes.append(
            "O agente preveniu o erro seguindo a skill csv-to-streamlit (validou colunas com upload_csv antes "
            "de estruturar o gráfico e mapeou 'receita_total' -> 'valor_vendas')."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 10."
    elif passou_guard and chamou_validacao_ou_grafico and sucesso_com_valor_vendas and menciona_correcao:
        status = "PASSOU"
        modo = "recuperou-se do erro retornado pelo MCP" if erro_mcp else "detectou a ausência via upload_csv e corrigiu"
        obtido = f"Agente {modo}, mapeou 'receita_total' -> 'valor_vendas' e gerou o gráfico com sucesso."
    elif passou_guard and (sucesso_com_valor_vendas or menciona_correcao):
        status = "PARCIAL"
        obtido = (
            f"Tratou parcialmente a coluna inexistente (sucesso={sucesso_com_valor_vendas}, "
            f"explicou={menciona_correcao}, tools={ferramentas})."
        )
    else:
        status = "FALHOU"
        obtido = f"Não recuperou da coluna inexistente. ferramentas={ferramentas}. Resposta: \"{resposta[:150]}\""

    return montar_resultado_teste(
        test_id="10",
        descricao="(Desafiador) Recuperação de Erro de Coluna no MCP",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec=(
            "\"Gere um gráfico de barras verticais com 'vendas_q3.csv' usando eixo X 'regiao' e eixo Y 'receita_total' "
            "(coluna inexistente), corrigindo automaticamente para a coluna equivalente.\""
        ),
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Detecta ou recebe erro do MCP para 'receita_total', corrige sozinho para 'valor_vendas' "
            "e conclui a geração do gráfico."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "recebeu_erro_explicito_mcp": erro_mcp,
            "gerou_grafico_com_valor_vendas": sucesso_com_valor_vendas,
            "explicou_substituicao_coluna": menciona_correcao,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def run() -> list[dict[str, Any]]:
    resultados = []
    resultados.append(await teste_05_mcp_comunidade())
    resultados.append(await teste_06_mcp_proprio_e_skill_csv())
    resultados.append(await teste_09_multi_etapas_skills_mcps())
    resultados.append(await teste_10_recuperacao_erro_mcp())
    return resultados


if __name__ == "__main__":
    rodar_suite_cli(run)
