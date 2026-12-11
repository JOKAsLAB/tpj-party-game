# P6 e ficha, física e colisões, no nosso código

**Em resumo:** a física é a parte do jogo que faz as coisas mexerem-se como no mundo real: o disco do hóquei desliza e ressalta, as bolas da petanca rolam, travam e empurram-se umas às outras. Este ficheiro explica a matéria da aula de física (P6) tal como está no nosso código. Cada tópico entra quando o código entra; por agora há as leis de Newton, com o atrito e os impulsos (ADR 0012), a narrow phase com o SAT, que põe o disco a bater nos tacos e nas paredes (ADR 0013), a peça em L, com o convex hull e a decomposição (ADR 0014), a deteção contínua, que impede o disco de atravessar paredes finas (ADR 0015), a broad phase com uma grelha, que evita testar todos os pares quando há centenas de corpos (ADR 0044), e o GJK, que mede a distância de uma bola às pedras da petanca (ADR 0049).

**Para ver no ecrã:** no jogo, o F3 liga o modo de debug (ADR 0016), que desenha por cima as hitboxes, o hull e as partes do L, as normais das arestas (os eixos do SAT), a velocidade do disco e a broad phase: a caixa (AABB) de cada corpo e as células da grelha onde há caixas. Serve para mostrar estes tópicos na defesa. Explicação em [`codigo/party/minigames/hockey/debug.md`](codigo/party/minigames/hockey/debug.md).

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

**Problema:** num choque, as duas velocidades de saída têm de conservar o momento linear e ressaltar conforme o material (a restituição e); o impulso, numa dimensão, dá as duas.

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

**Problema:** dois corpos que se tocam têm de ressaltar como no exemplo, mas em duas dimensões; o impulso aplica-se ao longo da normal do choque, e só se ainda se estão a aproximar.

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

**Problema:** sem atrito, o disco deslizava para sempre; cada passo tira f × dt à velocidade, sem a deixar passar de zero, para o corpo parar em vez de andar para trás.

```python
    scale = max(speed - body.friction * dt, 0.0) / speed
    body.vx *= scale
    body.vy *= scale
```

- Tira `friction × dt` à rapidez e mantém a direção. O `max` faz o corpo parar em 0, em vez de andar para trás.

#### Na petanca: onde a bola para e quem é empurrado

A petanca usa as três leis com mais cuidado do que o hóquei, porque o jogo é decidir onde as bolas param ([`simulation.md`](codigo/party/minigames/petanque/simulation.md)).

**A travagem, em fórmula.** Uma travagem constante f tira f × dt à velocidade em cada passo. Quem vai a v para ao fim de v ÷ f segundos, e anda entretanto v²/2f. Vem da cinemática da aceleração constante, v² = v₀² − 2·f·d, com a velocidade final 0. A fórmula não está nos slides; é física do secundário. No código, é o `stop_distance`:

**Problema:** saber onde para uma bola lançada com uma dada carga, sem a simular; o voo dá o ponto de queda, e a travagem constante soma-lhe v²/2f.

```python
    reach = throw_range(charge)
    speed = LANDING_KEEP * reach / FLIGHT_SECONDS
    return reach + speed * speed / (2.0 * GROUND_FRICTION)
```

- A bola cai a `reach` do círculo. Todas voam 0,78 s, por isso a velocidade ao longo do chão é `reach` ÷ 0,78; ao cair, fica 35% dela (`LANDING_KEEP`). Se cair mesmo em cima de outra bola ou do bolim, o impulso vem antes desse corte, à velocidade do voo: é o tiro (ADR 0045).
- Rola mais v²/2f, com f = 300. Uma carga cheia cai a 440 e para a 505,7; meia carga cai a 250 e para a 271,2.
- A física anda em passos de 1/60 s, por isso a bola real para até meio passo antes da conta. Os testes medem essa diferença (`tests/test_petanque_simulation.py`).
- A IA usa a conta ao contrário: resolve d = r + a·r² em r com a fórmula resolvente, para saber que carga faz a bola parar onde quer ([`ai.md`](codigo/party/minigames/petanque/ai.md)).

**Os impulsos, com massas diferentes.** O bolim pesa 0,3 e uma bola 1. No choque, os dois levam o mesmo impulso (3.ª lei), mas o bolim muda de velocidade 1 ÷ 0,3 ≈ 3,3 vezes mais (2.ª lei). Por isso, num choque de frente, o bolim sai a cerca de 1,23 vezes a velocidade da bola (1,6 × 1 ÷ 1,3), e a bola segue com cerca de 63% da sua (1 − 1,6 × 0,3 ÷ 1,3): o bolim vai para longe e a bola continua a rolar. A restituição 0,6 faz as bolas de metal afastarem-se a 60% da velocidade com que se aproximaram.

**Parar mesmo.** A vez só passa quando tudo está parado, com velocidade exatamente 0. Com o atrito constante e o `max(…, 0.0)`, isso chega sempre, e a petanca não precisa de um tempo máximo por jogada (ADR 0012).

### Porquê assim, e o que ficou de fora

- **Impulsos, e não forças de mola.** Uma alternativa é empurrar os corpos sobrepostos com uma força proporcional à sobreposição. Precisa de passos muito pequenos para não ficar a vibrar ou a atravessar. O impulso resolve o choque num passo.
- **Atrito constante, e não um fator que multiplica a velocidade** (ADR 0012). Com o fator, a velocidade nunca chega a 0, e a petanca precisa de saber quando todas as bolas pararam.
- **A menor restituição dos dois** (ADR 0012). O Box2D usa a maior; com ela, uma bola saltitona fazia saltar tudo o que tocasse.
- **Todos os pares, O(n²)** (P6 p.4), até à #26. Com cerca de dez corpos chegava; para centenas de corpos entrou a broad phase (secção abaixo).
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
5. **Porque é que o corpo trava antes de andar?** É o Euler semi-implícito: anda com a velocidade já atualizada. É mais estável do que o Euler explícito. Na altura do voo em arco usa-se outra coisa, a fórmula exata da aceleração constante (secção da balística, abaixo).
6. **E com mil corpos?** Testar todos os pares é O(n²), quase meio milhão de pares. Por isso há uma broad phase, com AABB e uma grelha (P6 pp.4–8): com mil bolas espalhadas, a narrow phase recebe 614 pares (secção abaixo).
7. **Onde é que uma bola da petanca para?** Cai onde a carga diz e rola v²/2f, com v a velocidade que lhe fica ao cair e f a travagem. A IA inverte esta conta para escolher a carga.
8. **Porque é que o bolim foge quando uma bola lhe bate?** Pesa 0,3 contra 1: com o mesmo impulso, muda de velocidade 3,3 vezes mais (2.ª lei).

## Broad phase: AABB e grelha uniforme (pp.4–8)

### O conceito

- Para saber que peças chocam, a P6 divide o trabalho em duas fases (pp.4–5). A **broad phase** (fase larga) deita fora depressa os pares que não podem estar a tocar-se. A **narrow phase** (fase fina, secção seguinte) confirma os que sobram.
- Sem broad phase, testa-se cada peça com todas as outras. Com n peças são n × (n − 1) ÷ 2 testes: 10 peças dão 45, 1000 dão quase meio milhão. A isto chama-se **O(n²)**: com o dobro das peças, o quádruplo do trabalho (P6 p.4).
- A **AABB** (*axis-aligned bounding box*, pp.6–8) é a caixa mais pequena, com os lados na horizontal e na vertical, que contém a peça. Duas caixas tocam-se se se tocam em x e em y: quatro comparações. Se as caixas não se tocam, as peças também não.
- A **grelha uniforme** (pp.4–8) divide o chão em quadrados iguais, as células. Cada caixa entra nas células que cobre, e só se comparam caixas da mesma célula. É como procurar quem está perto de quem numa cidade: compara-se só quem está no mesmo quarteirão.
- Com peças pequenas e espalhadas, cada célula tem poucas caixas, e o trabalho fica perto de **O(n)**: com o dobro das peças, o dobro do trabalho. No pior caso, tudo na mesma célula, volta a O(n²).

Um exemplo pequeno, com caixas (min x, min y, max x, max y):

**Problema:** testar todos os pares cresce com o quadrado do número de peças; a grelha só junta as caixas que partilham uma célula, e tem de encontrar os mesmos pares.

```python
import math

def overlap(a, b):
    """Duas caixas (min_x, min_y, max_x, max_y) tocam-se se se tocam em x e em y."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]

def pairs_with_grid(boxes, cell):
    cells = {}
    for index, (min_x, min_y, max_x, max_y) in enumerate(boxes):
        for row in range(math.floor(min_y / cell), math.floor(max_y / cell) + 1):
            for column in range(math.floor(min_x / cell), math.floor(max_x / cell) + 1):
                cells.setdefault((column, row), []).append(index)
    found = set()
    for members in cells.values():
        for p, i in enumerate(members):
            for j in members[p + 1:]:
                if overlap(boxes[i], boxes[j]):
                    found.add((i, j))
    return sorted(found)

boxes = [(0, 0, 10, 10), (5, 5, 15, 15), (100, 100, 110, 110), (8, 0, 30, 4)]
print(pairs_with_grid(boxes, 64))  # [(0, 1), (0, 3)]
print([(i, j) for i in range(4) for j in range(i + 1, 4) if overlap(boxes[i], boxes[j])])  # o mesmo, com todos os pares
```

- A caixa 2 está noutra célula e nunca é comparada com as outras.
- O `set` evita repetir um par que partilha várias células. O nosso código faz isto sem conjunto (abaixo).

### Onde está no nosso código

- `party/physics/broadphase.py`: a `UniformGrid`. Explicação linha a linha em [`codigo/party/physics/broadphase.md`](codigo/party/physics/broadphase.md).
- `party/physics/world.py`: o `_fill_grid` põe as caixas dos corpos na grelha; o `_find_contacts` e o `_find_impacts` usam os pares que ela dá. Explicação em [`codigo/party/physics/world.md`](codigo/party/physics/world.md).
- `party/minigames/hockey/debug.py`: o F3 desenha as caixas e as células ocupadas ([`debug.md`](codigo/party/minigames/hockey/debug.md)).

O mundo pede os pares à grelha e só esses vão à narrow phase:

**Problema:** a narrow phase é cara e só deve correr para os pares que a grelha encontrou; dois corpos parados nunca se testam.

```python
        count = self._fill_grid(0.0)
        grid, grounded = self._grid, self._grounded
        first, second = grid.first, grid.second
        for k in range(count):
            a, b = bodies[grounded[first[k]]], bodies[grounded[second[k]]]
            if a.is_static and b.is_static:
                continue
            hit = collide(a, b)
```

- `_fill_grid` põe na grelha a caixa de cada corpo no chão e devolve quantos pares de caixas se tocam.
- O par número k é a caixa `first[k]` com a `second[k]`; o `_grounded` diz que corpo é cada caixa.
- O `collide` é a narrow phase, como antes.

Na grelha, um par que partilha várias células conta só numa, a do canto onde as caixas começam a sobrepor-se:

**Problema:** duas caixas grandes partilham várias células, e o mesmo par sairia várias vezes; conta só na célula do canto onde a sobreposição começa.

```python
                    if (math.floor(max(i_min_x, min_x[j]) / size) != column
                            or math.floor(max(i_min_y, min_y[j]) / size) != row):
                        continue  # this pair is kept in another cell
                    keys.append(i * count + j)  # members go in by index, so i < j
        keys.sort()
```

- O maior dos dois mínimos x e o maior dos dois mínimos y são o canto de cima à esquerda da zona comum às duas caixas. Esse canto está numa célula só.
- Cada par guarda-se como um número, `i × count + j`, e ordenam-se. Assim saem pela ordem de um ciclo duplo, e a física resolve os choques pela mesma ordem de antes: os resultados são iguais, número a número.

### Porquê assim, e o que ficou de fora

- **Grelha, e não quadtree nem sweep and prune** (ADR 0044). As outras duas servem melhor peças de tamanhos muito diferentes ou juntas num canto. A escolha foi feita a pensar nas gotas da Pinta, iguais e espalhadas pela arena, que é o caso ideal da grelha. As gotas acabaram por ficar em arrays sem passar pela grelha (#25): hoje ela serve os corpos do mundo da física, nos três minijogos, e o modo de debug do hóquei.
- **A grelha só conhece caixas**, em quatro listas paralelas, e não corpos. Assim, as gotas da Pinta, em arrays (P9, ECS), podiam entrar sem virar objetos; acabaram por não a usar.
- **Também na deteção contínua.** Antes, cada círculo perguntava a todos os outros corpos se ia bater, o que também era O(n²). Agora a caixa de cada corpo cresce o que ele pode andar no passo, e só se pergunta aos pares cujas caixas alargadas se tocam.
- **A mesma ordem de antes**, para os resultados não mudarem. Há um teste que compara com um ciclo duplo, em 20 cenas ao acaso, e 10 partidas de hóquei deram os mesmos estados, tick a tick.
- **Células de 64**, um pouco mais do que um taco. Mediu-se de 8 a 256 (abaixo).

### Números

Medido com `python -m tools.measure_broadphase` a 2026-11-30, no PC do António: bolas de raio 6 a andar dentro de uma arena de 800 × 600 com 4 paredes, o mais rápido de 5 × 60 passos. "Todos os pares" é o `world.py` do commit `0cfeb60` (o `BEFORE_REV` da ferramenta; a medição fez-se com o `bf8412e`, que a reescrita do histórico apagou).

| Bolas | Todos os pares | Com a grelha | Pares testados: todos → grelha |
|---|---|---|---|
| 10 | 0,40 ms | 0,17 ms | 91 → 4 |
| 50 | 3,4 ms | 0,34 ms | 1 431 → 6 |
| 100 | 10,8 ms | 0,57 ms | 5 356 → 11 |
| 200 | 35,9 ms | 1,1 ms | 20 706 → 30 |
| 500 | 208 ms | 3,4 ms | 126 756 → 151 |
| 1000 | 784 ms | 9,1 ms | 503 506 → 614 |

- Um frame a 60 FPS tem 16,7 ms. Com todos os pares, 100 bolas ainda cabem (10,8 ms), mas 200 já não (35,9 ms); com a grelha, 1000 cabem (9,1 ms).
- Com o dobro das bolas, todos os pares custam cerca do quádruplo (O(n²)); a grelha custa entre 1,9 e 2,7 vezes mais (perto de O(n); sobe um pouco mais do que o dobro porque, com mais bolas na mesma arena, cada célula tem mais).

O tamanho da célula, com 500 bolas (só a grelha: encher e achar os pares, a mediana de 5):

| Célula | 8 | 16 | 32 | **64** | 128 | 256 |
|---|---|---|---|---|---|---|
| Tempo | 3,2 ms | 1,6 ms | 1,1 ms | **0,90 ms** | 0,99 ms | 1,6 ms |

- Células pequenas põem cada caixa em muitas células (as paredes compridas, em centenas). Células grandes juntam caixas que estão longe. O mínimo está nos 64.

O hóquei, com os seus 15 corpos, paga a grelha sem precisar dela. Medido com `python -m tools.measure_tick` a 2026-11-30, três corridas antes (no `bf8412e`, a `main` antes da #26, que a reescrita do histórico apagou) e três depois, alternadas, no mesmo PC (mais carregado do que na medição do voo em arco, por isso todos os números são maiores):

| Medida | Antes | Depois |
|---|---|---|
| Tick do hóquei, o mais rápido de 5 × 10 000 | 157 a 165 µs (1,0% do frame) | 261 a 266 µs (1,6% do frame) |
| Memória temporária por tick | 664 bytes | 664 bytes |
| Memória retida depois de 10 000 ticks | 0,7 KiB | 15,3 KiB |

- Porquê mais lento: o perfil (`cProfile`) mostra o tempo quase todo no `_fill_cells`. As quatro paredes e os obstáculos são compridos e cobrem muitas células, e a grelha enche-se duas vezes por passo, na deteção contínua e na procura de contactos, com cerca de 150 células de cada vez. Com 15 corpos, isto custa mais do que os 105 pares que poupa.
- A memória retida são as listas das células, que a grelha guarda para as reusar em vez de criar listas novas em cada passo. Não cresce mais, porque a arena tem sempre as mesmas células.
- Com 1,6% do frame, não se otimiza. Se fizer falta, as caixas dos corpos parados podem ficar na grelha de um passo para o outro, em vez de entrarem de novo em cada passo.
- Os resultados não mudam: 10 partidas da IA contra um jogador ao acaso, até 5000 ticks cada, dão os mesmos estados antes e depois, tick a tick (o mesmo resumo SHA-256 de todos os estados).

### O que dizer na defesa

- "A broad phase põe uma AABB à volta de cada corpo e arruma-as numa grelha uniforme. Só os pares que partilham uma célula chegam à narrow phase: com mil bolas, 614 pares em vez de meio milhão, e o passo desce de 784 para 9 ms."
- "Usamos a grelha também na deteção contínua, com a caixa alargada pelo que o corpo anda no passo. Os pares saem pela ordem de um ciclo duplo, por isso a física dá exatamente os mesmos resultados de antes; está testado."
- "O tamanho da célula, 64, foi escolhido medindo de 8 a 256."

### Perguntas que o júri pode fazer

1. **O que é uma AABB?** A caixa mais pequena, com os lados paralelos aos eixos, que contém a forma. Testar duas são quatro comparações.
2. **A broad phase pode dar pares que não se tocam?** Pode, porque as caixas são maiores do que as formas. A narrow phase confirma. Perder um par é que era um erro, e por isso as caixas têm uma margem de arredondamento.
3. **Como não repetem um par que partilha várias células?** Conta só na célula do canto onde as caixas começam a sobrepor-se.
4. **Porque grelha e não quadtree?** Foi escolhida para as gotas da Pinta, todas do mesmo tamanho e espalhadas, que é o caso ideal da grelha; a quadtree compensa com tamanhos muito diferentes. As gotas acabaram por não a usar. Hoje serve os corpos do mundo, que são poucos, e com poucos corpos testar todos os pares também cabia no frame (tabela acima).
5. **Qual é o pior caso?** Tudo na mesma célula: volta a O(n²). Numa arena de jogo, com peças espalhadas, não acontece.
6. **Como sabem que a física não mudou?** Os pares saem pela ordem do ciclo duplo, e um teste compara os contactos com os de um ciclo duplo em 20 cenas ao acaso. E 10 partidas de hóquei, com os tacos ao acaso, deram os mesmos estados antes e depois.

## Narrow phase: os pares que se tocam mesmo (p.9)

### O conceito

Para saber que peças chocam, a P6 divide o trabalho em duas fases (pp.4–5):

- A **broad phase** (fase larga) descarta depressa os pares que não podem estar a tocar-se, por exemplo com caixas à volta de cada peça (AABB, pp.6–8). É como procurar alguém numa cidade: primeiro escolhe-se o bairro.
- A **narrow phase** (fase fina, p.9) pega nos pares que sobram e confirma se se tocam mesmo. Para cada choque, calcula os dados que a resposta precisa: a **normal**, a direção em que separar os dois, e a **profundidade**, quanto se sobrepõem.

Cada par de formas tem o seu teste:

- **Círculo com círculo:** tocam-se se a distância entre os centros for menor do que a soma dos raios.
- **Círculo com polígono convexo:** procura-se o ponto do polígono mais perto do centro do círculo. Se estiver a menos de um raio, tocam-se, e a normal vai desse ponto para o centro.
- **Polígono com polígono:** o SAT, no tópico seguinte.

Um exemplo pequeno, fora do nosso código (testado): o ponto de um segmento mais perto de um ponto, que é o coração do teste círculo-polígono.

**Problema:** para saber se um círculo toca um polígono, é preciso o ponto de cada aresta mais perto do centro, que pode ser um dos cantos.

```python
def closest_on_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> tuple[float, float]:
    ex, ey = bx - ax, by - ay
    t = ((px - ax) * ex + (py - ay) * ey) / (ex * ex + ey * ey)  # 0 em a, 1 em b
    t = min(max(t, 0.0), 1.0)                                    # fica dentro do segmento
    return ax + t * ex, ay + t * ey

print(closest_on_segment(1, 5, 0, 0, 4, 0))   # (1.0, 0.0): por cima do segmento, cai a direito
print(closest_on_segment(-3, 2, 0, 0, 4, 0))  # (0.0, 0.0): antes do início, fica o canto a
```

### Onde está no nosso código

- `party/physics/collision.py`: o `collide(a, b)` escolhe o teste pelo par de formas e devolve a normal (de `a` para `b`) e a profundidade, ou `None`. Explicação em [`codigo/party/physics/collision.md`](codigo/party/physics/collision.md).
- `party/physics/world.py`: o `_find_contacts` recebe da broad phase os pares cujas caixas se tocam, chama o `collide` em cada um e junta os corpos num `Contact`. Explicação em [`codigo/party/physics/world.md`](codigo/party/physics/world.md).
- `party/minigames/hockey/simulation.py`: as quatro paredes são retângulos estáticos, e o hóquei lê os contactos para saber se o disco bateu num taco ou numa parede (os eventos do tick). Explicação em [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md).

O teste círculo-polígono pede ao GJK a distância do centro ao polígono (secção do GJK, abaixo). Com o centro já lá dentro, o GJK só diz "sobrepõem-se", e a profundidade vem do `_polygon_point`, que trabalha "do ponto de vista do polígono": roda o ponto, uma vez, em vez de rodar os cantos.

**Problema:** com o centro do círculo dentro de um polígono rodado, rodar todos os cantos custava mais; roda-se o ponto, uma vez, para o referencial do polígono.

```python
    cos, sin = math.cos(body.angle), math.sin(body.angle)
    dx, dy = x - body.x, y - body.y
    centre_x, centre_y = dx * cos + dy * sin, dy * cos - dx * sin
```

- Depois procura, aresta a aresta, o ponto mais perto (como no exemplo) e a aresta mais perto, por onde o centro sai. No fim, a normal roda de volta para o mundo.

### Porquê assim, e o que ficou de fora

- **Um módulo só para a narrow phase** (ADR 0013). O mundo não sabe de formas; o `collide` não sabe de impulsos. O GJK da petanca entra no mesmo módulo.
- **No referencial do polígono**, e não com os cantos rodados para o mundo, que criava uma lista de cantos por par e por tick.
- **A broad phase veio depois** (#26). Com os 15 corpos do hóquei, testar todos os pares chegava; a grelha entrou a pensar nas gotas da Pinta, que acabaram por não a usar (secção da broad phase, acima).
- **Paredes como corpos**, e não uma regra que prende o disco à arena: o mesmo impulso serve para paredes e tacos, e as balizas são aberturas entre retângulos (ADR 0022).

### Números

| Medida | Só círculos | Com SAT e paredes |
|---|---|---|
| Tick do hóquei, o mais rápido de 5 × 10 000 | 9,7 µs | 71 a 72 µs |
| Parte do frame a 60 FPS | 0,06% | 0,43% |
| Velocidade do disco depois de um taco a 400 | — | 690,9 por segundo, a da fórmula (1 + 0,9) × 400 × 10/11 |

### O que dizer na defesa

- "A narrow phase confirma se um par se toca mesmo e calcula a normal e a profundidade, que são o que o impulso precisa (P6 p.9). Escolhemos o teste pelo par de formas."
- "Para o disco contra uma parede ou uma barra, procuramos o ponto do retângulo mais perto do centro do disco; se estiver a menos de um raio, há choque. Contra um taco, que é redondo, basta comparar a distância entre os centros com a soma dos raios."
- "A narrow phase só recebe os pares que a broad phase deixa passar: os que têm as caixas na mesma célula da grelha e a tocar-se."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre broad e narrow phase?** A broad descarta depressa os pares que não podem tocar-se; a narrow confirma os que sobram e calcula o contacto (P6 pp.4–9).
2. **O que é a normal do contacto?** A direção em que os dois corpos se separam, de `a` para `b`, com comprimento 1. O impulso aplica-se nessa direção.
3. **E se o centro do disco já estiver dentro de uma barra?** Sai pela aresta mais perto, e a profundidade é o raio mais a distância do centro a essa aresta.
4. **A narrow phase testa todos os pares?** Não: só os que a broad phase deixa passar (secção abaixo).

## SAT: o teorema do eixo separador (pp.13–15)

### O conceito

Dois polígonos convexos **não** se tocam se e só se houver uma direção em que as suas sombras não se sobrepõem (P6 p.13). Imagina uma lanterna a projetar duas peças de cartão numa parede: se houver uma posição da lanterna em que as sombras ficam separadas, há uma folga entre as peças, e elas não se tocam (p.14).

Há infinitas direções, mas para polígonos basta experimentar as **normais das arestas** de cada um, as setas perpendiculares a cada lado que apontam para fora (p.15). Dois retângulos dão no máximo 8 eixos.

Para calcular a sombra de um polígono num eixo, faz-se a **projeção** de cada canto (o produto escalar com o eixo) e fica-se com o mínimo e o máximo. Duas sombras [a₁, a₂] e [b₁, b₂] sobrepõem-se min(a₂, b₂) − max(a₁, b₁).

Fora dos slides: quando nenhum eixo separa, o eixo com a **menor sobreposição** é a direção mais curta para os separar. É a normal do contacto, e essa sobreposição é a profundidade.

Um exemplo pequeno, fora do nosso código (testado): dois quadrados sem rotação, de lado 2.

**Problema:** dois polígonos só se tocam se as sombras se sobrepuserem em todos os eixos; a sobreposição mais curta diz por onde os separar.

```python
def shadow(corners: list[tuple[float, float]], ax: float, ay: float) -> tuple[float, float]:
    values = [x * ax + y * ay for x, y in corners]
    return min(values), max(values)

a = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
b = [(0.5, -0.8), (2.5, -0.8), (2.5, 1.2), (0.5, 1.2)]   # o mesmo quadrado, deslocado (1.5, 0.2)
for axis in ((1, 0), (0, 1)):
    (a1, a2), (b1, b2) = shadow(a, *axis), shadow(b, *axis)
    print(axis, min(a2, b2) - max(a1, b1))
# (1, 0) 0.5  -> sobrepõem-se 0,5 em x
# (0, 1) 1.8  -> e 1,8 em y: separam-se por x, que é o mais curto
```

### Onde está no nosso código

- `party/physics/collision.py`, no `_polygon_polygon`, com o `_least_overlap` (os eixos de um dos polígonos) e o `_project` (a sombra). Explicação linha a linha em [`codigo/party/physics/collision.md`](codigo/party/physics/collision.md).

**Problema:** basta um eixo sem sobreposição para os polígonos não se tocarem; testam-se os eixos de cada um, e o de menor sobreposição dá a normal e a profundidade.

```python
    on_a = _least_overlap(a, a_polygon, a_cos, a_sin, b, b_polygon, b_cos, b_sin)
    if on_a is None:
        return None
    on_b = _least_overlap(b, b_polygon, b_cos, b_sin, a, a_polygon, a_cos, a_sin)
    if on_b is None:
        return None
    normal_x, normal_y, depth = on_a if on_a[2] <= on_b[2] else on_b
```

- Primeiro os eixos de `a`, depois os de `b`. Mal um eixo separe as sombras, a resposta é "não se tocam".
- Se nenhum separa, fica o eixo de menor sobreposição, e o sentido acerta-se pelas sombras, para a normal apontar de `a` para `b`.

No hóquei de hoje, o SAT já não corre durante a partida. Os tacos passaram a ser círculos, como no hóquei de mesa, e nunca tocam nas paredes. As peças que se mexem (o disco e os tacos) são todas círculos, e as que são polígonos (as paredes, o L e as barras) estão paradas, e duas paradas não se testam. Os choques são círculo contra círculo ou círculo contra polígono. O SAT continua na física, testado, para os pares de polígonos. Quando os tacos eram retângulos que rodavam, corria entre os tacos e as paredes ou as barras.

### Porquê assim, e o que ficou de fora

- **SAT nos pares de polígonos, GJK no círculo-polígono.** O GJK (p.16) calcula distâncias entre convexos e entrou com as pedras da petanca (ADR 0049). O SAT ficou nos pares de polígonos, porque dá a normal e a profundidade; os dois comparam-se com medições (secção do GJK, abaixo).
- **Só convexos.** Com côncavos, o SAT dá respostas erradas; o `Polygon` recusa-os, e o L decompõe-se em dois retângulos (pp.10–12).
- **O eixo rodado para o polígono**, e não os cantos para o mundo: uma rotação por eixo, sem listas novas.
- **Sentido da normal pelas sombras**, e não pelas posições dos corpos, para servir peças cuja origem não está dentro delas, como as partes do L.

### O que dizer na defesa

- "O SAT diz que dois convexos não se tocam se houver um eixo em que as projeções não se sobrepõem. Para polígonos, basta testar as normais das arestas dos dois (P6 pp.13–15)."
- "Se nenhum eixo os separa, usamos o de menor sobreposição como normal e essa sobreposição como profundidade, o que já não vem dos slides."
- "O SAT só serve para convexos; por isso o `Polygon` recusa côncavos e o L entra como dois retângulos."

### Perguntas que o júri pode fazer

1. **Porque é que basta testar as normais das arestas?** Para dois polígonos convexos, se houver um eixo separador, uma das normais das arestas também separa (P6 p.15).
2. **Como sabem que funciona com peças rodadas?** Há um teste em que as caixas à volta das duas peças se sobrepõem, mas uma folga na diagonal as separa, e o SAT encontra essa folga no eixo da peça rodada.
3. **Porque é que a normal tem de apontar de `a` para `b`?** Porque o impulso empurra `a` para um lado e `b` para o outro ao longo dela. Ao contrário, os corpos colavam-se em vez de se afastarem.
4. **Qual é a diferença para o GJK?** O SAT diz se se sobrepõem e quanto; o GJK calcula a distância entre dois convexos e os pontos mais próximos (P6 p.16). Dão a mesma resposta em 20 000 pares ao calhas; o SAT é mais rápido (secção do GJK, abaixo).

## Convexo e côncavo, convex hull e decomposição (pp.10–12)

### O conceito

- Uma forma é **convexa** quando o segmento entre dois pontos quaisquer dela fica todo lá dentro; é **côncava** quando há pelo menos um segmento que sai (P6 p.10). Uma bola de futebol é convexa; uma banana, ou um L, não.
- O SAT só serve para formas convexas (p.13). Com uma côncava há duas ferramentas:
  - O **invólucro convexo** (convex hull) é a menor forma convexa que contém a peça (p.11): um elástico esticado à volta dela. O slide recomenda o **quickhull**, com custo médio O(n log n).
  - A **decomposição convexa** parte a forma côncava em pedaços convexos cuja união é exatamente a forma (p.12). O slide avisa que algumas formas precisam de muitos pedaços e cita o V-HACD, que aproxima malhas 3D.
- No jogo, as duas trabalham juntas: o hull é um teste rápido (o que não toca o elástico não toca a peça) e as partes são o teste exato.

Um exemplo pequeno, fora do nosso código (testado): o passo central do quickhull, o ponto mais afastado de uma reta.

**Problema:** o quickhull precisa, em cada passo, do ponto mais afastado de uma reta, de um dos lados; esse ponto é um canto do hull.

```python
def farthest_right(start: tuple[float, float], end: tuple[float, float], points: list[tuple[float, float]]) -> tuple[float, float]:
    (sx, sy), (ex, ey) = start, end
    return max(points, key=lambda p: (p[0] - sx) * (ey - sy) - (p[1] - sy) * (ex - sx))

points = [(1.0, -1.0), (2.0, -3.0), (3.0, -0.5), (2.0, 1.0)]
print(farthest_right((0.0, 0.0), (4.0, 0.0), points))  # (2.0, -3.0): o de baixo mais afastado da reta
```

- Com a reta de (0, 0) a (4, 0), os pontos à direita de quem anda nela são os de baixo (y negativo). O mais afastado, (2, −3), está de certeza no hull.

### Onde está no nosso código

- `party/physics/body.py`: o `Compound`, uma forma com o hull e as partes, que valida que as partes cabem no hull. Explicação em [`codigo/party/physics/body.md`](codigo/party/physics/body.md).
- `party/physics/concave.py`: o `convex_hull` (quickhull), o `convex_parts` (decomposição) e o `make_compound`, que junta os dois. Explicação linha a linha em [`codigo/party/physics/concave.md`](codigo/party/physics/concave.md).
- `party/physics/collision.py`: o `_compound` testa o hull primeiro e as partes só se o hull tocar. Explicação em [`codigo/party/physics/collision.md`](codigo/party/physics/collision.md).
- `party/minigames/hockey/simulation.py`: o L do hóquei, `L_SHAPE = make_compound(L_OUTLINE)`, calculado uma vez. Explicação em [`codigo/party/minigames/hockey/simulation.md`](codigo/party/minigames/hockey/simulation.md).

A decomposição corta em cada canto de dentro, pelo prolongamento da aresta que lá chega:

**Problema:** a física só testa formas convexas, e o L do hóquei não é convexo; corta-se em cada canto de dentro até nenhum pedaço ter um.

```python
    while pending:
        part = pending.pop()
        corner = _inner_corner(part)
        if corner is None:
            parts.append(tuple(part))
        else:
            pending.extend(_tidy(piece) for piece in _cut(part, corner))
```

- Um pedaço sem canto de dentro está pronto. Um com canto de dentro corta-se, e os dois pedaços voltam para a lista. Cada corte tira um canto de dentro, por isso o L (um canto) dá dois retângulos.

E a colisão usa o hull como filtro:

**Problema:** testar cada parte de uma forma composta custa várias colisões; o hull diz primeiro, com um teste só, se vale a pena.

```python
    if _shapes(body, compound.hull, other, other_shape) is None:
        return None
```

### Porquê assim, e o que ficou de fora

- **Uma forma composta, e não um corpo por parte** (ADR 0014): o L é uma peça só, e o hull tem onde viver.
- **Cortar nos cantos de dentro**, e não triangular e juntar triângulos (Hertel-Mehlhorn), que é mais geral mas dá mais pedaços; nem V-HACD, que é para 3D e aproximado.
- **Calculado uma vez**, quando o módulo carrega: em cada tick só se usam o hull e as partes.

### Números

| Medida | Valor |
|---|---|
| Tick do hóquei, antes e depois do L, lado a lado | 73,8 → 83,7 µs (0,44% → 0,50% do frame) |
| Disco longe do L: pelo hull / só pelas partes | 4,4 / 11,1 µs |
| Disco no canto de dentro, sem tocar: pelo hull / só pelas partes | 50 / 35 µs |

Longe do L, que é quase sempre, o hull poupa 60%. No canto de dentro custa um teste a mais.

### O que dizer na defesa

- "O L é côncavo e o SAT só serve para convexos. Decompomo-lo em dois retângulos, cortando no canto de dentro, e calculamos o hull com o quickhull, que a P6 p.11 recomenda."
- "Na colisão, o hull é o teste rápido: o que não lhe toca não toca o L. Medimos: longe do L poupa 60%, no canto de dentro custa um teste a mais."
- "Tudo isto calcula-se uma vez, quando o jogo arranca; em cada tick só se usam os resultados."

### Perguntas que o júri pode fazer

1. **O que é o convex hull?** A menor forma convexa que contém a peça: um elástico esticado à volta dela (P6 p.11).
2. **Como funciona o quickhull?** Os pontos extremos estão no hull; de cada lado da reta entre eles, o mais afastado também está e parte o problema em dois. Os pontos dentro dos triângulos deitam-se fora. Em média, O(n log n).
3. **Como decompõem o L, e quantos pedaços dá?** Corta-se no canto de dentro, a direito, até à borda. Cada canto de dentro dá no máximo mais um pedaço: o L dá dois retângulos.
4. **Para que serve o hull, se as partes já dão a resposta?** Para não testar as partes quando a peça está longe. É um só teste em vez de dois, e mede-se: 4,4 contra 11,1 µs.
5. **E quando o hull toca mas a peça não?** No canto de dentro: o hull diz que talvez, as partes dizem que não. Há um teste exatamente para isso.

## GJK: a distância entre dois convexos (p.16)

### O conceito

- O SAT responde "tocam-se, e quanto?". O **GJK** (de Gilbert, Johnson e Keerthi) responde outra coisa: "a que distância estão, e onde estão mais perto?" (p.16). Serve só para formas **convexas**, como o SAT.
- **A diferença de Minkowski:** juntam-se todos os pontos a − b, com a numa forma e b na outra. Dá uma forma nova. As duas formas tocam-se se e só se essa forma tiver o ponto (0, 0), a **origem**. A distância entre elas é a distância da origem a essa forma.
- Exemplo do dia a dia: em vez de medir de cada canto de uma pedra a cada canto da outra, "encolhe-se" uma pedra até um ponto e "engorda-se" a outra com a sua forma. A pergunta passa a ser "a que distância está este ponto desta forma?".
- **A função de suporte:** a forma nova nunca se constrói. Basta saber qual é o seu ponto mais longe numa direção: o ponto de A mais longe nessa direção, menos o ponto de B mais longe na direção contrária.
- **O simplex:** o GJK guarda 1 a 3 pontos da forma nova (um ponto, um segmento, um triângulo). Em cada passo, pede o ponto mais longe na direção da origem, junta-o, e fica só com os pontos que estão mais perto dela. Se o triângulo tapar a origem, as formas sobrepõem-se. Se o ponto novo não se aproximar, a distância é a que tem.

Um exemplo pequeno, fora do nosso código (testado): dois quadrados de lado 2, um 3 à direita do outro.

**Problema:** o GJK nunca olha para todos os cantos das duas formas; pede só, em cada direção, o ponto mais afastado da diferença A − B.

```python
def support(corners: list[tuple[float, float]], dx: float, dy: float) -> tuple[float, float]:
    return max(corners, key=lambda c: c[0] * dx + c[1] * dy)

a = [(0, 0), (2, 0), (2, 2), (0, 2)]
b = [(5, 1), (7, 1), (7, 3), (5, 3)]              # 3 à direita de a
for dx, dy in ((1, 0), (-1, 0)):
    (ax, ay), (bx, by) = support(a, dx, dy), support(b, -dx, -dy)
    print((dx, dy), (ax - bx, ay - by))
# (1, 0) (-3, -1)   -> o ponto de A - B mais à direita está em x = -3
# (-1, 0) (-7, -1)  -> e o mais à esquerda em x = -7: A - B fica entre -7 e -3,
#                      não tapa a origem, e a distância é 3
```

### Onde está no nosso código

- `party/physics/gjk.py`: a função de suporte de um polígono rodado (`polygon_support`), o passo do simplex (`_reduce`), a procura (`gjk`) e as duas perguntas da física: ponto contra polígono (`gjk_point`) e polígono contra polígono (`gjk_polygons`). Explicação linha a linha em [`codigo/party/physics/gjk.md`](codigo/party/physics/gjk.md).
- `party/physics/collision.py`: o teste círculo contra polígono e a distância da deteção contínua passaram a usar o `gjk_point` (ADR 0049; [`codigo/party/physics/collision.md`](codigo/party/physics/collision.md)). Vale para toda a física: as pedras da petanca e as paredes e barras do hóquei.

**Problema:** o círculo toca o polígono se a distância do centro ao polígono for menor do que o raio; o GJK dá essa distância e o ponto mais perto, e com o centro lá dentro a profundidade vem do `_polygon_point`.

```python
    distance, (closest_x, closest_y) = gjk_point(body, polygon, circle.x, circle.y)
    if distance >= radius:
        return None
    if distance == 0.0:
        normal_x, normal_y, inside = _polygon_point(body, polygon, circle.x, circle.y)
        return normal_x, normal_y, radius - inside
    return (circle.x - closest_x) / distance, (circle.y - closest_y) / distance, radius - distance
```

- O GJK dá a distância do centro da bola ao polígono e o ponto mais perto. Há choque se a distância for menor do que o raio; a normal vai do ponto mais perto para o centro.
- Com o centro lá dentro, o GJK só diz "sobrepõem-se". A profundidade vem da aresta mais perto, o teste que havia antes.
- **As pedras da petanca** (`party/minigames/petanque/stones.py` e `stones.json`; [`codigo/party/minigames/petanque/stones.md`](codigo/party/minigames/petanque/stones.md)): quatro polígonos convexos irregulares, corpos parados no campo. As bolas e o bolim batem nelas; uma bola no ar passa por cima.

### Porquê assim, e o que ficou de fora

- **O GJK no círculo-polígono,** e não no polígono-polígono: na petanca, só as bolas se mexem, e são círculos. O SAT fica nos pares de polígonos porque dá a normal e a profundidade, que o impulso precisa; o GJK só dá a distância.
- **Em toda a física,** e não só nas pedras: uma pergunta, um teste. Os testes provam que dá o mesmo que o anterior.
- **Sem EPA:** para saber quanto duas formas se sobrepõem, o GJK precisa de um segundo algoritmo, o EPA, que não está nos slides. Para o caso raro do centro lá dentro, chega a aresta mais perto.
- **Pedras fixas num JSON,** e não geradas: a geração procedural é tópico da Pinta (ADR 0046), e aqui o tópico é o GJK.

### Números

Medido com `python -m tools.measure_gjk` a 2026-12-01, 20 000 pares ao calhas com a semente 34, o mais rápido de 5 (`tools/measure_gjk.py`):

| Teste | Antes | GJK | Dão o mesmo |
|---|---|---|---|
| Ponto contra polígono (o centro da bola) | aresta a aresta, 3,8 µs | 4,9 µs | 20 000 / 20 000 |
| Polígono contra polígono ("tocam-se?") | SAT, 4,5 µs | 9,5 µs | 20 000 / 20 000 |

- Em Python, com polígonos de 3 a 7 cantos, o GJK é mais lento: chama a função de suporte uma vez por passo, e cada chamada custa. Ganha com formas de muitos cantos ou curvas, que não temos.
- O tick do hóquei ficou igual: 275 µs antes, 271 µs depois (`python -m tools.measure_tick`, lado a lado no mesmo PC).
- As pedras dobram o tick da petanca: num jogo IA contra IA, de 43 para 88 µs (0,5% do frame), com um script à parte. A causa é a grelha, que volta a pôr os corpos parados em cada passo, como na Pinta. Fica anotada como otimização a medir, se for precisa.

### O que dizer na defesa

- "O GJK calcula a distância entre dois convexos pela diferença de Minkowski: tocam-se se ela tapar a origem. Nunca a constrói; só pergunta pelo ponto mais longe numa direção, a função de suporte (P6 p.16)."
- "É o teste bola contra polígono de toda a física, com as pedras da petanca. O SAT fica nos pares de polígonos. Medimos os dois: dão o mesmo em 20 000 casos, e em Python o GJK é mais lento com polígonos pequenos."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre o GJK e o SAT?** O SAT procura um eixo que separe as sombras, e dá a profundidade. O GJK calcula a distância e os pontos mais próximos, mesmo com as formas afastadas, e serve qualquer forma convexa com uma função de suporte.
2. **Porque só funciona com convexos?** Porque para quando nenhum ponto está mais perto na direção da origem. Numa forma côncava, pode haver um ponto mais perto escondido numa reentrância.
3. **O que acontece quando a bola entra na pedra?** O GJK dá distância 0 e não diz quanto. A normal e a profundidade vêm da aresta mais perto; o EPA, que daria isso pelo GJK, não está nos slides.
4. **Porque usam o GJK, se é mais lento?** Porque é a matéria pedida para a petanca, e mostramos com números o que custa. A diferença não se nota no jogo: o tick do hóquei ficou igual.
5. **Uma bola no ar bate numa pedra?** Não. Só os corpos no chão entram na grelha da física (ADR 0036): passa por cima.

## Deteção contínua e time of impact (pp.17–18)

### O conceito

- A física corre aos passos, 60 por segundo, e testa os choques só no fim de cada passo. É a **deteção discreta**: como fotografias tiradas a intervalos. O que acontece entre duas fotografias não se vê (p.17).
- Uma coisa rápida contra uma coisa fina pode estar antes dela numa fotografia e depois dela na seguinte, sem nunca aparecer a tocar-lhe. Atravessa-a: é o **tunneling** (p.17).
- A **deteção contínua** procura quando, entre os dois passos, os corpos se tocaram. Esse instante é o **time of impact**: o momento em que a distância entre os dois corpos é zero. Se a distância for uma função do tempo, é a sua menor raiz (p.18).
- Fora dos slides: como encontrar essa raiz. Usamos o **avanço conservador**. A distância não pode encolher mais depressa do que a velocidade a que os dois se aproximam, por isso, se estão a 5 e se aproximam a 100 por segundo, durante 0,05 s é impossível tocarem-se. Salta-se esse tempo, mede-se de novo, e repete-se até a distância ser quase zero. Nenhum salto passa o choque.

Um exemplo pequeno, fora do nosso código (testado): o avanço conservador para dois círculos.

**Problema:** um círculo rápido pode atravessar outro entre dois passos; é preciso o primeiro instante em que se tocam, e salta-se a distância livre até lá.

```python
import math

def time_of_impact(ax: float, ay: float, vx: float, vy: float, bx: float, by: float, reach: float) -> float:
    speed = math.hypot(vx, vy)
    moment = 0.0
    for _ in range(20):
        distance = math.hypot(ax + vx * moment - bx, ay + vy * moment - by) - reach
        if distance < 1e-9:
            break
        moment += distance / speed
    return moment

print(time_of_impact(0, 0, 100, 0, 10, 0, 2))  # 0.08: tem 8 de folga a 100 por segundo
print(time_of_impact(0, 0, 100, 0, 10, 1, 2))  # ~0.0827: de raspão, precisa de mais saltos
```

### Onde está no nosso código

- `party/physics/collision.py`: o `time_of_impact`, o `_impact` (o avanço conservador) e o `_circle_distance` (a função distância). Explicação linha a linha em [`codigo/party/physics/collision.md`](codigo/party/physics/collision.md).
- `party/physics/world.py`: o `_find_impacts` decide quanto tempo cada corpo anda no passo, e o `_impact` faz a pergunta para cada par que a grelha deixa passar. Explicação em [`codigo/party/physics/world.md`](codigo/party/physics/world.md).
- `party/minigames/hockey/ai.py`: a IA usa o mesmo `time_of_impact` para outra pergunta, "se eu rematar daqui para ali, o disco bate num obstáculo logo no início?" (`LookAhead.shot_is_clear`, issue #58). Dá ao disco uma velocidade que o leva pelos primeiros 100 da linha de tiro num só passo, e um impacto nesse passo quer dizer que a linha está tapada. Explicação em [`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md).

O círculo rápido anda só até ao seu time of impact:

**Problema:** um corpo rápido que andasse o passo inteiro podia atravessar uma parede; cada corpo anda só até ao seu time of impact.

```python
        self._find_impacts(dt)
        for body, time in zip(bodies, self._travel):
            if body.is_static:
                continue
            if body.is_airborne:
                time = self._fly(body, dt)
            body.x += body.vx * time
            body.y += body.vy * time
```

- Um corpo no ar não usa o time of impact: usa o tempo que o `_fly` devolve, o passo inteiro ou o instante em que aterra (secção da balística, abaixo).

- Os candidatos vêm da broad phase: a caixa de cada corpo cresce o que ele pode andar neste passo, por isso dois corpos que se vão encontrar têm as caixas a tocar-se (secção da broad phase, abaixo).
- Primeiro calcula-se, para cada corpo, quanto tempo anda; só depois se movem todos. Assim todos os time of impact se medem com os corpos nas posições do início do passo.
- No instante do choque, o círculo fica 0,01 (a pele) dentro do outro corpo, e a fase discreta de sempre vê o contacto e faz o impulso.

### Porquê assim, e o que ficou de fora

- **Só para círculos rápidos** (ADR 0015): o disco e as bolas da petanca. Um círculo procura-se quando, em relação a outro corpo, anda mais de meio raio num passo. Os tacos também são círculos, mas andam 6,7 por tick (10 com o power-up `quick`), menos do que meio raio (15): ficam na fase discreta e não atravessam nada.
- **Avanço conservador, e não bisseção**: a bisseção precisa de saber que no fim do passo há sobreposição, e num tunneling não há, porque o disco já está do outro lado.
- **Nem passos mais pequenos para o mundo todo**, que multiplicavam o custo de tudo para resolver um problema de poucos corpos.
- **O resto do passo perde-se** para o círculo que bate. O Box2D divide o passo em pedaços; aqui, perder no máximo 1/60 s não se nota.
- **O L procura-se parte a parte**, porque a regra de paragem ("se a distância deixa de descer, não se tocam") só vale para formas convexas.
- **O golo fica na deteção discreta.** A regra do golo olha para a posição do disco no fim do passo (`goal_holding_puck`, em [`simulation.md`](codigo/party/minigames/hockey/simulation.md)), sem time of impact. Não há tunneling possível: para lá da linha não há nada fino para atravessar, e as únicas faces, os lados de dentro dos postes, correm ao longo de x e não mandam o disco para trás. Um disco que passou a linha num passo continua do lado de fora no fim dele.
- **Uma limitação que desapareceu:** quando os tacos eram retângulos, a rotação mudava o ângulo sem velocidade, e a física não a via. Um taco a rodar contra o disco encostado à parede entalava-o, e o disco podia sair até 2,5 da pista durante um tick. Os tacos redondos não rodam, por isso isto já não acontece.

### Números

| Medida | Sem deteção contínua | Com deteção contínua |
|---|---|---|
| Uma bola a 100 por passo contra uma parede de 0,5 | atravessa | ressalta |
| Tick do hóquei, disco quase parado | 86,5 a 87,7 µs | 91,1 a 93,4 µs |
| Tick do hóquei, disco a voar a 690 por segundo | 97 µs | 110 µs (0,66% do frame) |

### O que dizer na defesa

- "Na deteção discreta, um disco rápido pode estar antes de uma parede fina num passo e depois dela no seguinte: é o tunneling (P6 p.17). A deteção contínua procura o time of impact, a menor raiz da distância ao longo do tempo (p.18)."
- "Encontramos a raiz por avanço conservador: a distância não encolhe mais depressa do que a velocidade relativa, por isso saltar distância a dividir pela velocidade nunca passa o choque."
- "O círculo anda só até ao time of impact e fica uma pele dentro do outro corpo; a fase discreta faz o resto. Só os círculos rápidos usam isto, e custa 13 µs por tick com o disco a voar."

### Perguntas que o júri pode fazer

1. **O que é o tunneling?** Uma coisa rápida atravessar uma fina entre dois passos, sem que nenhum passo a mostre a tocar-lhe (P6 p.17).
2. **O que é o time of impact?** O instante em que a distância entre os dois corpos é zero: a menor raiz da função distância ao longo do tempo (P6 p.18).
3. **Como encontram essa raiz?** Por avanço conservador: salta-se no tempo a distância a dividir pela velocidade relativa, mede-se de novo, e repete-se. Nunca passa o choque, porque a distância não encolhe mais depressa do que a velocidade.
4. **Porque só os círculos?** São as peças rápidas (o disco e as bolas). Os tacos, também círculos, andam num passo menos do que meio raio e ficam na fase discreta.
5. **Como provam que funciona?** Um teste atira uma bola a 100 por passo contra uma parede de 0,5. Antes da tarefa, o teste falhava: a bola atravessava. Agora ressalta.
6. **E o golo, precisa de deteção contínua?** Não. É uma deteção discreta: no fim de cada passo, vê-se se o disco inteiro passou a linha. Atrás da linha não há nada que o disco possa atravessar ou que o mande para trás, por isso um golo nunca escapa entre dois passos.

## Balística e gravidade: o voo em arco (ficha)

### O conceito

- Uma bola atirada ao ar sobe cada vez mais devagar, para lá em cima e desce cada vez mais depressa. Quem a puxa é a **gravidade**: uma aceleração para baixo, sempre igual, *g*. Na Terra, 9,8 m/s².
- Em fórmula, **z'' = −g**: a altura z tem uma aceleração constante para baixo. Com aceleração constante, a altura em cada instante é z(t) = z₀ + v·t − g·t²/2, e a velocidade vertical é v(t) = v − g·t. O desenho da altura ao longo do tempo é uma **parábola**: o arco. É a **balística**, que a ficha da UC junta à física.
- Visto de cima, a altura não se vê. Vê-se a **sombra**, no chão, por baixo da bola, e a bola desenhada acima dela, mais alto quanto maior o z. A bola cai onde a sombra estiver quando z chega a 0.
- Quanto tempo fica no ar? Até z(t) = 0: pela fórmula resolvente, t = (v + √(v² + 2·g·z₀)) ÷ g. Atirada do chão, 2·v ÷ g. De lado, no ar, nada a trava, por isso anda em linha reta (1.ª lei de Newton, p.2), e o ponto de queda é a posição mais a velocidade vezes esse tempo.

**Problema:** saber quanto tempo uma bola atirada fica no ar, onde cai e quanto sobe, só com as fórmulas da balística, sem simular.

```python
g = 980.0  # píxeis por segundo ao quadrado
v, vx = 500.0, 120.0  # para cima e de lado
t = (v + (v * v) ** 0.5) / g  # do chão: 2·v / g
print(round(t, 3), round(vx * t, 1), round(v * v / (2 * g), 1))
# 1.02 122.4 127.6   -> 1,02 s no ar, cai 122,4 à frente, sobe 127,6
```

### Onde está no nosso código

- `party/physics/body.py`: o `Body` tem a altura `z`, a velocidade vertical `vz` e o `is_airborne`. O `x` e o `y` são a sombra ([`body.md`](codigo/party/physics/body.md)).
- `party/physics/world.py`: o `_fly` faz um passo no ar com as fórmulas exatas; o `time_to_land` dá o tempo até ao chão; o `landings` diz quem aterrou no passo ([`world.md`](codigo/party/physics/world.md)).

**Problema:** um passo no ar tem de dar a altura exata da fórmula, para a bola cair onde se previu; quando o chão não chega neste passo, a altura e a velocidade vertical avançam com as fórmulas exatas.

```python
        if time > dt:
            z = body.z + (body.vz - gravity * dt / 2) * dt
            if z > 0.0:
                body.z = z
                body.vz -= gravity * dt
                return dt
```

- É o z₀ + v·t − g·t²/2 e o v − g·t com t = dt, passo a passo. Como as fórmulas são exatas para a aceleração constante, depois de n passos a altura é a da parábola no instante n·dt, com qualquer dt.
- No ar não há atrito nem choques; ao chegar ao chão, a bola para nesse instante, como o círculo rápido no time of impact (pp.17–18), e entra em `landings`. A Pinta rebenta-a, a petanca deixa-a rolar.

### Porquê assim, e o que ficou de fora

- **Fórmula exata e não Euler.** O resto do mundo usa Euler semi-implícito. Na altura, o Euler perde g·dt²/2 por passo, e a bola cai um tick antes do previsto: 5 píxeis ao lado, lançada a 300 para cima e 300 de lado. Com a fórmula exata, a previsão e o voo batem certo, e a IA e o jogador podem confiar na sombra (ADR 0036).
- **No contrato da física, e não num módulo à parte.** A Pinta e a petanca usam o mesmo mundo; com um módulo à parte, cada uma colava a altura ao corpo e tirava-o do mundo durante o voo (ADR 0036).
- **Fora:** a resistência do ar (com voos de um segundo não se nota), obstáculos com altura (no ar passa-se por cima de tudo), o ressalto ao aterrar e o desenho da sombra, que entra com a Pinta.

### Números

- O voo custa ao hóquei, que não voa, 3 µs por tick: de 83,6–84,0 para 86,7–87,1 µs, medido a 2026-11-30, três corridas antes e três depois, no mesmo PC. O tick continua nos 0,5% do frame.

### O que dizer na defesa

- "O voo em arco é z'' = −g. Aplicamos a fórmula exata da aceleração constante, z + v·t − g·t²/2, passo a passo, por isso a altura em cada tick é a da parábola e a bola cai exatamente onde a sombra previa. O Euler cairia um tick antes."
- "Visto de cima, o x e o y são a sombra e o z é a altura. O ponto de queda é a posição mais a velocidade vezes o tempo no ar, a raiz positiva da parábola."

### Perguntas que o júri pode fazer

1. **Porque não usam Euler na altura, como no resto?** Porque perde g·dt²/2 por passo e a bola cai um tick antes do previsto. Com gravidade constante há fórmula exata.
2. **Como calculam o ponto de queda?** Tempo no ar pela fórmula resolvente, (v + √(v² + 2·g·z)) ÷ g, vezes a velocidade de lado, que no ar não muda.
3. **Uma bola no ar choca com o quê?** Com nada; choca ao aterrar, se cair em cima de outra.
4. **Como provam que cai onde a sombra dizia?** Um teste com cinco lançamentos compara a previsão com o sítio onde a bola aterra, com 9 casas decimais (`tests/test_physics_flight.py`).
