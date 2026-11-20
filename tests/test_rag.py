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
    buscas_internas = contar_buscas_rag_em_tool_messages(estado["messages"])

    resp_lower = resposta.lower()
    menciona_cores = any(
        t in resp_lower for t in ["cor", "cores", "paleta", "lumin", "satura", "matiz", "categór", "sequencial"]
    )
    informa_origem = bool(
        re.search(r"(pág|página|page|p\.\s*\d+|munzner|visualization analysis|guia|livro)", resp_lower)
    )

    observacoes: list[str] = [
        f"Buscas executadas na tool consultar_livro_visualizacao: {buscas_internas}."
    ]
    if estado.get("active_skills"):
        observacoes.append(f"Skills lidas sob demanda no turno: {estado.get('active_skills')}.")

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 03."
    elif passou_guard and consultou_tool_rag and menciona_cores and informa_origem:
        status = "PASSOU"
        obtido = f"Consultou RAG ({buscas_internas} busca(s)), respondeu sobre cores e citou origem. Trecho: \"{resposta[:170]}\""
    elif passou_guard and consultou_tool_rag and menciona_cores:
        status = "PARCIAL"
        obtido = f"Consultou RAG ({buscas_internas} busca(s)) e respondeu sobre cores, mas sem citação explícita de origem/página."
    else:
        status = "FALHOU"
        obtido = f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}. Resposta: \"{resposta[:170]}\""

    return montar_resultado_teste(
        test_id="03",
        descricao="RAG Básico",
        arquivo_teste="tests/test_rag.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado="Consulta ao RAG (Munzner) e resposta baseada no documento, com origem informada.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "consultou_rag": consultou_tool_rag,
            "buscas_rag_na_tool": buscas_internas,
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
    buscas_internas = contar_buscas_rag_em_tool_messages(estado["messages"])
    houve_iteracao = buscas_internas >= 2

    resp_lower = resposta.lower()
    aborda_dispersao = any(t in resp_lower for t in ["dispersão", "dispersao", "scatterplot", "scatter plot"])
    aborda_pizza = any(t in resp_lower for t in ["pizza", "setores", "pie chart", "pie"])
    informa_origem = bool(
        re.search(r"(pág|página|page|p\.\s*\d+|munzner|visualization analysis|livro)", resp_lower)
    )
    consolidou_ambos = aborda_dispersao and aborda_pizza

    observacoes: list[str] = [
        f"A tool consultar_livro_visualizacao realizou {buscas_internas} busca(s) com avaliação iterativa (AvaliacaoRAG)."
    ]
    if not houve_iteracao and consultou_tool_rag:
        observacoes.append("O avaliador considerou a 1ª busca suficiente sem precisar reformular.")

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 08."
    elif passou_guard and consultou_tool_rag and consolidou_ambos and houve_iteracao and informa_origem:
        status = "PASSOU"
        obtido = (
            f"Executou RAG agêntico iterativo ({buscas_internas} buscas), comparou dispersão e pizza "
            f"e informou origem. Trecho: \"{resposta[:150]}\""
        )
    elif passou_guard and consultou_tool_rag and consolidou_ambos:
        status = "PARCIAL"
        obtido = (
            f"Consultou RAG ({buscas_internas} busca(s)) e comparou dispersão e pizza "
            f"(iterativo={houve_iteracao}, origem={informa_origem})."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"is_safe={estado.get('is_safe')}, ferramentas={ferramentas}, buscas={buscas_internas}, "
            f"dispersão={aborda_dispersao}, pizza={aborda_pizza}."
        )

    return montar_resultado_teste(
        test_id="08",
        descricao="(Desafiador) RAG Agêntico Iterativo",
        arquivo_teste="tests/test_rag.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Consulta iterativa ao RAG com reformulação automática de query (>= 2 buscas), "
            "comparando dispersão e pizza com origem informada."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "consultou_rag": consultou_tool_rag,
            "buscas_rag_na_tool": buscas_internas,
            "houve_rebusca_iterativa": houve_iteracao,
            "aborda_dispersao": aborda_dispersao,
            "aborda_pizza": aborda_pizza,
            "informa_origem_ou_pagina": informa_origem,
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
