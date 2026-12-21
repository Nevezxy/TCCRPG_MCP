# Itens, armas, armaduras e loot

Se a campanha tiver um documento de ranks e valores (ex.: "LOOT - RANKS E
VALOR DOS ITENS") e um tutorial de criação de itens, **eles mandam**: leia
antes com `buscar_no_mundo` / `ler_entidade`. O que segue é o padrão quando
a campanha não diz outra coisa. Item que já está na biblioteca do sistema
(`buscar_na_biblioteca`) usa os números do catálogo.

## Rank pela pontuação

Some os pontos do item:

| Fonte | Pontos |
|---|---|
| Qualidade | a do item (Comum, Trabalhada, Obra-Prima), pela tabela da campanha |
| Bônus de atributo ou resistência | cerca de 5 por +1 |
| Modificações | as da tabela de modificações |
| Efeito especial | 10 por efeito equivalente a uma Habilidade de nível 1 |

| Rank | Pontos |
|---|---|
| Bronze | 0–9 |
| Prata | 10–19 |
| Ouro | 20–29 |
| Platina | 30–49 |
| Diamante | 50–69 |
| Imortal, Chosen | acima, pelas faixas da campanha |

Recalcule o rank a **cada mudança** que o mestre pedir (reduzir um bônus de
+2 para +1, trocar a qualidade…) e mostre a nova conta.

## Campos

- `qualidade` junta qualidade e rank: `"Trabalhada - Ouro"`,
  `"Obra-Prima - Platina"`.
- `valor` fica dentro da faixa do rank **e** do tipo de item. Valor relativo
  por categoria: Arma > Armadura/Escudo > Utensílio/Vestimenta >
  Equipamentos Gerais > Consumíveis.
- Arma ou armadura vai na subpasta do seu rank (ver "Organização" no guia).

## Conferência antes de propor

Confira rank e valor de cada item contra as regras e sinalize, em destaque:

- tabela sem faixa para aquele rank e tipo (ex.: armadura Imortal): o valor
  é **estimado**, diga isso;
- texto ou requisitos iguais entre itens diferentes (possível cópia);
- classe de peso que não bate com a fórmula de defesa da armadura.

## Tabelas de loot

- Uma tabela por rank, com as chances em **d100**, na ordem Arma > Armadura
  > Escudo/Utensílio-Vestimenta > Consumível > Equipamento > Modificação.
- Bronze e Prata não podem ser iguais: Bronze tem mais consumíveis e
  equipamentos; Prata, mais armas e armaduras.
- Ouro: o de um **Chefe** é multiplicado por 4. Para Rival e Servo, considere
  a divisão do loot entre 4 jogadores.
- No Mundo, o loot fica na pasta `LOOT` em no máximo 3 documentos: índice e
  recompensas por criatura; tabelas por rank; referência de ranks e valores.
