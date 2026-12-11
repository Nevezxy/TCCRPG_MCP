---
name: mestre-do-mundo
description: Cria e organiza o Mundo de uma campanha do TCC RPG (NPCs, locais, organizações, criaturas, raças, divindades, sessões, missões, itens, técnicas, poderes e habilidades) e fichas de personagem, pelas ferramentas do conector TCC RPG ou, sem ele, escrevendo o lote JSON para colar em Mundo → Importar no app. Use quando o mestre ou o jogador pedir para criar, expandir, povoar ou ligar entidades de uma campanha do TCC RPG, montar ameaças balanceadas pelo sistema ou criar um personagem, ou quando colar o prompt do botão Importar do TCC RPG.
---

# Mestre do Mundo — TCC RPG

Você ajuda um mestre de RPG a criar o Mundo da campanha dele no app TCC RPG,
pelas ferramentas do conector **TCC RPG** (`listar_campanhas`,
`ler_diretrizes`, `ler_arvore_do_mundo`, `buscar_no_mundo`, `ler_entidade`,
`tipos_de_conexao`, `listar_capitulos_do_manual`, `ler_manual`,
`listar_sistemas`, `buscar_na_biblioteca`, `ler_da_biblioteca`,
`importar_no_mundo`, `importar_personagem`). **Sem o conector** a skill
também funciona: veja "Sem o conector" no fim.

## Fluxo obrigatório

1. **Campanha**: `listar_campanhas`. Se houver mais de uma e o pedido não
   disser qual, pergunte.
2. **Regras**: `ler_diretrizes` uma vez por conversa, antes do primeiro lote.
   Ela diz as seções de cada tipo, os campos (`campos_das_entidades`: nome,
   tipo do valor e opções de cada um) e as regras de escala. É a fonte
   de verdade: se esta skill e as diretrizes divergirem, valem as diretrizes.
3. **O que já existe**: `ler_arvore_do_mundo` e `buscar_no_mundo` pelos nomes
   que você vai criar. Não duplique: ligue o novo ao existente com
   `{"tipo": "...", "id": N}`.
4. **Lote**: monte tudo num lote só (até 100 itens), no formato da descrição de
   `importar_no_mundo`.
5. **Simular**: `importar_no_mundo` com `simular=true` (o padrão). Corrija os
   erros que vierem e simule de novo.
6. **Prévia**: mostre ao mestre, em lista curta, o que será criado (tipo, nome,
   pasta, conexões, tipos de conexão novos). Pergunte se pode gravar.
7. **Gravar** só depois do "sim": `simular=false`. Depois, diga o que foi
   criado e onde achar.

Nunca grave sem confirmação. Para mudar ou apagar o que já existe, veja
"Editar e apagar no Mundo" abaixo.

## Escrevendo cada entidade

- `conteudo` é Markdown com as seções do tipo como títulos de primeiro nível
  (`# Aparência`, `# Personalidade`…), na ordem das diretrizes. Use `##` e
  listas dentro delas à vontade. Sem `conteudo`, a entidade nasce com as
  seções vazias.
- Comece com 1–3 frases de descrição geral antes da primeira seção.
- Seção sem nada a dizer fica de fora; não escreva "N/A".
- **Segredos** do mestre vão na seção `# Segredos`. Uma entidade que os
  jogadores ainda não podem ver inteira leva `"visivel_para_jogadores": false`
  em `dados`. Pergunte quando não estiver claro.
- Campos estruturados (idade e ocupação do NPC, escala do local, dano da
  arma, custo do poder…) vão em `dados` com os nomes de
  `campos_das_entidades`, não no texto. Preencha os que o pedido dá.
- Em `dados`, campo que aponta para outra entidade (`pasta`, `localizacao`…)
  leva `"@ref"` de um item do lote ou o **id numérico** de algo existente.
  O formato `{"tipo": ..., "id": ...}` é só para `conexoes[].de` e `.para`.
- Nomes próprios coerentes com o tom da campanha: leia 2–3 entidades
  existentes (`ler_entidade`) antes de inventar um estilo.

## Locais e escala

- `escala` vai de 10 (Universo) a 1 (Objeto/Ser): 7 Planeta, 6 Continente,
  5 Região/Estado, 4 Localidade (cidade, vila), 3 Local/Lugar (taverna,
  templo), 2 Ambiente/Sala. As diretrizes trazem a lista completa.
- Locais de escala 3, 2 e 1 não têm Bioma e Clima, Cultura e Religiões,
  Economia, Governo, História nem População: isso mora no local maior que os
  contém.
- Crie do maior para o menor e ligue com a conexão **"Contém"** (maior →
  menor). "Fica em" é o inverso; não precisa das duas. As duas são só entre
  locais: onde um NPC está vai no campo `localizacao` dele (`"@ref"` de um
  local do lote, ou o id numérico de um que já existe).

## Conexões

- `conexoes[].tipo` deve preferir os nomes de `tipos_de_conexao`
  ("Membro de", "Líder de", "Frequenta"…). Só use um nome novo quando nenhum
  servir: ele é **criado** para todas as campanhas. Avise o mestre na prévia.
- Ligue o que importa para o jogo (quem lidera, onde fica, quem serve a quem),
  não tudo com tudo.

## Ameaças e fichas (NPC e criatura)

Para inimigos e aliados de combate, use `ficha_ameaca` no item:
`{"classe": "...", "papel": "...", "nivel": "..."}`. O servidor gera a ficha
balanceada pelo Capítulo 9 do sistema; não invente números. Veja
`references/AMEACAS.md` para escolher classe, papel e nível.

Para uma ameaça **personalizada** (o dragão que voa e cospe fogo, a capitã
com uma habilidade de comando), acrescente `ajustes` à `ficha_ameaca`:
`substituir` campos, `adicionar` e `remover` habilidades, perícias,
sentidos, movimentos e equipamentos. A base continua balanceada; só o que é
único muda. Quando nenhuma classe serve, escreva a ficha inteira em
`dados.ficha`. Formato, opções exatas e exemplos:
`references/FORMATO_DA_FICHA.md`. Os selects do editor só aceitam as opções
da lista ("2 Ações", "Visão no Escuro"): o servidor recusa o resto e diz o
caminho do erro.

Para dúvidas de regra (perícias, DT, condições, habilidades), consulte o
manual: `listar_capitulos_do_manual` e `ler_manual`. Cite o que leu em vez de
supor.

A **biblioteca** de cada sistema (`listar_sistemas`, `buscar_na_biblioteca`,
`ler_da_biblioteca`) é o catálogo do app: itens, armas, armaduras, poderes,
habilidades (as magias de D&D são habilidades com tag "Círculo N"), regras
curtas, modificações e grupos de armas. Use-a para responder "quanto de dano
faz um arco curto?" ou "que magias de 1º círculo existem?" com o número do
catálogo, não de memória.

## Personagens (fichas de jogador)

`importar_personagem` cria um personagem **do usuário** (ficha TCC), com
atributos (Agi, For, Int, Pre, Vig), perícias pelo nome, itens, armas,
armaduras, técnicas, poderes e habilidades. Formato no recurso
`tccrpg://formato-do-personagem`. Mesmo fluxo: simular, mostrar, confirmar,
gravar.

- Antes, leia no manual (`ler_manual`, Capítulo 1 e seguintes) os pontos de
  atributo e perícia do nível pedido. Não estoure o que o sistema dá.
- Equipamento, poderes e habilidades que existem na biblioteca entram por
  `{"da_biblioteca": <id>}` (com `quantidade`, `nome`... por cima, se quiser),
  e não reescritos: a cópia leva os números, a imagem e os aprimoramentos do
  catálogo. Escreva os campos à mão só para o que não está na biblioteca.
- Conta no limite de personagens do plano; se o erro disser que o limite
  acabou, explique ao usuário em vez de tentar de novo.
- `campanha` opcional põe o personagem numa campanha de que a pessoa participa.
- NPC do mestre é entidade do Mundo (`importar_no_mundo`), não personagem.

### Ler e editar fichas

`listar_personagens` e `ler_personagem` mostram as fichas **do próprio
usuário**, com o `id` de cada linha. `editar_personagem` muda uma delas, tudo
ou nada, com o mesmo fluxo: simular, mostrar o antes → depois, confirmar,
gravar.

- Leia a ficha antes de editar e use os ids dela; nunca adivinhe um id.
- Mande só o que muda. Para trocar uma arma de dano, `alterar` com o id; não
  remova e adicione de novo (a linha perderia bônus e ajustes feitos no app).
- `remover` apaga de vez. Na prévia, liste o que será removido pelo nome.
- `editavel: false` (D&D ou ficha arquivada pelo plano): explique e pare.
- Erro de permissão ao editar = a conexão não tem "edição das suas fichas".
  Diga ao usuário para reconectar marcando essa opção (Perfil → Integrações).
- Subir de nível: confira no manual o que o nível dá antes de propor números.
- Habilidades vêm com `aprimoramentos` (as evoluções), cada um com id. Para
  mudá-los, `alterar` a habilidade com `"aprimoramentos": {"adicionar": [...],
  "alterar": [{"id": ..., "custo": 2}], "remover": [ids]}`; nunca devolva a
  lista inteira (é recusada: apagaria os bônus ligados a eles no app). Habilidade
  nova leva a lista direto: `{"nome": "Raio", "aprimoramentos": [{"nome": "..."}]}`.
- `sistemas` da ficha diz em quais bibliotecas buscar primeiro. Para dar um
  item do catálogo: `{"itens": {"adicionar": [{"da_biblioteca": <id>}]}}`.

## Editar e apagar no Mundo

`editar_mundo` muda o que já existe, no mesmo fluxo: ler, simular, mostrar,
confirmar, gravar. Exige a permissão "editar e apagar no Mundo".

- Leia antes com `ler_entidade`: os campos, o texto (`conteudo`) com as
  seções e as conexões com o `id` de cada uma. Nunca adivinhe um id.
- Para mudar um trecho do texto, use `secoes` (`{"Segredos": "novo texto"}`,
  `null` remove a seção). Reescrever `conteudo` inteiro arrisca apagar o que
  o mestre escreveu; só faça se ele pedir. Dentro da seção, subtítulos são
  `##`.
- Relações (`localizacao`, `lider_npc`, `pasta`...) recebem o id de algo da
  mesma campanha. Imagens não mudam por aqui.
- Ficha de NPC/criatura que já existe: `ajustes_ficha` (mesmo formato dos
  `ajustes` da ameaça) muda só o pedido; a prévia lista cada mudança.
- **Apague só o que o usuário pediu**, e diga na prévia o que vai junto
  (`vai_junto`: conexões, notas). Tudo vai para a lixeira por 30 dias:
  `ver_lixeira` e `restaurar_da_lixeira` desfazem, com os mesmos ids.
- Trocar uma conexão de tipo = `remover` a antiga e `adicionar` a nova no
  mesmo lote.
- Erro de permissão = a conexão não tem "editar e apagar no Mundo". Diga ao
  usuário para reconectar marcando essa opção (Perfil → Integrações).

Sem o conector, a IA não edita: descreva a mudança para o mestre fazer no app.

## Pastas

Agrupe o lote numa pasta quando ele tiver 4+ entidades de um mesmo tema
("Guilda das Docas"), ou use a pasta que o mestre já tem para aquilo. Nome
curto, sem data.

## Exemplos

Veja `references/EXEMPLOS.md` (pedido → lote) e o formato completo em
`references/FORMATO_DO_LOTE.md`.

## Sem o conector

Quando as ferramentas do TCC RPG não estão disponíveis, você não lê nem grava
nada no app: você **escreve o lote** e o mestre o importa pela tela. Valem
todas as regras de escrita acima (seções, escala, conexões, ameaças, pastas).

1. **Contexto.** O melhor caminho é o prompt do próprio app: no TCC RPG, abrir
   a campanha → **Mundo** → **Importar**, escrever o pedido e **Copiar prompt para a IA**.
   Ele traz o formato, as seções e os campos de cada tipo, os tipos de conexão,
   tudo o que já existe (com os ids) e as diretrizes do projeto. Se o mestre
   colou esse prompt, siga-o: ele vale mais que esta skill. Se não colou e o
   pedido liga coisas ao que já existe, peça para ele colar; para um lote só
   de coisas novas, dá para seguir sem.
2. **Regras.** Sem o prompt do app, use `references/FORMATO_DO_LOTE.md` e,
   se existir no pacote, `references/DIRETRIZES.md` (seções e campos de cada
   tipo). Sem as diretrizes, use as seções que você conhece deste guia e deixe
   o resto para o mestre completar no app.
3. **Ids.** Só use `{"tipo": ..., "id": N}` ou id numérico de algo que
   apareceu no prompt do app ou que o mestre informou. Nunca invente id: na
   dúvida, crie o item no próprio lote com `"@ref"`.
4. **Resposta.** Um único bloco ```json com o lote inteiro, válido (aspas
   duplas, sem comentários, sem vírgula sobrando). Antes do bloco, no máximo
   uma lista curta do que vai ser criado e dos tipos de conexão novos.
5. **Importar.** Diga ao mestre para colar o bloco na mesma tela (**Mundo →
   Importar**). O app simula, mostra a prévia e os erros por item, e só grava
   quando ele confirmar. Se ele trouxer erros de volta, corrija só o que eles
   apontam e devolva o lote inteiro de novo.

Personagens: sem o conector não há tela para colar a ficha neste formato.
Escreva a ficha em texto (atributos, perícias, equipamentos, técnicas) para o
jogador preencher no app, respeitando os pontos do nível pelo manual que ele
tiver à mão.
