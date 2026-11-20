from pathlib import Path
from src.schemas import AgentState

SKILLS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills"


def carrega_skills_node(state: AgentState) -> dict:
    """Monta o catálogo de skills disponíveis no prompt de sistema para carregamento sob demanda."""
    linhas = []

    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue

        conteudo = skill_md.read_text(encoding="utf-8")
        nome = skill_dir.name
        descricao = ""
        for linha in conteudo.splitlines():
            if linha.startswith("description:"):
                descricao = linha.replace("description:", "").strip()
                break
        linhas.append(f"- {nome}: {descricao} -> {skill_md}")

    available_skills = "\n".join(linhas)
    return {"active_skills": [], "skill_catalog": available_skills}
