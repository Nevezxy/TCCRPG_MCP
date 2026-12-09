"""Documento Tiptap (JSON do manual) → texto em Markdown simples.

O manual é guardado como a árvore do editor. Mandar esse JSON para a IA
gasta o contexto com marcação (`type`, `attrs`, `marks`...) e esconde o
que importa; texto com títulos e listas basta para ela ler as regras.
"""

from __future__ import annotations

from typing import Any


def _texto_inline(no: dict[str, Any]) -> str:
    if no.get("type") == "text":
        return str(no.get("text", ""))
    if no.get("type") == "hardBreak":
        return "\n"
    return "".join(_texto_inline(filho) for filho in no.get("content", []) or [])


def _blocos(no: dict[str, Any], prefixo_lista: str = "") -> list[str]:
    tipo = no.get("type")
    filhos = no.get("content", []) or []
    if tipo == "heading":
        nivel = int((no.get("attrs") or {}).get("level", 1))
        return ["#" * max(1, min(nivel, 6)) + " " + _texto_inline(no)]
    if tipo == "paragraph":
        texto = _texto_inline(no)
        return [prefixo_lista + texto] if texto.strip() else []
    if tipo in ("bulletList", "orderedList"):
        linhas: list[str] = []
        for i, item in enumerate(filhos, start=1):
            marcador = f"{i}. " if tipo == "orderedList" else "- "
            for j, linha in enumerate(_blocos(item)):
                linhas.append((marcador if j == 0 else "  ") + linha)
        return linhas
    if tipo == "table":
        linhas = []
        for linha in filhos:
            celulas = [" ".join(_blocos(celula)).strip() for celula in linha.get("content", []) or []]
            linhas.append("| " + " | ".join(celulas) + " |")
        return linhas
    if tipo == "text":
        return [_texto_inline(no)]
    # doc, listItem, blockquote, secaoManual e nós que o editor ganhar
    # depois: desce nos filhos em vez de perder o texto.
    resultado: list[str] = []
    for filho in filhos:
        resultado.extend(_blocos(filho))
    return resultado


def tiptap_para_texto(documento: Any) -> str:
    if isinstance(documento, str):
        return documento
    if not isinstance(documento, dict):
        return ""
    return "\n\n".join(bloco for bloco in _blocos(documento) if bloco.strip())
