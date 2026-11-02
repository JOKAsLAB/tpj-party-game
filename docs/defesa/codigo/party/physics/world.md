# `party/physics/world.py`

**Em resumo:** o mundo da física guarda todas as peças (os corpos) e faz o tempo andar, um bocadinho de cada vez. Em cada passo, trava as peças que deslizam, move-as, vê quais se estão a tocar e fá-las ressaltar umas nas outras, como bolas de bilhar. Quem diz se dois corpos se tocam é a narrow phase, em `collision.py`; o mundo decide a ordem das coisas e responde aos choques.

## A ideia, sem código

Pensa numa mesa de bilhar filmada a 60 imagens por segundo. Entre uma imagem e a seguinte passam 1/60 s. Para desenhar a imagem seguinte, faz-se sempre o mesmo:

1. Cada bola perde um pouco de velocidade com o atrito do pano.
2. Cada bola anda o que a sua velocidade manda nesse 1/60 s.
3. Procuram-se bolas que ficaram sobrepostas, ou seja, que se tocaram.
4. Para cada par que se toca, as duas ressaltam e afastam-se até deixarem de estar sobrepostas.

O `step` faz exatamente estes quatro pontos. Na matéria, o ponto 1 e o 4 vêm das leis de Newton (P6 p.2), o 3 é a narrow phase (P6 p.9), e a ideia de testar todos os pares, com o seu custo, é a da P6 p.4.

## O caminho de um passo

```text
 step(dt)
   │ 1. atrito: a velocidade de cada corpo desce friction × dt     _apply_friction
   │ 2. movimento: posição += velocidade × dt                       (Euler semi-implícito)
   │ 3. procura de choques: todos os pares, pela narrow phase        _find_contacts → collide
   │ 4. resposta: impulso nas velocidades, e separar as posições    _resolve
   ▼
 devolve a lista de contactos deste passo (o hóquei vai usá-la para o som e os golos)
```

## O código, bloco a bloco

### Importações

**Problema:** o mundo precisa de contas, de tipos, dos corpos e do teste que diz se dois corpos se tocam.

```python
import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body
from party.physics.collision import collide
```

- `math`, para o `isfinite` e o `hypot` (comprimento de um vetor).
- `Sequence` é "algo que se lê por índice e se percorre", sem prometer que se pode alterar. É o tipo que o mundo devolve, para quem está de fora não mexer na lista por dentro ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- `collide` é a narrow phase (`collision.md`): recebe dois corpos e diz se se tocam, com a normal e a profundidade.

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

    __slots__ = ("_bodies", "_contacts")

    def __init__(self) -> None:
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []

    @property
    def bodies(self) -> Sequence[Body]:
        return self._bodies
```

- O mundo é dono da lista de corpos. Quem está de fora lê-a por `bodies`, que devolve a mesma lista sem copiar (ler a cada tick não cria objetos). Como o tipo é `Sequence`, o verificador de tipos não deixa chamar `append` nela. Para pôr e tirar corpos há o `add` e o `remove`.
- `__slots__` escrito à mão, porque esta classe não é uma dataclass: só pode ter estes dois atributos ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- `_contacts` é criada uma vez e reutilizada em todos os passos, para não fazer uma lista nova a cada passo.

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
        Euler), then the hits are found and resolved. Returns this step's contacts in a list that
        is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        for body in self._bodies:
            if not body.is_static:
                _apply_friction(body, dt)
                body.x += body.vx * dt
                body.y += body.vy * dt
        self._find_contacts()
        for contact in self._contacts:
            _resolve(contact)
        return self._contacts
```

- `dt` é a duração do passo, em segundos. O ciclo de jogo chama sempre com o mesmo valor (1/60 s), com um acumulador: é o Game Loop (P4 p.24) em passo fixo, técnica que o slide não traz e que o `loop.md` explica. Assim, o jogo dá o mesmo resultado a 30 ou a 144 FPS, e a deteção contínua (P6 pp.17–18) trabalha sempre com o mesmo intervalo.
- `dt` 0, negativo, infinito ou NaN é erro. Andar para trás no tempo é sempre engano, e com `dt` infinito um corpo parado ficava com 0 × ∞ = NaN na posição.
- Os corpos estáticos (paredes) saltam-se: não travam nem andam.
- Para os outros, primeiro muda a velocidade (atrito) e só depois a posição, com a velocidade já nova. Chama-se **Euler semi-implícito**. A versão simples (Euler explícito) usa a velocidade antiga para andar e só depois a muda. Com forças que puxam para um ponto (uma mola, uma órbita), o explícito ganha energia aos poucos e fica instável; o semi-implícito não. Com o atrito, a diferença quase não se vê, mas o método fica certo para quando entrar a gravidade do voo em arco. Os dois métodos estão fora dos slides. O teste `test_friction_slows_the_body_before_it_moves` verifica a ordem.
- Sem atrito, o corpo anda velocidade × tempo e a velocidade não muda: é a primeira lei de Newton, a **inércia** (P6 p.2). Um disco no gelo continua a deslizar até alguma coisa o parar.
- Depois de todos se moverem, procuram-se os choques e resolvem-se um a um.
- Devolve-se a lista de contactos. Por ser a mesma lista em todos os passos, quem a quiser guardar para lá do passo tem de a copiar, e a docstring diz isso.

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

Medido com `python -m tools.measure_tick` a 2026-11-02, no PC do António (Python 3.14.7, pygame-ce 2.5.8). Na tarefa dos impulsos, o hóquei ainda não tinha pares de círculos, e o custo extra foi o do ciclo de pares e do atrito. Com o SAT e as paredes, o tick passou a 71–72 µs; esse custo é da narrow phase e está explicado em `collision.md`.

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
| Deteção contínua precisa de dt fixo | P6 pp.17–18 | razão do passo fixo |

Fora dos slides: o Euler semi-implícito, o atrito de Coulomb, a fórmula do impulso com restituição, a separação pela profundidade, `Sequence`, `__slots__`.

## O que dizer na defesa

- "Cada passo da física faz quatro coisas: atrito, movimento com Euler semi-implícito, deteção dos choques e resposta por impulsos. A ordem é sempre a mesma e o dt é fixo, por isso o resultado não depende dos FPS."
- "O impulso aplica a 2.ª e a 3.ª leis de Newton: os dois corpos levam o mesmo impulso em sentidos opostos, por isso o momento linear conserva-se, e cada um muda de velocidade na proporção de 1 ÷ massa. As paredes têm massa inversa 0."
- "Testamos todos os pares, que é O(n²); com dez corpos chega. A broad phase entra na Pinta, onde há centenas de gotas."

## Perguntas que o docente pode fazer

1. **Porque passo fixo?** Para a física não depender dos FPS. Com passo variável, um PC lento dava passos maiores, o disco atravessava paredes mais vezes e os dois PCs simulavam coisas diferentes.
2. **O que é o Euler semi-implícito, e porque não o explícito?** Muda primeiro a velocidade e depois anda com a velocidade nova. O explícito anda com a velocidade antiga; com forças que puxam para um ponto, como uma mola, ganha energia aos poucos e fica instável. Os dois estão fora dos slides.
3. **Onde estão as leis de Newton?** A 1.ª no movimento sem atrito: a velocidade mantém-se. A 2.ª no impulso a dividir pela massa. A 3.ª no mesmo impulso aplicado com sinais opostos aos dois corpos.
4. **Como sabem que o choque está certo?** Os testes verificam que o momento linear se conserva com qualquer massa e restituição, que a energia se conserva com restituição 1, que bolas iguais trocam de velocidade num choque frontal, e que uma parede não se mexe.
5. **Onde se decide se dois corpos se tocam?** Na narrow phase, em `collision.py`. O mundo só percorre os pares, chama o `collide` e responde aos choques.
6. **Porque é que não há impulso quando já se estão a afastar?** Porque o choque já foi resolvido. Outro impulso puxava-os um para o outro e ficavam a vibrar ou colados.
7. **Para que serve separar as posições, se o impulso já muda as velocidades?** As velocidades só afastam os corpos nos passos seguintes; neste passo continuam um dentro do outro. A separação pela profundidade desfaz isso já.
8. **O que acontece com 1000 corpos?** Quase meio milhão de pares por passo. Aí faz falta uma broad phase, com AABB e uma grelha (P6 pp.5–8), como vai ter a Pinta.
