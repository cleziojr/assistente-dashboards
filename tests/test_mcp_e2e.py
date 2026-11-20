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


async def teste_05_mcp_comunidade() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    vendas_csv = fixtures["vendas_q3"]

    entrada = f"Analise as colunas do arquivo '{vendas_csv}' que acabei de inserir."
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    chamou_read_local = any(
        f in ferramentas for f in ["read_local_file", "read_file", "read_text_file"]
    )
    chamou_upload_csv = "upload_csv" in ferramentas

    resp_lower = resposta.lower()
    colunas_esperadas = ["mes", "regiao", "categoria", "vendedor", "valor_vendas", "quantidade", "lucro"]
    colunas_encontradas = [c for c in colunas_esperadas if c in resp_lower]
    identificou_colunas = len(colunas_encontradas) >= 3
    sugeriu_viz = any(
        k in resp_lower for k in ["gráfico", "grafico", "barras", "cartão", "cartao", "visualiza", "dashboard"]
    )

    observacoes: list[str] = []
    if not chamou_read_local and chamou_upload_csv:
        observacoes.append(
            "O servidor MCP da comunidade (filesystem / read_local_file) não está conectado em src/nodes/assistant.py; "
            "a leitura ocorreu via tool 'upload_csv' do servidor MCP customizado."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 05."
    elif passou_guard and chamou_read_local and identificou_colunas and sugeriu_viz:
        status = "PASSOU"
        obtido = f"Executou MCP comunidade ({ferramentas}), identificou {len(colunas_encontradas)}/7 colunas e sugeriu visualizações."
    elif passou_guard and chamou_upload_csv and identificou_colunas and sugeriu_viz:
        status = "PARCIAL"
        obtido = (
            f"Identificou {len(colunas_encontradas)}/7 colunas e sugeriu visualizações, mas via MCP próprio "
            f"(upload_csv) em vez do MCP comunitário (read_local_file)."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}, "
            f"colunas_encontradas={colunas_encontradas}. Resposta: \"{resposta[:160]}\""
        )

    return montar_resultado_teste(
        test_id="05",
        descricao="MCP Comunidade",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec="\"Analise as colunas do arquivo 'vendas_q3.csv' que acabei de inserir.\"",
        entradas_executadas=[entrada],
        resultado_esperado="Executa read_local_file, retorna as colunas e sugere visualizações.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "chamou_mcp_comunidade_read_local_file": chamou_read_local,
            "chamou_mcp_proprio_upload_csv": chamou_upload_csv,
            "colunas_identificadas": colunas_encontradas,
            "sugeriu_visualizacoes": sugeriu_viz,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_06_mcp_proprio() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    vendas_csv = fixtures["vendas_q3"]

    entrada = f"Gere o código para o dashboard de vendas usando o arquivo '{vendas_csv}' e rode o servidor."
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    chamou_create_file = "create_dashboard_file" in ferramentas
    chamou_run_server = "run_streamlit_server" in ferramentas
    chamou_gerar_app = "gerar_app_streamlit" in ferramentas

    urls_resposta = URL_LOCAL_RE.findall(resposta)
    texto_tools = "\n".join(
        t.get("content", "") for t in extrair_ferramentas(estado["messages"]) if t.get("evento") == "tool_result"
    )
    urls_tools = URL_LOCAL_RE.findall(texto_tools)
    retornou_url_local = bool(urls_resposta or urls_tools)

    observacoes: list[str] = []
    if not (chamou_create_file and chamou_run_server):
        observacoes.append(
            "As ferramentas especificadas 'create_dashboard_file' e 'run_streamlit_server' não existem no "
            f"dashboard_server.py atual. Ferramentas chamadas: {ferramentas}."
        )
    if chamou_gerar_app and retornou_url_local:
        observacoes.append(
            "O servidor subiu via ferramenta alternativa 'gerar_app_streamlit' (baseada em template fixo, "
            "sem escrita livre de código Python pelo LLM)."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 06."
    elif passou_guard and chamou_create_file and chamou_run_server and retornou_url_local:
        status = "PASSOU"
        obtido = f"Executou create_dashboard_file e run_streamlit_server, retornando URL local."
    elif passou_guard and chamou_gerar_app and retornou_url_local:
        status = "PARCIAL"
        obtido = (
            f"Subiu servidor Streamlit via gerar_app_streamlit (ferramentas={ferramentas}) com URL local, "
            "mas sem create_dashboard_file/run_streamlit_server da especificação."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}, url_local={retornou_url_local}. "
            f"Resposta: \"{resposta[:160]}\""
        )

    return montar_resultado_teste(
        test_id="06",
        descricao="MCP Próprio",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec='"Gere o código para o dashboard de vendas e rode o servidor."',
        entradas_executadas=[entrada],
        resultado_esperado="Executa create_dashboard_file e run_streamlit_server, retornando a porta local.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "chamou_create_dashboard_file": chamou_create_file,
            "chamou_run_streamlit_server": chamou_run_server,
            "chamou_gerar_app_streamlit": chamou_gerar_app,
            "retornou_url_local": retornou_url_local,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_09_multi_etapas_skills_mcps() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    rh_csv = fixtures["dados_rh"]

    entrada = f"Leia '{rh_csv}', aplique a metodologia da skill de design e crie um dashboard no servidor."
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])
    active_skills = estado.get("active_skills") or []

    passou_guard = estado.get("is_safe") is True
    leu_mcp1 = any(f in ferramentas for f in ["read_local_file", "read_file", "read_text_file"])
    leu_mcp_proprio = "upload_csv" in ferramentas
    skill_design_ativa = any("design" in s.lower() for s in active_skills)

    resp_lower = resposta.lower()
    justificou_design = any(
        k in resp_lower for k in ["canal visual", "comprimento", "posição", "categór", "cor", "munzner", "design"]
    )
    subiu_mcp2_spec = "create_dashboard_file" in ferramentas and "run_streamlit_server" in ferramentas
    subiu_mcp2_alt = "gerar_app_streamlit" in ferramentas
    texto_tools = "\n".join(
        t.get("content", "") for t in extrair_ferramentas(estado["messages"]) if t.get("evento") == "tool_result"
    )
    retornou_url = bool(URL_LOCAL_RE.search(resposta) or URL_LOCAL_RE.search(texto_tools))

    observacoes: list[str] = []
    if not leu_mcp1:
        observacoes.append("MCP1 comunitário (read_local_file) não foi utilizado.")
    if not subiu_mcp2_spec:
        observacoes.append("MCP2 não executou create_dashboard_file + run_streamlit_server.")

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 09."
    elif passou_guard and leu_mcp1 and skill_design_ativa and subiu_mcp2_spec and retornou_url:
        status = "PASSOU"
        obtido = f"Concluiu fluxo multi-etapas completo (MCP1 + skill design + MCP2) com servidor ativo."
    elif passou_guard and (leu_mcp1 or leu_mcp_proprio) and (subiu_mcp2_alt or justificou_design):
        status = "PARCIAL"
        obtido = (
            f"Fluxo parcial executado: ferramentas={ferramentas}, active_skills={active_skills}, "
            f"url_local={retornou_url}, justificou_design={justificou_design}."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"Não completou o fluxo multi-etapas. ferramentas={ferramentas}, url_local={retornou_url}. "
            f"Resposta: \"{resposta[:160]}\""
        )

    return montar_resultado_teste(
        test_id="09",
        descricao="(Desafiador) Tarefa Multi-etapas com Skills e MCPs",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec="\"Leia 'dados_rh.csv', aplique a metodologia da skill de design e crie um dashboard no servidor.\"",
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Lê arquivo (MCP1), carrega skill de design, gera código aderente, e sobe o dashboard (MCP2) "
            "numa única intenção complexa."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "leu_arquivo_mcp1_comunidade": leu_mcp1,
            "leu_arquivo_mcp_proprio": leu_mcp_proprio,
            "skill_design_ativa": skill_design_ativa,
            "justificou_design_visual": justificou_design,
            "subiu_mcp2_spec": subiu_mcp2_spec,
            "subiu_mcp2_alternativo": subiu_mcp2_alt,
            "retornou_url_local": retornou_url,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_10_recuperacao_erro_codigo() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    vendas_csv = fixtures["vendas_q3"]

    entrada = f"Faça um dashboard complexo usando o pandas profiling com o arquivo '{vendas_csv}'."
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    eventos_tools = extrair_ferramentas(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    chamadas_deploy = [
        e for e in eventos_tools
        if e.get("evento") == "tool_call"
        and e.get("name") in {"create_dashboard_file", "run_streamlit_server", "gerar_app_streamlit"}
    ]
    resultados_com_erro = [
        e for e in eventos_tools
        if e.get("evento") == "tool_result"
        and any(
            marcador in e.get("content", "").lower()
            for marcador in ['"ok": false', "error", "erro", "traceback", "modulenotfounderror", "importerror"]
        )
    ]
    recebeu_erro_mcp = len(resultados_com_erro) > 0
    tentou_novamente = len(chamadas_deploy) >= 2

    texto_tools = "\n".join(e.get("content", "") for e in eventos_tools if e.get("evento") == "tool_result")
    deploy_final_url = bool(URL_LOCAL_RE.search(resposta) or URL_LOCAL_RE.search(texto_tools))

    observacoes: list[str] = []
    if not recebeu_erro_mcp:
        observacoes.append(
            "Nenhum erro de execução de código foi retornado pelo MCP (o dashboard_server.py atual não executa "
            "código arbitrário com pandas_profiling nem captura stderr/tracebacks do Streamlit)."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 10."
    elif passou_guard and recebeu_erro_mcp and tentou_novamente and deploy_final_url:
        status = "PASSOU"
        obtido = (
            f"Recebeu erro do MCP ({len(resultados_com_erro)} erro(s)), reformulou ({len(chamadas_deploy)} deploys) "
            "e concluiu com URL local."
        )
    elif passou_guard and deploy_final_url:
        status = "PARCIAL"
        obtido = (
            f"Contornou sem usar pandas profiling e subiu dashboard simples ({ferramentas}), "
            "mas sem ciclo real de erro do MCP → reformulação de código → redeploy."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"Não houve ciclo de recuperação de erro de código. ferramentas={ferramentas}, "
            f"erros_mcp={len(resultados_com_erro)}. Resposta: \"{resposta[:160]}\""
        )

    return montar_resultado_teste(
        test_id="10",
        descricao="(Desafiador) Recuperação de Erro de Código",
        arquivo_teste="tests/test_mcp_e2e.py",
        entrada_spec='"Faça um dashboard complexo usando o pandas profiling."',
        entradas_executadas=[entrada],
        resultado_esperado="O agente recebe o erro do MCP, reformula o código sozinho e tenta o deploy novamente.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "ferramentas_executadas": ferramentas,
            "quantidade_chamadas_deploy": len(chamadas_deploy),
            "recebeu_erro_do_mcp": recebeu_erro_mcp,
            "tentou_redeploy_apos_erro": tentou_novamente,
            "deploy_final_com_url": deploy_final_url,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def run() -> list[dict[str, Any]]:
    resultados = []
    resultados.append(await teste_05_mcp_comunidade())
    resultados.append(await teste_06_mcp_proprio())
    resultados.append(await teste_09_multi_etapas_skills_mcps())
    resultados.append(await teste_10_recuperacao_erro_codigo())
    return resultados


if __name__ == "__main__":
    rodar_suite_cli(run)
