# Exemplos: pedido → lote

## "Crie a guilda de ladrões das Docas de Varenna, com a líder e dois capangas"

Antes: `ler_arvore_do_mundo` mostrou as pastas `NPC'S/NÍVEL 4` (id 21) e
`NPC'S/NÍVEL 6` (id 23); `buscar_no_mundo("Docas")` achou o local 31;
`tipos_de_conexao` tem "Membro" e "LOCAL". A Ilsa leva a ficha completa em
`dados.ficha` (formato em `FORMATO_DA_FICHA.md`, cálculo em `AMEACAS.md`),
omitida aqui.

```json
{
  "entidades": [
    {"ref": "guilda", "tipo": "organizacao", "dados": {
      "nome": "Mãos de Sal", "visivel_para_jogadores": false,
      "conteudo": "Guilda de contrabandistas que controla o cais à noite.\n\n# Objetivos\nDominar a rota do sal...\n\n# Segredos\nPaga propina ao capitão da guarda."
    }},
    {"ref": "ilsa", "tipo": "npc", "dados": {
      "nome": "Ilsa Maré-Negra", "apelido": "A Maré", "idade": 41, "ocupacao": "Líder da guilda",
      "pasta": 23, "localizacao": 31, "visivel_para_jogadores": false,
      "conteudo": "Líder da guilda, ex-marinheira.\n\n# Personalidade\nFria, paciente...\n\n# Maior Desejo\nComprar um título de nobreza.",
      "ficha": {"template": "tcc", "name": "Ilsa Maré-Negra", "staticInfo": {"level": "6", "type": "Chefe"}}
    }},
    {"ref": "c1", "tipo": "npc", "dados": {"nome": "Bruto", "pasta": 21, "localizacao": 31, "visivel_para_jogadores": false}},
    {"ref": "c2", "tipo": "npc", "dados": {"nome": "Fiapo", "pasta": 21, "localizacao": 31, "visivel_para_jogadores": false}}
  ],
  "conexoes": [
    {"de": "@ilsa", "para": "@guilda", "tipo": "Membro"},
    {"de": "@c1", "para": "@guilda", "tipo": "Membro"},
    {"de": "@c2", "para": "@guilda", "tipo": "Membro"},
    {"de": "@guilda", "para": {"tipo": "local", "id": 31}, "tipo": "LOCAL"}
  ]
}
```

Prévia ao mestre: "1 organização e 3 NPCs, todos ocultos para os jogadores.
Ilsa: Chefe nível 6 (ficha no documento anexo), pasta NÍVEL 6; capangas na
NÍVEL 4. 4 conexões, nenhum tipo novo. Gravar?" Com fichas completas, os
capangas iriam numa segunda chamada.

## "Monte a cidade de Pedra-Funda com três bairros"

Crie do maior para o menor: a cidade com `"escala": 4` (Localidade) e os
bairros com `"escala": 3`, ligados com "Contém" da cidade para cada bairro.
Se a região onde a cidade fica já existe (escala 5), ligue região → cidade
com "Contém" também. No máximo 4 pontos de interesse por local.

## "Monte a sala do altar com o que dá para investigar"

Uma `local` com `"escala": 2`. O altar e o baú são escala 1: viram seções
`##` com a tabela `Perícia | DT | Descrição` e o contexto para o Mestre
dentro de `# Peculiaridades`, não locais próprios.

## "Prepare a sessão 4: emboscada na estrada"

Uma `sessao` com `# Resumo` e `# Eventos Importantes`, as criaturas da
emboscada na pasta de inimigos, com ficha (Servos no nível da party, um Rival
como líder), e conexões da sessão para o local da estrada.
