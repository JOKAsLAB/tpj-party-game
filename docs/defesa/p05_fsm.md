# P5 Máquinas de estados, no nosso código

**Em resumo:** uma máquina de estados é uma maneira de organizar comportamento: algo está sempre num de poucos "modos", e certos acontecimentos fazem-no mudar de um para outro. No nosso jogo há quatro: o adversário do hóquei controlado pelo computador, com três modos (defender, atacar, recuperar), o fluxo do jogo, que passa do menu à partida, à pausa e ao fim, a ronda da petanca, que passa de apontar a rolar e ao fim da ronda, e os códigos secretos do menu principal, que se reconhecem enquanto se escrevem. Este ficheiro explica a matéria da P5 tal como está no código: a FSM de um NPC e Moore e Mealy (ADR 0019), o DFA do fluxo do jogo (ADR 0024), o da ronda da petanca (ADR 0045) e o NDFA dos códigos (ADR 0061).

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

**Problema:** uma máquina de estados tem de dizer, para cada estado e cada evento, qual é o estado seguinte, e ficar onde está quando não há regra.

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

- `party/minigames/hockey/ai.py`: `Mode` (os estados), `Cue` (os eventos), `TRANSITIONS` (a tabela), `OUTPUTS` (o som de cada transição, na secção Moore e Mealy), `step` (um passo da máquina: δ e o som), `next_mode` (só δ) e `HockeyAI.poll` (um tick). Explicação linha a linha em [`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md).

**Problema:** a IA do hóquei tem de mudar de modo conforme o que acontece ao disco, com todas as regras à vista num só sítio; a função de transição δ fica numa tabela.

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

- Q = {Defender, Atacar, Recuperar}; Σ = {remate, disco a ir-se, disco ao alcance, em casa}; q₀ = Defender.
- "Disco a ir-se" é o disco fora da metade da IA, ou a fugir depressa depois de passar o taco. "Disco ao alcance" é o contrário: na metade da IA e sem se estar a ir.
- Os eventos leem-se do estado do jogo em cada tick, por prioridade: um remate primeiro, depois o disco a ir-se, depois o disco ao alcance, por fim estar em casa. Fica o primeiro evento que tem regra no estado atual.

| Estado | Evento | Próximo |
|---|---|---|
| Defender | remate | Defender (laço) |
| Defender | disco ao alcance | Atacar |
| Atacar | disco a ir-se | Recuperar |
| Atacar | remate | Defender |
| Recuperar | remate | Defender |
| Recuperar | disco ao alcance | Atacar |
| Recuperar | em casa | Defender |

### Porquê assim, e o que ficou de fora

- **A tabela, e não objetos de estado** (ADR 0019): os três estados só diferem no alvo do taco, e três classes com `enter`, `update` e `exit` não acrescentavam nada. Com a tabela, as regras leem-se num só sítio.
- **O laço Defender → Defender** é preciso por causa da política de prioridade: sem ele, um remate não tinha regra a Defender, e a escolha descia para "disco ao alcance". Foi um erro da primeira versão, apanhado por testes.
- **"A ir-se" e "ao alcance" nunca valem os dois (issue #12).** Antes, "ao alcance" era só "na minha metade". Logo a seguir a um remate valiam os dois, porque o disco ainda estava na metade da IA, mas a fugir. Atacar passava a Recuperar com "a ir-se"; Recuperar não tem regra para "a ir-se", a escolha descia para "ao alcance" e voltava a Atacar. O estado trocava em todos os ticks. Com os dois eventos contrários, cada tick tem uma só leitura. A política de prioridade (P5 p.26) escolhe entre eventos que valem ao mesmo tempo, mas não impede um ciclo entre dois estados.
- **Porquê "depois de passar o taco".** Um disco a fugir que ainda está entre o taco e a baliza tem de passar pelo taco. Se contasse como "a ir-se", a IA voltava para a linha de guarda e ficava no caminho dele, e o disco batia-lhe por trás e entrava. Medido, esta condição levou os autogolos com o disco a deslizar de 53 para 3 em 2400 jogadas (`codigo/party/minigames/hockey/ai.md`, `_cues`).
- **Memória fora dos estados.** Uma FSM só se lembra do estado atual (P5 p.7). A IA guarda mais: a previsão do remate em curso, o poste do ataque em curso e o último stick enviado. Pô-los em Q multiplicava os estados (Atacar ao poste de cima, Atacar ao de baixo…) sem mudar as regras da tabela. Ficam como variáveis à parte. A previsão e o poste apagam-se numa transição ou num choque; o último stick só muda quando sai um comando novo, porque serve para mandar o `Move` apenas quando o stick muda. Uma máquina de estados com variáveis já sai do modelo dos slides.
- **Ficou de fora uma FSM hierárquica** (P5 p.36): com três estados, não faz falta.
- **Dar a volta ao disco não é um estado** (issue #12). A FSM decide o que fazer; a maneira de atacar sem tocar no disco pelo caminho é geometria dentro do Atacar (`codigo/party/minigames/hockey/ai.md`). Um estado "Contornar" pedia regras novas e margens para não entrar e sair dele a cada tick.

### O que dizer na defesa

- "A IA do hóquei é uma FSM com Q = {Defender, Atacar, Recuperar} e δ numa tabela (estado, evento) → próximo estado, como o dicionário da P5 p.17."
- "Os eventos leem-se do estado do jogo por prioridade, uma decisão por tick (P5 p.26); o laço Defender → Defender faz o remate ganhar."

### Perguntas que o júri pode fazer

1. **O que é um DFA?** Um autómato em que cada par (estado, entrada) tem exatamente um próximo estado (P5 p.8).
2. **A vossa IA é um DFA?** A tabela só define as regras que mudam alguma coisa; para os outros pares, o estado fica (o `.get` com o estado atual por omissão). Isso equivale a ter um laço em todos os pares que faltam, por isso cada par tem um resultado.
3. **Porquê uma tabela e não `if`s?** Porque as regras ficam todas num sítio, legíveis e testáveis uma a uma, e mudar o comportamento é mudar a tabela.
4. **E se dois eventos acontecerem no mesmo tick?** Há uma ordem de prioridade fixa, e fica o primeiro que tem regra no estado atual.
5. **A prioridade chega para a máquina não oscilar?** Não. Com "a ir-se" e "ao alcance" a valer ao mesmo tempo, Atacar ia para Recuperar e Recuperar voltava a Atacar, tick sim, tick não, porque cada um tinha regra para um evento diferente. Corrigiu-se nos eventos: os dois passaram a excluir-se.
6. **A IA guarda alguma coisa fora do estado?** Guarda: a previsão do remate, o poste escolhido e o último stick. Como estados, multiplicavam Q sem mudar as regras. Como variáveis, a previsão e o poste apagam-se numa transição ou num choque, e o último stick só muda com um comando novo. É uma extensão ao modelo dos slides, e diz-se assim.

## Moore e Mealy (pp.14–15)

### O conceito

- Numa máquina de **Moore**, a saída depende só do estado atual: saída = g(estado). É uma saída que "pertence" ao estado, como "a porta está Aberta, passa-se" (P5 pp.14–15).
- Numa máquina de **Mealy**, a saída depende do estado e da entrada: saída = g(estado, entrada). É uma resposta ligada a um estado mais um acontecimento, como "a porta está Fechada e alguém tenta abrir: toca o som de trancada" (P5 p.15).

### Onde está no nosso código

- **Moore: o comportamento de cada modo.** Só o modo decide que regra põe o taco a andar: Defender guarda a linha, Atacar remata ao poste livre, Recuperar volta ao sítio de guarda. É o `match` do `_aim` de `ai.py`, que escolhe pelo modo e por mais nada.

**Problema:** cada modo tem o seu comportamento, e só o modo pode escolher qual corre; o `match` escolhe pelo modo e por mais nada.

```python
    def _aim(self, state: HockeyState) -> tuple[float, float]:
        """The spot the paddle goes to. The mode alone picks the behaviour that works it out, the
        Moore output (P5 pp.14-15). The spot also reads the snapshot, but not the cue, the FSM's
        input: it stays the mode's output, not a response to a mode and cue pair (Mealy)."""
        match self._mode:
            case Mode.DEFEND:
                return self._guard(state)
            case Mode.ATTACK:
                return self._strike_point(state)
            case Mode.RECOVER:
                return self._home
```

- **O alvo e o comando também são Moore.** O ponto para onde o taco vai lê o disco e os tacos, e o `Move` que a IA manda depende do alvo e de onde o taco está agora (o resto do `_aim` e o `poll`, com o `_stick`). Mas nenhum dos dois lê o evento (`Cue`), que é a entrada da máquina, a mesma que entra no δ. O disco e os tacos são os dados com que a regra do modo faz as contas. Por isso o alvo e o comando são a saída de Moore do modo, calculada em cada tick enquanto o modo dura: entrar em Defender por «remate» ou por «em casa» dá a mesma regra.
- **Mealy, como no exemplo dos slides: o som na transição (#42, ADR 0056).** É a única saída de Mealy do jogo. A porta trancada da P5 p.15 toca um som quando se tenta abrir uma porta fechada: a saída sai numa transição e depende do estado e da entrada. A IA faz o mesmo. Ao lado da tabela das transições (δ) há uma segunda tabela, a das saídas (λ), com a mesma chave, (modo, evento):

**Problema:** o som da IA tem de sair na mudança de modo e depender também do que a causou; a função de saída λ fica noutra tabela, com as mesmas chaves de δ.

```python
OUTPUTS: dict[tuple[Mode, Cue], Sound] = {  # the output function λ of a Mealy machine, as a table (P5 pp.14-15)
    (Mode.DEFEND, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.RECOVER, Cue.PUCK_IN_REACH): Sound.AI_ATTACK,
    (Mode.ATTACK, Cue.PUCK_COMING): Sound.AI_ALARM,
    (Mode.RECOVER, Cue.PUCK_COMING): Sound.AI_ALARM,
    # the other rules say nothing: (RECOVER, AT_HOME) enters DEFEND as (RECOVER, PUCK_COMING) does,
    # in silence, so the sound depends on the cue too, not on the mode alone
}
```

- A chave é o par (modo de onde se parte, evento que dispara a regra), como a do `TRANSITIONS`. O valor é o som dessa transição.
- As regras que não estão na tabela não tocam nada: o «sem saída» é também uma saída da máquina. Ficam de fora a volta para Recuperar (o disco foi-se, nada a dizer), o laço Defender → Defender (a IA já está a defender) e a chegada a casa.
- **A prova de que é Mealy e não Moore:** Recuperar → Defender acontece por dois eventos. Com «em casa», a IA chegou ao sítio e não há nada a dizer: silêncio. Com «remate», o adversário rematou e ela corre a defender: toca o alarme. O estado de chegada é o mesmo, Defender, e o som é diferente. Uma saída de Moore dependia só do estado e não podia fazer isto.
- **Cuidado: a prova está só aí.** Todas as entradas em Atacar tocam o mesmo som. Sozinhas, eram iguais a uma saída de Moore: um som tocado ao entrar no estado, no `enter()` de um objeto de estado. O que faz da tabela uma função de (estado, entrada), e não só do estado, é Recuperar → Defender. Se o júri apontar para o ataque, responde-se com o alarme.

| Estado | Evento | Próximo | Som (λ) |
|---|---|---|---|
| Defender | remate | Defender (laço) | nenhum |
| Defender | disco ao alcance | Atacar | ataque (sobe) |
| Atacar | disco a ir-se | Recuperar | nenhum |
| Atacar | remate | Defender | alarme (desce) |
| Recuperar | remate | Defender | alarme (desce) |
| Recuperar | disco ao alcance | Atacar | ataque (sobe) |
| Recuperar | em casa | Defender | nenhum |

- Um passo da máquina dá as duas coisas de uma vez, o próximo modo e o som, com a mesma regra encontrada:

**Problema:** o próximo modo e o som têm de sair da mesma regra, a primeira que serve aos acontecimentos do tick, para nunca se contradizerem e haver uma só decisão por tick.

```python
def step(mode: Mode, cues: Iterable[Cue]) -> tuple[Mode, Sound | None]:
    for cue in cues:
        target = TRANSITIONS.get((mode, cue))
        if target is not None:
            return target, OUTPUTS.get((mode, cue))
    return mode, None
```

- O `poll` da IA chama o `step` em cada tick e, se houver som, pede-o ao serviço de áudio (o Service Locator, [`p04_padroes.md`](p04_padroes.md#service-locator-pp3637)). Nos testes, o serviço é o nulo, e a IA corre muda.

### Porquê assim, e o que ficou de fora

- O `design.md` previa, para Moore, o sprite da IA pelo estado e, para Mealy, o som na transição (ADR 0019). O som entrou no M4 (#42), como acima. O sprite pelo estado não entra: a arte não é avaliada, e a IA desenha-se como o taco do jogador. A distinção de Moore fica no comportamento de cada modo.
- **Ficou de fora um som por estado de chegada** (entrar em Atacar toca isto, entrar em Defender toca aquilo). Era mais simples, mas era Moore disfarçado: dependia só do estado novo, e a chegada a casa e o remate soavam igual.
- **Ficou de fora pôr o som dentro de `TRANSITIONS`**, com pares (próximo modo, som) como valor. As duas funções da máquina, δ e λ, ficam em tabelas à parte, como na definição. O `next_mode`, só com o δ, continua a existir para os testes das transições.
- **Duas correções (issues #12 e #159).** A primeira versão chamava Moore ao alvo do taco. Na #12 passou a chamar-lhe Mealy, porque o alvo do Defender muda com o disco sem o modo mudar. Na #159 voltou a Moore, e é o certo: em λ(estado, entrada), a entrada é a da máquina, o evento, e o alvo não depende dele. O disco é um dado que a regra do modo lê, não uma entrada da FSM.
- **O som da IA ficou na Simplificação (#151, ADR 0062).** Chegou a estar na lista dos cortes, mas é o único sítio do código com uma saída de Mealy: cortá-lo perdia matéria.

### O que dizer na defesa

- "Moore: a saída depende só do estado; no nosso código, o comportamento que cada modo escolhe, com o alvo e o comando que a regra do modo calcula a partir do disco e dos tacos. Mealy: depende do estado e da entrada, que é o evento; no nosso código, só o som da transição."
- "O som da IA é Mealy como a porta trancada da P5 p.15: uma tabela λ com a mesma chave (modo, evento) que a das transições. De Recuperar para Defender, chegar a casa é silêncio e um remate é o alarme: o mesmo estado de chegada com saídas diferentes, o que Moore não consegue."

### Perguntas que o júri pode fazer

1. **Qual é a diferença entre Moore e Mealy?** Moore: saída = g(estado). Mealy: saída = g(estado, entrada).
2. **Onde está cada uma na vossa IA?** O comportamento de cada modo é Moore: só o modo o decide, e o alvo e o comando fazem parte dele. O som da transição é Mealy: depende do modo de onde se parte e do evento.
3. **O alvo do Defender muda com o disco. Isso não o faz Mealy?** Não. Em λ(estado, entrada), a entrada é a da máquina, o evento, o mesmo que entra no δ. O alvo nunca depende do evento: entrar em Defender por «remate» ou por «em casa» dá a mesma regra. O disco e os tacos são dados que a regra do modo lê. Chegámos a chamar-lhe Mealy, e corrigimos (#159).
4. **E o som na transição?** É o exemplo clássico de Mealy (a porta trancada, P5 p.15). Está na tabela `OUTPUTS`, a função λ, com a chave (modo, evento): entrar em Atacar soa a subir, um remate que manda defender soa a descer, e as outras regras ficam em silêncio.
5. **Como provam que o som é Mealy e não Moore?** Recuperar → Defender tem duas regras. Por «em casa» não toca nada; por «remate» toca o alarme. O estado de chegada é o mesmo, e a saída muda com a entrada. Há um teste que verifica isso (`tests/test_hockey_ai.py`, `MealyOutputTest`).
6. **Mas entrar em Atacar toca sempre o mesmo som. Isso não é Moore?** Essas regras, sozinhas, também se faziam com Moore: um som ao entrar em Atacar. A tabela é a mesma função λ(estado, evento) para todas, e é o alarme de Recuperar → Defender que mostra que a saída depende da entrada.
7. **Porque é que a IA soa, se o jogador vê o taco?** O som diz o que a IA decidiu um instante antes de o taco se mexer o bastante para se notar. É baixo e grave, para ficar atrás dos sons das ações. Quem joga sem som vê o mesmo no movimento do taco.

## O fluxo do jogo: um DFA com objetos de estado (pp.7–10, 16–24)

### O conceito

- O 5-tuplo (P5 p.7) e o DFA (p.8) estão explicados na secção da IA, acima. O fluxo do jogo usa-os por inteiro: Q, Σ, δ e q₀ estão todos escritos no código.
- **O F, os estados de aceitação** (p.7), só faz sentido num *reconhecedor*, uma máquina que lê uma palavra e diz se a aceita. O slide avisa que acabar o jogo não é o mesmo que aceitar uma palavra. Num fluxo de jogo, a saída é um estado **terminal** (nenhuma regra sai dele), mas não de aceitação.
- **A δ completa** (p.8): cada par (estado, entrada) tem um resultado, nem que seja um laço. Num jogo, escreve-se com a regra «evento não tratado → fica», o `dict.get` da p.17.
- **As duas formas juntas** (p.16 e pp.20–24): a tabela diz para onde se vai, e os objetos de estado dizem o que se faz em cada estado. Um só sítio muda o estado atual (p.16): o `change`, que faz o `exit` do antigo, a troca e o `enter` do novo, e que não faz nada num laço (p.22).
- **O ciclo de vida** (p.19): o `enter` corre uma vez ao entrar, seja qual for o caminho; o `update`, em cada tick; o `exit`, uma vez ao sair.

Um exemplo pequeno, fora do nosso código (testado), à maneira das pp.22–24:

**Problema:** juntar as duas formas: a tabela diz para onde se vai, e cada objeto de estado faz o seu trabalho ao entrar e ao sair, sem correr nada quando o evento não muda o estado.

```python
class Screen:
    def enter(self) -> None:
        pass

    def exit(self) -> None:
        pass


class Game(Screen):
    def enter(self) -> None:
        print("o relógio anda")

    def exit(self) -> None:
        print("o relógio para")


delta = {
    ("menu", "jogar"): "jogo",
    ("jogo", "esc"): "pausa",
    ("pausa", "esc"): "jogo",
}
screens = {"menu": Screen(), "jogo": Game(), "pausa": Screen()}
current = "menu"
for event in ["jogar", "esc", "foco", "esc"]:
    target = delta.get((current, event), current)   # sem regra, fica
    if target != current:                           # um laço não sai nem entra
        screens[current].exit()
        current = target
        screens[current].enter()
print(current)
# o relógio anda
# o relógio para
# o relógio anda
# jogo
```

O «foco» não tem regra na pausa: é um laço, e nada corre.

### Onde está no nosso código

- `party/core/flow.py`: Q (`ScreenId`), Σ (`FlowEvent`), q₀ (`START`), δ (`TRANSITIONS` e `next_screen`) e o executor (`Flow`). Explicação linha a linha em [`codigo/party/core/flow.md`](codigo/party/core/flow.md), com a tabela inteira em português.
- `party/screens/`: um objeto por estado (`Screen`, no `screen.py`, e as subclasses, nos outros ficheiros da pasta). Em [`codigo/party/screens/screen.md`](codigo/party/screens/screen.md).
- `party/app.py`: o `build_flow`, que dá a cada estado o seu objeto, e o ciclo que entrega as teclas e os frames ao ecrã aberto. Em [`codigo/party/app.md`](codigo/party/app.md).

O único sítio que muda o estado, como o `change` da p.22:

**Problema:** se vários sítios mudassem o estado, um podia esquecer o `exit` ou o `enter`; só o `_change` muda o ecrã, e um laço não corre nenhum dos dois.

```python
    def _change(self, target: ScreenId) -> None:
        """Exit the old screen, switch, enter the new one (P5 p.22). A self-loop runs neither, so an
        event that a screen ignores never restarts it."""
        if target is self._current:
            return
        self._screens[self._current].exit()
        self._current = target
        self._screens[target].enter()
```

- Q = {Menu principal, Escolher minijogo, Escolher modo, Criar sala, Procurar sala, A entrar, Lobby, Jogo, Pausa, Fim, Partida em rede, Menu por cima, Fim em rede, Saída}; Σ = {jogar, escolheu, contra a IA, criar sala, procurar sala, escolheu uma sala, os dois conhecem-se, a partida começou, a sala acabou, sair da sala, voltar, perdeu o foco, a partida acabou, continuar, revanche, menu principal, sair}; q₀ = Menu principal; o F não se aplica.
- São 14 × 17 = 238 pares (estado, evento): 51 na tabela e 187 laços. Todos têm resultado. Um teste verifica os 187 laços e outro as 51 regras, e assim os 238 estão todos verificados (`tests/test_flow.py`).
- **Dois caminhos para o lobby, com o mesmo símbolo.** O anfitrião chega lá de «Criar sala», quando um convidado entra; o convidado chega de «A entrar», quando a sala o aceita. Nos dois, o símbolo é «os dois conhecem-se» (`JOINED`), que vem da rede e não de uma tecla, como «a partida acabou» vem da partida ([`codigo/party/core/flow.md`](codigo/party/core/flow.md)).

### Porquê assim, e o que ficou de fora

- **A tabela e os objetos juntos**, e não só a tabela, como na IA (ADR 0019). Os ecrãs fazem coisas muito diferentes (desenhar menus, correr a partida, escurecer o jogo na pausa), e um objeto por ecrã evita um `if` sobre o ecrã em cada método. Com a tabela, todas as transições leem-se num sítio e testam-se sem pygame (ADR 0024).
- **Ficou de fora cada objeto devolver o estado seguinte**, como no livro que a P4 segue ([`p04_padroes.md`](p04_padroes.md), State): espalhava as transições pelas classes, contra a regra da p.16.
- **Q é um `Enum`**, e não os próprios objetos como nas pp.23–24, para a tabela não precisar de pygame.
- **A partida fica fora de Q**, no objeto do ecrã do jogo: o DFA só se lembra do estado, e a partida tem de sobreviver à pausa.
- **«Perdeu o foco» é um símbolo à parte** de «voltar»: só o jogo tem regra para ele, e num menu um alt-tab não recua um ecrã.
- Criar e procurar sala entraram com a #18; «A entrar» e o lobby, com o passo 2 da #19; os três da partida em rede, com o passo 3b (ADR 0032). Uma FSM hierárquica (p.36) ainda não faz falta com catorze estados: os sete das salas podiam ser um superestado «Em rede», mas não partilham regras que ele poupasse. O Esc de «A entrar» volta à lista, o do menu por cima volta à partida, e o dos outros vai ao modo; o «a sala acabou» só tem regra nos três da partida, que levam ao lobby, porque no próprio lobby a notícia aparece sem mudar de ecrã; e o fechar a janela já vale em todos os estados.
- **A partida em rede tem estados seus**, e não reutiliza o Jogo, a Pausa e o Fim com um modo «em rede» (ADR 0032). Com os mesmos estados, a tabela dizia que o Esc em rede leva à pausa, o que é falso: em rede não há pausa, e o Esc abre um menu por cima de uma partida que continua. A tabela tem de dizer o que o jogo faz, e é por isso que se testa.
- **«A entrar» é um estado, e não uma espera dentro de «Procurar sala»** (ADR 0030). Entre escolher a sala e estar nela, o Esc quer dizer outra coisa (desistir da ligação, e não sair da lista), e o ecrã mostra outra coisa. Escondida no ecrã de procurar, a espera precisava de um `if` em cada método.
- **Os estados das salas não têm regra para «perdeu o foco»:** um alt-tab deixa a sala aberta, a anunciar, a ouvir ou ligada. Em «Criar sala» e «Procurar sala», o enter abre a rede e o exit fecha-a (p.19), e o fluxo corre o exit em qualquer saída, até ao fechar a janela. O exit de «Criar sala» e de «A entrar» também sai da sala, mas só se o convidado ainda não disse quem é; se já disse, a sala passa ao lobby, que continua com ela. O lobby não tem enter nem exit: o Esc sai da sala no próprio ecrã, e o fechar da janela sai no `finally` do `run` (ADR 0030).
- **Uma sala que acaba vai para o lobby**, onde quer que acabe: o lobby já diz «O outro jogador saiu.» ou «A ligação caiu.», e não foi preciso outro ecrã só para a notícia (ADR 0032).
- **A revanche em rede é um laço.** «Revanche» é só o sim deste jogador, e o Fim em rede não tem regra para ele: o ecrã fica. Quem o muda é «a partida começou», que o lobby dá quando o anfitrião junta os dois sins. Contra a IA, a revanche vai logo para o jogo, porque não há por quem esperar.

### O que dizer na defesa

- "O fluxo do jogo é um DFA: Q são os catorze ecrãs, Σ os dezassete acontecimentos, δ uma tabela com a regra 'sem regra, fica', e q₀ o menu principal. O F não se aplica, porque não é um reconhecedor: a saída é terminal."
- "Juntamos as duas formas da P5: a tabela decide para onde se vai, e cada ecrã é um objeto com enter, exit e o seu comportamento. Só o change muda o estado, e um laço não reentra."

### Perguntas que o júri pode fazer

1. **O vosso fluxo é um DFA completo?** Sim. Os 187 pares que não estão na tabela dão o próprio estado, e há um teste que os verifica todos. Outro confirma as 51 regras da tabela, nem mais nem menos.
2. **Qual é o F?** Não se aplica: o fluxo não lê palavras para as aceitar. A saída é terminal, e a P5 p.7 distingue as duas coisas.
3. **Para que querem objetos, se já têm a tabela?** A tabela só diz o próximo estado. O que cada ecrã faz com as teclas, com o tempo e com o desenho está no objeto dele.
4. **Onde fica a partida quando se vai à pausa?** No objeto do ecrã do jogo, fora de Q. O `exit` do jogo para o relógio, e o `enter` retoma-o.
5. **A IA também é uma FSM. Porque é que é diferente?** A IA tem três estados que só mudam o alvo do taco, e chega-lhe a tabela. O fluxo tem ecrãs com comportamentos muito diferentes, e aí os objetos pagam-se.
6. **Se o DFA só se lembra do estado, onde ficam a opção escolhida num menu e o meio segundo do fim?** No objeto de cada ecrã, que os põe a zero no `enter`. É o «pôr um temporizador a zero» do ciclo de vida (P5 p.19). O DFA diz em que ecrã se está; o que um ecrã guarda enquanto está aberto é dele.
7. **E a ligação à sala, que passa de ecrã em ecrã?** Também fica fora de Q, num objeto que dura o jogo todo, a sala (`RoomSession`), que os ecrãs das salas recebem. Como a partida no ecrã do jogo: o DFA diz onde se está, e a sala guarda com quem (ADR 0030; [`codigo/party/net/session.md`](codigo/party/net/session.md)).

## A ronda da petanca: um DFA de três estados (pp.7–8, 14–15)

### O conceito

- É o mesmo modelo das secções de cima: estados Q, entradas Σ, a função δ e o estado inicial q₀ (P5 p.7), com um resultado para cada par (estado, entrada), laços incluídos (o DFA, p.8).
- A diferença está nas entradas. No fluxo, são acontecimentos que chegam de fora (uma tecla, a rede). Na ronda, são condições que a simulação verifica em cada tick: largou a bola, está tudo parado, a pausa acabou.

### Onde está no nosso código

- `party/minigames/petanque/state.py`: `Phase`, os três estados (Q). Explicação em [`codigo/party/minigames/petanque/state.md`](codigo/party/minigames/petanque/state.md).
- `party/minigames/petanque/simulation.py`: δ está espalhada pelo `_play` e pelos métodos que ele chama (`_throw`, `_pass_turn`, `_end_round` e `_new_round`). Explicação em [`codigo/party/minigames/petanque/simulation.md`](codigo/party/minigames/petanque/simulation.md).

O fim de cada tick do `_play`, onde a MOVING e a ROUND_OVER mudam de estado:

**Problema:** a petanca tem de passar a vez quando as bolas param e começar a ronda nova depois de uma pausa; o fim de cada tick olha para a fase e muda-a.

```python
        if self._phase is Phase.MOVING and self._at_rest():
            self._pass_turn()
        elif self._phase is Phase.ROUND_OVER:
            self._pause -= 1
            if self._pause == 0:
                self._new_round()
```

- Q = {AIMING (a apontar), MOVING (a rolar), ROUND_OVER (fim da ronda)}; Σ = {largou, tudo parado e há quem lance, tudo parado e a ronda acabou, a pausa acabou}; q₀ = AIMING; o F não se aplica.
- δ tem quatro regras:

| Estado | Entrada | Próximo |
|---|---|---|
| AIMING | largou | MOVING |
| MOVING | tudo parado, o bolim dentro e ainda há bolas | AIMING |
| MOVING | tudo parado, sem bolas ou com o bolim fora | ROUND_OVER |
| ROUND_OVER | a pausa acabou | AIMING |

- Os outros pares são laços: na AIMING, rodar e carregar não mudam o estado; na MOVING, ninguém joga e as bolas rolam; na ROUND_OVER, a pausa conta.
- O fim da partida fica fora desta máquina: quando um lugar chega aos 5 pontos, a base do minijogo (`Minigame`) marca o vencedor e deixa de avançar a ronda.
- **Moore (pp.14–15):** o que se desenha depende só da fase: a mira só na AIMING, o anel dos pontos só na ROUND_OVER. Não há saída de Mealy: o evento THROW, que saía na transição AIMING → MOVING, só servia o som do lançamento, e saiu com os sons da petanca (#150, ADR 0062).

### Porquê assim, e o que ficou de fora

- **Sem tabela, ao contrário do fluxo e da IA do hóquei.** Cada transição faz trabalho diferente: lançar a bola, passar a vez, dar os pontos, arrumar a ronda. Uma tabela só daria o estado seguinte, e esse trabalho continuava nos métodos. Com quatro regras, os `if` leem-se de uma vez.
- **A fase vai no estado da petanca** (110 bytes), e não só dentro da simulação: o desenho, a IA e o convidado em rede leem-na para saber o que fazer.

### O que dizer na defesa

- "A ronda da petanca é um DFA de três estados, AIMING, MOVING e ROUND_OVER, com q₀ AIMING. As entradas são condições que a simulação vê em cada tick: largar, tudo parado, a pausa acabou. O que não tem regra é um laço."

### Perguntas que o júri pode fazer

1. **Porque não usaram uma tabela, como no fluxo?** Porque cada uma das quatro transições faz trabalho próprio, e a tabela só diria para onde se vai. No fluxo são 51 regras sobre 14 estados, e aí a tabela paga-se.
2. **E se o jogador largar a bola durante a MOVING?** Nada acontece: só a AIMING lê a intenção de quem lança. É um laço, e há um teste que o prova.
3. **Como sabem que a MOVING acaba?** O atrito tira velocidade a tudo o que rola, em cada tick, até 0, e os choques nunca acrescentam energia (ADR 0012; [`p06_fisica.md`](p06_fisica.md)).

## Os códigos do menu: um NDFA simulado com um conjunto de estados (pp.11–13)

### O conceito

- Um código secreto é uma palavra que se escreve no menu principal, letra a letra, sem caixa de texto. O jogo tem de perceber quando a palavra acabou de ser escrita, no meio de todas as outras teclas.
- Exemplo do dia a dia: estás a ouvir alguém soletrar e queres saber se disse «CORAL» ou «COBRE». Depois do C e do O ainda não sabes qual vai ser; guardas as duas hipóteses na cabeça e só deitas uma fora quando chega a letra que a contradiz.
- É isto um **NDFA**, um autómato finito não determinístico (P5 p.11). Num DFA, cada par (estado, símbolo) tem exatamente um próximo estado. Num NDFA, pode ter **zero, um ou vários**.
- Na tabela de um NDFA, cada célula é um **conjunto de estados** (P5 p.12), e não um estado só.
- Para correr um NDFA, **simula-se**: guarda-se o conjunto de todos os estados onde a máquina pode estar. Cada símbolo leva cada um desses estados pela tabela, e a união de onde vão dá o conjunto novo (P5 p.11, «set of possibilities»).
- O NDFA **aceita** se pelo menos um dos caminhos acabar num estado de aceitação, um estado do F (P5 p.11). O traço da p.13 mostra-o: começa em {A}, lê «0» e fica {A, B}, lê outro «0» e fica {A, B, C}; como C é de aceitação, aceita.
- Aqui, ao contrário do fluxo do jogo, o **F aplica-se**: o autómato é mesmo um *reconhecedor* de palavras, e cada código tem o seu estado de aceitação.

Um exemplo pequeno, fora do nosso código (testado), com dois códigos, «ai» e «ao», que começam pela mesma letra:

**Problema:** reconhecer dois códigos que começam pela mesma letra sem saber, ao ler essa letra, qual deles vem; cada célula da tabela dá um conjunto de estados, e segue-se o conjunto todo.

```python
delta = {
    ("q0", "a"): {"q0", "ai:1", "ao:1"},   # o A pode ser o início de "ai" ou de "ao"
    ("q0", "i"): {"q0"},
    ("q0", "o"): {"q0"},
    ("ai:1", "i"): {"ai"},
    ("ao:1", "o"): {"ao"},
}
accepting = {"ai", "ao"}

active = {"q0"}
for symbol in "oaai":
    active = set().union(*(delta.get((state, symbol), set()) for state in active))
    print(symbol, sorted(active), sorted(active & accepting))
# o ['q0'] []
# a ['ai:1', 'ao:1', 'q0'] []
# a ['ai:1', 'ao:1', 'q0'] []
# i ['ai', 'q0'] ['ai']
```

- A célula (q0, «a») tem três estados: é aí que a máquina deixa de ser determinística.
- O q0 volta sempre a si próprio. Por isso o segundo «a» não estraga nada: os caminhos do primeiro morrem, e o q0 começa-os outra vez.
- `set().union(...)` junta os conjuntos de todos os estados ativos ([bases: variáveis e type hints, os conjuntos](bases.md#variáveis-e-type-hints)). Um par que não está na tabela dá o conjunto vazio, e esse caminho morre.

### Onde está no nosso código

- `party/core/codes.py`: Σ (`ALPHABET`), os estados (`CodeState`), q₀ (`START`), a tabela δ (`build_transitions`) e o simulador (`CodeRecogniser`). Python puro, sem pygame. Explicação linha a linha em [`codigo/party/core/codes.md`](codigo/party/core/codes.md).
- `party/screens/menus.py`: o `MainMenuScreen` passa cada tecla ao autómato, e `key_symbol` traduz a tecla para um símbolo de Σ. Em [`codigo/party/screens/menus.md`](codigo/party/screens/menus.md).
- `party/matches.py`: `paint_codes` liga cada código a uma paleta da Pinta. Em [`codigo/party/matches.md`](codigo/party/matches.md).
- `party/minigames/paint/renderer.py`: as paletas (`PALETTES`) e a troca (`use_palette`). Em [`codigo/party/minigames/paint/renderer.md`](codigo/party/minigames/paint/renderer.md).

A tabela δ, com as células como conjuntos (P5 p.12):

**Problema:** montar a tabela δ a partir da lista de códigos, sem a escrever à mão; q₀ ganha uma célula por símbolo, e cada letra depois da primeira dá uma regra.

```python
    table: dict[tuple[CodeState, str], frozenset[CodeState]] = {
        (START, symbol): frozenset({START} | {CodeState(code, 1) for code in words if code[0] == symbol})
        for symbol in ALPHABET
    }
    for code in words:
        for matched in range(1, len(code)):
            table[(CodeState(code, matched), code[matched])] = frozenset({CodeState(code, matched + 1)})
```

Um passo da simulação, como o traço da p.13:

**Problema:** dar um passo com uma tecla em todos os estados ativos de uma vez; o conjunto seguinte é a união dos próximos estados de cada um, e um código acaba quando o seu estado final lá está.

```python
        self._active = frozenset().union(*(self._table.get((state, symbol), frozenset()) for state in self._active))
        return tuple(code for code in self._codes if CodeState(code, len(code)) in self._active)
```

- Os códigos são `coral`, `cobre` e `ciano`. Os três começam por C, e dois por CO: são os prefixos comuns que pedem o não determinismo.
- Σ = as 26 letras minúsculas e um símbolo `?` para qualquer outra tecla (Enter, setas, Esc); 27 símbolos.
- Q = q₀ e um estado por cada letra escrita de cada código: (código, letras certas). São 1 + 3 × 5 = 16 estados. Cada código tem o seu ramo, por isso «C» e «CO» aparecem uma vez por código que começa assim.
- q₀ = (nenhum código, 0 letras). F = os três estados com o código todo escrito.
- A tabela tem 39 entradas: as 27 de q₀, uma por símbolo, e 4 por código (cada letra depois da primeira).
- O traço de «cob» no nosso autómato:

| Símbolo lido | Estados ativos |
|---|---|
| nenhum | {q₀} |
| c | {q₀, coral:1, cobre:1, ciano:1} |
| o | {q₀, coral:2, cobre:2} |
| b | {q₀, cobre:3} |

- Ao reconhecer um código, o menu troca a paleta da Pinta, toca o som `CODE_ACCEPTED` e mostra «Tinta CORAL desbloqueada» por baixo das opções. A tecla continua a ir para o menu: nenhum código tem W nem S, as letras que mexem na escolha, e há um teste que o confirma.

### Porquê assim, e o que ficou de fora

- **Um ramo por código, e não uma árvore de prefixos** (ADR 0061). Com os prefixos partilhados numa árvore (uma *trie*), cada par teria um só próximo estado, e a máquina era um DFA. Mas, quando uma letra falha, um DFA assim tem de recomeçar à mão, e não sabe recomeçar a meio: em «cocoral», o segundo C estragava «co» e o código perdia-se. No NDFA, o laço de q₀ começa um caminho novo em cada letra, e «cocoral» é reconhecido. Há um teste para isso.
- **Simular com o conjunto, e não converter para um DFA.** Qualquer NDFA tem um DFA equivalente (a construção dos subconjuntos), em que cada estado do DFA é um conjunto de estados do NDFA. Os slides não a mostram; é o que a simulação faz em tempo real, só para os conjuntos que aparecem. Com três códigos, o conjunto nunca passa de 4 estados.
- **Um símbolo só para todas as outras teclas.** Σ fica pequeno (27), e uma seta ou o Enter a meio parte o código, como deve.
- **Só no menu principal, e cada visita começa do zero** (o `enter` do ecrã, P5 p.19). Num menu com opções a mudar ou durante a partida, as letras já querem dizer outra coisa (o D e o A movem o jogador).
- **O que se desbloqueia é só desenho.** A paleta muda as cores da Pinta neste PC e não toca no estado nem na rede. Não se grava em disco: dura até se fechar o jogo.
- **Ficou de fora** pôr códigos com W ou S, que também moveriam a escolha do menu, e uma lista de códigos num ficheiro JSON: com três códigos, as constantes chegam.

### Números

- 16 estados, 27 símbolos, 39 entradas na tabela. No máximo 4 estados ativos ao mesmo tempo (logo a seguir a um C).
- Um passo é uma união de, no máximo, 4 conjuntos pequenos, por tecla premida: não se mediu, porque corre uma vez por tecla e não por frame.

### O que dizer na defesa

- "Os códigos do menu são um NDFA: a célula (q₀, C) da tabela tem quatro estados, porque C pode ser o início de qualquer dos três códigos. Simulamos com o conjunto dos estados ativos, como o traço da P5 p.13, e aceitamos quando o estado final de um código está no conjunto."
- "O q₀ tem um laço em todos os símbolos, por isso um código pode começar em qualquer tecla, mesmo na letra que estragou outro. Com uma árvore de prefixos seria um DFA, mas precisava de recomeços à mão."

### Perguntas que o júri pode fazer

1. **O que faz disto um NDFA e não um DFA?** A célula (q₀, «c») tem quatro estados: q₀ e o primeiro estado de cada código. Há pares com vários próximos estados, e pares sem nenhum (uma letra errada dentro de um código), que um DFA completo não pode ter (P5 pp.8 e 11).
2. **Como é que o simulam?** Com um `frozenset` dos estados ativos. Cada tecla leva cada estado pela tabela, e o conjunto novo é a união de todos os resultados. Um par que não está na tabela dá o conjunto vazio, e esse caminho morre.
3. **Quando aceita?** Quando o estado com o código todo escrito está no conjunto: basta um caminho chegar ao F (P5 p.11).
4. **E se eu escrever «cocoral»?** É reconhecido. O segundo C mata os caminhos de «co», mas o laço de q₀ começa outros na mesma letra.
5. **Podiam ter usado um DFA?** Podiam: a construção dos subconjuntos transforma qualquer NDFA num DFA, em que cada estado é um conjunto de estados do NDFA. A simulação faz o mesmo à medida, sem gerar os estados todos. Uma árvore de prefixos também dava um DFA, mas obrigava a recomeçar à mão quando uma letra falha.
6. **Porquê estes três códigos?** Para haver prefixos comuns (C nos três, CO em dois), que é onde o não determinismo se vê, e para nenhum ter W nem S, que mexem na escolha do menu.
7. **O código muda alguma coisa na partida em rede?** Não. Muda só as cores com que este PC desenha a Pinta. O estado, a rede e o outro PC ficam iguais.
