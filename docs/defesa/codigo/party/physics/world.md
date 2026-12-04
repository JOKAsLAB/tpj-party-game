# `party/physics/world.py`

**Em resumo:** o mundo da física guarda todas as peças (os corpos) e faz o tempo andar, um bocadinho de cada vez. Em cada passo, trava as peças que deslizam, move-as, vê quais se estão a tocar e fá-las ressaltar umas nas outras, como bolas de bilhar. Para não comparar cada peça com todas as outras, uma grelha (a broad phase, em `broadphase.py`) diz primeiro que pares estão perto; quem diz se se tocam mesmo é a narrow phase, em `collision.py`. O mundo decide a ordem das coisas e responde aos choques. Um disco muito rápido anda só até ao instante em que vai bater, para não atravessar uma parede fina entre duas imagens. Uma bola atirada ao ar sobe e desce com a gravidade, passa por cima de tudo e cai exatamente onde o mundo disse que ia cair.

## A ideia, sem código

Pensa numa mesa de bilhar filmada a 60 imagens por segundo. Entre uma imagem e a seguinte passam 1/60 s. Para desenhar a imagem seguinte, faz-se sempre o mesmo:

1. Cada bola perde um pouco de velocidade com o atrito do pano.
2. Cada bola anda o que a sua velocidade manda nesse 1/60 s. Se for tão rápida que, nesse tempo, passaria por cima de alguma coisa, anda só até lhe tocar.
3. Procuram-se bolas que ficaram sobrepostas, ou seja, que se tocaram. Para não comparar cada bola com todas, olha-se primeiro só para as que estão na mesma zona da mesa.
4. Para cada par que se toca, as duas ressaltam e afastam-se até deixarem de estar sobrepostas.

O `step` faz exatamente estes quatro pontos. Na matéria, o ponto 1 e o 4 vêm das leis de Newton (P6 p.2), o "só até lhe tocar" do 2 é a deteção contínua (P6 pp.17–18), o 3 é a broad phase com uma grelha (P6 pp.4–8) seguida da narrow phase (P6 p.9).

Agora imagina que alguém atira uma bola por cima da mesa. Enquanto está no ar, o pano não a trava e ela passa por cima das outras bolas; só a gravidade a puxa para baixo. Quando chega ao pano, para de cair, e daí em diante é uma bola como as outras. É a balística da ficha da cadeira.

## O caminho de um passo

```text
 step(dt)
   │ 1. atrito, só no chão: a velocidade desce friction × dt       _apply_friction
   │ 2. movimento: posição += velocidade × tempo                    (Euler semi-implícito)
   │    o tempo é dt, ou o time of impact de um círculo rápido     _find_impacts → grelha → time_of_impact
   │    no ar: a altura segue a parábola; ao chegar ao chão, aterra _fly → time_to_land
   │ 3. procura de choques: a grelha dá os pares, a narrow phase     _find_contacts → grelha → collide
   │    confirma
   │ 4. resposta: impulso nas velocidades, e separar as posições    _resolve
   ▼
 devolve a lista de contactos deste passo (o hóquei tira dela os eventos de choque);
 os que aterraram ficam em landings, para o minijogo decidir o que fazem
```

## O código, bloco a bloco

### Importações

**Problema:** o mundo precisa de contas, de tipos, dos corpos, do teste que diz se dois corpos se tocam e do que diz quando vão tocar.

```python
import math
from collections.abc import Sequence
from dataclasses import dataclass

from party.physics.body import Body, Circle, Point
from party.physics.broadphase import UniformGrid
from party.physics.collision import collide, time_of_impact

CONTINUOUS_TRAVEL: float = 0.5  # radii a circle may move in a step before it is checked for tunneling
GRAVITY: float = 980.0  # world units per second squared: the Earth's g if a world unit were a centimetre
CELL_SIZE: float = 64.0  # world units: a little over a paddle across; measured in tools/measure_broadphase.py
```

- `math`, para o `isfinite` e o `hypot` (comprimento de um vetor).
- `Sequence` é "algo que se lê por índice e se percorre", sem prometer que se pode alterar. É o tipo que o mundo devolve, para quem está de fora não mexer na lista por dentro ([bases: Variáveis e type hints](../../../bases.md#variáveis-e-type-hints)).
- `UniformGrid` é a broad phase (`broadphase.md`): uma grelha que diz que pares de corpos têm as caixas a tocar-se, sem os comparar todos.
- `collide` é a narrow phase (`collision.md`): recebe dois corpos e diz se se tocam, com a normal e a profundidade.
- `time_of_impact` é a deteção contínua (`collision.md`): diz em que instante do passo um círculo rápido vai tocar noutro corpo. `Circle` entra porque só os círculos a usam.
- `CONTINUOUS_TRAVEL`: um círculo que, em relação a outro corpo, anda mais de meio raio num passo é procurado com a deteção contínua. Abaixo disso, a fase discreta chega: o círculo entra pouco no outro corpo e sai pelo lado certo.
- `Point` é um par (x, y), o tipo do ponto onde uma bola vai cair (`landing`, abaixo).
- `GRAVITY` é a **gravidade**, a aceleração que puxa para o chão tudo o que está no ar. Na Terra, *g* é 9,8 m/s², ou 980 cm/s². No jogo, uma unidade do mundo é um píxel; com 980, um píxel porta-se como um centímetro. Uma bola atirada a 45° a 626 por segundo cai a 400 píxeis, meia arena, depois de 0,9 s no ar. É um valor de partida: a Pinta e a petanca afinam-no ao jogar (o mundo recebe-o no construtor, abaixo).
- `CELL_SIZE` é o lado de cada célula da grelha, em unidades do mundo. 64 é pouco mais do que um taco (60 de diâmetro) e cerca de cinco gotas. Escolheu-se medindo vários tamanhos (`measure_broadphase.md`).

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

    __slots__ = ("_bodies", "_contacts", "_gravity", "_grid", "_grounded", "_landings", "_travel")

    def __init__(self, gravity: float = GRAVITY) -> None:
        if not (math.isfinite(gravity) and gravity > 0):
            raise ValueError(f"gravity must be positive and finite, got {gravity}")
        self._bodies: list[Body] = []
        self._contacts: list[Contact] = []
        self._gravity: float = gravity
        self._grid: UniformGrid = UniformGrid(CELL_SIZE)  # broad phase (P6 pp.4-8)
        self._grounded: list[int] = []  # the index of each body in the grid, for the grid's pairs
        self._landings: list[Body] = []
        self._travel: list[float] = []  # how long each body moves this step; reused

    @property
    def bodies(self) -> Sequence[Body]:
        return self._bodies
```

- O mundo é dono da lista de corpos. Quem está de fora lê-a por `bodies`, que devolve a mesma lista sem copiar (ler a cada tick não cria objetos). Como o tipo é `Sequence`, o verificador de tipos não deixa chamar `append` nela. Para pôr e tirar corpos há o `add` e o `remove`.
- `__slots__` escrito à mão, porque esta classe não é uma dataclass: só pode ter estes sete atributos ([bases: Classes e objetos](../../../bases.md#classes-e-objetos)).
- A gravidade chega pelo construtor, com o `GRAVITY` por omissão: o hóquei faz `PhysicsWorld()` e não muda nada, e um minijogo que precise de outra passa-a ali. Tem de ser positiva e finita: com 0, uma bola atirada ao ar nunca mais descia; negativa, caía para cima.
- `_contacts` é criada uma vez e reutilizada em todos os passos, para não fazer uma lista nova a cada passo. O `_travel` e o `_landings`, também: um guarda quanto tempo cada corpo anda no passo, o outro os corpos que aterraram (abaixo).
- `_grid` é a grelha da broad phase, criada uma vez. `_grounded` diz, para cada caixa da grelha, que corpo é: a caixa 3 é o corpo `_bodies[_grounded[3]]`. Os corpos no ar não entram na grelha, por isso os números não coincidem.

### `landings` e `landing`: quem aterrou, e onde vai cair

**Problema:** o minijogo tem de saber que bolas chegaram ao chão neste passo, e onde uma bola no ar vai cair, para a IA apontar e o desenho o mostrar.

```python
    @property
    def landings(self) -> Sequence[Body]:
        """The bodies that reached the ground in the last step, in a list that is reused on the
        next step. The minigame decides what a landing does: the Pinta splashes, the petanca
        rolls (ADR 0036)."""
        return self._landings

    def landing(self, body: Body) -> Point:
        """Where `body` will touch the ground if nothing changes its course: where its shadow
        will be when it lands (ballistics, ficha). In the air nothing slows it down sideways, so
        it is the position plus the velocity times the time to land. A body on the ground is
        already there."""
        time = time_to_land(body.z, body.vz, self._gravity)
        return body.x + body.vx * time, body.y + body.vy * time
```

- `landings` é como a lista de contactos: a mesma lista em todos os passos, esvaziada no início de cada um. Lê-se depois do `step`.
- A física só diz "aterrou". O que isso faz é regra do minijogo: na Pinta, a bola rebenta e pinta o chão; na petanca, continua a rolar com o atrito. Assim o mundo serve os dois sem saber de nenhum (ADR 0036).
- `landing` é a **previsão**. No ar não há atrito, por isso, de lado, a bola anda em linha reta, a velocidade constante (1.ª lei de Newton, P6 p.2). Basta saber quanto tempo vai estar no ar (`time_to_land`, abaixo) e andar esse tempo à velocidade dela.
- Num jogo visto de cima, o `x` e o `y` do corpo são a sombra no chão. O ponto que o `landing` devolve é onde a sombra vai estar quando a bola lhe chegar. É o que a issue pedia: a bola cai onde a sombra dizia.
- Para um corpo no chão, o tempo no ar é 0 e o ponto é onde ele já está.
- A previsão só vale se nada mudar o voo. Como no ar nada toca na bola, só o código do minijogo a pode mudar (um power-up que a desvie, por exemplo).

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
        impact, so it cannot pass through anything. A body in the air has no friction and touches
        nothing: gravity changes its height, and it moves only up to the moment it lands. Returns
        this step's contacts in a list that is reused on the next step: copy it to keep it."""
        if not (math.isfinite(dt) and dt > 0):
            raise ValueError(f"dt must be positive and finite, got {dt}")
        bodies = self._bodies
        self._landings.clear()
        for body in bodies:
            if not (body.is_static or body.is_airborne):
                _apply_friction(body, dt)
        self._find_impacts(dt)
        for body, time in zip(bodies, self._travel):
            if body.is_static:
                continue
            if body.is_airborne:
                time = self._fly(body, dt)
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
- A lista dos que aterraram esvazia-se logo no início: o `landings` diz só o que aconteceu neste passo.
- Os corpos no ar não levam atrito: o atrito é o do chão, e no ar não há chão. A resistência do ar fica de fora; com bolas pesadas e voos de um segundo, não se nota.
- O passo tem agora três voltas aos corpos. Primeiro o atrito, nos que estão no chão. Depois, para cada corpo, quanto tempo anda neste passo (`_find_impacts`, abaixo): dt, ou menos, se for um círculo rápido que vai bater. Só no fim se move cada um pelo seu tempo. Um corpo no ar tem o tempo dado pelo `_fly` (abaixo): dt, ou o instante em que aterra, se for neste passo.
- Porque não mover logo cada corpo? Porque o time of impact de um corpo calcula-se com os outros nas posições do início do passo. Se um já se tivesse movido, o seguinte media-se contra ele no sítio errado.
- Para os outros, primeiro muda a velocidade (atrito) e só depois a posição, com a velocidade já nova. Chama-se **Euler semi-implícito**. A versão simples (Euler explícito) usa a velocidade antiga para andar e só depois a muda. Com forças que puxam para um ponto (uma mola, uma órbita), o explícito ganha energia aos poucos e fica instável; o semi-implícito não. Com o atrito, a diferença quase não se vê. Na altura do voo em arco não se usa nenhum dos dois: a gravidade é constante, e para uma aceleração constante há uma fórmula exata (`_fly`, abaixo). Os dois métodos estão fora dos slides. O teste `test_friction_slows_the_body_before_it_moves` verifica a ordem.
- Sem atrito e sem choque à frente, o corpo anda velocidade × dt e a velocidade não muda: é a primeira lei de Newton, a **inércia** (P6 p.2). Um disco no gelo continua a deslizar até alguma coisa o parar.
- Depois de todos se moverem, procuram-se os choques e resolvem-se um a um.
- Devolve-se a lista de contactos. Por ser a mesma lista em todos os passos, quem a quiser guardar para lá do passo tem de a copiar, e a docstring diz isso.

### `_fly`: um passo no ar

**Problema:** fazer subir e descer uma bola com a gravidade, de modo que caia exatamente onde o `landing` disse, e pará-la quando chega ao chão.

```python
    def _fly(self, body: Body, dt: float) -> float:
        """Ballistics (ficha): z'' = -g. The formulas for a constant acceleration, z + vz·t - g·t²/2
        and vz - g·t, are exact, so after any number of steps the height is the parabola's,
        whatever dt is, and the body lands where `landing` said (ADR 0036). A body that reaches the
        ground in this step lands at that moment, with no vertical speed, joins `landings` and
        stops for the rest of the step, like a fast circle at its time of impact (P6 pp.17-18).
        Returns how long it moved."""
        gravity = self._gravity
        time = time_to_land(body.z, body.vz, gravity)
        if time > dt:
            z = body.z + (body.vz - gravity * dt / 2) * dt
            if z > 0.0:
                body.z = z
                body.vz -= gravity * dt
                return dt
            time = dt  # rounding put the ground a hair before the end of the step
        body.z = 0.0
        body.vz = 0.0
        self._landings.append(body)
        return time
```

- **z'' = −g** quer dizer "a velocidade vertical desce *g* por segundo". É a gravidade da ficha: quem está no ar acelera para baixo, sempre ao mesmo ritmo, seja qual for a altura ou a velocidade.
- Com uma aceleração constante, a física do secundário dá a altura em qualquer instante: z(t) = z₀ + v·t − g·t²/2, e a velocidade: v(t) = v − g·t. O gráfico da altura é uma **parábola**: é o arco.
- O `_fly` aplica estas duas fórmulas a um passo, com t = dt. O `(body.vz - gravity * dt / 2) * dt` é o v·dt − g·dt²/2, escrito com uma multiplicação a menos.
- Porque não o Euler semi-implícito do resto do mundo? Porque o Euler só acerta na parábola quando dt tende para 0. Com o Euler, a altura perde g·dt²/2 em cada passo, e a bola chega ao chão um tick inteiro antes do tempo: lançada a 300 por segundo para cima e 300 de lado, cai 5 píxeis antes do sítio que a fórmula prevê (medido a 2026-11-30). A fórmula exata, aplicada passo a passo, dá a parábola certa em cada tick, com qualquer dt (o teste `test_the_height_follows_the_parabola_at_every_step` compara com 9 casas decimais). Assim, a previsão do `landing` e o voo de verdade batem certo.
- Antes de andar, pergunta-se quanto falta para chegar ao chão (`time_to_land`). Se for mais do que o passo, a bola continua no ar: muda a altura e a velocidade e anda o passo todo.
- Se for no máximo o passo, a bola **aterra** nesse instante: altura 0, velocidade vertical 0, entra em `landings`, e anda de lado só até lá (o `step` usa o tempo que o `_fly` devolve). É a mesma ideia do time of impact da deteção contínua (P6 pp.17–18): parar no instante do toque, aqui com o chão. O resto do passo perde-se, como no círculo rápido (no máximo 1/60 s), e a bola cai no ponto exato.
- O caso do `z > 0.0`: com números reais, se o tempo até ao chão é maior do que o passo, a altura no fim do passo é positiva. Com números do computador, que arredondam, pode dar um zero ou um negativo minúsculo quando as duas coisas quase coincidem. Aí, a bola aterra no fim do passo. Sem isto, ficava com altura 0 e velocidade para baixo: deixava de contar como no ar, sem nunca ter aterrado.
- Ao aterrar, a velocidade de lado fica como estava. A petanca pode travá-la no impacto, se ao jogar fizer falta; a física não decide isso (ADR 0036).

### `_find_impacts`: quanto tempo anda cada corpo

**Problema:** um disco que anda num passo mais do que a espessura de uma parede atravessa-a (tunneling, P6 p.17). Tem de andar só até ao instante em que vai tocar. E isto sem perguntar a cada círculo por todos os outros corpos, que com mil corpos é um milhão de perguntas por passo.

```python
    def _find_impacts(self, dt: float) -> None:
        """How long each body moves this step, into `_travel`: all of dt, or only up to its first
        time of impact if it is a circle that moves fast enough, against something, to pass
        through it (continuous collision detection, P6 pp.17-18). Slower bodies are left to the
        discrete test, and bodies in the air touch nothing. The broad phase gives the candidates:
        each body's box is grown by how far it can go in this step, so two bodies that can meet
        in it have boxes that overlap."""
        bodies = self._bodies
        travel = self._travel
        travel.clear()
        for _ in bodies:
            travel.append(dt)
        count = self._fill_grid(dt)
        grid, grounded = self._grid, self._grounded
        first, second = grid.first, grid.second
        for k in range(count):
            i, j = grounded[first[k]], grounded[second[k]]
            a, b = bodies[i], bodies[j]
            self._impact(a, i, b, dt)
            self._impact(b, j, a, dt)

    def _impact(self, body: Body, index: int, other: Body, dt: float) -> None:
        """If `body` is a circle fast enough against `other` to pass through it, and it hits it
        sooner than anything else seen so far, it moves only up to that moment."""
        shape = body.shape
        if body.is_static or not isinstance(shape, Circle):
            return
        if math.hypot(body.vx - other.vx, body.vy - other.vy) * dt <= shape.radius * CONTINUOUS_TRAVEL:
            return
        impact = time_of_impact(body, shape.radius, other, dt)
        if impact is not None and impact < self._travel[index]:
            self._travel[index] = impact
```

- Começa por dar a todos os corpos o passo inteiro, dt.
- Depois pede à grelha os pares que **podem** bater neste passo (`_fill_grid(dt)`, abaixo). A caixa de cada corpo cresce, para todos os lados, o que ele anda no passo (rapidez × dt). Se dois corpos se encontram a meio do passo, nesse instante cada um está dentro da sua caixa alargada, e as caixas tocam-se. Por isso a grelha nunca deixa de fora um par que ia bater. Também é por isso que a caixa cresce para todos os lados e não só para a frente: o `time_of_impact` olha para a velocidade **relativa**, e só pergunta quando a distância é menor do que ela × dt; as duas caixas alargadas cobrem essa distância.
- Cada par serve nos dois sentidos: `a` pode parar por causa de `b`, e `b` por causa de `a`.
- O `_impact` é a pergunta de antes, para um par. Só os círculos se procuram: o disco e as bolas da petanca são as peças rápidas. Os tacos andam 6,7 por tick e têm 16 de espessura, por isso nunca atravessam nada. Os corpos estáticos não andam.
- Se a distância que o círculo anda **em relação ao outro** neste passo (velocidade relativa × dt) for menos de meio raio (`CONTINUOUS_TRAVEL`), salta-se: a fase discreta trata disso.
- Para os outros, pede-se o time of impact (`collision.md`). Fica o mais cedo de todos: o disco para no primeiro corpo em que bate. Ficar com o menor não depende da ordem dos pares, por isso o resultado é igual ao de perguntar a todos.
- Os corpos no ar ficam de fora dos dois lados, porque não entram na grelha: uma bola no ar não para em nada, e um disco no chão não para numa bola que lhe passa por cima (teste `test_a_fast_ball_on_the_ground_passes_under_a_ball_in_the_air`). O tempo de uma bola no ar decide-o o `_fly`.
- O resto do passo, depois do choque, perde-se para esse círculo: fica parado, encostado (uma pele, 0,01, dentro do outro corpo). A fase discreta vê o contacto e o impulso vira-lhe a velocidade, e no passo seguinte já anda para o outro lado. Perder parte de um passo (no máximo 1/60 s) não se nota. Os motores como o Box2D dividem o passo em pedaços para não perder esse tempo; aqui não fez falta (ADR 0015).

### `_find_contacts`: que pares se tocam?

**Problema:** descobrir que corpos se tocam, sem esquecer nenhum par, sem testar o mesmo par duas vezes, e sem testar todos os pares.

```python
    def _find_contacts(self) -> None:
        """The broad phase (P6 pp.4-8) gives the pairs whose boxes overlap, in the order of a
        double loop, so the contacts come in the same order as testing every pair, O(n²), and
        are resolved in that order. The narrow phase (`collide`) checks each of them. Two static
        bodies never collide, and a body in the air flies over the others (ADR 0036)."""
        contacts = self._contacts
        contacts.clear()
        bodies = self._bodies
        count = self._fill_grid(0.0)
        grid, grounded = self._grid, self._grounded
        first, second = grid.first, grid.second
        for k in range(count):
            a, b = bodies[grounded[first[k]]], bodies[grounded[second[k]]]
            if a.is_static and b.is_static:
                continue
            hit = collide(a, b)
            if hit is not None:
                contacts.append(Contact(a, b, *hit))
```

- Testar todos os pares, com n corpos, são n × (n − 1) ÷ 2 testes: 10 corpos dão 45, 1000 dão quase meio milhão. Este crescimento é o **O(n²)** da P6 p.4. Até à #26 o mundo fazia isso, com um ciclo duplo.
- Agora a **broad phase** (P6 pp.4–8) faz a primeira escolha: a grelha (`broadphase.md`) dá só os pares cujas caixas (AABB) se tocam, já depois de os corpos se moverem. As caixas aqui não crescem (`_fill_grid(0.0)`): procura-se quem está a tocar agora, não quem pode vir a tocar.
- A grelha devolve os pares pela ordem que o ciclo duplo dava: primeiro todos os do corpo 0, depois os do 1, e assim por diante. Os choques resolvem-se um a um, e cada impulso muda as velocidades para o choque seguinte, por isso a ordem conta. Com a mesma ordem, os resultados são iguais aos de antes, número a número (teste `test_the_world_finds_every_contact_in_the_order_of_a_double_loop`; ADR 0044).
- Dois corpos estáticos nunca colidem: duas paredes encostadas não se empurram. Isto também garante que o `_resolve` nunca divide por zero (abaixo).
- Um corpo no ar passa por cima de tudo, paredes incluídas: não entra na grelha, por isso não entra em nenhum par. Uma bola que aterra em cima de outra já está no chão quando os pares se procuram, por isso o choque apanha-a e separa-as nesse passo (teste `test_a_ball_that_lands_on_another_pushes_it`). Obstáculos com altura, que travem uma bola no ar, ficam para a Pinta, se fizerem falta (ADR 0036).
- O `collide` é a narrow phase: escolhe o teste pelo par de formas (círculo-círculo, círculo-polígono ou SAT) e devolve a normal e a profundidade, ou `None`. O mundo junta-lhes os dois corpos e faz o `Contact`. O `*hit` desempacota os três números como argumentos ([bases: Funções](../../../bases.md#funções)).

### `_fill_grid`: as caixas dos corpos na grelha

**Problema:** as duas procuras acima precisam da grelha cheia com as caixas dos corpos no chão, uma com as caixas alargadas pelo passo e a outra sem.

```python
    def _fill_grid(self, dt: float) -> int:
        """Puts the box of every body on the ground in the grid, grown by how far it goes in `dt`,
        and returns how many pairs of boxes overlap. `_grounded` says which body each box is."""
        grid, grounded = self._grid, self._grounded
        grid.clear()
        grounded.clear()
        for index, body in enumerate(self._bodies):
            if body.is_airborne:
                continue
            grounded.append(index)
            grid.add_shape(body.shape, body.x, body.y, body.angle, math.hypot(body.vx, body.vy) * dt)
        return grid.find_pairs()
```

- Esvazia a grelha e a lista `_grounded`, sem criar listas novas.
- Para cada corpo no chão, guarda o índice dele e põe a caixa na grelha. A caixa cresce rapidez × `dt`: com o dt do passo, para a deteção contínua; com 0, para os contactos.
- O `enumerate` dá o índice e o corpo ao mesmo tempo ([bases: Funções](../../../bases.md#funções)).
- As caixas das paredes calculam-se outra vez em cada passo, embora não se mexam. Guardá-las era otimizar sem medição a pedir; não se fez.

### `time_to_land`: quanto tempo falta para chegar ao chão

**Problema:** saber quanto tempo uma bola ainda vai estar no ar, para prever onde cai e para a parar no instante certo.

```python
def time_to_land(z: float, vz: float, gravity: float) -> float:
    """How long a body at height `z`, going up at `vz`, takes to reach the ground: the positive
    root of z + vz·t - g·t²/2 = 0 (ballistics, ficha). Launched from the ground, it is 2·vz / g.
    A body on the ground that is not leaving it gives 0."""
    return (vz + math.sqrt(vz * vz + 2.0 * gravity * z)) / gravity
```

- A bola chega ao chão quando a altura z(t) = z + v·t − g·t²/2 dá 0. É uma equação do 2.º grau em t, e a **fórmula resolvente** dá as duas soluções: t = (v ± √(v² + 2·g·z)) ÷ g.
- Fica a solução com o **+**. Com a altura positiva, a raiz é maior do que |v|, e a solução com o − dá um tempo negativo: o instante, no passado, em que a bola teria saído do chão.
- Atirada do chão (z = 0), dá (v + v) ÷ g = **2·v ÷ g**: o tempo de subida (v ÷ g, até a velocidade chegar a 0) mais o de descida, igual. A 500 por segundo, com g = 980, são 1,02 s no ar. O topo do arco fica a v² ÷ (2·g), 128 píxeis.
- Um corpo no chão parado, ou a ser empurrado para baixo, dá (v + |v|) ÷ g = 0: já lá está.
- É uma função solta, fora da classe, porque só precisa de três números. A IA da petanca, que vai procurar lançamentos, pode usá-la sem um mundo.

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

**Problema:** dois corpos que já se afastam não podem levar outro empurrão, senão colavam-se ou vibravam; só quando se aproximam o impulso troca a velocidade, com a restituição certa.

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

**Problema:** mudar as velocidades deixa os corpos ainda um dentro do outro neste passo, por isso é preciso afastá-los até ficarem só encostados.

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

Com a broad phase (ADR 0044), medido a 2026-11-30, três corridas antes e três depois, alternadas, no mesmo PC (mais carregado do que na medição do voo em arco): o tick do hóquei passou de 157–165 para 261–266 µs, de 1,0% para 1,6% do frame. O tempo vai para encher a grelha duas vezes por passo com as paredes e os obstáculos, que cobrem muitas células. A memória temporária ficou nos 664 bytes. Com 1000 bolas, o passo desce de 784 para 9,1 ms. Tabelas completas na secção da broad phase de [`p06_fisica.md`](../../../p06_fisica.md) e em [`measure_broadphase.md`](../../tools/measure_broadphase.md).

Com o voo em arco (ADR 0036), medido a 2026-11-30 num PC diferente do da tabela, três corridas antes e três depois, as seis nesse PC: o tick do hóquei passou de 83,6–84,0 para 86,7–87,1 µs, o mais rápido de 5 × 10 000. São mais 3 µs, das perguntas "está no ar?" a cada corpo e a cada par, e o tick continua a ser 0,5% do frame. A memória temporária ficou nos 664 bytes. Não se otimiza.

## Matéria usada

| Tópico | Slides | No código |
|---|---|---|
| Game Loop (o passo fixo é fora dos slides, ver `loop.md`) | P4 p.24 | `step(dt)` com `dt` fixo |
| 1.ª lei de Newton, inércia | P6 p.2 | sem atrito, posição += velocidade × dt |
| 2.ª lei de Newton, F = m·a | P6 p.2 | impulso × `inverse_mass` |
| 3.ª lei de Newton, ação e reação | P6 p.2 | o mesmo impulso, com sinais opostos |
| Todos os pares, O(n²), e o que custa | P6 p.4 | o que o `_find_contacts` fazia antes da #26 |
| Broad phase com AABB e grelha uniforme (a grelha está em `broadphase.md`) | P6 pp.4–8 | `_fill_grid`, `_find_contacts`, `_find_impacts` |
| Narrow phase (o teste está em `collision.md`) | P6 p.9 | `collide` em `_find_contacts`, `Contact` |
| Deteção contínua e time of impact | P6 pp.17–18 | `_find_impacts` e `_impact`, que param o círculo rápido no time of impact; o `_fly` para a bola no instante em que toca no chão |
| Balística e gravidade | ficha | `GRAVITY`, `_fly` (z'' = −g, fórmula exata), `time_to_land`, `landing`, `landings` |

Fora dos slides: alargar a caixa pelo caminho do passo para a deteção contínua, os pares pela ordem do ciclo duplo, o limiar de meio raio para a deteção contínua, perder o resto do passo depois do choque, o Euler semi-implícito, o atrito de Coulomb, a fórmula do impulso com restituição, a separação pela profundidade, `Sequence`, `__slots__`, a fórmula exata para a aceleração constante em vez do Euler, passar por cima de tudo no ar e a física só dizer que aterrou (ADR 0036).

## O que dizer na defesa

- "Cada passo da física faz quatro coisas: atrito, movimento com Euler semi-implícito, deteção dos choques e resposta por impulsos. A ordem é sempre a mesma e o dt é fixo, por isso o resultado não depende dos FPS."
- "O impulso aplica a 2.ª e a 3.ª leis de Newton: os dois corpos levam o mesmo impulso em sentidos opostos, por isso o momento linear conserva-se, e cada um muda de velocidade na proporção de 1 ÷ massa. As paredes têm massa inversa 0."
- "Antes da narrow phase há uma broad phase: uma grelha uniforme com a AABB de cada corpo, e só os pares que partilham uma célula são testados. Os pares saem pela ordem do ciclo duplo, por isso os resultados são iguais aos de testar todos os pares, que era O(n²)."
- "Um círculo rápido anda só até ao seu time of impact, para não atravessar paredes finas: é a deteção contínua da P6. Os mais lentos ficam com a fase discreta."
- "No ar, a altura segue z'' = −g com a fórmula exata da aceleração constante, e não com Euler; por isso a bola cai exatamente onde o `landing` previu, e os testes comparam com 9 casas decimais. No ar não há atrito nem choques, e ao tocar no chão a bola para nesse instante, como no time of impact."

## Perguntas que o docente pode fazer

1. **Porque passo fixo?** Para a física não depender dos FPS. Com passo variável, um PC lento dava passos maiores, o disco atravessava paredes mais vezes e os dois PCs simulavam coisas diferentes.
2. **O que é o Euler semi-implícito, e porque não o explícito?** Muda primeiro a velocidade e depois anda com a velocidade nova. O explícito anda com a velocidade antiga; com forças que puxam para um ponto, como uma mola, ganha energia aos poucos e fica instável. Os dois estão fora dos slides.
3. **Onde estão as leis de Newton?** A 1.ª no movimento sem atrito: a velocidade mantém-se. A 2.ª no impulso a dividir pela massa. A 3.ª no mesmo impulso aplicado com sinais opostos aos dois corpos.
4. **Como sabem que o choque está certo?** Os testes verificam que o momento linear se conserva com qualquer massa e restituição, que a energia se conserva com restituição 1, que bolas iguais trocam de velocidade num choque frontal, e que uma parede não se mexe.
5. **Onde se decide se dois corpos se tocam?** Na narrow phase, em `collision.py`. O mundo só percorre os pares, chama o `collide` e responde aos choques.
6. **Porque é que não há impulso quando já se estão a afastar?** Porque o choque já foi resolvido. Outro impulso puxava-os um para o outro e ficavam a vibrar ou colados.
7. **Para que serve separar as posições, se o impulso já muda as velocidades?** As velocidades só afastam os corpos nos passos seguintes; neste passo continuam um dentro do outro. A separação pela profundidade desfaz isso já.
8. **O que acontece com 1000 corpos?** Testar todos os pares eram quase meio milhão de testes por passo. Com a grelha, só os pares que partilham uma célula: com bolas espalhadas, umas centenas (`measure_broadphase.md`).
9. **Como evitam que o disco atravesse uma parede fina?** Com deteção contínua: um círculo que anda mais de meio raio num passo, em relação a outro corpo, só anda até ao time of impact. Há um teste com uma bola a 100 por passo contra uma parede de 0,5: sem isto atravessava, com isto ressalta.
10. **O que acontece ao resto do passo, depois do choque?** Perde-se para esse círculo, que fica encostado até ao passo seguinte. No máximo é 1/60 s e não se nota; os motores grandes dividem o passo em pedaços para o aproveitar.
11. **Porque não usam o Euler semi-implícito também na altura?** Porque o Euler perde g·dt²/2 de altura em cada passo, e a bola chegava ao chão um tick antes do previsto (5 píxeis ao lado, a 300 por segundo). Com a gravidade constante, a fórmula z + v·t − g·t²/2 é exata, e aplicada passo a passo dá a parábola certa em cada tick.
12. **Como sabem onde a bola vai cair?** Pelo tempo no ar, a raiz positiva de z + v·t − g·t²/2 = 0, vezes a velocidade de lado, que no ar não muda. Há um teste com cinco lançamentos (para cima, a cair, para baixo, com passos maiores, a aterrar no primeiro passo) que compara a previsão com o sítio onde a bola aterra.
13. **Uma bola no ar choca com o quê?** Com nada: passa por cima das outras bolas e das paredes. Choca ao aterrar, se cair em cima de outra. Obstáculos com altura ficaram para a Pinta, se ela precisar (ADR 0036).
14. **Porque é que a física não faz a bola rebentar ou rolar ao aterrar?** Porque isso é regra do minijogo. A física põe-na em `landings`; a Pinta rebenta-a, a petanca deixa-a rolar. O mesmo mundo serve os dois.
15. **Como sabem que a grelha não perde choques?** Os testes comparam, em 20 cenas ao acaso, os contactos do mundo com os de um ciclo duplo, um a um e pela mesma ordem. E 10 partidas de hóquei com os tacos ao acaso deram os mesmos estados, tick a tick, antes e depois.
16. **Porque é que a caixa cresce com a velocidade, na deteção contínua?** Porque aí não se pergunta "tocam-se agora?", mas "podem tocar-se durante este passo?". A caixa alargada cobre todos os sítios onde o corpo pode estar durante o passo; se dois se encontram, as caixas alargadas tocam-se.
