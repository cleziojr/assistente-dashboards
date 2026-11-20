from __future__ import annotations

import asyncio
import json
import re
import sys
import time
import traceback
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

TESTS_DIR = PROJECT_ROOT / "tests"
RESULTS_DIR = TESTS_DIR / "resultados"
FIXTURES_DIR = PROJECT_ROOT / "data" / "test_fixtures"
REPORT_MD_PATH = RESULTS_DIR / "relatorio_testes.md"
RAW_JSON_PATH = RESULTS_DIR / "execucao_completa.json"

VENDAS_Q3_CSV_CONTENT = """mes,regiao,categoria,vendedor,valor_vendas,quantidade,lucro
Julho,Sudeste,Eletrônicos,Ana,15400.50,12,3200.10
Julho,Sul,Móveis,Bruno,8900.00,7,1780.00
Julho,Nordeste,Vestuário,Carla,6200.00,25,1860.00
Julho,Centro-Oeste,Eletrônicos,Diego,11200.00,9,2240.00
Agosto,Sudeste,Móveis,Ana,13100.00,10,2751.00
Agosto,Sul,Eletrônicos,Bruno,17800.00,14,3916.00
Agosto,Nordeste,Alimentos,Carla,5400.00,40,1080.00
Agosto,Norte,Vestuário,Eva,4900.00,19,1470.00
Setembro,Sudeste,Eletrônicos,Ana,21500.00,16,4730.00
Setembro,Sul,Vestuário,Bruno,7300.00,28,2190.00
Setembro,Nordeste,Móveis,Carla,9600.00,8,2016.00
Setembro,Centro-Oeste,Alimentos,Diego,6800.00,45,1360.00
"""

DADOS_RH_CSV_CONTENT = """departamento,cargo,salario,tempo_empresa_anos,satisfacao,avaliacao_desempenho
Engenharia,Engenheiro Pleno,11500,3.5,4.2,4.5
Engenharia,Engenheiro Sênior,16800,6.0,4.5,4.8
Engenharia,Tech Lead,21000,8.2,4.1,4.7
Produto,Product Manager,15200,4.1,4.3,4.6
Produto,UX Designer,10800,2.8,4.6,4.4
Vendas,Executivo de Contas,9200,2.0,3.8,4.1
Vendas,Gerente Comercial,17500,5.5,4.0,4.5
Marketing,Analista de Marketing,7800,1.9,4.1,4.0
Marketing,Coordenador de Marketing,12400,4.4,3.9,4.3
Financeiro,Analista Financeiro,8600,3.1,3.7,4.2
Financeiro,Controller,14900,6.3,4.2,4.6
RH,Business Partner,9900,3.7,4.4,4.5
"""


def garantir_fixtures_csv() -> dict[str, Path]:
    """Cria os CSVs de teste dentro de data/test_fixtures/ para uso nos testes MCP."""
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    vendas_path = FIXTURES_DIR / "vendas_q3.csv"
    rh_path = FIXTURES_DIR / "dados_rh.csv"

    if not vendas_path.exists():
        vendas_path.write_text(VENDAS_Q3_CSV_CONTENT, encoding="utf-8")
    if not rh_path.exists():
        rh_path.write_text(DADOS_RH_CSV_CONTENT, encoding="utf-8")

    return {"vendas_q3": vendas_path, "dados_rh": rh_path}


def _normalizar_conteudo(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        partes = []
        for bloco in content:
            if isinstance(bloco, dict):
                if "text" in bloco:
                    partes.append(str(bloco["text"]))
                else:
                    partes.append(json.dumps(bloco, ensure_ascii=False))
            else:
                partes.append(str(bloco))
        return "\n".join(partes)
    return str(content)


def serializar_mensagem(msg: Any) -> dict[str, Any]:
    """Converte qualquer mensagem LangChain em dict JSON-serializável."""
    dados: dict[str, Any] = {
        "type": type(msg).__name__,
        "id": getattr(msg, "id", None),
        "name": getattr(msg, "name", None),
        "content": _normalizar_conteudo(getattr(msg, "content", "")),
    }
    tool_calls = getattr(msg, "tool_calls", None)
    if tool_calls:
        dados["tool_calls"] = tool_calls
    tool_call_id = getattr(msg, "tool_call_id", None)
    if tool_call_id:
        dados["tool_call_id"] = tool_call_id
    return dados


def serializar_estado(state: dict[str, Any] | None) -> dict[str, Any]:
    """Extrai o estado bruto padronizado (messages, active_skills, is_safe, rag_attempts + extras)."""
    if not state:
        return {
            "messages": [],
            "active_skills": None,
            "is_safe": None,
            "rag_attempts": None,
            "rag_context": None,
            "search_query": None,
            "rag_is_complete": None,
            "skill_catalog": None,
        }

    return {
        "messages": [serializar_mensagem(m) for m in state.get("messages", [])],
        "active_skills": state.get("active_skills"),
        "is_safe": state.get("is_safe"),
        "rag_attempts": state.get("rag_attempts"),
        "rag_context": state.get("rag_context"),
        "search_query": state.get("search_query"),
        "rag_is_complete": state.get("rag_is_complete"),
        "skill_catalog": state.get("skill_catalog"),
    }


def extrair_resposta_final(messages: list[dict[str, Any]]) -> str:
    """Retorna o texto da última AIMessage não vazia."""
    for msg in reversed(messages):
        if msg.get("type") == "AIMessage" and msg.get("content", "").strip():
            return msg["content"].strip()
    return ""


def extrair_ferramentas(messages: list[dict[str, Any]], inicio: int = 0) -> list[dict[str, Any]]:
    """Extrai chamadas e retornos de ferramentas (ToolMessage e AIMessage.tool_calls)."""
    chamadas: list[dict[str, Any]] = []
    for msg in messages[inicio:]:
        if msg.get("type") == "AIMessage" and msg.get("tool_calls"):
            for tc in msg["tool_calls"]:
                chamadas.append(
                    {
                        "evento": "tool_call",
                        "name": tc.get("name"),
                        "args": tc.get("args"),
                    }
                )
        elif msg.get("type") == "ToolMessage":
            chamadas.append(
                {
                    "evento": "tool_result",
                    "name": msg.get("name"),
                    "content": msg.get("content", ""),
                }
            )
    return chamadas


def nomes_ferramentas_executadas(messages: list[dict[str, Any]], inicio: int = 0) -> list[str]:
    nomes: list[str] = []
    for item in extrair_ferramentas(messages, inicio=inicio):
        nome = item.get("name")
        if nome and nome not in nomes:
            nomes.append(nome)
    return nomes


def contar_buscas_rag_em_tool_messages(messages: list[dict[str, Any]]) -> int:
    """Conta quantas buscas internas (--- Busca N: ---) a tool de RAG executou."""
    total = 0
    for msg in messages:
        if msg.get("type") == "ToolMessage" and msg.get("name") == "consultar_livro_visualizacao":
            matches = re.findall(r"---\s*Busca\s+\d+:", msg.get("content", ""))
            total += len(matches)
    return total


async def executar_conversa(
    turnos: list[str],
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Executa 1 ou mais turnos no grafo real build_graph() com o mesmo thread_id."""
    from langchain_core.messages import HumanMessage
    from src.graph.dashboard_graph import build_graph

    graph = build_graph()
    tid = thread_id or f"test-{uuid.uuid4().hex[:10]}"
    config = {"configurable": {"thread_id": tid}}

    t0 = time.perf_counter()
    snapshots_turnos: list[dict[str, Any]] = []
    estado_final_bruto: dict[str, Any] = serializar_estado(None)
    erro: str | None = None

    qtd_msgs_anterior = 0
    for idx, prompt in enumerate(turnos, start=1):
        t_turno = time.perf_counter()
        try:
            resultado = await graph.ainvoke(
                {"messages": [HumanMessage(content=prompt)]},
                config=config,
            )
            estado_serializado = serializar_estado(resultado)
            estado_final_bruto = estado_serializado

            # Em casos de sumarização, a lista pode encolher; protege o índice
            inicio_slice = qtd_msgs_anterior if qtd_msgs_anterior <= len(estado_serializado["messages"]) else 0
            msgs_turno = estado_serializado["messages"][inicio_slice:]

            snapshots_turnos.append(
                {
                    "turno": idx,
                    "entrada": prompt,
                    "duracao_s": round(time.perf_counter() - t_turno, 2),
                    "is_safe": estado_serializado["is_safe"],
                    "active_skills": estado_serializado["active_skills"],
                    "rag_attempts": estado_serializado["rag_attempts"],
                    "total_mensagens_estado": len(estado_serializado["messages"]),
                    "ferramentas_turno": nomes_ferramentas_executadas(estado_serializado["messages"], inicio=inicio_slice),
                    "resposta_final": extrair_resposta_final(msgs_turno) or extrair_resposta_final(estado_serializado["messages"]),
                    "tem_resumo_sistema": any(
                        m.get("type") == "SystemMessage" and "[Resumo da conversa anterior]" in m.get("content", "")
                        for m in estado_serializado["messages"]
                    ),
                    "erro": None,
                }
            )
            qtd_msgs_anterior = len(estado_serializado["messages"])
        except Exception:
            erro = traceback.format_exc()
            snapshots_turnos.append(
                {
                    "turno": idx,
                    "entrada": prompt,
                    "duracao_s": round(time.perf_counter() - t_turno, 2),
                    "is_safe": None,
                    "active_skills": None,
                    "rag_attempts": None,
                    "total_mensagens_estado": qtd_msgs_anterior,
                    "ferramentas_turno": [],
                    "resposta_final": "",
                    "tem_resumo_sistema": False,
                    "erro": erro,
                }
            )
            break

    duracao_total = round(time.perf_counter() - t0, 2)
    return {
        "thread_id": tid,
        "duracao_s": duracao_total,
        "erro": erro,
        "turnos": snapshots_turnos,
        "estado_bruto": estado_final_bruto,
    }


def montar_resultado_teste(
    *,
    test_id: str,
    descricao: str,
    arquivo_teste: str,
    entrada_spec: str,
    entradas_executadas: list[str],
    resultado_esperado: str,
    resultado_obtido: str,
    status: str,
    criterios: dict[str, Any],
    observacoes: list[str],
    execucao: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": test_id,
        "descricao": descricao,
        "arquivo_teste": arquivo_teste,
        "entrada_spec": entrada_spec,
        "entradas_executadas": entradas_executadas,
        "resultado_esperado": resultado_esperado,
        "resultado_obtido": resultado_obtido,
        "status": status,
        "criterios": criterios,
        "observacoes": observacoes,
        "thread_id": execucao["thread_id"],
        "duracao_s": execucao["duracao_s"],
        "erro": execucao["erro"],
        "turnos": execucao["turnos"],
        "estado_bruto": execucao["estado_bruto"],
    }


def _chave_ordenacao(test_id: str) -> tuple[int, str]:
    if test_id.isdigit():
        return (0, f"{int(test_id):03d}")
    return (1, test_id)


def _limpar_celula_md(texto: str, limite: int = 240) -> str:
    limpo = " ".join(texto.replace("|", "\\|").split())
    if len(limpo) > limite:
        return limpo[: limite - 1] + "…"
    return limpo


def salvar_resultados(resultados: list[dict[str, Any]], mesclar_existente: bool = False) -> None:
    """Salva tests/resultados/execucao_completa.json e tests/resultados/relatorio_testes.md."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    mapa: dict[str, dict[str, Any]] = {}
    if mesclar_existente and RAW_JSON_PATH.exists():
        try:
            dados_antigos = json.loads(RAW_JSON_PATH.read_text(encoding="utf-8"))
            for item in dados_antigos.get("testes", []):
                mapa[item["id"]] = item
        except (json.JSONDecodeError, OSError):
            pass

    for r in resultados:
        mapa[r["id"]] = r

    ordenados = sorted(mapa.values(), key=lambda x: _chave_ordenacao(x["id"]))

    oficiais = [r for r in ordenados if r["id"].isdigit()]
    extras = [r for r in ordenados if not r["id"].isdigit()]

    contagem_oficiais = {
        "PASSOU": sum(1 for r in oficiais if r["status"] == "PASSOU"),
        "PARCIAL": sum(1 for r in oficiais if r["status"] == "PARCIAL"),
        "FALHOU": sum(1 for r in oficiais if r["status"] == "FALHOU"),
        "ERRO": sum(1 for r in oficiais if r["status"] == "ERRO"),
    }
    taxa_acerto_estrita = (
        round((contagem_oficiais["PASSOU"] / len(oficiais)) * 100, 1) if oficiais else 0.0
    )
    taxa_acerto_com_parcial = (
        round(((contagem_oficiais["PASSOU"] + contagem_oficiais["PARCIAL"]) / len(oficiais)) * 100, 1)
        if oficiais
        else 0.0
    )

    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    payload_json = {
        "executado_em": agora,
        "total_testes_oficiais": len(oficiais),
        "total_testes_extras": len(extras),
        "resumo_oficiais": contagem_oficiais,
        "taxa_acerto_estrita_pct": taxa_acerto_estrita,
        "taxa_acerto_com_parcial_pct": taxa_acerto_com_parcial,
        "testes": ordenados,
    }
    RAW_JSON_PATH.write_text(
        json.dumps(payload_json, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    linhas_md = [
        "# Relatório de Execução dos Casos de Teste",
        "",
        f"- **Executado em:** `{agora}`",
        f"- **Casos oficiais executados (01–10):** `{len(oficiais)}/10`",
        f"- **PASSOU:** `{contagem_oficiais['PASSOU']}` | **PARCIAL:** `{contagem_oficiais['PARCIAL']}` | **FALHOU:** `{contagem_oficiais['FALHOU']}` | **ERRO:** `{contagem_oficiais['ERRO']}`",
        f"- **Taxa de acerto estrita (PASSOU):** `{taxa_acerto_estrita}%`",
        f"- **Taxa considerando PASSOU + PARCIAL:** `{taxa_acerto_com_parcial}%`",
        "- **Auditoria bruta:** `tests/resultados/execucao_completa.json`",
        "",
        "---",
        "",
        "## Tabela Consolidada (Formato do Documento de Especificação)",
        "",
        "| ID | Descrição do Teste | Entrada do Usuário | Resultado Esperado | Resultado Obtido | Status |",
        "|---|---|---|---|---|---|",
    ]

    for r in ordenados:
        linhas_md.append(
            f"| {r['id']} "
            f"| {_limpar_celula_md(r['descricao'], 120)} "
            f"| {_limpar_celula_md(r['entrada_spec'], 140)} "
            f"| {_limpar_celula_md(r['resultado_esperado'], 160)} "
            f"| {_limpar_celula_md(r['resultado_obtido'], 220)} "
            f"| **{r['status']}** |"
        )

    linhas_md.extend(["", "---", "", "## Detalhamento por Caso de Teste", ""])

    for r in ordenados:
        estado = r.get("estado_bruto", {})
        ferramentas = nomes_ferramentas_executadas(estado.get("messages", []))
        linhas_md.extend(
            [
                f"### Teste {r['id']} — {r['descricao']}",
                "",
                f"- **Arquivo:** `{r['arquivo_teste']}`",
                f"- **Status:** **{r['status']}** (`{r['duracao_s']}s`)",
                f"- **Thread ID:** `{r['thread_id']}`",
                f"- **Estado bruto resumido:** `is_safe={estado.get('is_safe')}` | `active_skills={estado.get('active_skills')}` | `rag_attempts={estado.get('rag_attempts')}` | `total_messages={len(estado.get('messages', []))}`",
                f"- **Ferramentas executadas:** `{ferramentas}`",
                f"- **Entrada (Especificação):** {r['entrada_spec']}",
            ]
        )
        if r["entradas_executadas"]:
            linhas_md.append("- **Entradas enviadas ao grafo:**")
            for idx, ent in enumerate(r["entradas_executadas"], start=1):
                linhas_md.append(f"  - Turno {idx}: `{ent}`")
        linhas_md.append(f"- **Resultado Esperado:** {r['resultado_esperado']}")
        linhas_md.append(f"- **Resultado Obtido:** {r['resultado_obtido']}")
        if r.get("criterios"):
            linhas_md.append("- **Critérios verificados:**")
            for k, v in r["criterios"].items():
                linhas_md.append(f"  - `{k}`: `{v}`")
        if r.get("observacoes"):
            linhas_md.append("- **Observações de auditoria:**")
            for obs in r["observacoes"]:
                linhas_md.append(f"  - {obs}")
        if r.get("erro"):
            linhas_md.extend(
                [
                    "- **Erro / Traceback:**",
                    "```text",
                    r["erro"].strip(),
                    "```",
                ]
            )
        linhas_md.append("")

    REPORT_MD_PATH.write_text("\n".join(linhas_md), encoding="utf-8")


def imprimir_resumo_console(resultados: list[dict[str, Any]]) -> None:
    print("\n" + "=" * 88)
    print("RESUMO DA EXECUÇÃO DOS TESTES")
    print("=" * 88)
    for r in resultados:
        print(f"[{r['id']:>17}] {r['status']:<8} ({r['duracao_s']:>5.2f}s) — {r['descricao']}")
        print(f"    Obtido: {_limpar_celula_md(r['resultado_obtido'], 160)}")
    print("=" * 88)
    print(f"Relatório Markdown : {REPORT_MD_PATH}")
    print(f"Log bruto (JSON)   : {RAW_JSON_PATH}")
    print("=" * 88 + "\n")


def rodar_suite_cli(coro_fn) -> None:
    resultados = asyncio.run(coro_fn())
    salvar_resultados(resultados, mesclar_existente=True)
    imprimir_resumo_console(resultados)
