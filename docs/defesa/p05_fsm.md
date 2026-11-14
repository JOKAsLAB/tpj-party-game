# P5 Máquinas de estados, no nosso código

**Em resumo:** uma máquina de estados é uma maneira de organizar comportamento: algo está sempre num de poucos "modos", e certos acontecimentos fazem-no mudar de um para outro. No nosso jogo, o adversário do hóquei controlado pelo computador é uma máquina destas, com três modos (defender, atacar, recuperar). Este ficheiro explica a matéria da P5 tal como está no código. Cada tópico entra quando o código entra; por agora há a FSM de um NPC e Moore e Mealy (ADR 0019). O DFA do fluxo do jogo e o NDFA dos códigos de teclas são da frente A.

Os slides são os da P5, "Finite State Machines", de Diogo Gomes (36 páginas).

## FSM de um NPC: a IA do hóquei (pp.2–8, 16–27)

### O conceito

- Um **estado** é um modo de comportamento com nome, como Fechada ou Aberta numa porta. Um **evento** é algo que acontece ("abrir"). Uma **transição** muda de estado; uma **ação** faz trabalho, como tocar um som (P5 p.2).
- Há sempre um só estado atual, e para cada evento há um só resultado (P5 p.3). Um só estado evita combinações impossíveis de flags, como "parado" e "a andar" ao mesmo tempo (P5 p.5).
- O **modelo formal** (P5 p.7): um conjunto de estados Q, um alfabeto de entrada Σ, uma função de transição δ que dá o próximo estado a partir do estado e da entrada, e um estado inicial q₀.
- Num **DFA**, cada par (estado, entrada) tem exatamente um resultado; uma tabela completa inclui **laços**, regras que ficam no mesmo estado (P5 p.8).
- Em código, há duas formas (P5 p.16): um **dicionário de transições** (estado, evento) → próximo estado, ou **objetos de estado** com `enter`, `update` e `exit`. Num tick, o evento escolhe a transição e depois o estado atual trabalha (P5 p.23).
- Quando vários eventos acontecem ao mesmo tempo, é preciso uma **política de prioridade** explícita, e uma só decisão por tick (P5 p.26).

Um exemplo pequeno, fora do nosso código (testado), à maneira da P5 p.17:

```python
transitions = {
    ("Defend", "in reach"): "Attack",
    ("Attack", "away"): "Recover",
    ("Recover", "home"): "Defend",
}

def next_state(state: str, event: str) -> str:
    return transitions.get((state, event), state)   # sem regra, fica

state = "Defend"
for event in ["in reach", "away", "in reach", "home"]:
    state = next_state(state, event)
print(state)   # Defend: Attack, Recover, Recover (sem regra), Defend
```

### Onde está no nosso código

- `party/minigames/hockey/ai.py`: `Mode` (os estados), `Cue` (os eventos), `TRANSITIONS` (a tabela), `next_mode` (δ) e `HockeyAI.poll` (um tick). Explicação linha a linha em [`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md).

```python
TRANSITIONS: dict[tuple[Mode, Cue], Mode] = {  # the transition function, as a table (P5 p.17)
    (Mode.DEFEND, Cue.PUCK_COMING): Mode.DEFEND,  # a self-loop (P5 p.8): a shot outranks the rest
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.ATTACK, Cue.PUCK_AWAY): Mode.RECOVER,
    (Mode.ATTACK, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_COMING): Mode.DEFEND,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Mode.ATTACK,
    (Mode.RECOVER, Cue.AT_HOME): Mode.DEFEND,
}
```

- Q = {Defender, Atacar, Recuperar}; Σ = {remate, disco a ir-se, disco na minha metade, em casa}; q₀ = Defender.
- Os eventos leem-se do estado do jogo em cada tick, por prioridade: um remate primeiro, depois o disco a ir-se, depois o disco ao alcance, por fim estar em casa. Fica o primeiro evento que tem regra no estado atual.

| Estado | Evento | Próximo |
|---|---|---|
| Defender | remate | Defender (laço) |
| Defender | disco na minha metade | Atacar |
| Atacar | disco a ir-se | Recuperar |
| Atacar | remate | Defender |
| Recuperar | remate | Defender |
| Recuperar | disco na minha metade | Atacar |
| Recuperar | em casa | Defender |

### Porquê assim, e o que ficou de fora

- **A tabela, e não objetos de estado** (ADR 0019): os três estados só diferem no alvo do taco, e três classes com `enter`, `update` e `exit` não acrescentavam nada. Com a tabela, as regras leem-se num só sítio.
- **O laço Defender → Defender** é preciso por causa da política de prioridade: sem ele, um remate não tinha regra a Defender, e a escolha descia para "disco na minha metade". Foi um erro da primeira versão, apanhado por testes.
- **Ficou de fora uma FSM hierárquica** (P5 p.36): com três estados, não faz falta.

### O que dizer na defesa

- "A IA do hóquei é uma FSM com Q = {Defender, Atacar, Recuperar} e δ numa tabela (estado, evento) → próximo estado, como o dicionário da P5 p.17."
- "Os eventos leem-se do estado do jogo por prioridade, uma decisão por tick (P5 p.26); o laço Defender → Defender faz o remate ganhar."

### Perguntas que o júri pode fazer

1. **O que é um DFA?** Um autómato em que cada par (estado, entrada) tem exatamente um próximo estado (P5 p.8).
2. **A vossa IA é um DFA?** A tabela só define as regras que mudam alguma coisa; para os outros pares, o estado fica (o `.get` com o estado atual por omissão). Isso equivale a ter um laço em todos os pares que faltam, por isso cada par tem um resultado.
3. **Porquê uma tabela e não `if`s?** Porque as regras ficam todas num sítio, legíveis e testáveis uma a uma, e mudar o comportamento é mudar a tabela.
4. **E se dois eventos acontecerem no mesmo tick?** Há uma ordem de prioridade fixa, e fica o primeiro que tem regra no estado atual.

## Moore e Mealy (pp.14–15)

### O conceito

- Numa máquina de **Moore**, a saída depende só do estado atual: saída = g(estado). É uma saída que "pertence" ao estado, como "a porta está Aberta, passa-se" (P5 pp.14–15).
- Numa máquina de **Mealy**, a saída depende do estado e da entrada: saída = g(estado, entrada). É uma resposta ligada a um estado mais um acontecimento, como "a porta está Fechada e alguém tenta abrir: toca o som de trancada" (P5 p.15).

### Onde está no nosso código

- **Moore: o alvo do taco.** Cada modo da IA tem o seu alvo, que só depende do modo (e do que esse modo lê do jogo): Defender aponta à linha de guarda, Atacar a um ponto junto ao disco, Recuperar ao sítio de guarda. É o `_aim` de `ai.py`.

```python
    def _aim(self, state: HockeyState) -> tuple[float, float]:
        """The Moore output (P5 p.14): each mode's own aim, worked out from the snapshot."""
        match self._mode:
            case Mode.DEFEND:
                return self._home[0], self._guard_y(state.puck)
            case Mode.ATTACK:
                return self._strike_point(state)
            case Mode.RECOVER:
                return self._home
```

- **Mealy: o comando.** O `Move` que a IA manda depende do modo (pelo alvo) e da entrada (onde o taco está agora), e só sai quando muda. É o `poll`, com o `_stick`.

### Porquê assim, e o que ficou de fora

- O `design.md` previa, para Moore, o sprite da IA pelo estado e, para Mealy, o som na transição. A arte e o som entram no M4 (ADR 0019). O que já existe mostra a mesma distinção no comportamento: o que pertence ao estado (o alvo) e o que responde à entrada (o comando).

### O que dizer na defesa

- "Moore: a saída depende só do estado; no nosso código, o alvo do taco de cada modo. Mealy: depende do estado e da entrada; o comando, que vem do alvo e da posição do taco."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre Moore e Mealy?** Moore: saída = g(estado). Mealy: saída = g(estado, entrada).
2. **Onde está cada uma na vossa IA?** O alvo de cada modo é Moore; o comando que a IA manda, que depende também de onde está o taco, é Mealy.
3. **E o som na transição?** É o exemplo clássico de Mealy (a porta trancada, P5 p.15), e entra quando houver som (M4).
