# P6 e ficha, física e colisões, no nosso código

**Em resumo:** a física é a parte do jogo que faz as coisas mexerem-se como no mundo real: o disco do hóquei desliza e ressalta, as bolas da petanca rolam, travam e empurram-se umas às outras. Este ficheiro explica a matéria da aula de física (P6) tal como está no nosso código. Cada tópico entra quando o código entra; por agora há as leis de Newton, com o atrito e os choques entre círculos (ADR 0012).

Os slides são os da P6, "Physics Engine", de Diogo Gomes (19 páginas). A P6 dá as leis de Newton e a deteção de colisões; a forma de **responder** a um choque (o impulso, a restituição, o atrito) não está nos slides, e diz-se em cada sítio.

## Leis de Newton: inércia, atrito e impulsos (p.2)

### O conceito

O slide da p.2 traz as três leis do movimento de Newton:

1. **Inércia.** Sem forças, a velocidade de um corpo não muda: nem a rapidez nem a direção. Um disco no gelo perfeito deslizava para sempre.
2. **Força, massa e aceleração.** F = m·a. A mesma força acelera menos um corpo mais pesado. Empurrar um carrinho de compras vazio ou cheio com a mesma força dá velocidades diferentes.
3. **Ação e reação.** Quando um corpo empurra outro, o outro empurra-o de volta com a mesma força, em sentido contrário. No bilhar, a bola branca trava quando a outra arranca.

Num jogo, as leis aplicam-se aos bocadinhos, um passo de cada vez (1/60 s). Em cada passo:

- O **atrito** é uma força que trava. Fora dos slides: usamos o atrito de Coulomb, que tira sempre a mesma velocidade por segundo até o corpo parar.
- Um choque resolve-se com um **impulso**: em vez de uma força ao longo do tempo, uma mudança de velocidade instantânea, como uma tacada. Pela 3.ª lei, os dois corpos levam o mesmo impulso em sentidos opostos. Pela 2.ª, cada um muda de velocidade em impulso ÷ massa. Fora dos slides: a fórmula do impulso, e a **restituição**, que diz quanto o choque "devolve" (1 numa bola ideal, 0 no barro).
- Consequência das duas leis: o **momento linear**, massa × velocidade somado para os dois corpos, fica igual em qualquer choque. É assim que os testes confirmam que a física está certa.

Um exemplo pequeno, numa só dimensão, fora do nosso código (testado):

```python
def hit(m1: float, v1: float, m2: float, v2: float, e: float) -> tuple[float, float]:
    closing = v2 - v1                      # negativo: estão a aproximar-se
    j = -(1 + e) * closing / (1 / m1 + 1 / m2)
    return v1 - j / m1, v2 + j / m2

print(hit(1, 10, 1, -10, 1.0))             # (-10.0, 10.0): trocam de velocidade
print(hit(1, 30, 3, 0, 1.0))               # (-15.0, 15.0): o leve ressalta, o pesado arranca
print(hit(1, 10, 1, 0, 0.0))               # (5.0, 5.0): barro, seguem juntos
```

- `closing` é a velocidade de um vista pelo outro: negativa se estão a aproximar-se.
- `j` é o impulso. O `(1 + e)` para a aproximação (o 1) e cria o afastamento (a restituição `e`).
- `v1 - j / m1` e `v2 + j / m2`: o mesmo impulso com sinais opostos (3.ª lei), dividido pela massa de cada um (2.ª lei).
- No segundo caso, o momento antes é 1 × 30 = 30, e depois é 1 × (−15) + 3 × 15 = 30.

### Onde está no nosso código

- `party/physics/body.py`: o `Body` tem a massa, a restituição e o atrito, e a `inverse_mass` (1 ÷ massa, e 0 nas paredes). Explicação em [`codigo/party/physics/body.md`](codigo/party/physics/body.md).
- `party/physics/world.py`: o `step` aplica o atrito, move os corpos, procura os choques entre círculos e resolve-os com impulsos. Explicação em [`codigo/party/physics/world.md`](codigo/party/physics/world.md).

O coração é o `_resolve`, que é o exemplo de cima em duas dimensões, ao longo da normal do choque:

```python
    closing_speed = (b.vx - a.vx) * normal_x + (b.vy - a.vy) * normal_y
    if closing_speed < 0.0:
        restitution = min(a.restitution, b.restitution)
        impulse = -(1.0 + restitution) * closing_speed / inverse_total
        a.vx -= impulse * inverse_a * normal_x
        a.vy -= impulse * inverse_a * normal_y
        b.vx += impulse * inverse_b * normal_x
        b.vy += impulse * inverse_b * normal_y
```

- A **normal** é a direção do choque, de `a` para `b`, com comprimento 1. O produto escalar com a diferença das velocidades dá a velocidade de aproximação ao longo dela.
- `-=` num e `+=` no outro: 3.ª lei. `inverse_a` e `inverse_b`: 2.ª lei. Uma parede tem `inverse_mass` 0 e não se mexe, sem casos especiais.
- Depois do impulso, os corpos afastam-se pela profundidade da sobreposição, na mesma proporção (`world.md`).

O atrito fica no `_apply_friction`, antes de o corpo andar (Euler semi-implícito, fora dos slides):

```python
    scale = max(speed - body.friction * dt, 0.0) / speed
    body.vx *= scale
    body.vy *= scale
```

- Tira `friction × dt` à rapidez e mantém a direção. O `max` faz o corpo parar em 0, em vez de andar para trás.

### Porquê assim, e o que ficou de fora

- **Impulsos, e não forças de mola.** Uma alternativa é empurrar os corpos sobrepostos com uma força proporcional à sobreposição. Precisa de passos muito pequenos para não ficar a vibrar ou a atravessar. O impulso resolve o choque num passo.
- **Atrito constante, e não um fator que multiplica a velocidade** (ADR 0012). Com o fator, a velocidade nunca chega a 0, e a petanca precisa de saber quando todas as bolas pararam.
- **A menor restituição dos dois** (ADR 0012). O Box2D usa a maior; com ela, uma bola saltitona fazia saltar tudo o que tocasse.
- **Todos os pares, O(n²)** (P6 p.4). Com cerca de dez corpos chega; a broad phase entra na Pinta, com centenas de gotas.
- **Uma passagem por passo.** Os motores como o Box2D resolvem os contactos várias vezes por passo, para pilhas de corpos encostados. O hóquei e a petanca não as têm; repete-se se fizer falta.
- **Sem rotação nem atrito no choque.** Vistos de cima, os círculos não precisam de rodar para o jogo se perceber.

### Números

Medido com `python -m tools.measure_tick` a 2026-11-02, no mesmo PC antes e depois. O hóquei ainda não tem pares de círculos, por isso o custo extra é o do ciclo de pares e do atrito.

| Medida | Antes | Depois |
|---|---|---|
| Tick do hóquei, o mais rápido de 5 × 10 000 | 8,9 µs | 9,7 a 9,8 µs |
| Memória temporária por tick | 648 bytes | 648 bytes |

### O que dizer na defesa

- "A física aplica as três leis de Newton da P6 p.2: sem atrito, a velocidade mantém-se; no choque, os dois corpos levam o mesmo impulso em sentidos opostos, e cada um muda de velocidade na proporção de 1 ÷ massa."
- "O impulso e a restituição não estão nos slides. Confirmamos que estão certos pelas leis de conservação: o momento linear fica igual em qualquer choque, e a energia num choque elástico."
- "O atrito é uma travagem constante, para os corpos pararem mesmo, o que a petanca precisa para saber quando a jogada acabou (ADR 0012)."

### Perguntas que o júri pode fazer

1. **Onde está cada lei de Newton?** A 1.ª no movimento sem atrito, em que a velocidade não muda. A 2.ª no impulso multiplicado por 1 ÷ massa. A 3.ª no mesmo impulso aplicado com sinais opostos aos dois corpos.
2. **O que é a restituição?** Quanto o choque devolve da velocidade de aproximação: 1 numa bola ideal, 0 no barro. Num choque vale a menor das duas.
3. **Porque é que uma parede não se mexe?** Tem massa inversa 0, como se fosse infinitamente pesada. O impulso vezes 0 dá 0.
4. **Como provam que o choque está certo?** Com testes que verificam o momento linear para várias massas e restituições, a energia num choque elástico, e que duas bolas iguais trocam de velocidade num choque de frente.
5. **Porque é que o corpo trava antes de andar?** É o Euler semi-implícito: anda com a velocidade já atualizada. É mais estável do que o Euler explícito e fica certo para a gravidade do voo em arco.
6. **E com mil corpos?** Testar todos os pares é O(n²), quase meio milhão de pares. Aí entra a broad phase, com AABB e uma grelha (P6 pp.5–8), como na Pinta.
