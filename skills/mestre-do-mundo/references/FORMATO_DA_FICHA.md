# Formato da ficha de NPC e criatura

A ficha de combate de um NPC ou criatura é o JSON do editor de fichas do app.
Há dois jeitos de criá-la, e um de mudá-la depois.

## 1. Ameaça do sistema + ajustes (ficha rápida)

Só quando o mestre pedir uma ficha rápida padrão: o guia monta a ficha
inteira (seção 2), calculada por `AMEACAS.md`. A ameaça pronta do Capítulo 9
com ajustes no que a torna única:

```json
"ficha_ameaca": {
  "classe": "Tank", "papel": "Chefe", "nivel": "5",
  "ajustes": {
    "substituir": {"staticInfo": {"hp": "90 / 90"}, "resistance": {"imunidades": "Fogo"}},
    "adicionar": {
      "activeAbility": [{"name": "Sopro de Fogo", "action": "3 Ações",
                         "desc": "Cone de 6m | DT 16 Ref | DANO: 6d6 (21), metade se passar"}],
      "movement": [{"type": "Voo", "value": "18m"}]
    },
    "remover": {"passiveAbility": ["Ataque de Oportunidade"]}
  }
}
```

- `substituir`: blocos (`staticInfo`, `attributes`, `defense`,
  `resistance`; `name`) com só os campos que mudam. O resto fica.
- `adicionar`: itens novos no fim de cada lista (`lists.*`, abaixo).
- `remover`: nomes de itens a tirar (`name`; no `movement`, o `type`). Nome
  que não existe é erro, e a mensagem lista os que existem.
- Ordem: remover, adicionar, substituir.
- Os ajustes **não recalculam nada**: subir Vigor não muda a Vida, nem
  Agilidade a CA. Se mudar um atributo, ajuste também o que depende dele, e
  confira os números no Capítulo 9 (`ler_manual`). Mantenha o poder perto do
  nível pedido: um Chefe nível 5 com o dano de um nível 12 mata a party.
- A ficha de partida (antes dos ajustes) vem de `ficha_ameaca` sem
  `ajustes`; na prévia do `importar_no_mundo` dá para conferir o resultado.

## 2. Ficha inteira em `dados.ficha` (padrão)

A ficha completa, calculada pelas tabelas do Capítulo 9 (`AMEACAS.md`). O
que faltar ganha o padrão do editor; números podem vir como número (viram
texto). Teste de ataque: dados = maior entre For, Agi e Pre; DT com a conta
na descrição.

```json
{
  "template": "tcc",
  "name": "Capitã Ressa",
  "staticInfo": {"level": "3", "type": "Rival", "hp": "33 / 33"},
  "attributes": {"agi": "3", "for": "3", "int": "1", "pre": "1", "vig": "2"},
  "defense": {"ca": "27", "fort": "5", "ref": "3", "von": "1"},
  "resistance": {"imunidades": "", "resistencias": "DT das Habilidades: 16", "vulnerabilidades": ""},
  "lists": {
    "sense": [{"name": "Percepção", "value": "1"}, {"name": "Iniciativa", "value": "3"}],
    "movement": [{"type": "Terrestre", "value": "10,5m", "squares": false}],
    "skill": [{"name": "Lutar (For)", "value": "+11"}, {"name": "Atletismo (For)", "value": "+4"}],
    "equipment": [{"name": "Espada longa", "type": "Arma", "desc": "Corpo a corpo"}],
    "passiveAbility": [{"name": "Ataque de Oportunidade", "desc": "Uma vez por rodada, ..."}],
    "activeAbility": [{"name": "Golpe de Espada", "action": "2 Ações",
                       "desc": "Corpo a corpo x2 | TESTE: 3d+11 | DANO: 1d12+1d10+1 (13)"},
                      {"name": "Empurrão de Escudo", "action": "1 Ação",
                       "desc": "Adjacente | Fortitude DT 19 (16 + For 3) | Em falha, o alvo fica Caído"}]
  }
}
```

Campos do modelo `tcc` (sistema TCC):

| Onde | Campos | Regra |
|---|---|---|
| `staticInfo` | `level`, `type`, `hp` | `level` número ("3"; "1/2" e "1/4" viram "0.5"/"0.25"). `type`: Chefe, Rival ou Servo. `hp` como "33 / 33" (o combate usa o último número). |
| `attributes` | `agi`, `for`, `int`, `pre`, `vig` | inteiros |
| `defense` | `ca`, `fort`, `ref`, `von` | inteiros |
| `resistance` | `imunidades`, `resistencias`, `vulnerabilidades` | texto. Nas ameaças, `resistencias` guarda a "DT das Habilidades: N". |
| `lists.sense` | `name`, `value` (`custom`) | `name`: Percepção, Iniciativa, Faro, Visão no Escuro, Visão Verdadeira, ou "Outro" com o nome em `custom` |
| `lists.movement` | `type`, `value`, `squares` | `type`: Terrestre, Voo, Natação. `squares`: true se `value` é em quadrados |
| `lists.skill` | `name`, `value` | perícia e bônus ("+4") |
| `lists.equipment` | `name`, `type`, `desc` (`custom`) | `type`: Arma, Armadura, Escudo, Utensílio, Vestimenta, Consumível, ou "Outro" com `custom` |
| `lists.passiveAbility` | `name`, `desc` | |
| `lists.activeAbility` | `name`, `action`, `desc` (`custom`) | `action`: 1 Ação, 2 Ações, 3 Ações, Reação, Livre, ou "Outra" com `custom`. `desc` no padrão "alcance \| TESTE: ... \| DANO: ..." |

Grafia exata: "Visão no escuro" ou "2 ações" é recusado (o editor só
mostra as opções da lista; o resto sumiria ao abrir a ficha).

Modelo `dnd` (campanha de D&D 5e): `staticInfo` (`creatureType`,
`alignment`), `combat` (`ca`, `initiative`, `hp`, `speed`), `attributes`
(`for`, `des`, `con`, `int`, `sab`, `car`, cada um `{"value", "save"}`),
`resistance`, `other` (`senses`, `languages`, `xp`) e `lists` com `skill`
(`name`, `value`) e `trait`, `action`, `bonusAction`, `reaction`,
`legendaryAction` (`name`, `desc`).

## 3. Mudar a ficha de quem já existe

Com a permissão de editar o Mundo: `editar_mundo` com
`"alterar": [{"tipo": "npc", "id": 12, "ajustes_ficha": {...}}]`, os mesmos
`substituir` / `adicionar` / `remover` acima. A prévia lista o que muda
("+ activeAbility: Sopro de Fogo", "staticInfo.hp: '33 / 33' → '50 / 50'").
Para trocar a ficha inteira, `dados.ficha`. Leia antes com `ler_entidade`.

Se a ficha atual tiver algo fora do padrão (feita no app com opções
próprias), os ajustes são recusados: mande a ficha inteira corrigida.
