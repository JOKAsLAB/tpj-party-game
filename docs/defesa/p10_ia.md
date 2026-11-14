# P10 IA, no nosso código

**Em resumo:** a inteligência artificial nos jogos serve, entre outras coisas, para dar vida aos adversários controlados pelo computador. No nosso jogo, o primeiro é o do hóquei: decide o que fazer com uma máquina de estados e, para defender, imagina para onde o disco vai, correndo a física do jogo para a frente. Este ficheiro explica a matéria da P10 tal como está no código. Cada tópico entra quando o código entra; por agora há o NPC do hóquei (ADR 0019). A geração procedural e o A* são da Pinta (frente A); o MINIMAX, o MCTS e a rede neuronal são da petanca.

Os slides são os da P10, "Artificial Intelligence in Games", de Diogo Gomes (15 páginas).

## NPC: a IA do hóquei, que prevê o disco simulando a física (pp.4–5)

### O conceito

- Um **NPC** (non-playable character) é uma personagem que o jogador não controla. A P10 p.4 diz o que se pede à IA de um NPC: não ser pré-programada, ser menos previsível, ficar mais esperta, imitar os melhores jogadores.
- Num **inimigo**, a IA dá credibilidade aos movimentos e reage a qualquer situação que o jogador crie (P10 p.5).
- Para reagir bem, um NPC precisa muitas vezes de **prever**: saber onde as coisas vão estar, e não só onde estão.

Um exemplo pequeno, fora do nosso código (testado): prever onde uma bola cruza uma linha, avançando o tempo aos passos.

```python
def crossing(x: float, y: float, vx: float, vy: float, line_x: float, step: float) -> float:
    while x < line_x:
        x, y = x + vx * step, y + vy * step
        if y < 0:                  # ressalta no chão
            y, vy = -y, -vy
    return y

print(round(crossing(0, 10, 10, -10, 30, 0.1), 1))   # 20.0: desce 10, ressalta em 0 e sobe 20
```

### Onde está no nosso código

- `party/minigames/hockey/ai.py`: a `HockeyAI` decide com uma FSM (`p05_fsm.md`) e defende onde o disco vai passar, o que o `LookAhead` calcula correndo a física do jogo, com a mesma pista, o mesmo disco e o mesmo passo. Explicação linha a linha em [`codigo/party/minigames/hockey/ai.md`](codigo/party/minigames/hockey/ai.md).

```python
    def crossing_y(self, puck: PuckState, line_x: float, toward: float) -> float | None:
        body = self._puck
        body.x, body.y, body.vx, body.vy = puck.x, puck.y, puck.vx, puck.vy
        for _ in range(LOOK_AHEAD_STEPS):
            self._world.step(STEP)
            if (body.x - line_x) * toward >= 0:
                return body.y
        return None
```

- É o exemplo de cima, com a física verdadeira: o disco sozinho na pista, avançado passo a passo até cruzar a linha de guarda. Os ressaltos nas paredes, nas barras e no L, a restituição e o atrito entram todos, sem contas à parte.
- Corre uma vez por remate: entre dois choques, o caminho do disco não muda.

### Porquê assim, e o que ficou de fora

- **Correr a física, e não contas de reflexão** (ADR 0019): as contas só viam as paredes retas; a física vê tudo o que a partida vê.
- **Da P10 p.4**, a IA reage a qualquer situação e já não é a guarda pré-programada da versão anterior. Ser menos previsível (tempo de reação, erro na previsão) fica para os níveis de dificuldade; aprender com os jogadores não está no plano do hóquei.
- **A IA só lê o estado do jogo** (ADR 0008): sabe o mesmo que o jogador vê no ecrã, mas lê números exatos e prevê na perfeição. É mais forte do que uma pessoa, e um nível mais fácil teria de lhe tirar precisão.

### Números

- Contra um jogador ao acaso, 8 partidas de 3 minutos: o disco bateu na parede atrás do jogador 193 vezes (22 com a IA antiga) e atrás da IA 8 (9).
- A previsão custa 3,7 a 4,8 ms, uma vez por remate. A primeira versão repetia-a em todos os ticks quando o disco não chegava à linha; as 8 partidas levavam 183 s em vez de 24 s.

### O que dizer na defesa

- "A IA do hóquei é um NPC adversário (P10 pp.4–5): reage à situação que o jogador cria, com uma FSM, e para defender prevê onde o disco vai cruzar a sua linha correndo a física do próprio jogo para a frente."
- "A previsão corre uma vez por remate e custa 3,7 a 4,8 ms. Contra um jogador ao acaso, o disco bate 193 vezes atrás do jogador e 8 atrás da IA."

### Perguntas que o júri pode fazer

1. **Como é que a IA sabe onde defender?** Corre a física do jogo num mundo à parte, com o disco sozinho, até ele cruzar a linha de guarda.
2. **Porque não calcular com geometria?** Porque a geometria só via as paredes. A física vê as barras rodadas, o L, a restituição e o atrito, como na partida.
3. **A IA é justa?** Lê o mesmo estado que o jogador vê, mas lê-o com exatidão e prevê na perfeição. Um nível mais fácil daria-lhe tempo de reação e erro.
4. **Isto é IA a sério?** É IA de jogo, no sentido da P10 p.5: um adversário credível que reage ao jogador. Não aprende; a petanca terá procura (MINIMAX, MCTS) e uma rede neuronal.
