"""
Gera o .zip da skill "mestre-do-mundo" para instalar no Claude (Configurações →
Skills) ou anexar a um projeto/GPT/Gem, inclusive para usar SEM o conector.

    python scripts/empacotar_skill.py [-o mestre-do-mundo.zip] [--diretrizes ARQ.md]

`--diretrizes` põe o arquivo como `references/DIRETRIZES.md` dentro do zip.
As diretrizes do projeto não ficam neste repositório (ele é público e elas
moram no backend), por isso entram só no pacote de quem tem o arquivo. Sem
elas a skill funciona do mesmo jeito com o prompt do botão Importar do app,
que já as traz.
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "skills" / "mestre-do-mundo"


def empacotar(saida: Path, diretrizes: Path | None = None) -> list[str]:
    nomes = []
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as zip_:
        for arquivo in sorted(PASTA.rglob("*")):
            if arquivo.is_file() and "__pycache__" not in arquivo.parts:
                # O Claude exige a pasta da skill na raiz do zip.
                nome = f"mestre-do-mundo/{arquivo.relative_to(PASTA).as_posix()}"
                zip_.write(arquivo, nome)
                nomes.append(nome)
        if diretrizes:
            nome = "mestre-do-mundo/references/DIRETRIZES.md"
            zip_.writestr(nome, diretrizes.read_text(encoding="utf-8"))
            nomes.append(nome)
    return nomes


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    args.add_argument("-o", "--saida", type=Path, default=Path("mestre-do-mundo.zip"))
    args.add_argument("--diretrizes", type=Path)
    opcoes = args.parse_args()
    for nome in empacotar(opcoes.saida, opcoes.diretrizes):
        print(nome)
    print(f"-> {opcoes.saida}")


if __name__ == "__main__":
    main()
