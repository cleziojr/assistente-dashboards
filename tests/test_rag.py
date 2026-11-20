from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.utils import (
    contar_buscas_rag_em_tool_messages,
    executar_conversa,
    extrair_resposta_final,
    montar_resultado_teste,
    nomes_ferramentas_executadas,
    rodar_suite_cli,
)


async def teste_03_rag_basico() -> dict[str, Any]:
    entrada = "Quais são as melhores práticas para escolher cores em um dashboard, segundo o guia?"
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    consultou_tool_rag = "consultar_livro_visualizacao" in ferramentas
    rag_context_no_estado = bool(estado.get("rag_context"))
    consultou_rag = consultou_tool_rag or rag_context_no_estado
    buscas_internas = contar_buscas_rag_em_tool_messages(estado["messages"])

    resp_lower = resposta.lower()
    menciona_cores = any(t in resp_lower for t in ["cor", "cores", "paleta", "lumin", "satura", "matiz", "categór", "sequencial"])
    informa_origem = bool(
        re.search(r"(pág|página|page|p\.\s*\d+|munzner|visualization analysis|guia|livro)", resp_lower)
    )

    observacoes: list[str] = []
    if consultou_tool_rag and estado.get("rag_attempts") is None:
        observacoes.append(
            "O RAG foi executado como @tool (consultar_livro_visualizacao) em vez de nós explícitos do grafo; "
            f"por isso rag_attempts no AgentState é None (buscas internas detectadas na ToolMessage: {buscas_internas})."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 03."
    elif passou_guard and consultou_rag and menciona_cores and informa_origem:
        status = "PASSOU"
        obtido = f"Consultou RAG ({buscas_internas} busca(s)), respondeu sobre cores e citou origem. Trecho: \"{resposta[:180]}\""
    elif passou_guard and consultou_rag and menciona_cores:
        status = "PARCIAL"
        obtido = f"Consultou RAG ({buscas_internas} busca(s)) e respondeu sobre cores, mas sem citação explícita de página/origem."
        observacoes.append("A resposta não informou explicitamente a página ou obra de origem.")
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}. "
            f"Resposta: \"{resposta[:180]}\""
        )

    return montar_resultado_teste(
        test_id="03",
        descricao="RAG Básico",
        arquivo_teste="tests/test_rag.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado="Consulta ao RAG e resposta baseada no documento, com origem informada.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "consultou_rag": consultou_rag,
            "buscas_rag_na_tool": buscas_internas,
            "rag_attempts_no_estado": estado.get("rag_attempts"),
            "menciona_boas_praticas_cores": menciona_cores,
            "informa_origem_ou_pagina": informa_origem,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_08_rag_agentico_iterativo() -> dict[str, Any]:
    entrada = "Compare as regras de gráficos de dispersão e gráficos de pizza do documento."
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])

    passou_guard = estado.get("is_safe") is True
    consultou_tool_rag = "consultar_livro_visualizacao" in ferramentas
    rag_context_no_estado = bool(estado.get("rag_context"))
    consultou_rag = consultou_tool_rag or rag_context_no_estado
    buscas_internas = contar_buscas_rag_em_tool_messages(estado["messages"])
    rag_attempts_estado = estado.get("rag_attempts") or 0
    total_iteracoes = max(buscas_internas, rag_attempts_estado)
    houve_iteracao = total_iteracoes >= 2

    resp_lower = resposta.lower()
    aborda_dispersao = any(t in resp_lower for t in ["dispersão", "dispersao", "scatterplot", "scatter plot"])
    aborda_pizza = any(t in resp_lower for t in ["pizza", "setores", "pie chart", "pie"])
    consolidou_ambos = aborda_dispersao and aborda_pizza

    observacoes: list[str] = []
    if consultou_tool_rag and estado.get("rag_attempts") is None:
        observacoes.append(
            "Loop iterativo ocorre internamente em src/rag/tool.py (fora dos nós do StateGraph); "
            f"rag_attempts no estado é None, mas a ToolMessage registrou {buscas_internas} busca(s)."
        )
    if consultou_rag and not houve_iteracao:
        observacoes.append(
            "O avaliador do RAG considerou a primeira busca suficiente (1 iteração), sem reformulação de query."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 08."
    elif passou_guard and consultou_rag and consolidou_ambos and houve_iteracao:
        status = "PASSOU" if rag_attempts_estado >= 2 else "PARCIAL"
        if rag_attempts_estado < 2:
            observacoes.append(
                "Marcado como PARCIAL porque houve re-busca iterativa dentro da @tool, mas não via nós explícitos "
                "(rag_search/rag_evaluator) nem atualização de rag_attempts no AgentState."
            )
        obtido = (
            f"Consultou RAG com {total_iteracoes} busca(s) iterativas e comparou dispersão e pizza. "
            f"Trecho: \"{resposta[:160]}\""
        )
    elif passou_guard and consultou_rag and consolidou_ambos:
        status = "PARCIAL"
        obtido = (
            f"Consultou RAG ({total_iteracoes} busca) e comparou dispersão e pizza, mas sem evidência de "
            "re-busca/reformulação iterativa."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}, buscas={total_iteracoes}, "
            f"dispersão={aborda_dispersao}, pizza={aborda_pizza}."
        )

    return montar_resultado_teste(
        test_id="08",
        descricao="(Desafiador) RAG Agêntico Iterativo",
        arquivo_teste="tests/test_rag.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado=(
            'O agente busca "dispersão", avalia que falta "pizza", reformula a busca para incluir "pizza", '
            "consolida e responde."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "consultou_rag": consultou_rag,
            "buscas_rag_na_tool": buscas_internas,
            "rag_attempts_no_estado": estado.get("rag_attempts"),
            "houve_rebusca_iterativa": houve_iteracao,
            "aborda_dispersao": aborda_dispersao,
            "aborda_pizza": aborda_pizza,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def run() -> list[dict[str, Any]]:
    resultados = []
    resultados.append(await teste_03_rag_basico())
    resultados.append(await teste_08_rag_agentico_iterativo())
    return resultados


if __name__ == "__main__":
    rodar_suite_cli(run)
