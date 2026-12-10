# Exemplos: pedido → lote

## "Crie a guilda de ladrões das Docas de Varenna, com a líder e dois capangas"

Antes: `buscar_no_mundo("Docas")` achou o local `{"tipo": "local", "id": 31}`;
`tipos_de_conexao` tem "Membro de" e "Líder de".

```json
{
  "pastas": [{"ref": "pasta", "nome": "Guilda das Docas"}],
  "entidades": [
    {"ref": "guilda", "tipo": "organizacao", "dados": {
      "nome": "Mãos de Sal", "pasta": "@pasta",
      "conteudo": "Guilda de contrabandistas que controla o cais à noite.\n\n# Objetivos\nDominar a rota do sal...\n\n# Segredos\nPaga propina ao capitão da guarda."
    }},
    {"ref": "ilsa", "tipo": "npc", "dados": {"nome": "Ilsa Maré-Negra", "pasta": "@pasta",
      "localizacao": 31,
      "conteudo": "Líder da guilda, ex-marinheira.\n\n# Personalidade\nFria, paciente...\n\n# Maior Desejo\nComprar um título de nobreza."},
     "ficha_ameaca": {"classe": "Assassino", "papel": "Chefe", "nivel": "6"}},
    {"ref": "c1", "tipo": "npc", "dados": {"nome": "Bruto", "pasta": "@pasta"},
     "ficha_ameaca": {"classe": "Tank", "papel": "Servo", "nivel": "4"}},
    {"ref": "c2", "tipo": "npc", "dados": {"nome": "Fiapo", "pasta": "@pasta"},
     "ficha_ameaca": {"classe": "Guerreiro", "papel": "Servo", "nivel": "4"}}
  ],
  "conexoes": [
    {"de": "@ilsa", "para": "@guilda", "tipo": "Líder de"},
    {"de": "@c1", "para": "@guilda", "tipo": "Membro de"},
    {"de": "@c2", "para": "@guilda", "tipo": "Membro de"}
  ]
}
```

Prévia ao mestre: "1 pasta, 1 organização, 3 NPCs (Ilsa: Chefe Assassino 6;
capangas: Servos 4), 3 conexões. Ilsa fica nas Docas. Gravar?"

## "Monte a cidade de Pedra-Funda com três bairros"

Crie do maior para o menor: a cidade com `"escala": 4` (Localidade) e os
bairros também como Localidade ou, se forem só um ponto, `"escala": 3`,
ligados com "Contém" da cidade para cada bairro. Se a região onde a cidade
fica já existe (escala 5), ligue região → cidade com "Contém" também.

## "Prepare a sessão 4: emboscada na estrada"

Uma `sessao` com `# Resumo` e `# Eventos Importantes`, as criaturas da
emboscada com `ficha_ameaca` (Servos no nível da party, um Rival como líder)
e conexões da sessão para o local da estrada.
