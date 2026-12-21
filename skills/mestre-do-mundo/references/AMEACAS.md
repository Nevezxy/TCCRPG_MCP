# Ameaças: como montar a ficha

Resumo da seção "Criação de Ameaças" do **Capítulo 9 – Mestre**
(`ler_manual("Capítulo 9")`), mais as convenções deste guia. Os números vêm
sempre das **Tabelas de Balanceamento** do manual (uma por papel: Chefe,
Rival, Servo); nunca de memória e nunca das tabelas de dano de Habilidade
de jogador. Formato da ficha: `FORMATO_DA_FICHA.md` (`dados.ficha`, modelo
`"tcc"`).

## 1. Papel, nível e categoria

| Papel | Para quê |
|---|---|
| Chefe | Enfrenta sozinho uma party de até 4 jogadores do mesmo nível. Combate longo e perigoso. |
| Rival | Duelo um contra um com um jogador do mesmo nível. |
| Servo | Aparece em grupo, como apoio. Quatro servos de nível 1 equivalem a uma party de nível 5. |

Nível e categoria seguem o pedido: nível 1 é **Iniciante** (não 1/2).
Categorias: 1/4–1/2 Buxa, 1–5 Iniciante, 6–10 Mediano, 11–15 Avançado,
16–20 Supremo.

- Chefe de fim de arco: Chefe no nível da party.
- Capanga, guarda, enxame: Servo, em grupo.
- Rival recorrente de um personagem: Rival no nível dele.
- NPC que não luta não precisa de ficha (fica sem nível).

## 2. Classe

A classe muda linhas da tabela ("passos") e pontos. Um passo = usar o valor
da linha de cima ou de baixo só naquela característica; o resto fica na
linha do nível. Fora da tabela, use o limite.

| Classe | Perfil | Ajustes |
|---|---|---|
| Guerreiro | Dano direto e pressão | Ataque e Defesa +2; Resistências e DT −2 |
| Tank | Linha de frente | Vida +1 passo, Defesa +2; Atributos e DT −1 passo |
| Assassino | Muito dano em pouco tempo | Dano Médio +1 passo, Ataque +2; Vida −1 passo, Defesa −2 |
| Suporte | Cura, fortalece, conjura | DT +4; Vida −1 passo, Defesa −2 |

A classe também orienta a ficha: o número de Habilidades por categoria
(abaixo), a escolha dos atributos e o que as Habilidades fazem.

## 3. Atributos e o que eles mudam

- Todos começam em 1; a coluna ATRIBUTOS da tabela é o número de pontos
  **a mais** para distribuir.
- Regra da casa: na categoria **Iniciante**, nenhum atributo passa de **3**.
- Agilidade: soma no deslocamento (padrão 7,5m + Agi) e na Defesa
  (`Defesa N + Agi`).
- Força: soma no dano corpo a corpo, multiplicada pela categoria (Iniciante
  ×2, Mediano ×4, Avançado ×6, Supremo ×8). Rival usa a metade; Servo, 1/5.
  À distância, a Agilidade faz o mesmo com metade do bônus.
- Presença: soma no dano de Habilidades, com os mesmos multiplicadores.
- Intelecto: perícias extras (Intelecto + 2, +2 por categoria depois de
  Buxa) e o comportamento em combate (1 Instintivo … 6 Gênio).
- Vigor: entra na Vida (`Vida N + Vig × k` da tabela) e cada ponto faz a RD
  valer para mais um tipo de dano.

## 4. Vida, Defesa, Resistências e Sentidos

- Vida, Defesa e Resistências (Forte / Média / Fraca para Fortitude,
  Reflexos e Vontade) saem da linha do nível, com os passos da classe.
- Percepção e Iniciativa: uma recebe o valor da resistência Média e a outra
  o da Fraca, conforme o conceito.
- **RD** (Redução de Danos) pela categoria: Buxa 2, Iniciante 5, Mediano 10,
  Avançado 20, Supremo 40. Confira a RD e a quantidade de tipos de dano que
  ela cobre (pelo Vigor) em toda ficha.

## 5. Ataque (teste)

- Em ataques básicos e Habilidades, use o **maior entre For, Agi e Pre**
  (Pre para conjuradores). O número de dados do teste é o valor desse
  atributo; o bônus é o ATK da tabela (com o ajuste da classe).
  Ex.: Agi 3 e ATK +10 → `TESTE: 3d+10`.
- Ataques secundários (que complementam o principal): ATK −2.

## 6. Dano

- Use o **Dano Médio** da tabela do papel. Ele vale para um ataque de
  **2 Ações = 100%**; 1 Ação = 50%; 3 Ações = 150% (±50% por ação).
- Quando combinar com o conceito, divida o dano em vários golpes: "Corpo a
  corpo x2" com metade do Dano Médio em cada um.
- Habilidades em área ou com vários alvos causam **menos** dano que as de
  alvo único.
- Escreva os dados e a média: `DANO: 4d10 (22)`.

## 7. DT das Habilidades

DT final = **DT da tabela** (linha do nível do papel, com o ajuste da
classe) **+ atributo-chave** do tipo da Habilidade:

| Tipo | Exemplos | Atributo-chave |
|---|---|---|
| Atlética | derrubar, empurrar, arremessar | o maior entre Agi e For |
| Fisiológica | sopros, venenos, doenças | Vig |
| Controle / mental | condições mentais, dano psíquico | Pre |
| Magia | conjurações | o maior entre Int e Pre |

Na dúvida sobre o tipo, trate como Magia. Mostre a conta no texto:
"Fortitude DT 21 (18 + For 3)".

## 8. Habilidades

- Quantidade: Chefe tem **duas** Habilidades por categoria; Rival e Servo,
  **uma**. A cada categoria o nível da Habilidade sobe 1. Confira o total
  pelo nível e pela classe; a quantidade de NPCs e de Habilidades por ficha
  segue o pedido, não é fixa.
- O Capítulo 5 é das Habilidades de jogador: use-o só para consultar regras.
  Importa mais o resultado em jogo do que seguir o capítulo à risca.
- Varie o custo: 1 Ação, 2 Ações, 3 Ações, Reação, passiva. Quanto mais
  ações, mais forte. Não deixe tudo em 2 Ações.
- Habilidade sem dano compensa as ações gastas com outros efeitos
  (condição, deslocamento, cura, proteção).
- Elementos e Habilidades temáticas são **novos e balanceados**: não
  reaproveite os que já existem nos documentos da campanha.
- Condições: use as do Capítulo 7, com o nome exato e o grau ("Agarrado I").
  Pode criar uma condição nova se descrever o efeito, ou defini-la como
  combinação das existentes ("Envenenado = Doente + Fraco + Lento no mesmo
  grau").
- Habilidades gerais prontas do Capítulo 9 (Ataque de Oportunidade, Ataque
  Furtivo, Cura Acelerada, Redução de Danos, Voo…) entram com o valor da
  categoria.

## 9. Mudanças em fichas existentes

- **Subir de nível** (ex.: Rival 1 → Rival 2): recalcule Vida, Ataque,
  Defesa, Resistências, DT e dano pela tabela e pela classe, e entregue um
  documento comparando antes e depois antes de gravar.
- **Trocar o elemento** de um NPC: atualize o texto e a ficha, troque a
  Habilidade temática e recalcule a DT.
- Mudou a regra (ex.: a DT de um tipo)? Aplique só nas entidades indicadas,
  e proponha auditar as outras que usam a mesma regra.

## Modelos de referência

Se a campanha tiver uma pasta de NPCs modelo, use só os textos (`.md`) como
referência de estilo; ignore as imagens de ficha.
