"""
Servidor MCP do TCC RPG: deixa uma IA (Claude, Cursor, Gemini CLI...) ler o
Mundo de uma campanha e criar entidades nele, pela chave de integração.

Decisões (ver `docs/PLANO_IA_MUNDO.md`, Etapa 3, no backend):

- **Cada poder é um degrau que a pessoa marca ao conectar.** Ler e criar
  (escopo "mundo"); editar as próprias fichas (`editar_personagem`, `enviar_imagem_da_ficha`, escopo
  "fichas"); editar e apagar no Mundo, pastas e imagens inclusive
  (`editar_mundo`, `enviar_imagem`, escopo "edicao"); editar o Escudo do Mestre e o catálogo da Loja
  (`editar_escudo_do_mestre`, `editar_loja`, escopo "mesa"). Sem o degrau,
  a chave recusa a rota no backend, não aqui.
- **Apagar no Mundo nunca é definitivo.** `editar_mundo` manda o que apaga
  para a lixeira da campanha (30 dias), e `restaurar_da_lixeira` traz de
  volta com os mesmos ids. A exceção é a imagem trocada por
  `enviar_imagem` e as irmãs dela: como no site, a antiga não tem lixeira. As ferramentas que mudam ou removem algo são as
  únicas marcadas como destrutivas.
- **Toda escrita simula por padrão.** O fluxo que as instruções pedem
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

Fichas pelas regras (TCC ou D&D 2024), do nível 1 ao 20: prefira o modo
automático, o mesmo assistente do app, a `importar_personagem` (que monta a
ficha à mão e não sobe nível).
- Criar: `ler_regras_de_criacao` (classes, origens/espécies, antecedentes,
  atributos) → converse com o usuário sobre o conceito →
  `ver_escolhas_da_criacao` → `criar_personagem_guiado` com simular=true,
  mostrar, confirmar, gravar. No D&D, atributos por rolagem saem de
  `rolar_atributos_dnd`.
- Subir de nível: `ver_proximo_nivel` (o que ganha e o que precisa
  escolher) → explique as opções e deixe o usuário escolher →
  `subir_nivel` com simular=true → mostrar o antes → depois → gravar.
  `desfazer_nivel` volta o último. Ficha feita à mão: `ver_proximo_nivel`
  diz como ligar o modo automático (`ativar_modo_automatico`).
- Habilidades do TCC por pontos: `ler_regras_de_habilidade_tcc` e
  `calcular_habilidade_tcc` antes de pôr uma no nível.
Nunca escolha pelo usuário o que é decisão dele (classe, poderes, magias,
trilha): sugira e pergunte. Subir, desfazer e ativar exigem a permissão
"edição das suas fichas".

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

Imagem de uma entidade do Mundo (retrato, token, logo, foto de um item...):
`enviar_imagem`, por URL https ou base64, com a mesma permissão e o mesmo
esquema simular → mostrar → confirmar → gravar. A imagem trocada não vai
para a lixeira: confirme antes de substituir uma que já existe. O banner da
campanha é o tipo "campanha". Fichas do usuário (foto, banner, token, itens,
armas, poderes...): `enviar_imagem_da_ficha`, com a permissão "edição das
suas fichas". Biblioteca do sistema: `enviar_imagem_da_biblioteca`, só
superusuário. O manual não aceita imagens.

Pastas do Mundo: `listar_pastas` (id, nome, mãe, ícone, cor, ordem, se os
jogadores veem). Criar: `importar_no_mundo` (tipo "pasta"). Renomear, mover,
mudar ícone/cor (várias de uma vez com `ids`) ou apagar: `editar_mundo` com
tipo "pasta". Apagar uma pasta apaga as subpastas e manda o que estava nela
para a raiz; a prévia diz quantas.

Escudo do Mestre (fichas dos jogadores ao vivo e o combate) e Loja (o
catálogo): `ler_escudo_do_mestre` / `editar_escudo_do_mestre` e `ler_loja` /
`editar_loja`, no mesmo esquema simular → mostrar → confirmar → gravar.
Exigem ser mestre/moderador e a permissão "editar o Escudo do Mestre e a
Loja". Saldo dos jogadores e histórico de compras nunca mudam por aqui.

Regras e bibliotecas do sistema (para tirar dúvidas e montar fichas): o
manual (`listar_capitulos_do_manual` / `ler_manual`) explica as regras; a
biblioteca de cada sistema (`listar_sistemas`, `buscar_na_biblioteca`,
`ler_da_biblioteca`) tem itens, armas, armaduras, poderes, habilidades e
magias prontos, regras curtas, modificações e grupos de armas. Para pôr na
ficha algo que já está na biblioteca, use {"da_biblioteca": <id>} em
`importar_personagem` / `editar_personagem` em vez de reescrever os campos:
a cópia sai fiel ao catálogo. `ler_personagem` diz quais sistemas a ficha
usa; busque neles primeiro.

Editar o próprio manual (o livro do Sistema RPG) é só para superusuário, o
autor: `ler_guia_de_edicao_do_manual` (uma vez) → `ler_blocos_do_manual`
(blocos numerados, estilos e a revisão) → `editar_manual` com simular=true
→ mostrar o antes → depois → confirmar → gravar. Muda texto, tabelas,
listas, destaques, colunas e o visual (fonte, cor, alinhamento, bordas,
página). `criar_capitulo_do_manual` acrescenta um capítulo no fim. Exige a
conexão com "Acesso completo". Nunca mude o livro sem o usuário ter pedido.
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


async def _gravar(caminho: str, corpo: dict[str, Any], simular: bool, o_que: str, proximo_passo: str) -> Any:
    """POST das ferramentas que gravam. Erro de validação (400 com `erros`)
    volta achatado, campo a campo, com "nada foi gravado": a IA corrige e
    simula de novo. Na simulação, a resposta ganha o `proximo_passo`, que
    lembra de mostrar a prévia antes de gravar."""
    try:
        resultado = await _cliente().post(caminho, {**corpo, "simular": simular})
    except ErroDaApi as exc:
        if exc.status == 400 and isinstance(exc.corpo, dict) and "erros" in exc.corpo:
            linhas = [f"- {onde}: {msg}" for onde, msg in _achatar(exc.corpo["erros"])]
            raise ToolError(f"{o_que} tem erros; nada foi gravado. Corrija e simule de novo:\n" + "\n".join(linhas)) from exc
        raise ToolError(str(exc)) from exc
    if simular and isinstance(resultado, dict):
        resultado["proximo_passo"] = proximo_passo
    return resultado


PROXIMO_PASSO = (
    "Nada foi gravado. Mostre esta prévia ao usuário e, se ele confirmar, "
    "chame de novo com simular=false."
)
PROXIMO_PASSO_MUDANCAS = (
    "Nada foi gravado. Mostre estas mudanças (e o que seria apagado) ao usuário e, "
    "se ele confirmar, chame de novo com simular=false."
)
PROXIMO_PASSO_IMAGEM = (
    "Nada foi gravado. Mostre ao usuário a imagem nova e a atual, que seria substituída sem ir para a "
    "lixeira, e, se ele confirmar, chame de novo com simular=false."
)


def _pasta(p: dict[str, Any]) -> dict[str, Any]:
    """Os campos de uma pasta que interessam à IA (sem datas nem campanha)."""
    return {
        k: p.get(k)
        for k in ("id", "nome", "pasta_pai", "icone", "cor", "ordem", "visivel_para_jogadores")
    }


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
    se os jogadores a veem) e todas as pastas (id, nome, `pasta_pai` = id da
    mãe ou null na raiz, ícone, cor, ordem e se os jogadores a veem).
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
        resultado["pastas"] = [_pasta(p) for p in pastas]
    return resultado


@mcp.tool(annotations=LEITURA)
async def listar_pastas(campanha: int) -> dict[str, Any]:
    """As pastas do Mundo da campanha, em lista plana: id, nome, `pasta_pai`
    (id da mãe; null na raiz), ícone (emoji ou nome da biblioteca de ícones),
    cor (#rrggbb), ordem, se os jogadores a veem e quantas subpastas e
    entidades há direto dentro de cada uma. Use antes de criar uma pasta (para
    não duplicar) e para ter os ids de `editar_mundo` com tipo "pasta"."""
    pastas = await _get(f"/campanha/{campanha}/pastas/")
    arvore = await _get(f"/campanha/{campanha}/arvore/")
    por_pasta: dict[Any, int] = {}
    for e in arvore.get("entidades", []):
        por_pasta[e.get("pasta")] = por_pasta.get(e.get("pasta"), 0) + 1
    filhas: dict[Any, int] = {}
    for p in pastas:
        filhas[p.get("pasta_pai")] = filhas.get(p.get("pasta_pai"), 0) + 1
    return {
        "total": len(pastas),
        "pastas": [
            {**_pasta(p), "subpastas": filhas.get(p.get("id"), 0), "entidades": por_pasta.get(p.get("id"), 0)}
            for p in pastas
        ],
        "entidades_na_raiz": por_pasta.get(None, 0),
    }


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
    `imagens` traz a URL atual de cada imagem da entidade (null se vazia),
    com o nome do `campo` que `enviar_imagem` aceita.
    Com tipo "pasta", a pasta (nome, mãe, ícone, cor, ordem, visibilidade) e
    o que está direto dentro dela: `subpastas` e `entidades`. Imagem, mapa e
    canva não são lidos por aqui."""
    if tipo == "pasta":
        return await _ler_pasta(id)
    caminho = CAMINHO_DO_TIPO.get(tipo)
    if caminho is None:
        validos = ", ".join([*CAMINHO_DO_TIPO, "pasta"])
        raise ToolError(f'Tipo "{tipo}" não é lido por aqui. Use um de: {validos}.')
    entidade = await _get(f"/campanha/{caminho}/{id}/")
    # O nome do campo muda com o tipo (foto, imagem, midia, logo...). Quem diz
    # quais são imagens é a API: só elas vêm com o par `<campo>_ajuste`.
    sufixo = "_ajuste"
    campos = [k.removesuffix(sufixo) for k in entidade if k.endswith(sufixo)]
    return {**entidade, "imagens": {campo: entidade[campo] for campo in campos if campo in entidade}}


async def _ler_pasta(id: int) -> dict[str, Any]:
    pasta = await _get(f"/campanha/pastas/{id}/")
    resultado = {**_pasta(pasta), "campanha": pasta.get("campanha")}
    campanha = pasta.get("campanha")
    try:
        pastas = await _cliente().get(f"/campanha/{campanha}/pastas/")
        arvore = await _cliente().get(f"/campanha/{campanha}/arvore/")
    except ErroDaApi:
        # O conteúdo é um extra: sem ele a pasta em si continua respondida.
        resultado["aviso"] = "Não deu para listar o conteúdo; veja `ler_arvore_do_mundo`."
        return resultado
    resultado["subpastas"] = [{"id": p.get("id"), "nome": p.get("nome")} for p in pastas if p.get("pasta_pai") == id]
    resultado["entidades"] = [
        {"tipo": e.get("tipo"), "id": e.get("id"), "nome": e.get("nome")}
        for e in arvore.get("entidades", []) if e.get("pasta") == id
    ]
    return resultado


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
        dados = await _capitulo_por_titulo(capitulo)
    else:
        dados = await _get(f"/sistema/manual-rpg/capitulos/{capitulo}/")
    return {"id": dados["id"], "titulo": dados["titulo"], "texto": tiptap_para_texto(dados.get("conteudo"))}


async def _capitulo_por_titulo(trecho: str) -> dict[str, Any]:
    manual = await _get("/sistema/manual-rpg/")
    achados = [c for c in manual.get("capitulos", []) if trecho.lower() in c["titulo"].lower()]
    if not achados:
        titulos = ", ".join(c["titulo"] for c in manual.get("capitulos", []))
        raise ToolError(f'Nenhum capítulo com "{trecho}" no título. Capítulos: {titulos}.')
    return achados[0]


async def _id_do_capitulo(capitulo: str) -> str:
    capitulo = capitulo.strip()
    return capitulo if _UUID.match(capitulo) else (await _capitulo_por_titulo(capitulo))["id"]


@mcp.tool(annotations=LEITURA)
async def ler_blocos_do_manual(capitulo: str, inicio: int = 1, busca: str = "") -> dict[str, Any]:
    """Os blocos de texto de um capítulo do manual (parágrafos, títulos,
    código), numerados, com "onde" estão (tabela/linha/coluna, lista,
    destaque, colunas), o `estilo` que foge do `estilo_comum` do capítulo, a
    `pagina` (largura e fundo da folha) e a `revisao`. É a leitura para editar com
    `editar_manual`: os números e a revisão vêm daqui. `capitulo`: id ou parte
    do título. `busca` filtra os blocos com o termo; páginas de até 150
    blocos (`proximo_inicio` diz de onde seguir)."""
    params: dict[str, Any] = {"inicio": inicio}
    if busca.strip():
        params["busca"] = busca.strip()
    return await _get(f"/sistema/ia/manual/{await _id_do_capitulo(capitulo)}/blocos/", params)


def _lista(valor: list[dict[str, Any]] | str, exemplo: str) -> list[dict[str, Any]]:
    """Como `_objeto`, para as ferramentas cujo corpo é uma lista."""
    if isinstance(valor, str):
        # Embrulhada num objeto para reaproveitar as mensagens de JSON cortado.
        valor = _objeto('{"lista": ' + valor.strip() + "}", exemplo)["lista"]
    if not isinstance(valor, list) or not all(isinstance(item, dict) for item in valor):
        raise ToolError(f"Mande uma lista de objetos, como {exemplo}.")
    return valor


GUIA_DE_EDICAO_DO_MANUAL = """\
# Operações de `editar_manual`

Os números de bloco e a `revisao` vêm de `ler_blocos_do_manual`; num pedido,
todos os números são os da leitura, mesmo depois de inserções. Valores em
português. Cor: "#rrggbb" (null tira). Borda: {"estilo": "simples", "pt": 1,
"cor": "#000000"}, com estilo nenhuma, simples, dupla, tracejada, pontilhada,
sulco, relevo, baixo_relevo ou alto_relevo e pt de 0.25 a 6. Em geral, null
volta ao padrão.

## Texto
- `trocar` {procurar, por, bloco?, todas?}: trecho exato; o novo herda a
  formatação do trecho. Sem `bloco`, procura no capítulo todo. Prefira a
  `reescrever` para mudanças pequenas.
- `reescrever` {bloco, texto}: o bloco inteiro; guarda fonte, cor e
  alinhamento. `**negrito**` e `*itálico*` valem.
- `remover` {bloco}: só com pedido explícito do usuário.
- `titulo` {texto}: o título do capítulo.

## Inserir: `inserir_depois` / `inserir_antes` {bloco, tipo, ...}
- `paragrafo` {texto} (padrão; linha em branco separa parágrafos) e
  `titulo` {texto, nivel 1-6}: com o estilo do vizinho.
- `item` {texto}: item novo na lista do bloco (não um 2º parágrafo no item).
- `lista` {itens: [...], numerada?, marcador: bolinha|circulo|quadrado|traco,
  numeracao: 1|a|A|i|I, inicio?}.
- `tabela` {linhas: [["Nível", "DT"], ["Fácil", 10]], cabecalho: true,
  largura: % 1-100, alinhamento: esquerda|centro|direita, borda}.
- `destaque` {texto, estilo: nota|dica|aviso|perigo|citacao, titulo?}.
- `citacao` {texto}.
- `colunas` {colunas: 2 (o texto corre entre elas) ou ["texto da 1ª",
  "texto da 2ª"], texto?, espaco: 0-96 px, divisoria: true}: seção nova,
  sempre na raiz do capítulo.
- `separador` {largura: % 5-100, alinhamento: esquerda|centro|direita, borda}.
- `quebra_de_coluna`: dentro de uma seção em colunas.
- `fora_de`: lista|tabela|destaque|citacao|colunas, para pôr o novo do lado
  de fora desse contêiner (ex.: um parágrafo depois da lista, não no item).
- `agrupar_em_colunas` {de, ate, colunas, espaco?, divisoria?}: põe blocos
  que já existem numa seção em colunas.

## Visual
- `formatar` {bloco ou blocos: [...], trecho?, todas?, ...}:
  - no trecho ou no bloco: fonte (Arial, Inter, Georgia, Times New Roman,
    Verdana, Courier New, Trebuchet MS, Segoe UI Emoji), tamanho (pt 6-96),
    cor, realce, negrito, italico, sublinhado, tachado (true/false);
  - só no bloco: alinhamento (esquerda|centro|direita|justificado), recuo
    (níveis de 0,5", 0-10), recuo_primeira (-4 a 4), entrelinha (1-3),
    espaco_antes / espaco_depois (pt 0-72), tipo (paragrafo|titulo) + nivel.
- `formatar_tabela` {bloco (qualquer um dentro dela), largura, alinhamento,
  borda, altura_da_linha (px), celulas: {alcance: celula|linha|coluna|tabela,
  fundo, borda (os 4 lados), bordas: {topo, base, esq, dir},
  alinhamento_vertical: topo|meio|base, margem: pt 0-20}}.
- `formatar_lista` {bloco, numerada, marcador, numeracao, inicio}.
- `formatar_destaque` {bloco, estilo, titulo}.
- `formatar_colunas` {bloco, colunas 1-6, espaco, divisoria}.
- `pagina` {largura: px 480-1600, fundo}: a folha do livro todo, não só
  deste capítulo.

## Tabelas
- `inserir_linha` {bloco, posicao: depois|antes, celulas: [textos]}: com a
  estrutura da linha do bloco; depois do cabeçalho, a nova é de dados.
- `inserir_coluna` {bloco, posicao, celulas: [um texto por linha]}.
- `remover_linha` / `remover_coluna` {bloco}: só com pedido explícito.
Células mescladas são respeitadas: a que atravessa o lugar cresce ou
encolhe.

A leitura mostra `estilo_comum` (o mais frequente no capítulo) e, por
bloco, só o `estilo` que difere dele; null = sem aquilo.
"""


@mcp.tool(annotations=LEITURA)
async def ler_guia_de_edicao_do_manual() -> str:
    """Todas as operações de `editar_manual`, com os campos e valores de
    cada uma: texto, inserir (tabela, lista, item, destaque, colunas...),
    visual (fonte, cor, alinhamento, bordas, página) e linhas/colunas de
    tabela. Leia antes da primeira edição do manual."""
    return GUIA_DE_EDICAO_DO_MANUAL


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def editar_manual(
    capitulo: str, revisao: int, operacoes: list[dict[str, Any]] | str, simular: bool = True
) -> dict[str, Any]:
    """Edita um capítulo do Sistema RPG (o livro de `/sistema-rpg`), tudo ou
    nada: texto, estrutura (tabelas, listas, itens, destaques, colunas) e
    visual (fonte, tamanho, cor, alinhamento, bordas, fundo e largura da
    página). Só para superusuário (o autor do livro). Leia antes com
    `ler_blocos_do_manual` (`revisao` e números dos blocos) e, na primeira
    vez, `ler_guia_de_edicao_do_manual` (os campos de cada operação).

    [{"acao": "trocar", "procurar": "DT 15", "por": "DT 12"},
     {"acao": "inserir_depois", "bloco": 8, "tipo": "item", "texto": "Novo item"},
     {"acao": "inserir_depois", "bloco": 12, "tipo": "tabela", "linhas": [["Nível", "DT"], ["Fácil", 10]]},
     {"acao": "formatar", "bloco": 3, "fonte": "Georgia", "cor": "#7a1f1f", "alinhamento": "centro"},
     {"acao": "formatar_tabela", "bloco": 14, "celulas": {"alcance": "linha", "fundo": "#eeeeee"}},
     {"acao": "inserir_linha", "bloco": 15, "celulas": ["Difícil", "20"]}]

    Ações: trocar, reescrever, remover, titulo, inserir_depois, inserir_antes
    (tipo: paragrafo, titulo, item, lista, tabela, destaque, citacao, colunas,
    separador, quebra_de_coluna), agrupar_em_colunas, formatar,
    formatar_tabela, formatar_lista, formatar_destaque, formatar_colunas,
    pagina, inserir_linha, inserir_coluna, remover_linha, remover_coluna.
    Remover algo só com pedido explícito do usuário (o histórico de versões
    do site desfaz).

    Com simular=true (padrão) nada é gravado: a resposta traz o antes →
    depois do texto, o que foi inserido e a formatação mudada. Mostre ao
    usuário e só chame com simular=false depois que ele confirmar. Gravar
    entra no histórico de versões do capítulo. Exige superusuário e conexão
    com "Acesso completo"."""
    corpo = {"revisao": revisao, "operacoes": _lista(operacoes, '[{"acao": "trocar", ...}]')}
    return await _gravar(
        f"/sistema/ia/manual/{await _id_do_capitulo(capitulo)}/editar/", corpo, simular, "A edição do manual",
        PROXIMO_PASSO_MUDANCAS,
    )


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    )
)
async def criar_capitulo_do_manual(titulo: str, texto: str, simular: bool = True) -> dict[str, Any]:
    """Capítulo novo no fim do Sistema RPG, a partir de texto: `#`, `##`...
    no começo da linha viram títulos, linha em branco separa parágrafos,
    `**negrito**` e `*itálico*` valem. Só para superusuário. Tabelas, listas,
    colunas e formatação entram depois, com `editar_manual`. Com simular=true (padrão)
    nada é gravado; mostre a prévia e só grave com simular=false depois que o
    usuário confirmar. Exige conexão com "Acesso completo"."""
    return await _gravar(
        "/sistema/ia/manual/capitulos/", {"titulo": titulo, "texto": texto}, simular, "O capítulo", PROXIMO_PASSO
    )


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
    vai em `dados.pasta` (id de `listar_pastas` ou "@ref" de uma do lote).

    Pastas e subpastas: na lista `pastas` ou como entidade de tipo "pasta":
    {"ref": "covis", "tipo": "pasta", "dados": {"nome": "Covis",
     "pasta": "@guilda", "icone": "skull", "cor": "#7f1d1d", "ordem": 2,
     "visivel_para_jogadores": false}}
    `icone`: emoji ou nome da biblioteca de ícones do app (sword, shield,
    crown, castle...); nome fora dela é erro, com os parecidos. `cor`: #rrggbb.

    Com simular=true (padrão) só valida e devolve a prévia, sem gravar.
    Mostre a prévia ao usuário e só chame com simular=false depois que ele
    confirmar. Exige chave com escopo "mundo" e ser mestre/moderador.

    Se o lote tiver erros, eles voltam por item (ex.: "entidades[2].dados.nome"):
    corrija e simule de novo. Mande o lote como objeto. Lotes com fichas
    completas ficam grandes e podem chegar cortados: prefira poucos NPCs por
    chamada (ex.: 3) e, se a resposta disser que o JSON veio truncado,
    reenvie o lote inteiro ou divida-o."""
    lote = _objeto(lote, '{"pastas": [...], "entidades": [...], "conexoes": [...]}')
    return await _gravar(f"/campanha/{campanha}/mundo/importar/", lote, simular, "O lote", PROXIMO_PASSO)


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
    Formato: recurso `tccrpg://formato-do-personagem`. A ficha nasce "à mão",
    fora do modo automático: para uma ficha que siga as regras e suba de
    nível, prefira `criar_personagem_guiado`.

    Com simular=true (padrão) só valida, sem gravar. Mostre a prévia ao
    usuário e só chame com simular=false depois que ele confirmar. Conta no
    limite de personagens do plano. Exige chave com escopo "mundo"."""
    ficha = _objeto(ficha, '{"personagem": {...}, "atributos": {...}, "pericias": {...}}')
    return await _gravar("/personagem/importar/", ficha, simular, "A ficha", PROXIMO_PASSO)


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
    return await _gravar(
        f"/personagem/{id}/ia/editar/", mudancas, simular, "A edição",
        "Nada foi gravado. Mostre estas mudanças ao usuário e, se ele confirmar, chame de novo com simular=false.",
    )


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
      por aqui: use `enviar_imagem`.
    - `secoes`: troca só aquela seção (`# Título`) do texto; null a remove;
      título que não existe vira seção nova no fim. Prefira isto a reescrever
      `dados.conteudo` inteiro.
    - `ajustes_ficha` (npc/criatura): muda a ficha de combate sem reescrevê-la,
      com `substituir` / `adicionar` / `remover` (recurso
      `tccrpg://formato-da-ficha`); a prévia lista cada mudança. Ficha com
      algo fora do padrão recusa ajustes: mande `dados.ficha` inteira.
    - `dados.pasta` move a entidade de pasta (id de `listar_pastas`; null
      põe na raiz).
    - Pastas: tipo "pasta" em `alterar` e `apagar`. `dados`: nome, pasta (a
      mãe; mover para dentro de si mesma ou de uma filha é recusado), icone
      (emoji ou nome da biblioteca: sword, shield, crown...; "" tira), cor
      (#rrggbb; "" tira), ordem, visivel_para_jogadores. O mesmo em várias de
      uma vez: {"tipo": "pasta", "ids": [3, 4, 5], "dados": {"cor": "#7f1d1d"}}
      (`ids` vale para qualquer tipo, só com `dados`). Apagar uma pasta apaga
      as subpastas junto e manda as entidades dela para a raiz (não as apaga);
      a prévia diz quantas, e `restaurar_da_lixeira` devolve tudo ao lugar.
    - `apagar` e `conexoes.remover` mandam para a lixeira da campanha, com
      tudo o que vai junto (conexões, notas): a prévia diz o quê.

    Com simular=true (padrão) nada é gravado: a resposta traz o antes → depois
    de cada campo e o que seria apagado. Mostre isso ao usuário e só chame com
    simular=false depois que ele confirmar. Exige conexão com permissão de
    "editar e apagar no Mundo"."""
    mudancas = _objeto(mudancas, '{"alterar": [...], "apagar": [...]}')
    return await _gravar(f"/campanha/{campanha}/mundo/editar/", mudancas, simular, "A edição", PROXIMO_PASSO_MUDANCAS)


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True
    )
)
async def enviar_imagem(
    campanha: int, tipo: str, id: int | None = None, url: str = "", base64: str = "", campo: str = "",
    simular: bool = True,
) -> dict[str, Any]:
    """Põe ou troca a imagem de uma entidade do Mundo que já existe. `tipo` e
    `id` são os de `ler_arvore_do_mundo` (npc, local, itemcampanha,
    armacampanha...); pasta, mapa e canva não entram. Com tipo "campanha"
    (sem `id`), o banner da campanha. Para a ficha de um personagem, use
    `enviar_imagem_da_ficha`.

    A imagem vem em UM destes:
    - `url`: endereço https público que devolve o arquivo da imagem (não a
      página onde ela aparece). Prefira este.
    - `base64`: o conteúdo do arquivo; só para imagens pequenas, porque um
      texto grande costuma chegar cortado.
    PNG, JPEG ou WebP, até 2 MB e 2048x2048. SVG e GIF são recusados.

    `campo`: vazio usa a imagem principal do tipo. Alguns têm uma segunda:
    npc e criatura "token", divindade "simbolo", organizacao "logo". Os nomes
    e as URLs atuais estão em `imagens`, de `ler_entidade`. Na Loja, um
    equipamento da campanha aparece com a imagem dele daqui.

    Com simular=true (padrão) nada é gravado: a resposta traz formato,
    dimensões, tamanho e `imagem_atual`, a que seria substituída. Mostre isso
    ao usuário e só chame com simular=false depois que ele confirmar; aí vem
    a `url` da imagem salva. A imagem substituída NÃO vai para a lixeira.
    Exige ser mestre/moderador e conexão com permissão de "editar e apagar no
    Mundo"."""
    return await _enviar_imagem(
        f"/campanha/{campanha}/mundo/imagem/", simular, tipo=tipo, id=id, url=url, base64=base64, campo=campo
    )


async def _enviar_imagem(caminho: str, simular: bool, **corpo: Any) -> Any:
    # Vazio é "não informado": o backend escolhe a imagem principal e cobra o
    # que faltar.
    corpo = {k: v for k, v in corpo.items() if v not in (None, "")}
    return await _gravar(caminho, corpo, simular, "A imagem", PROXIMO_PASSO_IMAGEM)


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True
    )
)
async def enviar_imagem_da_ficha(
    personagem: int, parte: str = "personagem", id: int | None = None, url: str = "", base64: str = "",
    campo: str = "", simular: bool = True,
) -> dict[str, Any]:
    """Põe ou troca uma imagem de uma ficha do próprio usuário (TCC ou D&D).

    - Do personagem (`parte` "personagem", sem `id`): `campo` "foto" (padrão),
      "banner", "fundo" ou "token". As URLs atuais estão em `imagens`, de
      `ler_personagem`.
    - De uma linha: `parte` itens, armas, armaduras, tecnicas, poderes ou
      habilidades, com o `id` dela em `ler_personagem`. O que veio da
      biblioteca já tem a imagem do catálogo; trocar aqui muda só a ficha.

    Imagem em `url` ou `base64`, limites e prévia como em `enviar_imagem`:
    com simular=true (padrão) nada é gravado; mostre a prévia ao usuário e só
    chame com simular=false depois que ele confirmar. A imagem substituída
    NÃO vai para a lixeira. Exige conexão com permissão de "edição das suas
    fichas"."""
    return await _enviar_imagem(
        f"/personagem/{personagem}/ia/imagem/", simular, parte=parte, id=id, url=url, base64=base64, campo=campo
    )


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True
    )
)
async def enviar_imagem_da_biblioteca(
    tipo: str, id: int, url: str = "", base64: str = "", simular: bool = True
) -> dict[str, Any]:
    """Põe ou troca a imagem de uma entrada da biblioteca do sistema, que é a
    mesma para todas as mesas: só para superusuário. `tipo`: itens, armas,
    armaduras, poderes ou habilidades; `id` de `buscar_na_biblioteca`. A
    imagem atual está em `imagens`, de `ler_da_biblioteca`. Cópias que já
    estão em fichas continuam com a imagem que tinham.

    Imagem em `url` ou `base64`, limites e prévia como em `enviar_imagem`:
    com simular=true (padrão) nada é gravado; mostre a prévia e só chame com
    simular=false depois que o usuário confirmar. Exige a conexão com "Acesso
    completo"."""
    if tipo not in TIPOS_DA_BIBLIOTECA:
        raise ToolError(f'Tipo "{tipo}" não existe na biblioteca. Use um de: {", ".join(TIPOS_DA_BIBLIOTECA)}.')
    return await _enviar_imagem(f"/sistema/ia/biblioteca/{tipo}/{id}/imagem/", simular, url=url, base64=base64)


@mcp.tool(annotations=LEITURA)
async def ver_lixeira(campanha: int) -> dict[str, Any]:
    """O que foi apagado no Mundo da campanha (e na Loja: produtos e
    prateleiras) e ainda pode voltar: id do item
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


@mcp.tool(annotations=LEITURA)
async def ler_escudo_do_mestre(campanha: int) -> dict[str, Any]:
    """O Escudo do Mestre da campanha, como o mestre o vê: as fichas dos
    jogadores ao vivo (status atual/máximo, atributos, defesas, bônus
    ativos), na `ordem` dos cards, e o combate (rodada, quem age, se a mesa o
    vê e cada participante com id, iniciativa e PV de combate). `editavel`
    resume o que `editar_escudo_do_mestre` muda. Só mestre/moderador."""
    return await _get(f"/campanha/{campanha}/escudo/ia/")


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def editar_escudo_do_mestre(
    campanha: int, mudancas: dict[str, Any] | str, simular: bool = True
) -> dict[str, Any]:
    """Muda o Escudo do Mestre, tudo ou nada. Leia antes com
    `ler_escudo_do_mestre` (ids dos personagens e dos participantes). Só
    mande o que muda:

    {"ordem": [14, 9, 21],
     "combate": {"visivel_para_jogadores": true,
                 "adicionar": [{"todos_personagens": true},
                               {"tipo": "npc", "id": 12, "iniciativa": 15},
                               {"tipo": "criatura", "id": 4, "quantidade": 3},
                               {"tipo": "avulso", "nome": "Guarda", "pv": 10}],
                 "alterar": [{"id": 88, "iniciativa": 20, "pv_atual": 7, "pv_visivel": false}],
                 "remover": [90],
                 "turno": "proximo"}}

    - `ordem`: ids dos personagens na ordem dos cards (todos os do escudo).
    - `combate.adicionar`: personagem, npc, criatura (com `quantidade` para
      vários) ou avulso (`nome`, `pv`). Sem `iniciativa`, rola. `pv_visivel`:
      se os jogadores veem o PV.
    - `combate.alterar`: iniciativa, pv_atual, pv_max, pv_visivel.
    - `combate.remover`: tira da lista de iniciativa (não apaga nada do Mundo
      nem a ficha). Só com pedido explícito do usuário.
    - `combate.turno`: "proximo", "anterior" ou "reiniciar" (volta à rodada 1).
    Não muda as fichas dos jogadores nem dá recompensas: isso é na tela.

    Com simular=true (padrão) nada é gravado: a resposta traz o antes →
    depois. Mostre ao usuário e só chame com simular=false depois que ele
    confirmar. Exige ser mestre/moderador e conexão com a permissão "editar o
    Escudo do Mestre e a Loja"."""
    mudancas = _objeto(mudancas, '{"ordem": [...], "combate": {...}}')
    return await _gravar(
        f"/campanha/{campanha}/escudo/ia/editar/", mudancas, simular, "A edição do Escudo", PROXIMO_PASSO_MUDANCAS
    )


@mcp.tool(annotations=LEITURA)
async def ler_loja(campanha: int) -> dict[str, Any]:
    """O catálogo da Loja da campanha: as prateleiras (categorias: nome,
    ícone, cor, ordem, se os jogadores veem, rotação da vitrine) e os
    produtos (id, nome, origem = o equipamento que se vende, com tipo e id,
    preço, estoque, se está à venda, ordem e prateleiras). Traz também as
    últimas compras e quantos anúncios há no Comércio Livre, só para
    consulta: saldos e compras nunca mudam pelo conector. Só mestre/moderador."""
    return await _get(f"/campanha/{campanha}/loja/ia/")


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def editar_loja(campanha: int, mudancas: dict[str, Any] | str, simular: bool = True) -> dict[str, Any]:
    """Muda o catálogo da Loja, tudo ou nada. Leia antes com `ler_loja`. Só
    mande o que muda:

    {"categorias": {"criar": [{"ref": "armas", "nome": "Armas", "icone": "sword",
                               "cor": "#7f1d1d", "visivel_para_jogadores": true}],
                    "alterar": [{"id": 3, "nome": "Poções"},
                                {"ids": [4, 5], "cor": "#1d4ed8"}],
                    "apagar": [6]},
     "produtos": {"criar": [{"origem": {"tipo": "armacampanha", "id": 5}, "preco": 120,
                             "quantidade_disponivel": 3, "categorias": ["@armas"]},
                            {"origem": {"tipo": "armas", "id": 40}, "preco": 15}],
                  "alterar": [{"id": 21, "preco": 90, "disponivel": false},
                              {"ids": [22, 23], "quantidade_disponivel": null}],
                  "apagar": [24]}}

    - `origem`: o equipamento vendido. Do Mundo: itemcampanha, armacampanha,
      armaduracampanha (ids de `ler_arvore_do_mundo`/`buscar_no_mundo`). Da
      biblioteca do sistema: itens, armas, armaduras (ids de
      `buscar_na_biblioteca`). O nome e os números vêm do equipamento.
    - Produto: preco (≥ 0), quantidade_disponivel (null = ilimitado),
      disponivel (à venda), ordem, categorias (ids ou "@ref" do lote).
    - Prateleira: nome, descricao, icone (emoji ou nome da biblioteca de
      ícones), cor (#rrggbb), ordem, visivel_para_jogadores, rotacao_ativa,
      rotacao_quantidade, rotacao_intervalo_minutos, rotacao_metodo.
    - `apagar` vai para a lixeira da campanha (`restaurar_da_lixeira`
      devolve). Tirar um produto não apaga as compras feitas; apagar uma
      prateleira deixa os produtos na loja. Só com pedido explícito.
    - Saldo dos jogadores, histórico de compras e Comércio Livre não mudam
      por aqui: pedir é erro.

    Com simular=true (padrão) nada é gravado: a resposta traz o antes →
    depois e o que iria para a lixeira. Mostre ao usuário e só chame com
    simular=false depois que ele confirmar. Exige ser mestre/moderador e
    conexão com a permissão "editar o Escudo do Mestre e a Loja"."""
    mudancas = _objeto(mudancas, '{"categorias": {...}, "produtos": {...}}')
    return await _gravar(
        f"/campanha/{campanha}/loja/ia/editar/", mudancas, simular, "A edição da Loja", PROXIMO_PASSO_MUDANCAS
    )


# ------------------------------------------- criação guiada e nível (TCC e D&D)


async def _post_leitura(caminho: str, corpo: dict[str, Any]) -> Any:
    """POST que só calcula (escolhas, conta de Habilidade): o erro de regra
    volta como texto, como nas ferramentas que gravam."""
    try:
        return await _cliente().post(caminho, corpo)
    except ErroDaApi as exc:
        if exc.status == 400 and isinstance(exc.corpo, dict) and "erros" in exc.corpo:
            linhas = [f"- {onde}: {msg}" for onde, msg in _achatar(exc.corpo["erros"])]
            raise ToolError("Não fecha com as regras:\n" + "\n".join(linhas)) from exc
        raise ToolError(str(exc)) from exc


def _sistema(sistema: str) -> str:
    valor = sistema.strip().lower()
    if valor in ("d&d", "dnd5e", "d&d 2024", "dnd 2024", "5e"):
        valor = "dnd"
    if valor not in ("tcc", "dnd"):
        raise ToolError('Sistema "{}" não existe aqui. Use "tcc" (Sistema TCC) ou "dnd" (D&D 2024).'.format(sistema))
    return valor


@mcp.tool(annotations=LEITURA)
async def ler_regras_de_criacao(sistema: str, completo: bool = False) -> dict[str, Any]:
    """O que se escolhe antes de tudo para criar uma ficha pelas regras.
    `sistema`: "tcc" ou "dnd" (D&D 2024).

    TCC: classes (PV, PE, perícias, níveis de Poder Geral/Habilidade,
    truques), truques, origens, perícias, Poderes Gerais com requisitos, a
    classe personalizada e as regras de atributo. D&D: classes, espécies,
    antecedentes, conjunto padrão, compra de pontos, tendências e XP.

    As descrições vêm curtas; `completo=true` traz inteiras (maior). Use
    para conversar com o usuário sobre o conceito; depois,
    `ver_escolhas_da_criacao`."""
    params = {"completo": "1"} if completo else None
    return await _get(f"/personagem/ia/criacao/{_sistema(sistema)}/", params)


@mcp.tool(annotations=LEITURA)
async def ver_escolhas_da_criacao(
    sistema: str, conceito: dict[str, Any] | str, completo: bool = False
) -> dict[str, Any]:
    """As escolhas do nível 1 para um conceito, montadas pelo app (nada é
    gravado). Mesmo formato das de `ver_proximo_nivel`.

    TCC: {"classe": "Combatente", "truque": "Poderoso", "origem": "Atleta",
          "atributos": {"Agi": 2, "For": 3, "Int": 1, "Pre": 1, "Vig": 2}}
    D&D: {"classe": "Mago", "especie": "Elfo", "antecedente": "Sábio"}
         (com "atributos" e "bonus_antecedente", os talentos que pedem
         atributo já vêm filtrados).

    Cada escolha tem `id`, `titulo`, `quantidade` e `opcoes` (o `valor` é o
    que se responde); uma opção com `subescolhas` pede mais se for escolhida.
    `textos` diz o que mais a criação pede (nome, Técnica, Habilidade...).
    Mostre as opções ao usuário e deixe ele decidir."""
    corpo = _objeto(conceito, '{"classe": ..., "truque": ..., "origem": ..., "atributos": {...}}')
    if completo:
        corpo = {**corpo, "completo": True}
    return await _post_leitura(f"/personagem/ia/criacao/{_sistema(sistema)}/escolhas/", corpo)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=False,
                                      open_world_hint=False))
async def rolar_atributos_dnd() -> dict[str, Any]:
    """Rola os atributos de uma ficha de D&D no servidor (4d6, descarta o
    menor, seis vezes). Devolve os valores e um `token`: a criação só aceita
    valores rolados com ele ({"metodo": "rolagem", "valores": {...},
    "token": ...}). Não grava nada; role só se o usuário quiser rolar."""
    return await _post_leitura("/personagem/ia/criacao/dnd/rolar-atributos/", {})


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False
    )
)
async def criar_personagem_guiado(
    sistema: str, ficha: dict[str, Any] | str, simular: bool = True
) -> dict[str, Any]:
    """Cria uma ficha do usuário no nível 1 pelas regras (TCC ou D&D 2024),
    no modo automático do app: ela já nasce pronta para `subir_nivel`.

    TCC: {"nome": "Ana", "classe": "Combatente", "truque": "Poderoso",
          "origem": "Atleta", "atributos": {"Agi": 2, "For": 3, "Int": 1, "Pre": 1, "Vig": 2},
          "escolhas": {"pericias": ["Lutar", "Percepção", "Iniciativa"], ...},
          "tecnica": {"nome": "Chamas", "descricao": "...", "mecanica": "...", "limitacoes": "..."},
          "habilidade": {"nome": "Soco Flamejante", "descricao": "..."},
          "historia": "..."}
    D&D: {"nome": "Bram", "classe": "Guerreiro", "especie": "Humano", "antecedente": "Soldado",
          "atributos": {"metodo": "padrao", "valores": {"for": 15, "des": 14, "con": 13,
                                                       "int": 12, "sab": 10, "car": 8}},
          "bonus_antecedente": {"for": 2, "con": 1}, "tendencia": "Neutro e Bom",
          "escolhas": {...}}

    `escolhas` responde as de `ver_escolhas_da_criacao` ({id: [valores]};
    "aumento": {id: {atributo: pontos}}). `campanha` (opcional) põe a ficha
    numa campanha de que o usuário participa.

    Com simular=true (padrão) nada é gravado: a resposta traz a ficha como
    ficaria. Mostre ao usuário e só chame com simular=false depois que ele
    confirmar. Conta no limite de personagens do plano. Exige o escopo
    "mundo"."""
    ficha = _objeto(ficha, '{"nome": ..., "classe": ..., "atributos": {...}, "escolhas": {...}}')
    return await _gravar(f"/personagem/ia/criacao/{_sistema(sistema)}/criar/", ficha, simular, "A ficha", PROXIMO_PASSO)


@mcp.tool(annotations=LEITURA)
async def ver_proximo_nivel(personagem: int, classe: str = "", completo: bool = False) -> dict[str, Any]:
    """O que o próximo nível de uma ficha do usuário dá e pede, pelas regras
    do sistema dela (TCC ou D&D): `ganhos` automáticos (PV, PE, bônus,
    características), `escolhas` (trilha, Poder Geral, Habilidade, atributo,
    magias, subclasse, talento...) e a `revisao` para mandar em `subir_nivel`.

    D&D: `classe` para subir em outra classe (multiclasse; as possíveis vêm
    em `classes_disponiveis`). Se a ficha foi feita à mão (ou por
    `importar_personagem`), a resposta diz como ligar o modo automático."""
    params: dict[str, Any] = {}
    if classe.strip():
        params["classe"] = classe.strip()
    if completo:
        params["completo"] = "1"
    return await _get(f"/personagem/{personagem}/ia/nivel/", params or None)


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def subir_nivel(personagem: int, nivel: dict[str, Any] | str, simular: bool = True) -> dict[str, Any]:
    """Sobe um nível numa ficha do usuário, com as escolhas de
    `ver_proximo_nivel`:

    TCC: {"escolhas": {"trilha": ["nova:Duelista"]}, "revisao": "...",
          "habilidades": {"habilidade": {"nome": "Raio", "descricao": "..."}},
          "aprimoramentos": {"aprimoramento_1": {"nome": "...", "descricao": "..."}}}
    D&D: {"classe": "Guerreiro", "escolhas": {...}, "pv_modo": "media", "revisao": "..."}

    `habilidades`/`aprimoramentos` (TCC) vão pelo id da escolha que os pede;
    a Habilidade pode vir montada por pontos ({"nome", "construcao"}, ver
    `calcular_habilidade_tcc`) ou só com nome e descrição. `pv_modo` (D&D):
    "media" ou "rolar" (a prévia usa a média; o dado só rola ao gravar).

    Com simular=true (padrão) nada é gravado: a resposta traz o antes →
    depois (PV, PE, atributos, perícias, poderes, magias...). Mostre ao
    usuário e só chame com simular=false depois que ele confirmar. Exige a
    permissão "edição das suas fichas"."""
    corpo = _objeto(nivel, '{"escolhas": {...}, "revisao": "..."}')
    return await _gravar(f"/personagem/{personagem}/ia/nivel/subir/", corpo, simular, "O nível", PROXIMO_PASSO_MUDANCAS)


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def desfazer_nivel(personagem: int, simular: bool = True, confirmar_conflitos: bool = False) -> dict[str, Any]:
    """Desfaz o último nível de uma ficha no modo automático (um por vez), e
    a ficha volta ao que era. Só com pedido do usuário.

    Com simular=true (padrão) nada muda: a resposta traz o antes → depois e
    os `conflitos` (o que foi editado à mão depois daquele nível e se
    perderia). Com conflitos, gravar exige confirmar_conflitos=true, e só
    depois de o usuário aceitar perdê-los. A criação e a ativação não se
    desfazem. Exige a permissão "edição das suas fichas"."""
    corpo = {"confirmar_conflitos": confirmar_conflitos}
    return await _gravar(f"/personagem/{personagem}/ia/nivel/desfazer/", corpo, simular, "Desfazer", PROXIMO_PASSO_MUDANCAS)


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False
    )
)
async def ativar_modo_automatico(
    personagem: int, dados: dict[str, Any] | str, simular: bool = True
) -> dict[str, Any]:
    """Liga o modo automático numa ficha feita à mão, para ela subir de
    nível pelas regras. Não muda as linhas da ficha; registra o que ela é.
    `ver_proximo_nivel` traz a sugestão lida da ficha (TCC).

    TCC: {"classe": "Combatente", "truque": "Poderoso", "origem": "Atleta", "nivel": 3,
          "resistencias": {"forte": "Fortitude", "media": "Reflexos"},
          "trilhas": [{"nome": "Duelista", "poderes": 1}]}
    D&D: {"classes": [{"classe": "Guerreiro", "nivel": 3, "subclasse": "Campeão"}],
          "especie": "Humano", "antecedente": "Soldado", "tendencia": "Neutro e Bom"}

    Com simular=true (padrão) nada muda. Confirme com o usuário antes de
    gravar: a ativação não se desfaz. Exige a permissão "edição das suas
    fichas"."""
    corpo = _objeto(dados, '{"classe": ..., "nivel": ...}')
    return await _gravar(f"/personagem/{personagem}/ia/ativar/", corpo, simular, "A ativação", PROXIMO_PASSO_MUDANCAS)


@mcp.tool(annotations=LEITURA)
async def ler_regras_de_habilidade_tcc() -> dict[str, Any]:
    """As tabelas do criador de Habilidades por pontos do Sistema TCC
    (Capítulo 5): execução, alcance, duração, alvo/área, resistência, tipos de
    dano, efeitos e o custo de cada um, e os pontos e PE por nível. Use para
    montar a `construcao` de `calcular_habilidade_tcc`."""
    return await _get("/personagem/ia/habilidades-tcc/regras/")


@mcp.tool(annotations=LEITURA)
async def calcular_habilidade_tcc(
    personagem: int, construcao: dict[str, Any] | str, nivel_maximo: int | None = None
) -> dict[str, Any]:
    """A conta de uma Habilidade do TCC montada por pontos, na ficha dada
    (DT, nível máximo e truques dela): pontos gastos, PE, erros e avisos.
    Nada é gravado. `nivel_maximo`: o do nível novo, ao subir de categoria.
    Com a conta fechada, mande {"nome", "descricao", "construcao"} em
    `subir_nivel` (habilidades) ou na criação (habilidade)."""
    corpo: dict[str, Any] = {"construcao": _objeto(construcao, '{"nivel": 1, "alcance": "curto", ...}')}
    if nivel_maximo is not None:
        corpo["nivel_maximo"] = nivel_maximo
    return await _post_leitura(f"/personagem/{personagem}/ia/habilidades-tcc/calcular/", corpo)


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
