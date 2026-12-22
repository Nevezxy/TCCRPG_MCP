"""Ferramentas do MCP contra a API simulada (respx).

O que importa testar aqui é o contrato com o backend (rotas, corpo, como os
erros voltam para a IA); as regras em si são testadas no backend.
"""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
import respx
from mcp.server.mcpserver.exceptions import ToolError

from tccrpg_mcp import servidor
from tccrpg_mcp.cliente import ApiTccrpg, ErroDeConfiguracao

API = "http://api.test"
CHAVE = "tccrpg_chave-de-teste"


@pytest.fixture
def api():
    with respx.mock(base_url=API, assert_all_called=False) as mock:
        servidor.usar_api(ApiTccrpg(API, CHAVE))
        yield mock
    servidor.usar_api(None)


def chamar(nome, **argumentos):
    resultado = asyncio.run(servidor.mcp.call_tool(nome, argumentos))
    estruturado = resultado.structured_content
    return estruturado.get("result", estruturado) if isinstance(estruturado, dict) else estruturado


def test_manda_a_chave_no_cabecalho(api):
    rota = api.get("/campanha/").respond(200, json=[])
    chamar("listar_campanhas")
    assert rota.calls.last.request.headers["Authorization"] == f"Token {CHAVE}"


def test_listar_campanhas_resume(api):
    api.get("/campanha/").respond(200, json=[
        {"id": 7, "nome": "Varenna", "mestre_info": {"username": "rafa"}, "descricao": "x" * 500, "anotacoes": "segredo"},
    ])
    [campanha] = chamar("listar_campanhas")
    assert campanha == {"id": 7, "nome": "Varenna", "mestre": "rafa", "descricao": "x" * 300}


def test_arvore_sem_campos_de_desenho_e_com_as_pastas(api):
    api.get("/campanha/7/arvore/").respond(200, json={"entidades": [
        {"tipo": "npc", "id": 1, "nome": "Ilsa", "pasta": 3, "icone": "x", "cor": "#fff", "ordem": 0,
         "visivel_para_jogadores": False},
    ]})
    api.get("/campanha/7/pastas/").respond(200, json=[
        {"id": 3, "nome": "INIMIGOS", "pasta_pai": None, "cor": "#000", "subpastas_count": 0},
    ])
    assert chamar("ler_arvore_do_mundo", campanha=7) == {
        "total": 1,
        "entidades": [{"tipo": "npc", "id": 1, "nome": "Ilsa", "pasta": 3, "visivel_para_jogadores": False}],
        "pastas": [{"id": 3, "nome": "INIMIGOS", "pasta_pai": None, "icone": None, "cor": "#000", "ordem": None,
                    "visivel_para_jogadores": None}],
    }


def test_arvore_sem_permissao_nas_pastas_ainda_responde(api):
    api.get("/campanha/7/arvore/").respond(200, json={"entidades": []})
    api.get("/campanha/7/pastas/").respond(401, json={"detail": "Rota fora do alcance."})
    resultado = chamar("ler_arvore_do_mundo", campanha=7)
    assert resultado["pastas"] is None
    assert "id de pasta" in resultado["aviso"]


def test_busca_passa_o_termo(api):
    rota = api.get("/campanha/7/busca/").respond(200, json=[{"tipo": "local", "id": 2, "nome": "Docas", "snippet": ""}])
    assert chamar("buscar_no_mundo", campanha=7, termo="  docas ")[0]["nome"] == "Docas"
    assert rota.calls.last.request.url.params["q"] == "docas"


def test_busca_vazia_nem_chama_a_api(api):
    with pytest.raises(ToolError, match="termo"):
        chamar("buscar_no_mundo", campanha=7, termo="  ")


@pytest.mark.parametrize("tipo,caminho", [("npc", "npcs"), ("local", "locais"), ("itemcampanha", "itens-campanha")])
def test_ler_entidade_usa_a_rota_do_tipo(api, tipo, caminho):
    api.get(f"/campanha/{caminho}/5/").respond(200, json={"id": 5, "nome": "X"})
    assert chamar("ler_entidade", tipo=tipo, id=5)["id"] == 5


def test_ler_entidade_de_tipo_nao_importavel(api):
    with pytest.raises(ToolError, match="mapa"):
        chamar("ler_entidade", tipo="mapa", id=1)


def test_manual_por_titulo_vira_texto(api):
    conteudo = {"type": "doc", "content": [
        {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "DT"}]},
        {"type": "paragraph", "content": [{"type": "text", "text": "Fácil é 10."}]},
        {"type": "bulletList", "content": [
            {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Difícil: 20"}]}]},
        ]},
    ]}
    api.get("/sistema/manual-rpg/").respond(200, json={"capitulos": [
        {"id": "a", "titulo": "Introdução", "ordem": 1, "conteudo": {}},
        {"id": "b", "titulo": "Perícias e Testes", "ordem": 2, "conteudo": conteudo},
    ]})
    capitulo = chamar("ler_manual", capitulo="perícias")
    assert capitulo["titulo"] == "Perícias e Testes"
    assert capitulo["texto"] == "## DT\n\nFácil é 10.\n\n- Difícil: 20"


def test_manual_titulo_inexistente_lista_os_capitulos(api):
    api.get("/sistema/manual-rpg/").respond(200, json={"capitulos": [{"id": "a", "titulo": "Introdução"}]})
    with pytest.raises(ToolError, match="Introdução"):
        chamar("ler_manual", capitulo="Magia")


def test_importar_simula_por_padrao(api):
    rota = api.post("/campanha/7/mundo/importar/").respond(200, json={
        "simulado": True, "criados": {"ilsa": {"tipo": "npc", "id": None, "nome": "Ilsa"}}, "conexoes": 0, "avisos": [],
    })
    lote = {"entidades": [{"ref": "ilsa", "tipo": "npc", "dados": {"nome": "Ilsa"}}]}
    resultado = chamar("importar_no_mundo", campanha=7, lote=lote)
    assert json.loads(rota.calls.last.request.content) == {**lote, "simular": True}
    assert resultado["simulado"] is True
    assert "simular=false" in resultado["proximo_passo"]


def test_importar_aceita_o_lote_em_texto_json(api):
    rota = api.post("/campanha/7/mundo/importar/").respond(200, json={"simulado": True, "criados": {}})
    lote = {"entidades": [{"ref": "ilsa", "tipo": "npc", "dados": {"nome": "Ilsa"}}]}
    chamar("importar_no_mundo", campanha=7, lote=json.dumps(lote))
    assert json.loads(rota.calls.last.request.content) == {**lote, "simular": True}


def test_lote_truncado_pede_para_reenviar_sem_chamar_a_api(api):
    rota = api.post("/campanha/7/mundo/importar/").respond(200, json={})
    with pytest.raises(ToolError, match="truncado"):
        chamar("importar_no_mundo", campanha=7, lote='{"entidades": [{"ref": "ilsa", "tipo": "np')
    assert not rota.called


def test_json_invalido_no_meio_diz_onde(api):
    with pytest.raises(ToolError, match="linha 1, coluna"):
        chamar("editar_mundo", campanha=7, mudancas='{"alterar": [}, "apagar": []}')


def test_lote_cortado_fora_de_um_texto_tambem_e_truncado(api):
    with pytest.raises(ToolError, match="truncado"):
        chamar("importar_personagem", ficha='{"personagem": {"nome": "Ilsa"}')


def test_importar_de_verdade(api):
    rota = api.post("/campanha/7/mundo/importar/").respond(201, json={"simulado": False, "criados": {}, "conexoes": 0, "avisos": []})
    resultado = chamar("importar_no_mundo", campanha=7, lote={"entidades": []}, simular=False)
    assert json.loads(rota.calls.last.request.content)["simular"] is False
    assert "proximo_passo" not in resultado


def test_erros_do_lote_voltam_por_item(api):
    api.post("/campanha/7/mundo/importar/").respond(400, json={"erros": {
        "entidades[0].dados": {"nome": ["Este campo é obrigatório."], "ficha": {"lists": ["Precisa ser objeto."]}},
        "conexoes[0].tipo": ['Tipo de conexão "Odeia" não existe.'],
    }})
    with pytest.raises(ToolError) as erro:
        chamar("importar_no_mundo", campanha=7, lote={"entidades": [{}]})
    mensagem = str(erro.value)
    assert "nada foi gravado" in mensagem
    assert "entidades[0].dados.nome: Este campo é obrigatório." in mensagem
    assert "entidades[0].dados.ficha.lists: Precisa ser objeto." in mensagem
    assert 'conexoes[0].tipo: Tipo de conexão "Odeia" não existe.' in mensagem


@pytest.mark.parametrize("status,trecho", [
    (401, "chave de integração foi recusada"),
    (403, "mestre ou um moderador"),
    (429, "60 lotes por hora"),
    (502, "Tente de novo em instantes"),
])
def test_erros_http_viram_mensagem_para_a_ia(api, status, trecho):
    api.post("/campanha/7/mundo/importar/").respond(status, json={})
    with pytest.raises(ToolError, match=trecho):
        chamar("importar_no_mundo", campanha=7, lote={})


def test_api_fora_do_ar(api):
    api.get("/campanha/").mock(side_effect=httpx.ConnectError("recusada"))
    with pytest.raises(ToolError, match="Não consegui falar"):
        chamar("listar_campanhas")


def test_sem_chave_explica_onde_criar(monkeypatch):
    servidor.usar_api(None)
    monkeypatch.delenv("TCCRPG_TOKEN", raising=False)
    with pytest.raises(ToolError, match="Perfil → Integrações"):
        chamar("listar_campanhas")


def test_chave_sem_prefixo_e_recusada():
    with pytest.raises(ErroDeConfiguracao, match="tccrpg_"):
        ApiTccrpg(API, "eyJ-um-jwt-colado-por-engano")


def test_ferramentas_que_mudam_algo():
    """O que grava simula por padrão; o que muda ou remove o que existe é
    marcado como destrutivo (o cliente pede confirmação). Apagar no Mundo só
    existe dentro de `editar_mundo`, que manda para a lixeira: nenhuma
    ferramenta apaga de vez."""
    ferramentas = {t.name: t for t in asyncio.run(servidor.mcp.list_tools())}
    gravam = {n for n, t in ferramentas.items() if not (t.annotations and t.annotations.read_only_hint)}
    assert gravam == {
        "importar_no_mundo", "importar_personagem", "editar_personagem", "editar_mundo", "restaurar_da_lixeira",
        "enviar_imagem", "enviar_imagem_da_ficha", "enviar_imagem_da_biblioteca",
        "editar_escudo_do_mestre", "editar_loja", "editar_manual", "criar_capitulo_do_manual",
        "criar_personagem_guiado", "subir_nivel", "desfazer_nivel", "ativar_modo_automatico",
    }
    destrutivas = {n for n in gravam if ferramentas[n].annotations.destructive_hint}
    assert destrutivas == {
        "editar_personagem", "editar_mundo", "enviar_imagem", "enviar_imagem_da_ficha",
        "enviar_imagem_da_biblioteca", "editar_escudo_do_mestre", "editar_loja",
        "editar_manual", "subir_nivel", "desfazer_nivel", "ativar_modo_automatico",
    }
    assert not any(p in n for n in ferramentas for p in ("excluir", "apagar", "deletar"))
    for nome in gravam - {"restaurar_da_lixeira"}:
        assert ferramentas[nome].input_schema["properties"]["simular"]["default"] is True


def test_formato_da_ficha_no_recurso_e_no_guia():
    [conteudo] = asyncio.run(servidor.mcp.read_resource("tccrpg://formato-da-ficha"))
    assert '"ajustes"' in conteudo.content and "Visão no Escuro" in conteudo.content
    assert "references/FORMATO_DA_FICHA.md" in servidor.texto_do_guia()


def test_recurso_formato_do_lote():
    [conteudo] = asyncio.run(servidor.mcp.read_resource("tccrpg://formato-do-lote"))
    assert '"entidades"' in conteudo.content


def test_importar_personagem_simula_por_padrao(api):
    rota = api.post("/personagem/importar/").respond(200, json={
        "simulado": True, "personagem": {"id": None, "nome": "Ilsa"}, "criados": {"armas": 1}, "campanha": None,
    })
    ficha = {"personagem": {"nome": "Ilsa"}, "atributos": {"Agi": 3}, "armas": [{"nome": "Adaga"}]}
    resultado = chamar("importar_personagem", ficha=ficha)
    assert json.loads(rota.calls.last.request.content) == {**ficha, "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_importar_personagem_erros_por_caminho(api):
    api.post("/personagem/importar/").respond(400, json={"erros": {
        "atributos.Sorte": ["Não existe na ficha. Use: Agi, For, Int, Pre, Vig."],
        "armas[1].nome": ["Este campo não pode ser em branco."],
    }})
    with pytest.raises(ToolError) as erro:
        chamar("importar_personagem", ficha={"personagem": {"nome": "X"}}, simular=False)
    mensagem = str(erro.value)
    assert "nada foi gravado" in mensagem
    assert "atributos.Sorte: Não existe na ficha" in mensagem
    assert "armas[1].nome:" in mensagem


def test_guia_de_criacao_vem_da_skill():
    """O conector entrega a skill sem cópia: mesmo texto, sem o cabeçalho
    YAML, com as referências junto. É só leitura."""
    resultado = chamar("ler_guia_de_criacao")
    texto = resultado if isinstance(resultado, str) else json.dumps(resultado, ensure_ascii=False)
    assert "Mestre do Mundo" in texto and "name: mestre-do-mundo" not in texto
    assert "references/AMEACAS.md" in texto and "references/EXEMPLOS.md" in texto
    assert "references/ITENS_E_LOOT.md" in texto
    [ferramenta] = [t for t in asyncio.run(servidor.mcp.list_tools()) if t.name == "ler_guia_de_criacao"]
    assert ferramenta.annotations.read_only_hint
    [conteudo] = asyncio.run(servidor.mcp.read_resource("tccrpg://guia-de-criacao"))
    assert conteudo.content == servidor.texto_do_guia()


def test_formato_do_lote_vem_da_skill():
    """Fonte única: o recurso do conector e a skill são o mesmo arquivo."""
    [conteudo] = asyncio.run(servidor.mcp.read_resource("tccrpg://formato-do-lote"))
    assert conteudo.content == servidor.FORMATO_DO_LOTE
    assert "references/FORMATO_DO_LOTE.md" in servidor.texto_do_guia()


def test_empacotar_skill(tmp_path):
    import importlib.util, zipfile
    spec = importlib.util.spec_from_file_location("empacotar", Path(__file__).parents[1] / "scripts" / "empacotar_skill.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    diretrizes = tmp_path / "d.md"
    diretrizes.write_text("# Diretrizes de teste", encoding="utf-8")
    saida = tmp_path / "skill.zip"
    modulo.empacotar(saida, diretrizes)
    with zipfile.ZipFile(saida) as zip_:
        nomes = set(zip_.namelist())
        assert {"mestre-do-mundo/SKILL.md", "mestre-do-mundo/references/FORMATO_DO_LOTE.md",
                "mestre-do-mundo/references/DIRETRIZES.md"} <= nomes
        assert zip_.read("mestre-do-mundo/SKILL.md").startswith(b"---\nname: mestre-do-mundo")


def test_ler_personagem(api):
    api.get("/personagem/ia/").respond(200, json=[{"id": 7, "nome": "Ilsa"}])
    api.get("/personagem/7/ia/").respond(200, json={"personagem": {"id": 7}, "armas": [{"id": 31}]})
    assert chamar("listar_personagens") == [{"id": 7, "nome": "Ilsa"}]
    assert chamar("ler_personagem", id=7)["armas"] == [{"id": 31}]


def test_editar_personagem_simula_por_padrao(api):
    rota = api.post("/personagem/7/ia/editar/").respond(200, json={
        "simulado": True, "personagem": {"id": 7, "nome": "Ilsa"},
        "mudancas": {"personagem": {"nivel": {"antes": 3, "depois": 4}}},
    })
    resultado = chamar("editar_personagem", id=7, mudancas={"personagem": {"nivel": 4}})
    assert json.loads(rota.calls.last.request.content) == {"personagem": {"nivel": 4}, "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_editar_personagem_erros_por_caminho(api):
    api.post("/personagem/7/ia/editar/").respond(400, json={"erros": {"armas.alterar[0]": ["32 não é um id de armas desta ficha."]}})
    with pytest.raises(ToolError) as erro:
        chamar("editar_personagem", id=7, mudancas={"armas": {"alterar": [{"id": 32, "dano": "1d6"}]}})
    assert "nada foi gravado" in str(erro.value)
    assert "armas.alterar[0]: 32 não é um id" in str(erro.value)


def test_enviar_imagem_simula_por_padrao(api):
    rota = api.post("/campanha/3/mundo/imagem/").respond(200, json={"simulado": True, "imagem_atual": None})
    resultado = chamar("enviar_imagem", campanha=3, tipo="npc", id=12, url="https://site.com/a.png")
    assert json.loads(rota.calls.last.request.content) == {
        "tipo": "npc", "id": 12, "url": "https://site.com/a.png", "simular": True,
    }
    assert "simular=false" in resultado["proximo_passo"]


def test_enviar_imagem_grava_e_devolve_a_url(api):
    rota = api.post("/campanha/3/mundo/imagem/").respond(200, json={"simulado": False, "url": "https://cdn/x.png"})
    resultado = chamar(
        "enviar_imagem", campanha=3, tipo="organizacao", id=4, base64="YWJj", campo="logo", simular=False
    )
    assert json.loads(rota.calls.last.request.content) == {
        "tipo": "organizacao", "id": 4, "base64": "YWJj", "campo": "logo", "simular": False,
    }
    assert resultado == {"simulado": False, "url": "https://cdn/x.png"}


def test_enviar_imagem_banner_ficha_e_biblioteca(api):
    casos = [
        ("enviar_imagem", {"campanha": 3, "tipo": "campanha"}, "/campanha/3/mundo/imagem/", {"tipo": "campanha"}),
        ("enviar_imagem_da_ficha", {"personagem": 9, "campo": "banner"}, "/personagem/9/ia/imagem/",
         {"parte": "personagem", "campo": "banner"}),
        ("enviar_imagem_da_ficha", {"personagem": 9, "parte": "armas", "id": 31}, "/personagem/9/ia/imagem/",
         {"parte": "armas", "id": 31}),
        ("enviar_imagem_da_biblioteca", {"tipo": "armas", "id": 7}, "/sistema/ia/biblioteca/armas/7/imagem/", {}),
    ]
    for ferramenta, argumentos, caminho, corpo in casos:
        rota = api.post(caminho).respond(200, json={"simulado": True})
        chamar(ferramenta, url="https://site.com/a.png", **argumentos)
        assert json.loads(rota.calls.last.request.content) == {
            **corpo, "url": "https://site.com/a.png", "simular": True,
        }
    with pytest.raises(ToolError, match="não existe na biblioteca"):
        chamar("enviar_imagem_da_biblioteca", tipo="../x", id=1, url="https://site.com/a.png")


def test_enviar_imagem_erro_volta_para_a_ia(api):
    api.post("/campanha/3/mundo/imagem/").respond(400, json={"erros": {"url": ["Endereço bloqueado."]}})
    with pytest.raises(ToolError, match="nada foi gravado(.|\n)*url: Endereço bloqueado"):
        chamar("enviar_imagem", campanha=3, tipo="npc", id=12, url="https://localhost/a.png")


def test_editar_mundo_aponta_para_enviar_imagem():
    ferramentas = {t.name: t for t in asyncio.run(servidor.mcp.list_tools())}
    assert "enviar_imagem" in ferramentas["editar_mundo"].description


def test_ler_entidade_traz_as_imagens_atuais(api):
    api.get("/campanha/organizacoes/4/").respond(200, json={
        "id": 4, "logo": "https://cdn/l.png", "logo_ajuste": {"escala": 1}, "imagem": None, "imagem_ajuste": None,
    })
    entidade = chamar("ler_entidade", tipo="organizacao", id=4)
    assert entidade["imagens"] == {"logo": "https://cdn/l.png", "imagem": None}
    assert entidade["logo"] == "https://cdn/l.png"


def test_editar_mundo_simula_por_padrao(api):
    rota = api.post("/campanha/3/mundo/editar/").respond(200, json={
        "simulado": True, "alterados": [], "conexoes": {"adicionadas": 0, "removidas": []},
        "apagados": [{"tipo": "npc", "id": 12, "nome": "Ilsa", "vai_junto": "1 conexão", "lixeira_id": None}],
        "avisos": [],
    })
    resultado = chamar("editar_mundo", campanha=3, mudancas={"apagar": [{"tipo": "npc", "id": 12}]})
    assert json.loads(rota.calls.last.request.content) == {"apagar": [{"tipo": "npc", "id": 12}], "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_editar_mundo_erros_por_caminho(api):
    api.post("/campanha/3/mundo/editar/").respond(400, json={"erros": {"alterar[0].dados.foto": ['"foto" imagens não mudam por aqui.']}})
    with pytest.raises(ToolError) as erro:
        chamar("editar_mundo", campanha=3, mudancas={"alterar": [{"tipo": "npc", "id": 1, "dados": {"foto": "x"}}]})
    assert "nada foi gravado" in str(erro.value)
    assert "alterar[0].dados.foto" in str(erro.value)


def test_lixeira(api):
    api.get("/campanha/3/lixeira/").respond(200, json={"dias_na_lixeira": 30, "itens": [{"id": 5, "nome": "Ilsa"}]})
    rota = api.post("/campanha/3/lixeira/5/restaurar/").respond(200, json={"restaurado": {"tipo": "npc", "id": 12}, "avisos": []})
    assert chamar("ver_lixeira", campanha=3)["itens"][0]["id"] == 5
    assert chamar("restaurar_da_lixeira", campanha=3, item=5)["restaurado"]["id"] == 12
    assert rota.called


def test_listar_sistemas(api):
    api.get("/sistema/ia/sistemas/").respond(200, json=[{"id": 1, "nome": "TCC"}])
    assert chamar("listar_sistemas") == [{"id": 1, "nome": "TCC"}]


def test_buscar_na_biblioteca_manda_so_os_filtros_dados(api):
    rota = api.get("/sistema/ia/biblioteca/").respond(200, json={"resultados": [], "total": 0})
    chamar("buscar_na_biblioteca", termo=" espada ", sistema=1)
    assert dict(rota.calls.last.request.url.params) == {"termo": "espada", "sistema": "1"}
    chamar("buscar_na_biblioteca", tipo="habilidades", tag="Círculo 3", pagina=2)
    assert dict(rota.calls.last.request.url.params) == {"tipo": "habilidades", "tag": "Círculo 3", "pagina": "2"}


def test_buscar_na_biblioteca_devolve_o_erro_da_api(api):
    api.get("/sistema/ia/biblioteca/").respond(400, json={"erro": 'Informe "termo", "tipo" ou "tag".'})
    with pytest.raises(ToolError, match="termo"):
        chamar("buscar_na_biblioteca")


def test_ler_da_biblioteca(api):
    api.get("/sistema/ia/biblioteca/armas/40/").respond(200, json={"id": 40, "nome": "Espada Longa"})
    assert chamar("ler_da_biblioteca", tipo="armas", id=40)["nome"] == "Espada Longa"


def test_ler_da_biblioteca_recusa_tipo_desconhecido_sem_chamar_a_api(api):
    with pytest.raises(ToolError, match="itens, armas"):
        chamar("ler_da_biblioteca", tipo="../usuario", id=1)
    assert not api.calls


def test_formato_do_personagem_explica_a_biblioteca():
    assert '"da_biblioteca"' in servidor.FORMATO_DO_PERSONAGEM


def test_formato_do_personagem_mostra_os_aprimoramentos():
    assert '"aprimoramentos": [{"nome": "Círculos Superiores"' in servidor.FORMATO_DO_PERSONAGEM


def test_ler_diretrizes_traz_o_catalogo_de_campos(api):
    """A IA só acerta "ocupacao" e "localizacao" se ler os nomes de algum lugar."""
    catalogo = {"comuns": {"pasta": "pasta (id ou @ref)"},
                "por_tipo": {"npc": {"ocupacao": "texto até 200", "localizacao": "local (id ou @ref)"}}}
    api.get("/campanha/ia/diretrizes/").respond(json={"texto": "...", "campos_das_entidades": catalogo})
    assert chamar("ler_diretrizes")["campos_das_entidades"] == catalogo
    [conteudo] = asyncio.run(servidor.mcp.read_resource("tccrpg://formato-do-lote"))
    assert "campos_das_entidades" in conteudo.content


# ------------------------------------------------------------- pastas


PASTAS = [
    {"id": 3, "nome": "Inimigos", "pasta_pai": None, "icone": "Skull", "cor": "#7f1d1d", "ordem": 0,
     "visivel_para_jogadores": False, "campanha": 7, "subpastas_count": 1, "criado_em": "x"},
    {"id": 4, "nome": "Covis", "pasta_pai": 3, "icone": "🐉", "cor": None, "ordem": 1,
     "visivel_para_jogadores": True, "campanha": 7, "subpastas_count": 0, "criado_em": "x"},
]
ARVORE = {"entidades": [
    {"tipo": "npc", "id": 1, "nome": "Ilsa", "pasta": 3},
    {"tipo": "local", "id": 2, "nome": "Docas", "pasta": None},
    {"tipo": "criatura", "id": 9, "nome": "Lobo", "pasta": 4},
]}


def test_listar_pastas_com_campos_e_contagens(api):
    api.get("/campanha/7/pastas/").respond(200, json=PASTAS)
    api.get("/campanha/7/arvore/").respond(200, json=ARVORE)
    resultado = chamar("listar_pastas", campanha=7)
    assert resultado["total"] == 2 and resultado["entidades_na_raiz"] == 1
    assert resultado["pastas"][0] == {
        "id": 3, "nome": "Inimigos", "pasta_pai": None, "icone": "Skull", "cor": "#7f1d1d", "ordem": 0,
        "visivel_para_jogadores": False, "subpastas": 1, "entidades": 1,
    }
    assert resultado["pastas"][1]["subpastas"] == 0 and resultado["pastas"][1]["entidades"] == 1


def test_ler_entidade_pasta_traz_o_conteudo(api):
    api.get("/campanha/pastas/3/").respond(200, json=PASTAS[0])
    api.get("/campanha/7/pastas/").respond(200, json=PASTAS)
    api.get("/campanha/7/arvore/").respond(200, json=ARVORE)
    pasta = chamar("ler_entidade", tipo="pasta", id=3)
    assert pasta["nome"] == "Inimigos" and pasta["campanha"] == 7 and "criado_em" not in pasta
    assert pasta["subpastas"] == [{"id": 4, "nome": "Covis"}]
    assert pasta["entidades"] == [{"tipo": "npc", "id": 1, "nome": "Ilsa"}]


def test_ler_entidade_pasta_sem_conteudo_ainda_responde(api):
    api.get("/campanha/pastas/3/").respond(200, json=PASTAS[0])
    api.get("/campanha/7/pastas/").respond(401, json={"detail": "Rota fora do alcance."})
    pasta = chamar("ler_entidade", tipo="pasta", id=3)
    assert pasta["id"] == 3 and "aviso" in pasta


def test_ler_entidade_tipo_invalido_lista_pasta(api):
    with pytest.raises(ToolError) as erro:
        chamar("ler_entidade", tipo="prateleira", id=1)
    assert "pasta" in str(erro.value) and "npc" in str(erro.value)


def test_editar_mundo_pastas_em_lote_simula(api):
    rota = api.post("/campanha/7/mundo/editar/").respond(200, json={"simulado": True, "alterados": []})
    mudancas = {"alterar": [{"tipo": "pasta", "ids": [3, 4], "dados": {"cor": "#1d4ed8", "icone": "shield"}}]}
    resultado = chamar("editar_mundo", campanha=7, mudancas=mudancas)
    assert json.loads(rota.calls.last.request.content) == {**mudancas, "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_cor_invalida_volta_por_campo(api):
    api.post("/campanha/7/mundo/editar/").respond(400, json={
        "erros": {"alterar[0].dados.cor": ['Cor inválida: use hex no formato #rrggbb, como "#7f1d1d".']},
    })
    with pytest.raises(ToolError) as erro:
        chamar("editar_mundo", campanha=7, mudancas={"alterar": [{"tipo": "pasta", "id": 3, "dados": {"cor": "vermelho"}}]})
    assert "nada foi gravado" in str(erro.value) and "alterar[0].dados.cor: Cor inválida" in str(erro.value)


# ---------------------------------------------------------- escudo e loja


def test_ler_escudo(api):
    api.get("/campanha/7/escudo/ia/").respond(200, json={"personagens": [], "ordem": [], "combate": None})
    assert chamar("ler_escudo_do_mestre", campanha=7)["combate"] is None


def test_editar_escudo_simula_por_padrao(api):
    rota = api.post("/campanha/7/escudo/ia/editar/").respond(200, json={"simulado": True, "mudancas": {}})
    mudancas = {"combate": {"adicionar": [{"todos_personagens": True}], "turno": "proximo"}}
    resultado = chamar("editar_escudo_do_mestre", campanha=7, mudancas=mudancas)
    assert json.loads(rota.calls.last.request.content) == {**mudancas, "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_editar_escudo_gravar_sem_proximo_passo(api):
    rota = api.post("/campanha/7/escudo/ia/editar/").respond(200, json={"simulado": False, "mudancas": {}})
    resultado = chamar("editar_escudo_do_mestre", campanha=7, mudancas='{"ordem": [2, 1]}', simular=False)
    assert json.loads(rota.calls.last.request.content) == {"ordem": [2, 1], "simular": False}
    assert "proximo_passo" not in resultado


def test_editar_escudo_sem_permissao_explica(api):
    api.post("/campanha/7/escudo/ia/editar/").respond(401, json={
        "detail": 'Esta chave não edita o Escudo do Mestre nem a Loja. Reconecte escolhendo "editar o Escudo do Mestre e a Loja".',
    })
    with pytest.raises(ToolError) as erro:
        chamar("editar_escudo_do_mestre", campanha=7, mudancas={"ordem": [1]})
    assert "Escudo do Mestre" in str(erro.value)


def test_ler_loja(api):
    api.get("/campanha/7/loja/ia/").respond(200, json={"categorias": [], "produtos": [], "compras": {"total": 0}})
    assert chamar("ler_loja", campanha=7)["compras"]["total"] == 0


def test_editar_loja_simula_por_padrao(api):
    rota = api.post("/campanha/7/loja/ia/editar/").respond(200, json={"simulado": True, "produtos": {}})
    mudancas = {"produtos": {"criar": [{"origem": {"tipo": "armacampanha", "id": 5}, "preco": 120}]}}
    resultado = chamar("editar_loja", campanha=7, mudancas=mudancas)
    assert json.loads(rota.calls.last.request.content) == {**mudancas, "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_editar_loja_recusa_saldo_por_campo(api):
    api.post("/campanha/7/loja/ia/editar/").respond(400, json={
        "erros": {"saldo": ["O conector só muda o catálogo da Loja; saldos e compras ficam como estão."]},
    })
    with pytest.raises(ToolError) as erro:
        chamar("editar_loja", campanha=7, mudancas={"saldo": {"3": 100}})
    assert "A edição da Loja tem erros; nada foi gravado" in str(erro.value)
    assert "saldo: O conector só muda o catálogo" in str(erro.value)


# ----------------------------------------------- criação guiada e nível


def test_regras_de_criacao_normaliza_o_sistema(api):
    rota = api.get("/personagem/ia/criacao/dnd/").respond(200, json={"sistema": "dnd", "classes": []})
    assert chamar("ler_regras_de_criacao", sistema="D&D")["sistema"] == "dnd"
    assert "completo" not in rota.calls.last.request.url.params
    chamar("ler_regras_de_criacao", sistema="dnd", completo=True)
    assert rota.calls.last.request.url.params["completo"] == "1"


def test_sistema_desconhecido_nem_chama_a_api(api):
    with pytest.raises(ToolError) as erro:
        chamar("ler_regras_de_criacao", sistema="gurps")
    assert '"tcc"' in str(erro.value) and '"dnd"' in str(erro.value)


def test_escolhas_da_criacao_com_erro_de_regra(api):
    api.post("/personagem/ia/criacao/tcc/escolhas/").respond(400, json={"erros": {"regra": ["Distribua exatamente 4 pontos."]}})
    with pytest.raises(ToolError) as erro:
        chamar("ver_escolhas_da_criacao", sistema="tcc", conceito={"classe": "Tank", "atributos": {}})
    assert "regra: Distribua exatamente 4 pontos." in str(erro.value)


def test_criar_personagem_guiado_simula_por_padrao(api):
    rota = api.post("/personagem/ia/criacao/tcc/criar/").respond(200, json={"simulado": True, "ficha": {}})
    resultado = chamar("criar_personagem_guiado", sistema="tcc", ficha={"nome": "Ana", "classe": "Tank"})
    assert json.loads(rota.calls.last.request.content) == {"nome": "Ana", "classe": "Tank", "simular": True}
    assert "simular=false" in resultado["proximo_passo"]


def test_ver_proximo_nivel_passa_a_classe(api):
    rota = api.get("/personagem/5/ia/nivel/").respond(200, json={"modo_automatico": "dnd", "escolhas": []})
    chamar("ver_proximo_nivel", personagem=5, classe=" Mago ")
    assert rota.calls.last.request.url.params["classe"] == "Mago"


def test_subir_nivel_simula_e_grava(api):
    rota = api.post("/personagem/5/ia/nivel/subir/").respond(200, json={"simulado": True, "mudancas": {}})
    nivel = {"escolhas": {"trilha": ["nova:Duelista"]}, "revisao": "abc"}
    assert "proximo_passo" in chamar("subir_nivel", personagem=5, nivel=nivel)
    assert json.loads(rota.calls.last.request.content) == {**nivel, "simular": True}
    chamar("subir_nivel", personagem=5, nivel=nivel, simular=False)
    assert json.loads(rota.calls.last.request.content)["simular"] is False


def test_subir_nivel_sem_permissao(api):
    api.post("/personagem/5/ia/nivel/subir/").respond(401, json={
        "detail": 'Esta chave não edita fichas. Reconecte escolhendo "edição das suas fichas".'})
    with pytest.raises(ToolError) as erro:
        chamar("subir_nivel", personagem=5, nivel={"escolhas": {}})
    assert "edição das suas fichas" in str(erro.value)


def test_desfazer_nivel_manda_a_confirmacao(api):
    rota = api.post("/personagem/5/ia/nivel/desfazer/").respond(200, json={"simulado": True, "conflitos": []})
    chamar("desfazer_nivel", personagem=5)
    assert json.loads(rota.calls.last.request.content) == {"confirmar_conflitos": False, "simular": True}
    chamar("desfazer_nivel", personagem=5, simular=False, confirmar_conflitos=True)
    assert json.loads(rota.calls.last.request.content) == {"confirmar_conflitos": True, "simular": False}


def test_ativar_e_habilidade_tcc(api):
    ativar = api.post("/personagem/5/ia/ativar/").respond(200, json={"simulado": True})
    chamar("ativar_modo_automatico", personagem=5, dados={"classe": "Tank", "nivel": 3})
    assert json.loads(ativar.calls.last.request.content)["simular"] is True
    conta = api.post("/personagem/5/ia/habilidades-tcc/calcular/").respond(200, json={"pe": 2, "erros": []})
    assert chamar("calcular_habilidade_tcc", personagem=5, construcao={"nivel": 1}, nivel_maximo=2)["pe"] == 2
    assert json.loads(conta.calls.last.request.content) == {"construcao": {"nivel": 1}, "nivel_maximo": 2}
    api.post("/personagem/ia/criacao/dnd/rolar-atributos/").respond(200, json={"valores": [15], "token": "t"})
    assert chamar("rolar_atributos_dnd")["token"] == "t"


ID_CAP = "6f1c2a3b-4d5e-4f60-8a7b-9c0d1e2f3a4b"


def test_blocos_do_manual_pelo_titulo(api):
    api.get("/sistema/manual-rpg/").respond(200, json={"capitulos": [{"id": ID_CAP, "titulo": "Perícias e Testes"}]})
    rota = api.get(f"/sistema/ia/manual/{ID_CAP}/blocos/").respond(200, json={"revisao": 3, "blocos": []})
    assert chamar("ler_blocos_do_manual", capitulo="perícias", busca=" DT ")["revisao"] == 3
    assert dict(rota.calls.last.request.url.params) == {"inicio": "1", "busca": "DT"}


def test_editar_manual_simula_por_padrao_e_aceita_lista_em_texto(api):
    rota = api.post(f"/sistema/ia/manual/{ID_CAP}/editar/").respond(200, json={"simulado": True, "mudancas": {}})
    operacoes = [{"acao": "trocar", "procurar": "DT 15", "por": "DT 12"}]
    resultado = chamar("editar_manual", capitulo=ID_CAP, revisao=3, operacoes=json.dumps(operacoes))
    assert json.loads(rota.calls.last.request.content) == {"revisao": 3, "operacoes": operacoes, "simular": True}
    assert "simular=false" in resultado["proximo_passo"]
    chamar("editar_manual", capitulo=ID_CAP, revisao=3, operacoes=operacoes, simular=False)
    assert json.loads(rota.calls.last.request.content)["simular"] is False


def test_editar_manual_erros_voltam_campo_a_campo(api):
    api.post(f"/sistema/ia/manual/{ID_CAP}/editar/").respond(400, json={"erros": {
        "operacoes[0].bloco": ["Bloco 99 não existe."],
    }})
    with pytest.raises(ToolError, match=r"nada foi gravado[\s\S]*operacoes\[0\]\.bloco: Bloco 99"):
        chamar("editar_manual", capitulo=ID_CAP, revisao=3, operacoes=[{"acao": "remover", "bloco": 99}])
    with pytest.raises(ToolError, match="cortado no fim"):
        chamar("editar_manual", capitulo=ID_CAP, revisao=3, operacoes='[{"acao": "remover", "bl')


def test_criar_capitulo_do_manual(api):
    rota = api.post("/sistema/ia/manual/capitulos/").respond(200, json={"simulado": True, "blocos": []})
    chamar("criar_capitulo_do_manual", titulo="Descanso", texto="# Descanso\n\nCurto: 1 hora.")
    assert json.loads(rota.calls.last.request.content) == {
        "titulo": "Descanso", "texto": "# Descanso\n\nCurto: 1 hora.", "simular": True,
    }


def test_guia_de_edicao_do_manual_cobre_todas_as_acoes():
    guia = chamar("ler_guia_de_edicao_do_manual")
    for acao in ("trocar", "reescrever", "remover", "titulo", "inserir_depois", "agrupar_em_colunas", "formatar",
                 "formatar_tabela", "formatar_lista", "formatar_destaque", "formatar_colunas", "pagina",
                 "inserir_linha", "inserir_coluna", "remover_linha", "remover_coluna"):
        assert f"`{acao}`" in guia, acao
    for tipo in ("paragrafo", "titulo", "item", "lista", "tabela", "destaque", "citacao", "colunas", "separador",
                 "quebra_de_coluna"):
        assert f"`{tipo}`" in guia, tipo
