# `party/physics/world.py`

**Em resumo:** o mundo da física guarda todas as peças (os corpos) e faz o tempo andar, um bocadinho de cada vez. Em cada passo, trava as peças que deslizam, move-as, vê quais se estão a tocar e fá-las ressaltar umas nas outras, como bolas de bilhar. Quem diz se dois corpos se tocam é a narrow phase, em `collision.py`; o mundo decide a ordem das coisas e responde aos choques. Um disco muito rápido anda só até ao instante em que vai bater, para não atravessar uma parede fina entre duas imagens.

## A ideia, sem código

Pensa numa mesa de bilhar filmada a 60 imagens por segundo. Entre uma imagem e a seguinte passam 1/60 s. Para desenhar a imagem seguinte, faz-se sempre o mesmo:

1. Cada bola perde um pouco de velocidade com o atrito do pano.
2. Cada bola anda o que a sua velocidade manda nesse 1/60 s. Se for tão rápida que, nesse tempo, passaria por cima de alguma coisa, anda só até lhe tocar.
3. Procuram-se bolas que ficaram sobrepostas, ou seja, que se tocaram.
4. Para cada par que se toca, as duas ressaltam e afastam-se até deixarem de estar sobrepostas.

O `step` faz exatamente estes quatro pontos. Na matéria, o ponto 1 e o 4 vêm das leis de Newton (P6 p.2), o "só até lhe tocar" do 2 é a deteção contínua (P6 pp.17–18), o 3 é a narrow phase (P6 p.9), e a ideia de testar todos os pares, com o seu custo, é a da P6 p.4.

## O caminho de um passo

```text
 step(dt)
   │ 1. atrito: a velocidade de cada corpo desce friction × dt     _apply_friction
   │ 2. movimento: posição += velocidade × tempo                    (Euler semi-implícito)
   │    o tempo é dt, ou o time of impact de um círculo rápido     _first_impact → time_of_impact
   │ 3. procura de choques: todos os pares, pela narrow phase        _find_contacts → collide
   │ 4. resposta: impulso nas velocidades, e separar as posições    _resolve
   ▼
 devolve a lista de contactos deste passo (o hóquei vai usá-la para o som e os golos)
```

## O código, bloco a bloco

### Importações

**Problema:** o mundo precisa de contas, de tipos, dos corpos, do teste que diz se dois corpos se tocam e do que diz quando vão tocar.

```python
import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body, Circle
from party.physics.collision import collide, time_of_impact

CONTINUOUS_TRAVEL: float = 0.5  # radii a circle may move in a step before it is checked for tunneling
```

- `math`, para o `isfinite` e o `hypot` (comprimento de um vetor).
- `Sequence` é "algo que se lê por índice e se percorre", sem prometer que se pode alterar. É o tipo que o mundo devolve, para quem está de fora não mexer na lista por dentro ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- `collide` é a narrow phase (`collision.md`): recebe dois corpos e diz se se tocam, com a normal e a profundidade.
- `time_of_impact` é a deteção contínua (`collision.md`): diz em que instante do passo um círculo rápido vai tocar noutro corpo. `Circle` entra porque só os círculos a usam.
- `CONTINUOUS_TRAVEL`: um círculo que, em relação a outro corpo, anda mais de meio raio num passo é procurado com a deteção contínua. Abaixo disso, a fase discreta chega: o círculo entra pouco no outro corpo e sai pelo lado certo.

### `Contact`: dois corpos a tocar

**Problema:** quem encontra um choque tem de dizer a quem o resolve que par se toca, em que direção e quanto se sobrepõe.

```python
@dataclass(frozen=True, slots=True)
class Contact:
    """Two bodies touching. The normal is a unit vector from `a` to `b`; `depth` is the overlap."""

    a: Body
    b: Body
    normal_x: float
    normal_y: float
    depth: float
```

- É o que a **narrow phase** devolve. A narrow phase é a fase que confirma se dois corpos se tocam mesmo e calcula os dados do contacto (P6 p.9).
- A **normal** é a direção em que os dois corpos se separam: uma seta de `a` para `b`, de comprimento 1. Duas bolas que batem de frente, com `b` à direita de `a`, têm a normal (1, 0).
- A **profundidade** (`depth`) é quanto se sobrepõem. Duas bolas de raio 1 com os centros a 1,5 sobrepõem-se 0,5.
- `frozen=True`: é um facto sobre este passo, e ninguém o muda depois ([bases: Dataclasses](../../../bases.md#dataclasses)).
- Cria-se um `Contact` por choque, não por par testado. Num passo sem choques não se cria nenhum, por isso a regra "não criar objetos em cada frame" fica cumprida no caso normal.

### `PhysicsWorld`: os corpos

**Problema:** alguém tem de ser dono da lista de corpos e de a proteger de alterações às escondidas.

```python
class PhysicsWorld:
    """The game loop calls `step` with a fixed dt (Game Loop, P4), so the result does not
    depend on the frame rate."""

    __slots__ = ("_bodies", "_contacts", "_travel")

    def __init__(self) -> None:
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []
        self._travel: list[float] = []  # how long each body moves this step; reused

    @property
    def bodies(self) -> Sequence[Body]:
        return self._bodies
```

- O mundo é dono da lista de corpos. Quem está de fora lê-a por `bodies`, que devolve a mesma lista sem copiar (ler a cada tick não cria objetos). Como o tipo é `Sequence`, o verificador de tipos não deixa chamar `append` nela. Para pôr e tirar corpos há o `add` e o `remove`.
- `__slots__` escrito à mão, porque esta classe não é uma dataclass: só pode ter estes três atributos ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- `_contacts` é criada uma vez e reutilizada em todos os passos, para não fazer uma lista nova a cada passo. O `_travel`, também: guarda quanto tempo cada corpo anda no passo (abaixo).

### `add` e `remove`

**Problema:** um corpo posto duas vezes andava a dobrar, e tirar um corpo que não está lá é sinal de engano.

```python
    def add(self, body: Body) -> None:
        if body in self._bodies:
            raise ValueError("body is already in the world")
        self._bodies.append(body)

    def remove(self, body: Body) -> None:
        if body not in self._bodies:
            raise ValueError("body is not in the world")
        self._bodies.remove(body)
```

- Os dois casos são erro, e diz-se ([bases: Erros](../../../bases.md#erros-raise-try-e-with)).
- O `in` e o `remove` comparam com `==`. Como o `Body` tem `eq=False` (ver `body.md`), comparam a identidade: tira-se o corpo que se pediu, mesmo que outro tenha os mesmos valores.
- São O(n): percorrem a lista. Com dez corpos não conta, e acontecem fora do passo (ao montar a arena, ao apanhar um power-up).

### `step`: um passo

**Problema:** fazer o tempo andar `dt` segundos, sempre pela mesma ordem, para o resultado ser previsível e igual em todos os PCs.

```python
    def step(self, dt: float) -> Sequence[Contact]:
        """One step: friction changes the velocity, then the velocity moves the body (semi-implicit
        Euler), then the hits are found and resolved. A fast circle moves only up to its time of
        impact, so it cannot pass through anything. Returns this step's contacts in a list that is
        reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        bodies = self._bodies
        for body in bodies:
            if not body.is_static:
                _apply_friction(body, dt)
        travel = self._travel
        travel.clear()
        for body in bodies:
            travel.append(self._first_impact(body, dt))
        for body, time in zip(bodies, travel):
            if not body.is_static:
                body.x += body.vx * time
                body.y += body.vy * time
        self._find_contacts()
        for contact in self._contacts:
            _resolve(contact)
        return self._contacts
```

- `dt` é a duração do passo, em segundos. O ciclo de jogo chama sempre com o mesmo valor (1/60 s), com um acumulador: é o Game Loop (P4 p.24) em passo fixo, técnica que o slide não traz e que o `loop.md` explica. Assim, o jogo dá o mesmo resultado a 30 ou a 144 FPS, e a deteção contínua (P6 pp.17–18) trabalha sempre com o mesmo intervalo.
- `dt` 0, negativo, infinito ou NaN é erro. Andar para trás no tempo é sempre engano, e com `dt` infinito um corpo parado ficava com 0 × ∞ = NaN na posição.
- Os corpos estáticos (paredes) saltam-se: não travam nem andam.
- O passo tem agora três voltas aos corpos. Primeiro o atrito, em todos. Depois, para cada corpo, quanto tempo anda neste passo (`_first_impact`, abaixo): dt, ou menos, se for um círculo rápido que vai bater. Só no fim se move cada um pelo seu tempo.
- Porque não mover logo cada corpo? Porque o time of impact de um corpo calcula-se com os outros nas posições do início do passo. Se um já se tivesse movido, o seguinte media-se contra ele no sítio errado.
- Para os outros, primeiro muda a velocidade (atrito) e só depois a posição, com a velocidade já nova. Chama-se **Euler semi-implícito**. A versão simples (Euler explícito) usa a velocidade antiga para andar e só depois a muda. Com forças que puxam para um ponto (uma mola, uma órbita), o explícito ganha energia aos poucos e fica instável; o semi-implícito não. Com o atrito, a diferença quase não se vê, mas o método fica certo para quando entrar a gravidade do voo em arco. Os dois métodos estão fora dos slides. O teste `test_friction_slows_the_body_before_it_moves` verifica a ordem.
- Sem atrito e sem choque à frente, o corpo anda velocidade × dt e a velocidade não muda: é a primeira lei de Newton, a **inércia** (P6 p.2). Um disco no gelo continua a deslizar até alguma coisa o parar.
- Depois de todos se moverem, procuram-se os choques e resolvem-se um a um.
- Devolve-se a lista de contactos. Por ser a mesma lista em todos os passos, quem a quiser guardar para lá do passo tem de a copiar, e a docstring diz isso.

### `_first_impact`: quanto tempo anda cada corpo

**Problema:** um disco que anda num passo mais do que a espessura de uma parede atravessa-a (tunneling, P6 p.17). Tem de andar só até ao instante em que vai tocar.

```python
    def _first_impact(self, body: Body, dt: float) -> float:
        """How long `body` moves this step: all of dt, or only up to its first time of impact if
        it is a circle that moves fast enough, against something, to pass through it (continuous
        collision detection, P6 pp.17-18). Slower bodies are left to the discrete test."""
        shape = body.shape
        if body.is_static or not isinstance(shape, Circle):
            return dt
        reach = shape.radius * CONTINUOUS_TRAVEL
        earliest = dt
        for other in self._bodies:
            if other is body or math.hypot(body.vx - other.vx, body.vy - other.vy) * dt <= reach:
                continue
            impact = time_of_impact(body, shape.radius, other, dt)
            if impact is not None and impact < earliest:
                earliest = impact
        return earliest
```

- Só os círculos se procuram: o disco e as bolas da petanca são as peças rápidas. Os tacos andam 6,7 por tick e têm 16 de espessura, por isso nunca atravessam nada. Os corpos estáticos não andam.
- Para cada outro corpo, a distância que o círculo anda **em relação a ele** neste passo é a velocidade relativa × dt. Se for menos de meio raio (`reach`), salta-se: a fase discreta trata disso. Esta conta barata deixa de fora quase todos os pares quando o disco vai devagar.
- Para os outros, pede-se o time of impact (`collision.md`). Fica o mais cedo de todos: o disco para no primeiro corpo em que bate.
- O resto do passo, depois do choque, perde-se para esse círculo: fica parado, encostado (uma pele, 0,01, dentro do outro corpo). A fase discreta vê o contacto e o impulso vira-lhe a velocidade, e no passo seguinte já anda para o outro lado. Perder parte de um passo (no máximo 1/60 s) não se nota. Os motores como o Box2D dividem o passo em pedaços para não perder esse tempo; aqui não fez falta (ADR 0015).

### `_find_contacts`: que pares se tocam?

**Problema:** descobrir que corpos se tocam, sem esquecer nenhum par e sem testar o mesmo par duas vezes.

```python
    def _find_contacts(self) -> None:
        """Test every pair once: O(n²) (P6 p.4). Hockey and petanca have about ten bodies, so no
        broad phase yet; the narrow phase (`collide`) checks each pair."""
        contacts = self._contacts
        contacts.clear()
        bodies = self._bodies
        count = len(bodies)
        for i in range(count):
            a = bodies[i]
            for j in range(i + 1, count):
                b = bodies[j]
                if a.is_static and b.is_static:
                    continue
                hit = collide(a, b)
                if hit is not None:
                    contacts.append(Contact(a, b, *hit))
```

- Os dois ciclos percorrem todos os pares: o `j` começa em `i + 1`, por isso cada par aparece uma vez (o par (1, 2) entra, o (2, 1) não) e nenhum corpo se testa consigo próprio.
- Com n corpos são n × (n − 1) ÷ 2 pares: 10 corpos dão 45 pares, 1000 dão quase meio milhão. Este crescimento é o **O(n²)** da P6 p.4. Com os cerca de dez corpos do hóquei e da petanca, chega. A **broad phase** (P6 pp.5–8), que corta os pares que não podem tocar-se antes de os testar, faz falta na Pinta, com centenas de gotas (frente A, M3).
- Usa-se `range` e índices, e não `bodies[i + 1:]`, porque a fatia criava uma lista nova em cada volta do ciclo.
- Dois corpos estáticos nunca colidem: duas paredes encostadas não se empurram. Isto também garante que o `_resolve` nunca divide por zero (abaixo).
- O `collide` escolhe o teste pelo par de formas (círculo-círculo, círculo-polígono ou SAT) e devolve a normal e a profundidade, ou `None`. O mundo junta-lhes os dois corpos e faz o `Contact`. O `*hit` desempacota os três números como argumentos ([bases: Funções](../../../bases.md#funções)).

### `_apply_friction`: o atrito

**Problema:** um disco ou uma bola que desliza tem de perder velocidade aos poucos e parar, sem nunca começar a andar para trás.

```python
def _apply_friction(body: Body, dt: float) -> None:
    """Sliding friction (ADR 0012; not in the slides): the speed drops by the same amount every
    second, whatever it is, along the velocity, and stops at zero instead of turning back."""
    if body.friction == 0.0:
        return
    speed = math.hypot(body.vx, body.vy)
    if speed == 0.0:
        return
    scale = max(speed - body.friction * dt, 0.0) / speed
    body.vx *= scale
    body.vy *= scale
```

- O **atrito** trava sempre a mesma quantidade por segundo: com `friction` 10, um corpo a 50 passa a 40 ao fim de um segundo, e um a 5 para em meio segundo. É o atrito de Coulomb dos livros de física (F = μ·N; a massa corta-se e fica uma travagem constante). Os slides não o trazem; a escolha está no ADR 0012.
- Sem atrito, ou parado, não há nada a fazer, e sai-se logo. O `speed == 0.0` também evita dividir por zero na linha seguinte.
- `math.hypot(vx, vy)` é o comprimento da velocidade, a rapidez, pelo teorema de Pitágoras.
- `scale` é a fração da velocidade que fica. Multiplicar `vx` e `vy` pelo mesmo número muda a rapidez sem mudar a direção: o atrito trava, não desvia.
- O `max(..., 0.0)`: se a travagem deste passo for maior do que a velocidade que resta, o corpo para em 0, em vez de ficar com velocidade negativa e andar para trás. Assim um corpo para mesmo, num tempo finito, e a petanca vai saber quando todas as bolas pararam.

### `_resolve`: o impulso

**Problema:** dois corpos que se tocam têm de ressaltar como na vida real (o mais leve muda mais, nada se cria nem se perde além do que a restituição manda) e deixar de estar um dentro do outro.

```python
def _resolve(contact: Contact) -> None:
    """Impulse resolution (P6 p.2; the impulse formula is not in the slides). Both bodies get the
    same impulse in opposite directions along the normal (third law), so the momentum is kept;
    each changes speed by impulse / mass (second law), so the lighter one changes more. Then the
    overlap is undone, shared in the same proportion."""
    a, b = contact.a, contact.b
    normal_x, normal_y = contact.normal_x, contact.normal_y
    inverse_a, inverse_b = a.inverse_mass, b.inverse_mass
    inverse_total = inverse_a + inverse_b  # never 0: two static bodies are never a contact
    closing_speed = (b.vx - a.vx) * normal_x + (b.vy - a.vy) * normal_y
```

- Um **impulso** é um empurrão muito curto, como uma tacada: em vez de uma força ao longo do tempo, uma mudança de velocidade instantânea. A conta da velocidade com impulsos está fora dos slides; as leis que a justificam estão na P6 p.2.
- `inverse_mass` é 1 ÷ massa, e 0 nas paredes (`body.md`). A soma nunca é 0, porque dois corpos estáticos nunca chegam aqui.
- `closing_speed` é a **velocidade relativa ao longo da normal**: a velocidade de `b` vista por `a`, projetada na direção do choque (produto escalar). Se for negativa, estão a aproximar-se; se for positiva, já se estão a afastar.

```python
    if closing_speed < 0.0:
        restitution = min(a.restitution, b.restitution)
        impulse = -(1.0 + restitution) * closing_speed / inverse_total
        a.vx -= impulse * inverse_a * normal_x
        a.vy -= impulse * inverse_a * normal_y
        b.vx += impulse * inverse_b * normal_x
        b.vy += impulse * inverse_b * normal_y
```

- Só há ressalto se estiverem a aproximar-se. Dois corpos sobrepostos que já se afastam (por exemplo, depois de um choque no passo anterior) não levam outro impulso, senão colavam-se ou vibravam.
- A **restituição** do choque é a menor das duas (ADR 0012): uma bola de borracha contra uma de barro não ressalta.
- A fórmula do impulso: a velocidade de aproximação inverte-se e é multiplicada pela restituição. Com restituição 1, afastam-se tão depressa como se aproximaram; com 0, ficam com a mesma velocidade ao longo da normal. O `1 +` existe porque o impulso tem primeiro de parar a aproximação (o "1") e depois criar o afastamento (a restituição). Dividir pela soma das massas inversas reparte o impulso pelos dois.
- **3.ª lei de Newton, ação e reação** (P6 p.2): `a` leva o impulso num sentido (`-=`) e `b` no outro (`+=`), com o mesmo tamanho. É por isso que o **momento linear** (massa × velocidade, somado) se conserva em todos os choques; o teste `test_momentum_is_kept_whatever_the_masses_and_restitution` verifica-o.
- **2.ª lei de Newton, F = m·a** (P6 p.2): cada um muda de velocidade em impulso × (1 ÷ massa). O mais leve muda mais. Uma parede, com massa inversa 0, não muda nada, e a bola ressalta nela com a mesma fórmula.

```python
    push = contact.depth / inverse_total
    a.x -= push * inverse_a * normal_x
    a.y -= push * inverse_a * normal_y
    b.x += push * inverse_b * normal_x
    b.y += push * inverse_b * normal_y
```

- Mudar as velocidades não chega: os corpos continuam um dentro do outro neste passo. Por isso afastam-se ao longo da normal o suficiente para ficarem só encostados.
- A separação reparte-se como o impulso: o mais leve anda mais. Uma bola de massa 1 encostada a uma de massa 3, com 1 de sobreposição, anda 0,75 e a outra 0,25 (teste `test_the_overlap_is_undone_and_the_heavier_body_moves_less`). Uma parede não anda.
- Resolve-se cada contacto uma vez, pela ordem em que foram encontrados. Com muitas bolas encostadas umas às outras, resolver um par pode voltar a sobrepor outro. Os motores de física como o Box2D repetem a resolução várias vezes por passo; aqui uma passagem chega para o hóquei e a petanca, e repete-se se a petanca mostrar que faz falta.

## Números

Medido com `python -m tools.measure_tick` a 2026-11-02, no PC do António (Python 3.14.7, pygame-ce 2.5.8). Na tarefa dos impulsos, o hóquei ainda não tinha pares de círculos, e o custo extra foi o do ciclo de pares e do atrito. Com o SAT e as paredes, o tick passou a 71–72 µs; esse custo é da narrow phase e está explicado em `collision.md`. Com a deteção contínua, o tick com o disco a voar passou de 97 para 110 µs, medido lado a lado (`collision.md`, ADR 0015).

| Medida | Antes | Depois |
|---|---|---|
| Tick do hóquei, o mais rápido de 5 × 10 000 | 8,9 µs | 9,7 a 9,8 µs |
| Memória temporária por tick | 648 bytes | 648 bytes |

Os 4,4 µs do README foram medidos noutro PC; comparam-se só números do mesmo PC.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop (o passo fixo é fora dos slides, ver `loop.md`) | P4 p.24 | `step(dt)` com `dt` fixo |
| 1.ª lei de Newton, inércia | P6 p.2 | sem atrito, posição += velocidade × dt |
| 2.ª lei de Newton, F = m·a | P6 p.2 | impulso × `inverse_mass` |
| 3.ª lei de Newton, ação e reação | P6 p.2 | o mesmo impulso, com sinais opostos |
| Todos os pares, O(n²) | P6 p.4 | `_find_contacts` |
| Narrow phase (o teste está em `collision.md`) | P6 p.9 | `collide` em `_find_contacts`, `Contact` |
| Deteção contínua e time of impact | P6 pp.17–18 | `_first_impact`, que para o círculo rápido no time of impact |

Fora dos slides: o limiar de meio raio para a deteção contínua, perder o resto do passo depois do choque, o Euler semi-implícito, o atrito de Coulomb, a fórmula do impulso com restituição, a separação pela profundidade, `Sequence`, `__slots__`.

## O que dizer na defesa

- "Cada passo da física faz quatro coisas: atrito, movimento com Euler semi-implícito, deteção dos choques e resposta por impulsos. A ordem é sempre a mesma e o dt é fixo, por isso o resultado não depende dos FPS."
- "O impulso aplica a 2.ª e a 3.ª leis de Newton: os dois corpos levam o mesmo impulso em sentidos opostos, por isso o momento linear conserva-se, e cada um muda de velocidade na proporção de 1 ÷ massa. As paredes têm massa inversa 0."
- "Testamos todos os pares, que é O(n²); com dez corpos chega. A broad phase entra na Pinta, onde há centenas de gotas."
- "Um círculo rápido anda só até ao seu time of impact, para não atravessar paredes finas: é a deteção contínua da P6. Os mais lentos ficam com a fase discreta."

## Perguntas que o docente pode fazer

1. **Porque passo fixo?** Para a física não depender dos FPS. Com passo variável, um PC lento dava passos maiores, o disco atravessava paredes mais vezes e os dois PCs simulavam coisas diferentes.
2. **O que é o Euler semi-implícito, e porque não o explícito?** Muda primeiro a velocidade e depois anda com a velocidade nova. O explícito anda com a velocidade antiga; com forças que puxam para um ponto, como uma mola, ganha energia aos poucos e fica instável. Os dois estão fora dos slides.
3. **Onde estão as leis de Newton?** A 1.ª no movimento sem atrito: a velocidade mantém-se. A 2.ª no impulso a dividir pela massa. A 3.ª no mesmo impulso aplicado com sinais opostos aos dois corpos.
4. **Como sabem que o choque está certo?** Os testes verificam que o momento linear se conserva com qualquer massa e restituição, que a energia se conserva com restituição 1, que bolas iguais trocam de velocidade num choque frontal, e que uma parede não se mexe.
5. **Onde se decide se dois corpos se tocam?** Na narrow phase, em `collision.py`. O mundo só percorre os pares, chama o `collide` e responde aos choques.
6. **Porque é que não há impulso quando já se estão a afastar?** Porque o choque já foi resolvido. Outro impulso puxava-os um para o outro e ficavam a vibrar ou colados.
7. **Para que serve separar as posições, se o impulso já muda as velocidades?** As velocidades só afastam os corpos nos passos seguintes; neste passo continuam um dentro do outro. A separação pela profundidade desfaz isso já.
8. **O que acontece com 1000 corpos?** Quase meio milhão de pares por passo. Aí faz falta uma broad phase, com AABB e uma grelha (P6 pp.5–8), como vai ter a Pinta.
9. **Como evitam que o disco atravesse uma parede fina?** Com deteção contínua: um círculo que anda mais de meio raio num passo, em relação a outro corpo, só anda até ao time of impact. Há um teste com uma bola a 100 por passo contra uma parede de 0,5: sem isto atravessava, com isto ressalta.
10. **O que acontece ao resto do passo, depois do choque?** Perde-se para esse círculo, que fica encostado até ao passo seguinte. No máximo é 1/60 s e não se nota; os motores grandes dividem o passo em pedaços para o aproveitar.
