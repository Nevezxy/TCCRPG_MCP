# TCC RPG — servidor MCP

Deixa uma IA (Claude, ChatGPT, Gemini, Le Chat, Cursor, VS Code...) ler o
Mundo de uma campanha do TCC RPG e **criar entidades nele** — NPCs, locais,
organizações, criaturas, sessões, missões e o resto — seguindo as diretrizes
do projeto.

Você pede, por exemplo, *"crie a guilda de ladrões das Docas de Varenna, com a
líder, dois capangas e o esconderijo"*. A IA lê as diretrizes, procura o que já
existe, monta o lote, **mostra a prévia** e só grava depois do seu "sim".

## O que a IA pode e não pode fazer

| Ferramenta | Faz | Grava? |
|---|---|---|
| `listar_campanhas` | Campanhas que a chave alcança | não |
| `ler_arvore_do_mundo` | Todas as entidades da campanha (tipo, id, nome, pasta) e as pastas (id, nome, pasta-mãe, ícone, cor, ordem, visibilidade) | não |
| `listar_pastas` | As pastas do Mundo, com ícone, cor, ordem, visibilidade e quantas subpastas/entidades cada uma tem | não |
| `buscar_no_mundo` | Busca por nome e texto | não |
| `ler_entidade` | Todos os campos de uma entidade, com a URL das imagens atuais; com tipo "pasta", a pasta e o que está nela | não |
| `tipos_de_conexao` | Tipos de conexão que já existem ("Membro", "Contém"...) | não |
| `ler_guia_de_criacao` | Como criar bem: fluxo, organização, escala, ameaças, itens e loot, exemplos (a skill abaixo) | não |
| `ler_diretrizes` | Seções, campos e regras de escala de cada tipo | não |
| `listar_capitulos_do_manual` / `ler_manual` | Regras do sistema | não |
| `listar_sistemas` | Sistemas de regras (TCC, D&D 2024...) com o tamanho da biblioteca e as tags de cada tipo | não |
| `buscar_na_biblioteca` | Busca no catálogo de itens, armas, armaduras, poderes, habilidades/magias, regras, modificações e grupos de armas (resumo paginado) | não |
| `ler_da_biblioteca` | Uma entrada inteira do catálogo, com os aprimoramentos das habilidades | não |
| `importar_no_mundo` | Cria pastas, entidades e conexões (até 100, tudo ou nada); NPC e criatura com a ficha inteira ou a ameaça pronta do sistema com ajustes. Aceita o lote como objeto ou texto JSON, e avisa quando ele chega truncado | só com `simular=false` |
| `importar_personagem` | Cria um personagem seu (ficha TCC) com atributos, perícias, itens, armas, técnicas, poderes e habilidades; o que já está na biblioteca entra copiado com `{"da_biblioteca": id}` | só com `simular=false` |
| `listar_personagens` / `ler_personagem` | Suas fichas, inteiras, com o id de cada linha | não |
| `ler_regras_de_criacao` / `ver_escolhas_da_criacao` | Para criar pelas regras (TCC ou D&D 2024): classes, origens/espécies, antecedentes, atributos e as escolhas do nível 1 de um conceito | não |
| `rolar_atributos_dnd` | Rola os atributos de D&D no servidor, com o token que a criação exige | não |
| `criar_personagem_guiado` | Cria a ficha no nível 1 pelo assistente do app (modo automático), pronta para subir de nível | só com `simular=false`; exige o escopo "mundo" |
| `ver_proximo_nivel` | O que o próximo nível dá e pede (trilha, poderes, Habilidade, atributo, magias, subclasse, talento...) | não |
| `subir_nivel` / `desfazer_nivel` | Sobe um nível com as escolhas, ou desfaz o último, com o antes → depois | só com `simular=false`; exige o escopo "fichas" |
| `ativar_modo_automatico` | Liga as regras numa ficha feita à mão, para ela subir de nível | só com `simular=false`; exige o escopo "fichas" |
| `ler_regras_de_habilidade_tcc` / `calcular_habilidade_tcc` | O criador de Habilidades por pontos do TCC e a conta de uma Habilidade na ficha | não |
| `editar_personagem` | Muda campos, atributos, perícias, status e adiciona/altera/remove itens, armas, técnicas... e os aprimoramentos das habilidades de uma ficha sua (tudo ou nada) | só com `simular=false`; exige o escopo "fichas" |
| `editar_mundo` | Muda campos e seções do texto, ajusta fichas de NPC/criatura, liga/desliga conexões e apaga entidades do Mundo; renomeia, move, recolore e apaga pastas, várias de uma vez com `ids` (tudo ou nada; apagar vai para a lixeira) | só com `simular=false`; exige o escopo "edicao" |
| `enviar_imagem` | Põe ou troca a imagem de uma entidade do Mundo (NPC, local, item, arma...) ou o banner da campanha, por URL https ou base64: PNG, JPEG ou WebP, até 2 MB e 2048x2048. A imagem antiga não vai para a lixeira | só com `simular=false`; exige o escopo "edicao" |
| `enviar_imagem_da_ficha` | O mesmo para uma ficha sua: foto, banner, fundo, token e a imagem de cada item, arma, técnica, poder e habilidade | só com `simular=false`; exige o escopo "fichas" |
| `enviar_imagem_da_biblioteca` | O mesmo para uma entrada da biblioteca do sistema. Só superusuário | só com `simular=false`; exige o escopo "mesa" |
| `ver_lixeira` / `restaurar_da_lixeira` | O que foi apagado nos últimos 30 dias (Mundo, pastas e catálogo da Loja), e trazer de volta com os mesmos ids | restaurar, sim; exige o escopo "edicao" |
| `ler_escudo_do_mestre` | O Escudo do Mestre: as fichas dos jogadores ao vivo, a ordem dos cards e o combate | não |
| `editar_escudo_do_mestre` | Reordena os cards e conduz o combate (pôr/tirar participantes, iniciativa, PV de combate, turno, o que a mesa vê). Não mexe nas fichas dos jogadores nem dá recompensas | só com `simular=false`; exige o escopo "mesa" |
| `ler_loja` | O catálogo da Loja (prateleiras e produtos), as últimas compras e quantos anúncios há no Comércio Livre | não |
| `editar_loja` | Cria, muda e apaga (para a lixeira) prateleiras e produtos: preço, estoque, à venda, ícone, cor, ligação com um equipamento do Mundo ou da biblioteca. Saldos e histórico de compras nunca mudam | só com `simular=false`; exige o escopo "mesa" |
| `ler_blocos_do_manual` | Os blocos de texto de um capítulo do manual, numerados, com onde estão (tabela, lista, colunas), o estilo de cada um, a página e a revisão | não |
| `ler_guia_de_edicao_do_manual` | As operações de `editar_manual` e os campos de cada uma | não |
| `editar_manual` | Muda texto, estrutura (tabelas e suas linhas/colunas, listas e itens, destaques, citações, seções em colunas, separadores) e visual (fonte, tamanho, cor, realce, alinhamento, recuos, espaçamento, bordas, fundo das células, largura e fundo da página) de um capítulo do Sistema RPG; entra no histórico de versões. Só superusuário | só com `simular=false`; exige o escopo "mesa" |
| `criar_capitulo_do_manual` | Capítulo novo no fim do Sistema RPG, a partir de texto com `#` para títulos. Só superusuário | só com `simular=false`; exige o escopo "mesa" |

Cada poder é uma opção que **você** marca ao conectar (ou ao criar a chave):
"edição das suas fichas" libera `editar_personagem`, `enviar_imagem_da_ficha`, `subir_nivel`,
`desfazer_nivel` e `ativar_modo_automatico`; "editar e apagar no
Mundo" libera `editar_mundo` (pastas inclusive), `enviar_imagem` e a restauração; "editar o
Escudo do Mestre e a Loja" (o "Acesso completo") libera `editar_escudo_do_mestre`
e `editar_loja` e, para o superusuário, `editar_manual`,
`criar_capitulo_do_manual` e `enviar_imagem_da_biblioteca`.
Os degraus somam: cada um inclui os anteriores. Sem marcar, a chave recusa.
Ler o Escudo e a Loja vale para qualquer chave, mas só para o mestre ou um
moderador da campanha.
**Nenhuma entidade se apaga de vez por aqui** (só a imagem trocada, como
no site): o que `editar_mundo` apaga (com as
conexões e notas que iam junto) fica 30 dias na lixeira da campanha, que o
mestre também vê no app. A chave não acessa conta, assinatura nem pagamento;
fichas de outros jogadores, de D&D ou arquivadas pelo plano não se editam.

## Jeito mais fácil: conector online (sem instalar nada)

O TCC RPG já roda este servidor em `https://<api>/mcp`, com login pela sua
conta. No app: **Perfil → Integrações → Conectar uma IA** mostra o endereço
e os passos para cada IA. Em resumo:

- **Claude** (site, desktop, celular): Configurações → Conectores → Adicionar
  conector personalizado → cole o endereço → Conectar → autorize.
- **ChatGPT**: modo desenvolvedor → criar conector com o endereço e OAuth
  (depende do plano do ChatGPT).
- **Gemini**, **Le Chat**: servidor MCP personalizado com o endereço.
- **Cursor / VS Code**: `{"url": "https://<api>/mcp"}` na configuração de MCP;
  o editor abre o login sozinho.

Para mudar o que uma IA já conectada pode fazer (por exemplo, liberar a
edição das fichas ou o Escudo do Mestre), não precisa desconectar: em
**Perfil → Integrações**, use "Permissões" na conexão. Vale na próxima
chamada da IA. O site também avisa, ao entrar, quando há permissões novas.

Faz parte dos planos pagos e do Amigo do TCC RPG. No plano grátis, use o
servidor local abaixo (com uma chave) ou "Importar no Mundo" no app.

O conector já entrega à IA o guia de criação (`ler_guia_de_criacao`, a skill
[`skills/mestre-do-mundo`](skills/mestre-do-mundo)): não precisa instalar nada.

## Servidor local (avançado)

Roda na sua máquina, com uma chave criada à mão. Útil no Claude Code, em
scripts e no plano grátis.

### 1. Crie a chave

No TCC RPG: **Perfil → Integrações → Chaves manuais → Nova chave**.

- **O que a chave pode fazer**: "Leitura e criação no Mundo" para criar;
  "Leitura, criação no Mundo e edição das suas fichas" para a IA também
  mexer nas suas fichas; "Tudo acima e editar/apagar no Mundo (com
  lixeira)" para ela também mudar o que já existe; "Tudo acima e editar o
  Escudo do Mestre e o catálogo da Loja" para ela também conduzir o combate
  e cuidar da Loja; "Só leitura" se a IA só vai consultar.
- **Campanhas**: todas, ou só as que você escolher.
- Copie a chave (`tccrpg_...`): ela aparece **uma vez só**. Guarde como senha.

### 2. Instale

Precisa de Python 3.11+. Com [uv](https://docs.astral.sh/uv/) não precisa
instalar nada à parte: os exemplos abaixo usam `uvx`, que baixa e roda.

Sem uv, num terminal dentro desta pasta:

```bash
python -m venv .venv
.venv/Scripts/pip install -e .      # Windows
# .venv/bin/pip install -e .        # macOS / Linux
```

e troque, nos exemplos, `"command": "uvx"` + `"args"` pelo caminho do
executável: `"command": "C:/caminho/TCCRPG_MCP/.venv/Scripts/tccrpg-mcp.exe"`.

As duas variáveis de ambiente:

- `TCCRPG_TOKEN`: a chave criada no passo 1.
- `TCCRPG_API_URL`: endereço da API (padrão `http://127.0.0.1:8000`, a API local).

### 3. Ligue no seu cliente

#### Claude Desktop

*Configurações → Desenvolvedor → Editar configuração* abre o
`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "tccrpg": {
      "command": "uvx",
      "args": ["--from", "C:/caminho/para/TCCRPG_MCP", "tccrpg-mcp"],
      "env": {
        "TCCRPG_API_URL": "https://sua-api.onrender.com",
        "TCCRPG_TOKEN": "tccrpg_..."
      }
    }
  }
}
```

Reinicie o Claude Desktop.

#### Claude Code

```bash
claude mcp add tccrpg --env TCCRPG_API_URL=https://sua-api.onrender.com --env TCCRPG_TOKEN=tccrpg_... -- uvx --from C:/caminho/para/TCCRPG_MCP tccrpg-mcp
```

#### Cursor

`~/.cursor/mcp.json` (ou `.cursor/mcp.json` no projeto): o mesmo bloco
`mcpServers` do Claude Desktop.

#### VS Code (Copilot)

`.vscode/mcp.json`:

```json
{
  "servers": {
    "tccrpg": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "C:/caminho/para/TCCRPG_MCP", "tccrpg-mcp"],
      "env": { "TCCRPG_API_URL": "https://sua-api.onrender.com", "TCCRPG_TOKEN": "tccrpg_..." }
    }
  }
}
```

#### Gemini CLI

`~/.gemini/settings.json`: o mesmo bloco `mcpServers` do Claude Desktop.

#### ChatGPT

O ChatGPT só aceita servidores remotos: use o conector online (acima).

> **Não ponha a chave em arquivo versionado.** Em `.vscode/mcp.json` e
> `.cursor/mcp.json` dentro de um projeto, prefira a configuração global do
> usuário, ou os campos de entrada secreta do cliente.

## Use

Exemplos de pedido:

- "Liste minhas campanhas no TCC RPG."
- "Na campanha Varenna, crie a taverna Javali Bêbado no bairro das Docas, com
  o dono e dois frequentadores."
- "Crie 5 criaturas de nível 3 para a floresta de Umbral, com ficha de ameaça."
- "Crie uma ladra nível 3 para eu jogar em Varenna, com adaga e corda."
- "O que o manual diz sobre DT de perícias?"
- "Que magias de 1º círculo o mago pode ter? Põe Mísseis Mágicos na minha ficha."
- "Adiciona uma espada longa da biblioteca no inventário da Ilsa."

A IA sempre simula primeiro e mostra o que vai criar. Se a prévia estiver
boa, responda "pode gravar".

## Problemas comuns

- **"A chave de integração foi recusada"**: a chave foi revogada, expirou,
  é "Só leitura" e você pediu para criar, ou a campanha não está entre as
  permitidas. Crie outra em Perfil → Integrações.
- **"Sem permissão"**: criar exige ser mestre ou moderador da campanha.
- **"Faz parte dos planos pagos"** (conector online): o plano da conta não
  inclui o conector. Use o servidor local com uma chave, ou "Importar no
  Mundo".
- **Demora na primeira chamada**: no plano grátis do Render a API dorme;
  a primeira resposta pode levar ~1 minuto.

## Skill "mestre-do-mundo"

[`skills/mestre-do-mundo`](skills/mestre-do-mundo) ensina a IA o fluxo (buscar
→ simular → mostrar a prévia → gravar), como escrever cada tipo de entidade,
a organização em pastas, a escala dos locais, como calcular a ficha das
ameaças pelo Capítulo 9 e como dar rank e valor a itens e loot. Não grava
nada sozinha: usa as ferramentas deste servidor.

**Com o conector, não precisa instalar**: ele entrega este mesmo texto pela
ferramenta `ler_guia_de_criacao`, e as instruções do servidor pedem que a IA o
leia antes de criar.

**Sem o conector** a skill também serve: a IA escreve o lote JSON e você cola
no app (**Mundo → Importar**), que simula, mostra a prévia e só grava quando
você confirmar. O melhor é colar na IA o prompt do botão **Copiar prompt para a IA**
dessa tela: ele traz o que já existe na campanha e as diretrizes.

Para gerar o `.zip`:

```bash
python scripts/empacotar_skill.py -o mestre-do-mundo.zip
```

(`--diretrizes ARQUIVO.md` põe as diretrizes do projeto dentro do zip, para
usar sem o prompt do app.)

- **Claude (site/desktop)**: envie o `.zip` em Configurações → Capacidades →
  Skills.
- **Claude Code**: copie a pasta `skills/mestre-do-mundo` para `~/.claude/skills/`.
- **ChatGPT, Gemini, Le Chat**: anexe ou cole o `SKILL.md` e os arquivos de
  `references/` nas instruções do projeto, GPT ou Gem.

As regras do sistema e as diretrizes não estão copiadas na skill: a IA lê as
atuais pelo servidor (`ler_diretrizes`, `ler_manual`) ou pelo prompt do app.

## Desenvolvimento

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
.venv/Scripts/python -m pytest
```

Para testar à mão: `npx @modelcontextprotocol/inspector .venv/Scripts/tccrpg-mcp.exe`.

O desenho e as decisões estão em `docs/PLANO_IA_MUNDO.md`, no repositório
do backend (Etapas 3, 4 e 6). O conector online usa este mesmo pacote: o
backend o instala fixado num commit (`requirements.txt`).
