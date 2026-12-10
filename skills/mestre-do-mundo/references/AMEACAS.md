# Ameaças: classe, papel e nível

Resumo do Capítulo 9 do sistema ("Criação de Ameaças") para escolher os
parâmetros de `ficha_ameaca`. Detalhes e tabelas: `ler_manual` no Capítulo 9.

## Papel de combate (`papel`)

| Papel | Para quê |
|---|---|
| `Chefe` | Enfrenta sozinho uma party de até 4 jogadores do mesmo nível. Combate longo e perigoso. |
| `Rival` | Duelo um contra um com um jogador do mesmo nível. |
| `Servo` | Aparece em grupo, como apoio. Quatro servos de nível 1 equivalem a uma party de nível 5. |

## Classe (`classe`)

| Classe | Perfil |
|---|---|
| `Guerreiro` | Dano direto e pressão: mais Ataque e Defesa, menos Resistência e DT. |
| `Tank` | Linha de frente: mais Vida e Defesa, menos atributos e DT. |
| `Assassino` | Muito dano em pouco tempo: mais Dano e Ataque, menos Vida e Defesa. |
| `Suporte` | Cura, fortalece e conjura: DT bem mais alta, menos Vida e Defesa. |

## Nível (`nivel`)

`"1/4"`, `"1/2"` e `"1"` a `"20"`, como texto. Categoria de desafio:
1/4–1/2 Buxa, 1–5 Iniciante, 6–10 Mediano, 11–15 Avançado, 16–20 Supremo.

## Como escolher

- Pergunte (ou deduza da campanha) o nível da party e quantos jogadores são.
- Chefe de fim de arco: `Chefe` no nível da party.
- Capanga, guarda, enxame: `Servo`, alguns níveis abaixo, em grupo.
- Rival recorrente de um personagem: `Rival` no nível dele.
- A classe segue a ficção: o curandeiro da seita é `Suporte`; o
  guarda-costas, `Tank`.
- NPC que não luta não precisa de `ficha_ameaca`.
- O que a ameaça tem de único (voo, sopro, imunidade, habilidade de
  comando) vai em `ajustes`, sem trocar a classe: ver `FORMATO_DA_FICHA.md`.
