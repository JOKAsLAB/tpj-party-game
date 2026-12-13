# Deck dos padrões: o que tem cada slide

**Em resumo:** um deck de 20 slides sobre os 15 padrões da P4 tal como estão no party game: 14 no código e o Singleton, que ficou de fora de propósito. Serve para estudar e, se houver tempo na defesa, para apresentar. Cada slide mostra o jogo a mexer, a definição, o código e onde ele está. O que se diz em cada slide está no [`guiao.md`](guiao.md), ao lado.

A explicação completa de cada padrão está no [`p04_padroes.md`](../p04_padroes.md). Este ficheiro só diz o que vai no slide e aponta para lá.

## Antes de tudo

- **Para que serve.** Para estudar, sobretudo. O docente não pediu slides: a defesa é jogar e depois abrir o projeto (visita guiada em [`visita/`](visita/README.md)). Se houver tempo, o deck mostra os padrões em 11 min, ou em 6 com os slides marcados com ★.
- **Ordem.** A do caminho de um tick: o motor primeiro (loop, comandos, eventos, ecrãs, serviços), depois a base dos minijogos, e por fim o que é de cada minijogo.
- **Cada slide de padrão** tem o nome e a página da P4, uma frase-título, a definição numa linha, um excerto curto do código (copiado do ficheiro: pode saltar linhas, mas não muda nenhuma), onde está e porque ficou assim. À direita, um GIF do jogo onde o padrão se vê.
- **Os GIFs** são gravados do jogo, sem janela: a IA contra a IA, ou o jogo inteiro com teclas carregadas a frames certos. Os excertos conferem-se com o código antes de cada versão do deck.

## 1. Capa ★ · ~15 s

- **No slide:** «Party game», «Os 15 padrões da P4 no nosso código», Tópicos de Programação para Jogos, 2026/27, e os dois nomes, como no README.
- **Visual:** a Pinta, IA contra IA, a ocupar o slide todo.

## 2. O jogo ★ · ~30 s

- **Título:** «Três minijogos, o mesmo motor».
- **No slide:** hóquei (tempo real, ganha quem marca 5 golos), Pinta a arena (tempo real, ganha quem pinta mais chão em 60 s) e petanca (por turnos, ganha quem chega a 5 pontos). Cada um joga-se contra a IA ou em rede, entre dois PCs.
- **Visual:** os três minijogos lado a lado, a mexer.

## 3. O mapa dos padrões ★ · ~30 s

- **Título:** «15 padrões: 14 no código, 1 de fora de propósito».
- **No slide:** uma tabela.

| Onde | Padrões |
|---|---|
| Motor, os três minijogos usam-no | Game Loop, Update Method, Double Buffer, Command, Event Queue, Observer, State, Service Locator |
| Base dos minijogos | Subclass Sandbox |
| Hóquei | Type Object, Bytecode |
| Pinta a arena | Component, Flyweight, Prototype |
| Petanca | o desfazer do Command |
| De fora | Singleton |

## 4. Game Loop (P4 p.24) · ~35 s

- **Título:** «O jogo avança em ticks de 1/60 s, a 30 ou a 144 FPS».
- **Definição:** o ciclo ler o input → atualizar → desenhar, com um relógio que separa o tempo do jogo da velocidade do PC.
- **Código** (`party/core/loop.py`, `FixedStep.advance`):

```python
self._accumulator_ns += min(frame_ns, self._max_frame_ns)
ticks, self._accumulator_ns = divmod(self._accumulator_ns, self._tick_ns)
return ticks
```

- **Onde:** `party/core/loop.py` (`FixedStep`, o acumulador, e `GameLoop`); `party/app.py` (`run`: a janela, o relógio e o desenho, uma vez por frame).
- **Porquê:** com passo variável, um PC lento dava passos maiores, e a física dava resultados diferentes conforme o PC. Em rede, só o anfitrião simula, mas os dois PCs contam os ticks ao mesmo ritmo, e os comandos e os estados levam o número do tick.
- **Visual:** hóquei, IA contra IA.

## 5. Update Method (P4 pp.25–26) · ~30 s

- **Título:** «O loop chama o `update` sem saber que minijogo está a correr».
- **Definição:** cada objeto tem um `update` que simula um tick do seu comportamento, e o loop chama-o em todos.
- **Código** (`party/core/minigame.py`, `Minigame.update`):

```python
self._events = self._no_events
if self._outcome is Outcome.PLAYING:
    self._play(intents, dt)
return self._snapshot(tick, self._events)
```

- **Onde:** `party/core/loop.py` (o contrato `Simulation`); `party/core/minigame.py` (o `update` da base, igual nos três); `party/minigames/hockey/simulation.py` (o `update` de cada taco).
- **Porquê:** o `update` recebe tudo por argumento e devolve o `State`, e o loop não sabe como o minijogo guarda as coisas. É stamp coupling (P3 p.9): cada minijogo usa só uma parte das intenções (o hóquei lê 2 dos 6 campos).
- **Visual:** Pinta, IA contra IA.

## 6. Double Buffer (P4 p.23) · ~35 s

- **Título:** «Desenha-se escondido e mostra-se o frame inteiro de uma vez».
- **Definição:** dois buffers: escreve-se no de trás, lê-se o da frente, e no fim trocam.
- **Código** (`party/core/loop.py`, `GameLoop._run_tick`, e `party/app.py`, `run`):

```python
self._previous, self._current = self._current, state
```

```python
pygame.display.flip()
```

- **Onde:** em três sítios. No ecrã, o `flip` da `party/app.py`. No estado, o `State` imutável de `party/core/state.py`, que o desenho, a IA e a rede leem. No loop, o `previous` e o `current` do `GameLoop`.
- **Porquê:** cada tick faz um `State` novo em vez de reutilizar dois buffers, porque o estado também vai para a rede e para a IA. Custo medido: 712 bytes temporários por tick, e 15,2 KiB retidos depois de 10 000 ticks (README, «O jogo hoje»).
- **Visual:** hóquei, IA contra IA.

## 7. Command (P4 pp.3–6) ★ · ~40 s

- **Título:** «O teclado, a IA e a rede dão os mesmos comandos».
- **Definição:** um pedido feito objeto, com um `execute`; quem cria o pedido fica separado de quem o executa.
- **Código** (`party/core/commands.py`, `Move`, e `party/core/loop.py`, `GameLoop._run_tick`):

```python
def execute(self, intent: PlayerIntent) -> None:
    intent.move_x = self.x
    intent.move_y = self.y
```

```python
for command in controller.poll(tick, self._current):
    command.execute(intent)
```

- **Onde:** `party/core/commands.py` (`Move`, `Aim`, `Charge`, `Release`, `Neutral`, `Undo`); `party/core/controller.py` (o contrato `Controller`); `party/core/keyboard.py` (`KeyboardController`); `party/minigames/hockey/ai.py` (`HockeyAI`).
- **Porquê:** o comando escreve na `PlayerIntent` («quero ir para a esquerda») e não mexe no taco. As velocidades ficam no minijogo, num sítio só.
- **Visual:** hóquei contra a IA: a IA joga com comandos, como o teclado.

## 8. Desfazer (P4 p.7) · ~35 s

- **Título:** «O U desfaz o último lançamento, e a resposta da IA vai com ele».
- **Definição:** desfazer é voltar ao estado de antes de uma ação. Na P4, cada comando sabe desfazer-se: o `Up` guarda a posição anterior (`self.prev`), e o `undo()` repõe-na.
- **Código** (`party/minigames/petanque/simulation.py`, `PetanqueSimulation._undo`):

```python
history = self._history
if not any(table.thrower == seat for table in history):
    return
while history[-1].thrower != seat:
    history.pop()
self.set_table(history.pop())
```

- **Onde:** `party/core/commands.py` (o comando `Undo`, tecla U); `party/minigames/petanque/simulation.py` (a pilha `_history` e o `_undo`). Só contra a IA, só enquanto se aponta, só na ronda em curso.
- **Porquê:** guarda-se a mesa (`Table`) antes de cada lançamento, em vez de desfazer comandos: o `undo()` de cada comando não trazia de volta os choques nem as bolas fora (ADR 0053).
- **Visual:** petanca: o jogador lança, a IA responde, o U repõe a mesa.

## 9. Event Queue (P4 pp.34–35) · ~35 s

- **Título:** «Um toque no Espaço entre dois ticks não se perde».
- **Definição:** separar o momento em que se envia do momento em que se processa: quem envia põe na fila e volta, quem processa tira mais tarde, pela ordem (FIFO).
- **Código** (`party/core/keyboard.py`, `KeyboardController.press` e `poll`):

```python
self._queue.append(Release if self._charging else Charge)
```

```python
for make in self._queue:
    commands.append(make(tick))
self._queue.clear()
```

- **Onde:** em três sítios. A fila do teclado (`party/core/keyboard.py`); a ligação TCP do lobby, com uma thread e uma `SimpleQueue`, a forma da p.35 (`party/net/link.py`); a caixa de entrada dos comandos da rede (`party/net/remote_commands.py`).
- **Porquê:** as teclas chegam ao ritmo dos frames e os comandos aplicam-se ao ritmo dos ticks. A 120 FPS, metade dos frames não corre nenhum tick: sem a fila, um toque no espaço entre dois ticks perdia o lançamento.
- **Visual:** a Pinta: teclas a meio da partida, a pausa e o regresso.

## 10. Observer (P4 pp.12–14) ★ · ~40 s

- **Título:** «O golo não sabe quem o ouve: o HUD e o som inscrevem-se».
- **Definição:** uma dependência de um para muitos: quando um objeto muda, os dependentes são avisados, e quem muda não os conhece.
- **Código** (`party/app.py`, `subscribe_sounds`, e `party/core/events.py`, `GameEvents.dispatch`):

```python
events.subscribe(GOAL_SCORED, play_goal)
events.subscribe(MATCH_OVER, play_match_over)
```

```python
for handler in tuple(handlers):
    handler(event)
```

- **Onde:** `party/core/events.py` (`GameEvents`: `subscribe`, `unsubscribe`, `dispatch`; o `MatchEvents` publica o golo e o fim); `party/screens/match.py` (o HUD inscreve-se no golo enquanto a partida está no ecrã); `party/app.py` (os sons do golo e do fim).
- **Porquê:** a forma funcional da p.14: o ouvinte é uma função, sem herdar de uma classe `Observer`.
- **Visual:** hóquei: a IA marca e o marcador pulsa. O «GOLO» no meio vem do estado, e não do evento.

## 11. State (P4 pp.20–22) ★ · ~35 s

- **Título:** «Cada ecrã é um objeto, e a tecla vai para o que está aberto».
- **Definição:** um objeto muda de comportamento quando o seu estado interno muda, e parece mudar de classe.
- **Código** (`party/app.py`, `handle_event`):

```python
elif event.type == pygame.KEYDOWN:
    meaning = flow.screen.key_down(event.key)
    if meaning is not None:
        flow.fire(meaning)
```

- **Onde:** `party/screens/screen.py` (a base `Screen`: `enter`, `exit`, `key_down`, `key_up`, `update`, `draw`); um objeto por ecrã em `party/screens/` (`menus.py`, `match.py`, `rooms.py`, `room_match.py`); `party/core/flow.py` (as transições, a DFA da P5).
- **Porquê:** sem o `if/elif` da p.22. Com 14 ecrãs e seis métodos, cada método teria 14 ramos. Um ecrã novo é uma classe nova, sem mexer nos outros.
- **Visual:** os menus, de ecrã em ecrã. O S desce a escolha num menu e, numa partida, mexe o jogador.

## 12. Service Locator (P4 pp.36–37) · ~35 s

- **Título:** «Quem toca um som pede-o ao locator, sem saber quem o faz».
- **Definição:** um ponto de acesso global a um serviço, que esconde a classe de quem o presta e como foi escolhida.
- **Código** (`party/app.py`, `play_goal`, e `party/core/services.py`, `ServiceLocator.provide_audio`):

```python
services.get_audio().play(Sound.GOAL)
```

```python
self._audio = NullAudio() if audio is None else audio
```

- **Onde:** `party/core/services.py` (`Audio`, `NullAudio`, `Images`, `NullImages`, `ServiceLocator` e o locator do jogo, `services`); `party/core/mixer_audio.py` (o provider verdadeiro, `MixerAudio`); `party/app.py` (o `run` dá-lhe o provider ao arrancar).
- **Porquê:** pelo construtor, o áudio tinha de passar por objetos que não o usam até chegar à IA do hóquei e aos menus. O serviço nulo deixa o jogo correr mudo num PC sem placa de som (ADR 0055).
- **Visual:** hóquei: o som do golo é pedido ao locator.

## 13. Singleton (P4 pp.18–19) ★ · ~30 s

- **Título:** «O Singleton ficou de fora, de propósito».
- **Definição:** garantir que uma classe tem uma só instância e dar um ponto de acesso global a ela.
- **Código** (`party/core/services.py`): o locator do jogo é um objeto global, mas a classe deixa criar outro.

```python
services: ServiceLocator = ServiceLocator()
```

- **No jogo:** há uma sala (`RoomSession`), um objeto dos eventos de jogo (`GameEvents`) e um locator, mas nenhum é Singleton. A sala e os eventos chegam pelo construtor; os testes criam os seus.
- **Porquê:** com um Singleton, os testes partilhavam o mesmo objeto, e os testes de dois PCs precisam de duas salas no mesmo processo. A dependência escondida é o custo da P9 p.5.
- **Visual:** petanca, IA contra IA.

## 14. Subclass Sandbox (P4 pp.28–29) · ~35 s

- **Título:** «Os três minijogos escrevem as regras só com as operações da base».
- **Definição:** a base dá operações protegidas, e cada subclasse escreve o seu comportamento num método sandbox, só com elas.
- **Código** (`party/core/minigame.py`, `Minigame`):

```python
@abstractmethod
def _play(self, intents: Sequence[PlayerIntent], dt: float) -> None:
    """The sandbox method: one tick of this minigame's rules, written with the operations below."""
```

- **Onde:** `party/core/minigame.py` (`_play` e as oito operações: `_add_body`, `_remove_body`, `_step_physics`, `_landings`, `_emit`, `_award_point`, `_set_score`, `_end_match`); as subclasses em `party/minigames/hockey/simulation.py`, `paint/simulation.py` e `petanque/simulation.py`.
- **Porquê:** só a base guarda o mundo da física, os eventos e o marcador. Se um deles mudar, muda um método da base, não os três minijogos.
- **Visual:** hóquei, IA contra IA.

## 15. Type Object (P4 pp.30–31) ★ · ~35 s

- **Título:** «Um obstáculo novo é uma linha no JSON, sem código».
- **Definição:** uma classe de tipo guarda o que todos os objetos desse tipo partilham, e cada objeto aponta para o seu tipo.
- **Código** (`party/minigames/hockey/obstacles.json`):

```json
"arena": [
  {"type": "l_piece", "x": 360, "y": 60, "angle": 0},
  {"type": "bar", "x": 330, "y": 470, "angle": 0.5},
  {"type": "bar", "x": 470, "y": 470, "angle": -0.5}
]
```

- **Onde:** `party/minigames/hockey/obstacles.py` (`ObstacleType`: contorno, forma, restituição e cor; `Obstacle`: o tipo, a posição e o ângulo); `obstacles.json` (os tipos e a pista); `simulation.py` (um corpo da física por obstáculo).
- **Porquê:** com uma subclasse por obstáculo, cada tipo novo era código novo (ADR 0017). As duas barras partilham o mesmo objeto `ObstacleType`.
- **Visual:** hóquei: o L e as duas barras.

## 16. Bytecode (P4 p.27) ★ · ~40 s

- **Título:** «Cada power-up é um programa que uma máquina virtual corre».
- **Definição:** passar comportamento de código para dados, e criar uma máquina virtual que interpreta e executa esses dados.
- **Código** (`party/minigames/hockey/powerups.json`, o `boost`, e `party/minigames/hockey/bytecode.py`, `run`):

```json
"program": ["PUCK_VX", ["PUSH", 1.5], "MUL", "PUCK_VY", ["PUSH", 1.5], "MUL", "SET_PUCK_VELOCITY"]
```

```python
case Op.MUL:
    right, left = stack.pop(), stack.pop()
    stack.append(left * right)
```

- **Onde:** `party/minigames/hockey/bytecode.py` (as 8 instruções `Op`, o montador `assemble` e a VM `run`); `powerups.json` (os quatro programas); `simulation.py` (o `_update_powerup` corre o programa; o `_Effects` é a única porta da VM para o jogo).
- **Porquê:** com uma função Python por power-up, cada power-up novo era código novo (ADR 0018). A VM executa o `boost` sem saber o que é um boost.
- **Visual:** hóquei: o disco apanha um power-up.

## 17. Component (P4 pp.32–33) · ~35 s

- **Título:** «O jogador da Pinta são três componentes que não se conhecem».
- **Definição:** uma entidade que toca em várias áreas divide-se em componentes, um por área, em vez de uma classe que faz tudo.
- **Código** (`party/minigames/paint/player.py`, `Painter.update`):

```python
self.movement.update(intent, dt)
self.aim.update(intent, dt)
return self.launcher.update(intent, dt)
```

- **Onde:** `party/minigames/paint/player.py`: o `Painter` (a entidade) e os componentes `Movement` (a física, o único que mexe no corpo), `Aim` (a pontaria) e `Launcher` (a carga e o tipo de disparo).
- **Porquê:** antes, o `Painter` fazia tudo num `update`. Agora cada componente testa-se sozinho, e o disparo mudou sem tocar no movimento.
- **Visual:** Pinta, IA contra IA.

## 18. Flyweight (P4 pp.8–11) ★ · ~40 s

- **Título:** «1200 casas e 3 tintas: cada casa guarda só um byte».
- **Definição:** usar a partilha para ter muitos objetos pequenos sem gastar demais. O que é comum (intrínseco) guarda-se uma vez.
- **Código** (`party/minigames/paint/state.py`, `Ink`):

```python
@dataclass(frozen=True, slots=True)
class Ink:
    byte: int
    owner: int | None
```

- **Onde:** `party/minigames/paint/state.py` (`Ink` e a tabela `INKS`, uma por tinta); `party/minigames/paint/renderer.py` (`ink_tile`: um ladrilho de 20 × 20 píxeis por tinta, partilhado por todas as casas dessa tinta); `party/minigames/paint/simulation.py` (o `_splat` conta pelo dono da tinta).
- **Porquê:** a grelha ficou em bytes, e não numa lista de 1200 referências: 1,3 KiB em vez de 9,7 KiB, e o chão já tinha de ir em bytes para a rede (ADR 0038).
- **Visual:** Pinta: o chão a encher-se de tinta.

## 19. Prototype (P4 pp.15–17) · ~35 s

- **Título:** «Cada bola é um clone do disparo que o jogador tem».
- **Definição:** uma instância serve de modelo, e os objetos novos fazem-se copiando-a.
- **Código** (`party/minigames/paint/shots.py`, `Shot.clone`, e `party/minigames/paint/player.py`, `Launcher.shoot`):

```python
shot = copy.copy(self)
shot.seat = seat
return shot
```

```python
return self.prototype.clone(seat)
```

- **Onde:** `party/minigames/paint/shots.py` (`Shot`, o protótipo, feito uma vez a partir do `shots.json`); `party/minigames/paint/player.py` (o `Launcher` faz de `Spawner` da p.17: `load` troca o protótipo, `shoot` clona-o).
- **Porquê:** ficou de lado uma classe por tipo (`NormalShot`, `FastShot`, `WideShot`), a versão ingénua da p.16: os três só diferem nos números.
- **Visual:** Pinta: o anel à volta de um jogador é o disparo que apanhou.

## 20. Fecho ★ · ~15 s

- **Título:** «Agora abrimos o projeto: por que minijogo começamos?»
- **No slide:** «Tudo isto, explicado do zero e com perguntas: `docs/defesa/p04_padroes.md`».
- **Visual:** hóquei, IA contra IA, a ocupar o slide todo.
