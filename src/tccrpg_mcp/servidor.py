"""
Servidor MCP do TCC RPG: deixa uma IA (Claude, Cursor, Gemini CLI...) ler o
Mundo de uma campanha e criar entidades nele, pela chave de integração.

Decisões (ver `docs/PLANO_IA_MUNDO.md`, Etapa 3, no backend):

- **Cada poder é um degrau que a pessoa marca ao conectar.** Ler e criar
  (escopo "mundo"); editar as próprias fichas (`editar_personagem`, escopo
  "fichas"); editar e apagar no Mundo (`editar_mundo`, escopo "edicao"). Sem
  o degrau, a chave recusa a rota no backend, não aqui.
- **Apagar no Mundo nunca é definitivo.** `editar_mundo` manda o que apaga
  para a lixeira da campanha (30 dias), e `restaurar_da_lixeira` traz de
  volta com os mesmos ids. As ferramentas que mudam ou removem algo são as
  únicas marcadas como destrutivas.
- **`importar_no_mundo` simula por padrão.** O fluxo que as instruções pedem
  é: simular → mostrar a prévia → gravar só depois do "sim" do usuário.
- **As regras moram no backend.** Diretrizes, tipos e campos vêm da API
  (`ler_diretrizes`), e a validação é a mesma da tela. Este servidor não
  repete nenhuma regra: um erro de validação volta inteiro para a IA, que
  se corrige com ele.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .cliente import ApiTccrpg, ErroDaApi, ErroDeConfiguracao
from .texto import tiptap_para_texto

INSTRUCOES = """\
Este servidor conecta você ao TCC RPG, um app de campanhas de RPG de mesa.
Use-o para consultar o Mundo de uma campanha (NPCs, locais, organizações,
criaturas, sessões, missões...) e para criar entidades novas nele. Também
cria personagens (fichas de jogador) com `importar_personagem`, no mesmo
esquema: simular, mostrar, confirmar, gravar.

Fluxo para criar:
1. `listar_campanhas` para achar o id da campanha.
2. `ler_guia_de_criacao` e `ler_diretrizes` antes do primeiro lote: o guia
   ensina como criar bem (escala, ameaças, exemplos); as diretrizes dizem as
   seções e os campos de cada tipo. Siga os dois.
3. `ler_arvore_do_mundo` / `buscar_no_mundo` para não duplicar o que existe,
   achar a pasta certa (a árvore lista as pastas com id) e ligar o novo ao
   existente com {"tipo": ..., "id": ...}.
4. `importar_no_mundo` com simular=true (o padrão). Corrija os erros que vierem.
5. Mostre ao usuário o que será criado e peça confirmação.
6. Só então `importar_no_mundo` com simular=false.
7. Releia ao menos um registro gravado e diga o que ficou em aberto.
Nunca grave sem a confirmação do usuário.

Fichas de personagem do próprio usuário: `listar_personagens`,
`ler_personagem` e `editar_personagem` (simular, mostrar o antes → depois,
confirmar, gravar). Editar exige que a conexão tenha a permissão "edição das
suas fichas".

Mudar ou apagar o que já existe no Mundo: `ler_entidade` (traz os campos,
o texto com as seções e as conexões com id), depois `editar_mundo` com
simular=true, mostrar o antes → depois e o que será apagado, confirmar,
gravar. Apagar vai para a lixeira da campanha: `ver_lixeira` e
`restaurar_da_lixeira` desfazem. Exige a permissão "editar e apagar no
Mundo". Nunca apague sem o usuário ter pedido.

Regras e bibliotecas do sistema (para tirar dúvidas e montar fichas): o
manual (`listar_capitulos_do_manual` / `ler_manual`) explica as regras; a
biblioteca de cada sistema (`listar_sistemas`, `buscar_na_biblioteca`,
`ler_da_biblioteca`) tem itens, armas, armaduras, poderes, habilidades e
magias prontos, regras curtas, modificações e grupos de armas. Para pôr na
ficha algo que já está na biblioteca, use {"da_biblioteca": <id>} em
`importar_personagem` / `editar_personagem` em vez de reescrever os campos:
a cópia sai fiel ao catálogo. `ler_personagem` diz quais sistemas a ficha
usa; busque neles primeiro.
"""


# Detalhe de cada tipo importável. Espelha as rotas `<tipo>_detalhe` do
# backend (`Campanha/urls.py`), que são as únicas que a chave lê.
CAMINHO_DO_TIPO = {
    "npc": "npcs",
    "local": "locais",
    "organizacao": "organizacoes",
    "criatura": "criaturas",
    "raca": "racas",
    "divindade": "divindades",
    "sessao": "sessoes",
    "missao": "missoes",
    "evento": "eventos",
    "documento": "documentos",
    "itemcampanha": "itens-campanha",
    "armacampanha": "armas-campanha",
    "armaduracampanha": "armaduras-campanha",
    "tecnicacampanha": "tecnicas-campanha",
    "podercampanha": "poderes-campanha",
    "habilidadecampanha": "habilidades-campanha",
}

_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

LEITURA = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)

mcp = MCPServer(name="tccrpg", title="TCC RPG", instructions=INSTRUCOES)

_api: ApiTccrpg | None = None


def usar_api(api: ApiTccrpg | None) -> None:
    """Troca o cliente (testes) ou o descarta (None: recria do ambiente)."""
    global _api
    _api = api


def _cliente() -> ApiTccrpg:
    # Criado na primeira chamada, e não ao importar: sem TCCRPG_TOKEN o
    # servidor ainda sobe, e a IA recebe a explicação como erro da ferramenta
    # (em vez de o cliente MCP mostrar só "servidor caiu").
    global _api
    if _api is None:
        try:
            _api = ApiTccrpg.do_ambiente()
        except ErroDeConfiguracao as exc:
            raise ToolError(str(exc)) from exc
    return _api


async def _get(caminho: str, params: dict[str, Any] | None = None) -> Any:
    try:
        return await _cliente().get(caminho, params)
    except ErroDaApi as exc:
        raise ToolError(str(exc)) from exc


def _achatar(erros: Any, onde: str = "") -> list[tuple[str, str]]:
    """Os erros do serializer vêm aninhados (`{"entidades[0].dados": {"nome":
    [...]}}`). Achatados em `entidades[0].dados.nome: ...`, a IA acha o campo
    sem ler um dicionário Python."""
    if isinstance(erros, dict):
        return [par for chave, valor in erros.items() for par in _achatar(valor, f"{onde}.{chave}" if onde else str(chave))]
    if isinstance(erros, list):
        if all(isinstance(e, str) for e in erros):
            return [(onde, "; ".join(erros))]
        return [par for i, valor in enumerate(erros) for par in _achatar(valor, f"{onde}[{i}]")]
    return [(onde, str(erros))]


def _objeto(valor: dict[str, Any] | str, exemplo: str) -> dict[str, Any]:
    """O corpo das ferramentas que gravam, como objeto.

    Alguns clientes mandam o objeto serializado num texto JSON (e lotes
    grandes chegam cortados no meio). Aceitar o texto evita um vaivém de
    erros de schema; e dizer que o JSON veio truncado, em vez de um "JSON
    inválido" genérico, leva a IA a reenviar o lote inteiro ou dividi-lo,
    que é o conserto certo."""
    if isinstance(valor, str):
        texto = valor.strip()
        try:
            valor = json.loads(texto)
        except json.JSONDecodeError as exc:
            # Cortado no meio de um texto, o erro aponta o começo dele, não o fim.
            if exc.pos >= len(texto) - 1 or exc.msg.startswith("Unterminated string"):
                raise ToolError(
                    "O JSON chegou cortado no fim (truncado); nada foi gravado. Reenvie o objeto inteiro "
                    "ou divida em chamadas menores (menos itens, ou fichas em outra chamada)."
                ) from exc
            raise ToolError(f"JSON inválido na linha {exc.lineno}, coluna {exc.colno}: {exc.msg}.") from exc
    if not isinstance(valor, dict):
        raise ToolError(f"Mande um objeto, como {exemplo}.")
    return valor


@mcp.tool(annotations=LEITURA)
async def listar_campanhas() -> list[dict[str, Any]]:
    """Lista as campanhas que a chave alcança (id, nome, mestre, descrição).
    Use o `id` nas outras ferramentas. Criar entidades exige ser mestre ou
    moderador da campanha."""
    campanhas = await _get("/campanha/")
    return [
        {
            "id": c.get("id"),
            "nome": c.get("nome"),
            "mestre": (c.get("mestre_info") or {}).get("username"),
            "descricao": (c.get("descricao") or "")[:300],
        }
        for c in campanhas
    ]


@mcp.tool(annotations=LEITURA)
async def ler_arvore_do_mundo(campanha: int) -> dict[str, Any]:
    """Todas as entidades do Mundo da campanha (tipo, id, nome, id da pasta e
    se os jogadores a veem) e todas as pastas (id, nome, id da pasta-mãe).
    Leve (sem conteúdo): use para ter o panorama, evitar duplicatas e achar
    o id da pasta onde pôr algo novo (`dados.pasta`), em vez de criar uma
    pasta com o mesmo nome. Para o texto de uma entidade, `ler_entidade`."""
    arvore = await _get(f"/campanha/{campanha}/arvore/")
    entidades = [
        {
            "tipo": e["tipo"], "id": e["id"], "nome": e["nome"], "pasta": e.get("pasta"),
            "visivel_para_jogadores": e.get("visivel_para_jogadores"),
        }
        for e in arvore.get("entidades", [])
    ]
    resultado: dict[str, Any] = {"total": len(entidades), "entidades": entidades}
    try:
        pastas = await _cliente().get(f"/campanha/{campanha}/pastas/")
    except ErroDaApi:
        # Backend anterior à leitura de pastas pela chave: a árvore continua
        # servindo, só sem os nomes.
        resultado["pastas"] = None
        resultado["aviso"] = "A API não deixou ler as pastas; use o id de pasta de uma entidade que já está nela."
    else:
        resultado["pastas"] = [
            {"id": p.get("id"), "nome": p.get("nome"), "pasta_pai": p.get("pasta_pai")} for p in pastas
        ]
    return resultado


@mcp.tool(annotations=LEITURA)
async def buscar_no_mundo(campanha: int, termo: str) -> list[dict[str, Any]]:
    """Busca por nome e texto nas entidades da campanha. Devolve tipo, id,
    nome e um trecho. Use antes de criar algo, para não duplicar, e para achar
    o id de algo existente a que ligar o novo."""
    termo = termo.strip()
    if not termo:
        raise ToolError("Informe um termo de busca.")
    return await _get(f"/campanha/{campanha}/busca/", {"q": termo})


@mcp.tool(annotations=LEITURA)
async def ler_entidade(tipo: str, id: int) -> dict[str, Any]:
    """Todos os campos de uma entidade do Mundo (inclusive `conteudo` e a
    ficha). `tipo` é o da árvore/busca: npc, local, organizacao, criatura...
    Imagem, mapa e canva não são lidos por aqui."""
    caminho = CAMINHO_DO_TIPO.get(tipo)
    if caminho is None:
        raise ToolError(f'Tipo "{tipo}" não é lido por aqui. Use um de: {", ".join(CAMINHO_DO_TIPO)}.')
    return await _get(f"/campanha/{caminho}/{id}/")


@mcp.tool(annotations=LEITURA)
async def tipos_de_conexao() -> list[dict[str, Any]]:
    """Os tipos de conexão que já existem (ex.: "Membro", "Contém"), com o
    inverso de cada um. Prefira estes em `conexoes[].tipo`; um nome que não
    está aqui é criado como tipo novo na importação."""
    tipos = await _get("/campanha/tipos-conexao/")
    return [
        {k: t.get(k) for k in ("id", "nome", "inverso_nome", "descricao") if k in t}
        for t in tipos
    ]


@mcp.tool(annotations=LEITURA)
async def ler_diretrizes() -> dict[str, Any]:
    """As diretrizes de criação do projeto: o texto (como escrever cada tipo),
    as seções de cada tipo, as regras de escala dos locais e, em
    `campos_das_entidades`, os campos que cada tipo aceita em `dados`
    (`comuns` a todos + `por_tipo`): o nome exato, o tipo do valor, as
    opções e para onde aponta cada relação. Use só esses nomes: um campo
    que o tipo não tem é erro. Leia antes do primeiro lote."""
    return await _get("/campanha/ia/diretrizes/")


@mcp.tool(annotations=LEITURA)
async def listar_capitulos_do_manual() -> list[dict[str, Any]]:
    """Capítulos do manual do sistema de RPG (perícias, DTs, habilidades,
    ameaças...): id, título e ordem. Leia um com `ler_manual`."""
    manual = await _get("/sistema/manual-rpg/")
    return [
        {"id": c["id"], "titulo": c["titulo"], "ordem": c.get("ordem")}
        for c in manual.get("capitulos", [])
    ]


@mcp.tool(annotations=LEITURA)
async def ler_manual(capitulo: str) -> dict[str, Any]:
    """Texto de um capítulo do manual, em Markdown. `capitulo` é o id ou
    parte do título (ex.: "Perícias")."""
    capitulo = capitulo.strip()
    if not _UUID.match(capitulo):
        manual = await _get("/sistema/manual-rpg/")
        achados = [c for c in manual.get("capitulos", []) if capitulo.lower() in c["titulo"].lower()]
        if not achados:
            titulos = ", ".join(c["titulo"] for c in manual.get("capitulos", []))
            raise ToolError(f'Nenhum capítulo com "{capitulo}" no título. Capítulos: {titulos}.')
        dados = achados[0]
    else:
        dados = await _get(f"/sistema/manual-rpg/capitulos/{capitulo}/")
    return {"id": dados["id"], "titulo": dados["titulo"], "texto": tiptap_para_texto(dados.get("conteudo"))}


# Tipos da biblioteca (`Sistema/biblioteca_ia.py`, `TIPOS`). Conferidos aqui
# porque `tipo` entra no caminho da URL de `ler_da_biblioteca`.
TIPOS_DA_BIBLIOTECA = (
    "itens", "armas", "armaduras", "poderes", "habilidades", "regras", "modificacoes", "grupos_armas",
)


@mcp.tool(annotations=LEITURA)
async def listar_sistemas() -> list[dict[str, Any]]:
    """Os sistemas de regras do app (TCC, D&D 2024...): id, nome, quantas
    entradas a biblioteca de cada um tem por tipo e as tags de poderes,
    habilidades e regras (classes, círculos de magia...), para filtrar
    `buscar_na_biblioteca`. `ler_personagem` diz quais sistemas uma ficha usa."""
    return await _get("/sistema/ia/sistemas/")


@mcp.tool(annotations=LEITURA)
async def buscar_na_biblioteca(
    termo: str = "", tipo: str = "", sistema: int | None = None, tag: str = "", pagina: int = 1
) -> dict[str, Any]:
    """Busca na biblioteca dos sistemas por nome e descrição (sem diferenciar
    acento). Devolve um resumo de até 25 entradas por página (tipo, id, nome,
    tag, sistema, começo da descrição); a entrada inteira vem de
    `ler_da_biblioteca`.

    `tipo`: um ou vários, separados por vírgula: itens, armas, armaduras,
    poderes, habilidades (no D&D, as magias são habilidades com tag
    "Círculo N"), regras, modificacoes, grupos_armas. `sistema`: id de
    `listar_sistemas`. `tag`: ex. "Bárbaro" (poderes de classe), "Círculo 1"
    (magias). Magias de uma classe: tag "Círculo 1" e termo "Mago" (a classe
    está na descrição). Sem `termo`, informe `tipo` ou `tag` para listar.
    Descrições vêm em texto, com ênfase em Markdown."""
    params = {"termo": termo.strip(), "tipo": tipo.strip(), "sistema": sistema, "tag": tag.strip()}
    params = {k: v for k, v in params.items() if v not in (None, "")}
    if pagina != 1:
        params["pagina"] = pagina
    return await _get("/sistema/ia/biblioteca/", params)


@mcp.tool(annotations=LEITURA)
async def ler_da_biblioteca(tipo: str, id: int) -> dict[str, Any]:
    """Uma entrada inteira da biblioteca: todos os campos (dano, crítico,
    custo, execução, alcance...), a descrição completa e, nas habilidades,
    os aprimoramentos. Itens, armas, armaduras, poderes e habilidades trazem
    `copiar_para_a_ficha`: o trecho pronto para `importar_personagem` ou
    para o "adicionar" de `editar_personagem`."""
    if tipo not in TIPOS_DA_BIBLIOTECA:
        raise ToolError(f'Tipo "{tipo}" não existe na biblioteca. Use um de: {", ".join(TIPOS_DA_BIBLIOTECA)}.')
    return await _get(f"/sistema/ia/biblioteca/{tipo}/{id}/")


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    )
)
async def importar_no_mundo(
    campanha: int, lote: dict[str, Any] | str, simular: bool = True
) -> dict[str, Any]:
    """Cria pastas, entidades e conexões no Mundo da campanha de uma vez (até
    100 itens, tudo ou nada). Formato do lote: recurso `tccrpg://formato-do-lote`
    (chaves `pastas`, `entidades`, `conexoes`; refs temporárias com "@ref").
    NPC e criatura de combate: a ficha inteira em `dados.ficha`, calculada
    pelo Capítulo 9 (guia de criação, AMEACAS), ou `ficha_ameaca` com
    `ajustes` para uma ficha rápida; formato e opções exatas no recurso
    `tccrpg://formato-da-ficha`. Entidades nascem visíveis para os jogadores:
    mande `"visivel_para_jogadores": false` em `dados` para ocultar. A pasta
    vai em `dados.pasta` (id de `ler_arvore_do_mundo`, que lista as pastas).

    Com simular=true (padrão) só valida e devolve a prévia, sem gravar.
    Mostre a prévia ao usuário e só chame com simular=false depois que ele
    confirmar. Exige chave com escopo "mundo" e ser mestre/moderador.

    Se o lote tiver erros, eles voltam por item (ex.: "entidades[2].dados.nome"):
    corrija e simule de novo. Mande o lote como objeto. Lotes com fichas
    completas ficam grandes e podem chegar cortados: prefira poucos NPCs por
    chamada (ex.: 3) e, se a resposta disser que o JSON veio truncado,
    reenvie o lote inteiro ou divida-o."""
    lote = _objeto(lote, '{"pastas": [...], "entidades": [...], "conexoes": [...]}')
    corpo = {**lote, "simular": simular}
    try:
        resultado = await _cliente().post(f"/campanha/{campanha}/mundo/importar/", corpo)
    except ErroDaApi as exc:
        if exc.status == 400 and isinstance(exc.corpo, dict) and "erros" in exc.corpo:
            linhas = [f"- {onde}: {msg}" for onde, msg in _achatar(exc.corpo["erros"])]
            raise ToolError("O lote tem erros; nada foi gravado. Corrija e simule de novo:\n" + "\n".join(linhas)) from exc
        raise ToolError(str(exc)) from exc
    if simular:
        resultado["proximo_passo"] = (
            "Nada foi gravado. Mostre esta prévia ao usuário e, se ele confirmar, "
            "chame de novo com simular=false."
        )
    return resultado


FORMATO_DO_PERSONAGEM = """\
Personagem (`importar_personagem`), ficha TCC. Até 100 linhas filhas; tudo ou nada.

{
  "personagem": {"nome": "Ilsa", "nivel": 3, "raca": "Humana", "origem": "Docas",
                 "aparencia": "...", "personalidade": "...", "historia": "..."},
  "atributos": {"Agi": 3, "For": 1, "Int": 2, "Pre": 2, "Vig": 1},
  "pericias": {"Furtividade": 2, "Enganação": 1},
  "itens": [{"nome": "Corda", "quantidade": 1, "peso": 1}],
  "armas": [{"nome": "Adaga", "dano": "1d4", "tipo_dano": "Perfurante", "alcance": "Adjacente"}],
  "armaduras": [{"nome": "Couro", "defesa": 2}],
  "tecnicas": [{"nome": "...", "descricao": "...", "mecanica": "...", "limitacoes": "..."}],
  "poderes": [{"nome": "...", "descricao": "...", "custo": 1, "tag": "..."}],
  "habilidades": [{"nome": "...", "descricao": "...", "custo": 2, "nivel": 1, "execucao": "1 Ação",
                   "alcance": "Curto", "alvo_area": "Um Alvo", "duracao": "Instantânea", "resistencia": "Nenhuma",
                   "aprimoramentos": [{"nome": "Círculos Superiores", "descricao": "...", "custo": 1}]}],
  "campanha": 12
}

- Atributos da ficha TCC: Agi, For, Int, Pre, Vig. Perícias: as da ficha (Acrobacia,
  Atletismo, Furtividade, Percepção...); valor = treinamento. Nome fora da ficha é erro,
  e o erro lista os nomes válidos.
- Cada parte aceita só os campos do exemplo (e peso/valor/qualidade/consumivel nos
  itens, armas e armaduras; ataque/dano_extra/margem_critico/critico/empunhadura nas
  armas). Imagens, bônus e automações se acertam no app depois.
- `aprimoramentos` de uma habilidade: as evoluções em ordem (nome, descricao, custo e,
  se quiser, ordem). Não combine com "da_biblioteca", que já traz os do catálogo.
- Da biblioteca: em itens, armas, armaduras, poderes e habilidades, um objeto
  {"da_biblioteca": <id>} copia a entrada do catálogo inteira (campos, imagem e,
  nas habilidades, os aprimoramentos), como o "Adicionar da Biblioteca" do app. O que
  vier junto vai por cima: {"da_biblioteca": 12, "quantidade": 3} ou
  {"da_biblioteca": 40, "nome": "Espada do Pai"}. Ache o id com
  `buscar_na_biblioteca`. Prefira isso a reescrever o que já está no catálogo.
- `campanha` é opcional: id de uma campanha de que a pessoa participa.
- Para valores de atributos, perícias, custo e balanceamento, consulte o manual
  (`ler_manual`, Capítulo 1 em diante).
"""


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    )
)
async def importar_personagem(ficha: dict[str, Any] | str, simular: bool = True) -> dict[str, Any]:
    """Cria um personagem do usuário (ficha TCC) com atributos, perícias, itens,
    armas, armaduras, técnicas, poderes e habilidades de uma vez, tudo ou nada.
    Formato: recurso `tccrpg://formato-do-personagem`.

    Com simular=true (padrão) só valida, sem gravar. Mostre a prévia ao
    usuário e só chame com simular=false depois que ele confirmar. Conta no
    limite de personagens do plano. Exige chave com escopo "mundo"."""
    ficha = _objeto(ficha, '{"personagem": {...}, "atributos": {...}, "pericias": {...}}')
    corpo = {**ficha, "simular": simular}
    try:
        resultado = await _cliente().post("/personagem/importar/", corpo)
    except ErroDaApi as exc:
        if exc.status == 400 and isinstance(exc.corpo, dict) and "erros" in exc.corpo:
            linhas = [f"- {onde}: {msg}" for onde, msg in _achatar(exc.corpo["erros"])]
            raise ToolError("A ficha tem erros; nada foi gravado. Corrija e simule de novo:\n" + "\n".join(linhas)) from exc
        raise ToolError(str(exc)) from exc
    if simular:
        resultado["proximo_passo"] = (
            "Nada foi gravado. Mostre esta prévia ao usuário e, se ele confirmar, "
            "chame de novo com simular=false."
        )
    return resultado


@mcp.tool(annotations=LEITURA)
async def listar_personagens() -> list[dict[str, Any]]:
    """As fichas de personagem do próprio usuário (id, nome, nível,
    campanhas, arquivado). Só as dele, nunca as de outros jogadores."""
    return await _get("/personagem/ia/")


@mcp.tool(annotations=LEITURA)
async def ler_personagem(id: int) -> dict[str, Any]:
    """A ficha inteira de um personagem do usuário, no formato de
    `importar_personagem`, com o `id` de cada item, arma, armadura, técnica,
    poder e habilidade (para `editar_personagem`). `sistemas` são as
    bibliotecas que a ficha usa (filtro `sistema` de `buscar_na_biblioteca`).
    Cada habilidade traz `aprimoramentos` (as evoluções, como o "Círculos
    Superiores" de uma magia), com o id de cada um para `editar_personagem`.
    `status` traz valor atual
    e máximo (vida, mana...). `editavel` diz se dá para editar pelo conector
    (fichas de D&D e arquivadas pelo plano só se leem)."""
    return await _get(f"/personagem/{id}/ia/")


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def editar_personagem(id: int, mudancas: dict[str, Any] | str, simular: bool = True) -> dict[str, Any]:
    """Edita uma ficha do usuário, tudo ou nada. Leia antes com
    `ler_personagem` para ter os ids. Só mande o que muda:

    {"personagem": {"nivel": 4, "historia": "..."},
     "atributos": {"Agi": 4}, "pericias": {"Furtividade": 3},
     "status": {"Vida": {"valor_atual": 12}},
     "armas": {"adicionar": [{"nome": "Arco", "dano": "1d8"}],
               "alterar": [{"id": 31, "dano": "1d6"}],
               "remover": [32]}}

    Aprimoramentos de uma habilidade vão dentro dela. Ao adicionar a
    habilidade, uma lista: {"nome": "Raio", "aprimoramentos": [{"nome": "...",
    "custo": 1}]}. Numa que já existe, adicionar/alterar/remover com os ids
    da leitura (nunca a lista inteira de volta, que é recusada):
    {"habilidades": {"alterar": [{"id": 51, "aprimoramentos": {
        "adicionar": [{"nome": "Chamas Persistentes", "custo": 3}],
        "alterar": [{"id": 9, "custo": 2}], "remover": [10]}}]}}
    Campos: nome, descricao, custo, ordem (sem ordem, entra no fim).

    Partes com adicionar/alterar/remover: itens, armas, armaduras, tecnicas,
    poderes, habilidades (mesmos campos de `importar_personagem`). Para
    adicionar algo da biblioteca do sistema, mande {"da_biblioteca": <id>}
    (de `buscar_na_biblioteca`), com o que quiser por cima, ex.
    {"itens": {"adicionar": [{"da_biblioteca": 12, "quantidade": 3}]}}.
    Status aceita valor_atual e valor_temp. Remover apaga a linha de vez.

    Com simular=true (padrão) nada é gravado: a resposta diz o que mudaria,
    campo a campo (antes → depois). Mostre isso ao usuário e só chame com
    simular=false depois que ele confirmar. Exige conexão com permissão de
    "edição das suas fichas"."""
    mudancas = _objeto(mudancas, '{"personagem": {"nivel": 4}}')
    corpo = {**mudancas, "simular": simular}
    try:
        resultado = await _cliente().post(f"/personagem/{id}/ia/editar/", corpo)
    except ErroDaApi as exc:
        if exc.status == 400 and isinstance(exc.corpo, dict) and "erros" in exc.corpo:
            linhas = [f"- {onde}: {msg}" for onde, msg in _achatar(exc.corpo["erros"])]
            raise ToolError("A edição tem erros; nada foi gravado. Corrija e simule de novo:\n" + "\n".join(linhas)) from exc
        raise ToolError(str(exc)) from exc
    if simular:
        resultado["proximo_passo"] = (
            "Nada foi gravado. Mostre estas mudanças ao usuário e, se ele confirmar, "
            "chame de novo com simular=false."
        )
    return resultado


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def editar_mundo(campanha: int, mudancas: dict[str, Any] | str, simular: bool = True) -> dict[str, Any]:
    """Muda, liga/desliga e apaga o que já existe no Mundo, tudo ou nada.
    Leia antes com `ler_entidade` (campos, seções do texto e conexões com id).
    Só mande o que muda:

    {"alterar": [{"tipo": "npc", "id": 12,
                  "dados": {"ocupacao": "Espiã", "localizacao": 7},
                  "secoes": {"Segredos": "Novo texto da seção.", "Ganchos": null}}],
     "conexoes": {"adicionar": [{"de": {"tipo": "npc", "id": 12},
                                 "para": {"tipo": "organizacao", "id": 3},
                                 "tipo": "Membro"}],
                  "remover": [45]},
     "apagar": [{"tipo": "local", "id": 9}]}

    - `dados`: campos da entidade (os mesmos da criação). Imagens não mudam
      por aqui.
    - `secoes`: troca só aquela seção (`# Título`) do texto; null a remove;
      título que não existe vira seção nova no fim. Prefira isto a reescrever
      `dados.conteudo` inteiro.
    - `ajustes_ficha` (npc/criatura): muda a ficha de combate sem reescrevê-la,
      com `substituir` / `adicionar` / `remover` (recurso
      `tccrpg://formato-da-ficha`); a prévia lista cada mudança. Ficha com
      algo fora do padrão recusa ajustes: mande `dados.ficha` inteira.
    - `dados.pasta` move a entidade de pasta (id de `ler_arvore_do_mundo`).
    - `apagar` e `conexoes.remover` mandam para a lixeira da campanha, com
      tudo o que vai junto (conexões, notas): a prévia diz o quê.

    Com simular=true (padrão) nada é gravado: a resposta traz o antes → depois
    de cada campo e o que seria apagado. Mostre isso ao usuário e só chame com
    simular=false depois que ele confirmar. Exige conexão com permissão de
    "editar e apagar no Mundo"."""
    mudancas = _objeto(mudancas, '{"alterar": [...], "apagar": [...]}')
    corpo = {**mudancas, "simular": simular}
    try:
        resultado = await _cliente().post(f"/campanha/{campanha}/mundo/editar/", corpo)
    except ErroDaApi as exc:
        if exc.status == 400 and isinstance(exc.corpo, dict) and "erros" in exc.corpo:
            linhas = [f"- {onde}: {msg}" for onde, msg in _achatar(exc.corpo["erros"])]
            raise ToolError("A edição tem erros; nada foi gravado. Corrija e simule de novo:\n" + "\n".join(linhas)) from exc
        raise ToolError(str(exc)) from exc
    if simular:
        resultado["proximo_passo"] = (
            "Nada foi gravado. Mostre estas mudanças (e o que seria apagado) ao usuário e, "
            "se ele confirmar, chame de novo com simular=false."
        )
    return resultado


@mcp.tool(annotations=LEITURA)
async def ver_lixeira(campanha: int) -> dict[str, Any]:
    """O que foi apagado no Mundo da campanha e ainda pode voltar: id do item
    na lixeira, tipo, nome, o que foi junto, quando e por quem. Some de vez
    depois de `dias_na_lixeira`. Só o mestre vê."""
    return await _get(f"/campanha/{campanha}/lixeira/")


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    )
)
async def restaurar_da_lixeira(campanha: int, item: int) -> dict[str, Any]:
    """Traz de volta um item da lixeira (`item` é o id de `ver_lixeira`), com
    os mesmos ids, conexões e notas. O que dependia de algo apagado de vez
    nesse meio-tempo volta sem a referência, e a resposta avisa. Exige
    conexão com permissão de "editar e apagar no Mundo"."""
    try:
        return await _cliente().post(f"/campanha/{campanha}/lixeira/{item}/restaurar/", {})
    except ErroDaApi as exc:
        raise ToolError(str(exc)) from exc


@mcp.resource("tccrpg://formato-do-personagem", name="formato-do-personagem", mime_type="text/markdown",
              description="Formato da ficha de personagem para importar, com exemplo.")
def formato_do_personagem() -> str:
    return FORMATO_DO_PERSONAGEM


@mcp.resource("tccrpg://formato-do-lote", name="formato-do-lote", mime_type="text/markdown",
              description="Formato do lote de importação do Mundo, com exemplo.")
def formato_do_lote() -> str:
    return FORMATO_DO_LOTE


@mcp.resource("tccrpg://formato-da-ficha", name="formato-da-ficha", mime_type="text/markdown",
              description="Formato da ficha de NPC/criatura: ajustes da ameaça e ficha inteira, com as opções exatas.")
def formato_da_ficha() -> str:
    return FORMATO_DA_FICHA


@mcp.resource("tccrpg://diretrizes", name="diretrizes", mime_type="text/markdown",
              description="Diretrizes de criação do TCC RPG (texto completo).")
async def diretrizes() -> str:
    dados = await _get("/campanha/ia/diretrizes/")
    return str(dados.get("texto", ""))


def _pasta_do_guia() -> Path:
    """No pacote instalado a skill vem em `tccrpg_mcp/mestre-do-mundo`
    (force-include do pyproject); rodando do repositório, em `skills/`."""
    instalada = Path(__file__).parent / "mestre-do-mundo"
    if instalada.is_dir():
        return instalada
    return Path(__file__).resolve().parents[2] / "skills" / "mestre-do-mundo"


# O formato do lote mora na skill (references/FORMATO_DO_LOTE.md): a mesma
# página serve ao conector, à skill instalada e ao pacote sem conector.
FORMATO_DO_LOTE = (_pasta_do_guia() / "references" / "FORMATO_DO_LOTE.md").read_text(encoding="utf-8")
FORMATO_DA_FICHA = (_pasta_do_guia() / "references" / "FORMATO_DA_FICHA.md").read_text(encoding="utf-8")


def texto_do_guia() -> str:
    pasta = _pasta_do_guia()
    principal = (pasta / "SKILL.md").read_text(encoding="utf-8")
    # O cabeçalho YAML só serve para instalar como skill; para a IA é ruído.
    principal = re.sub(r"\A---\n.*?\n---\n", "", principal, flags=re.S).strip()
    partes = [principal]
    for arquivo in sorted((pasta / "references").glob("*.md")):
        partes.append(f"<!-- references/{arquivo.name} -->\n" + arquivo.read_text(encoding="utf-8").strip())
    return "\n\n".join(partes) + "\n"


@mcp.tool(annotations=LEITURA)
def ler_guia_de_criacao() -> str:
    """Guia de como criar no TCC RPG: o fluxo, como escrever cada tipo, a
    escala dos locais, como montar ameaças e exemplos de lote validados. Leia
    uma vez por conversa, antes de criar. Quem já tem a skill
    "mestre-do-mundo" instalada já tem este texto."""
    return texto_do_guia()


@mcp.resource("tccrpg://guia-de-criacao", name="guia-de-criacao", mime_type="text/markdown",
              description="Guia de criação (a skill mestre-do-mundo), com referências.")
def guia_de_criacao() -> str:
    return texto_do_guia()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
