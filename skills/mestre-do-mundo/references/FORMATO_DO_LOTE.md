# Formato do lote

Lote da importação (`importar_no_mundo`). Até 100 itens; tudo ou nada.

```json
{
  "pastas": [ {"ref": "p-guilda", "nome": "Guilda das Sombras", "pasta_pai": "@outra-pasta"} ],
  "entidades": [
    {"ref": "docas", "tipo": "local",
     "dados": {"nome": "Docas de Varenna", "pasta": "@p-guilda", "escala": 3,
               "conteudo": "# Descrição\nCais de pedra..."}},
    {"ref": "ilsa", "tipo": "npc",
     "dados": {"nome": "Ilsa Corvo", "pasta": "@p-guilda", "ocupacao": "Mestra da guilda", "localizacao": "@docas",
               "visivel_para_jogadores": false}},
    {"ref": "bruto", "tipo": "npc", "dados": {"nome": "Bruto"},
     "ficha_ameaca": {"classe": "Guerreiro", "papel": "Servo", "nivel": "3"}}
  ],
  "conexoes": [
    {"de": "@ilsa", "para": "@docas", "tipo": "LOCAL"},
    {"de": "@bruto", "para": {"tipo": "organizacao", "id": 42}, "tipo": "Membro"}
  ]
}
```

- Mande o lote como objeto. Até 100 itens, mas com fichas completas prefira
  poucos NPCs por chamada: lote grande chega truncado (reenvie inteiro).
- `ref` é um apelido temporário; "@ref" aponta para um item do mesmo lote.
  Para algo que já existe: em `conexoes`, {"tipo": "npc", "id": 12}; em
  `dados` (pasta, localizacao...), o id numérico. Ids pela busca/árvore
  (`ler_arvore_do_mundo` e `listar_pastas` trazem as pastas, com nome e id).
- `tipo`: npc, local, organizacao, criatura, raca, divindade, sessao, missao,
  evento, documento, itemcampanha, armacampanha, armaduracampanha,
  tecnicacampanha, podercampanha, habilidadecampanha. (Imagem, mapa e canva
  não são importáveis.)
- O item só tem `ref`, `tipo`, `dados` e `ficha_ameaca`. Tudo o que é da
  entidade vai em `dados`, inclusive a pasta: "pasta": "@ref-da-pasta".
- `dados` são os campos da entidade (os mesmos da tela), com os nomes de
  `ler_diretrizes` → `campos_das_entidades` (`comuns` + `por_tipo`): idade,
  ocupação e estado do NPC, por exemplo, são `idade`, `ocupacao` e
  `estado_atual`. Campo que o tipo não tem é erro (o erro lista os aceitos);
  opção inválida também (o erro lista as opções). `conteudo` é texto com
  seções "# Título"; sem `conteudo`, a entidade nasce com as seções do tipo.
- `ficha_ameaca` (npc e criatura) gera a ficha pelo Capítulo 9; se classe,
  papel ou nível forem inválidos, o erro lista as opções. Com `"ajustes"`
  (substituir/adicionar/remover) a ameaça vira personalizada; ou escreva a
  ficha inteira em `dados.ficha` (não os dois). Ver `FORMATO_DA_FICHA.md`.
- Pastas: na lista `pastas` (como no exemplo: `pasta_pai` é a mãe) ou em
  `entidades` com `"tipo": "pasta"` e os campos em `dados`, como as outras:
  `{"ref": "covis", "tipo": "pasta", "dados": {"nome": "Covis", "pasta": "@p-guilda",
  "icone": "skull", "cor": "#7f1d1d", "ordem": 2, "visivel_para_jogadores": false}}`.
  `icone` é um emoji ("🐉") ou um nome da biblioteca de ícones do app (sword,
  shield, crown, castle, map-pin, skull...): nome fora dela é erro, com os
  parecidos. `cor` é hex #rrggbb. Campos em `campos_das_entidades.pasta`.
  Antes de criar uma pasta, procure em `listar_pastas` se ela já existe.
- `visivel_para_jogadores` nasce `true` se não for mandado: mande `false`
  para o que os jogadores ainda não podem ver.
- `conexoes[].tipo`: prefira um nome de `tipos_de_conexao`. Um nome novo cria
  um tipo novo, para todas as campanhas: avise o usuário na prévia.
- Hierarquia de locais: conexão "Contém" (maior → menor) ou "Fica em", só
  entre locais. Onde um NPC está vai em `dados.localizacao`.
