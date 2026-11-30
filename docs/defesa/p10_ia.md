# P10 IA, no nosso código

**Em resumo:** a inteligência artificial nos jogos serve, entre outras coisas, para dar vida aos adversários controlados pelo computador. No nosso jogo, o primeiro é o do hóquei: decide o que fazer com uma máquina de estados e, para defender, imagina para onde o disco vai, correndo a física do jogo para a frente. Para atacar, olha para onde está o taco do jogador e remata para o lado da baliza que ele deixa livre. Este ficheiro explica a matéria da P10 tal como está no código. Cada tópico entra quando o código entra; por agora há o NPC do hóquei (ADR 0019) e o NPC simples da petanca, que calcula a força do lançamento invertendo a física. A geração procedural e o A* são da Pinta; o MINIMAX, o MCTS e a rede neuronal são da petanca.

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
- A atacar, a IA também reage ao jogador (issue #12): o `_post` escolhe, das duas alturas junto aos postes, a que tem a linha de tiro mais longe do taco do jogador, e mantém-na durante o ataque. Para chegar atrás do disco sem lhe tocar, o taco dá-lhe a volta (`_round_the_puck`), pelo lado onde cabe junto às paredes, em vez de o atravessar e o meter na própria baliza. Remata a partir do ponto de toque (`_strike`), para o disco sair mesmo na direção do poste. Com o disco a deslizar, faz as contas para onde ele vai estar daqui a 0,1 s (`_lead`), uma previsão curta e em linha reta.
- A IA também prevê se um remate bate num obstáculo logo à frente do disco (issue #58): usa a deteção contínua da física (`time_of_impact`, P6 pp.17–18) e, se os dois postes estiverem tapados, não remata. Um remate que já passou o taco já não se persegue por trás: o taco passa-lhe à frente pelo lado.

### Porquê assim, e o que ficou de fora

- **Correr a física, e não contas de reflexão** (ADR 0019): as contas só viam as paredes retas; a física vê tudo o que a partida vê.
- **Da P10 p.4**, a IA reage a qualquer situação e já não é a guarda pré-programada da versão anterior. Ser menos previsível (tempo de reação, erro na previsão) e aprender com os jogadores não estão no plano do hóquei.
- **A IA só lê o estado do jogo** (ADR 0008): sabe o mesmo que o jogador vê no ecrã, mas lê números exatos e prevê na perfeição. Nisso é mais forte do que uma pessoa.
- **Rematar ao meio da baliza não reagia a nada** (P10 p.5: reagir à situação que o jogador cria). O jogador parado no seu sítio, no meio da baliza, nunca sofria golo. Agora a IA olha para o taco dele e remata para o lado livre. Os níveis de dificuldade não entram no hóquei: são da petanca, com o MINIMAX e o MCTS, para não repetir o tópico.

### Números

- Na primeira versão da FSM (ADR 0019), com o taco retangular e o ataque anterior à issue #12, contra um jogador ao acaso, 8 partidas de 3 minutos: o disco bateu na parede atrás do jogador 193 vezes (22 com a guarda pré-programada) e atrás da IA 8 (9).
- A previsão custa 3,7 a 4,8 ms, uma vez por remate. A primeira versão repetia-a em todos os ticks quando o disco não chegava à linha; as 8 partidas levavam 183 s em vez de 24 s.
- Autogolos, em 2400 jogadas de 3 s contra um jogador ao acaso, medidos com `tools/measure_own_goals.py`: com o disco parado entre a linha de guarda e a baliza, 374 antes da issue #12 e 0 depois; com o disco a deslizar para a baliza, 409 e 3. Do ponto de serviço, contra um jogador parado: 0 golos em 2 antes, 2 em 2 depois. Em 200 000 ticks de partidas, a IA marca os mesmos 156 golos, com 0 autogolos (1 antes). Estas sementes (0 a 19) foram as da afinação; nas 20 a 39, que a afinação não viu, os autogolos com o disco a deslizar passam de 415 para 7, e nas partidas fica 1 autogolo em cada versão. Os pormenores estão no `ai.md`.
- Na issue #58, a ferramenta ganhou cinco cenários. Com um remate que já passou o taco, os autogolos passaram de 157 para 14 em 2400 jogadas. Com o disco rápido na vertical (42), a fugir de trás do taco (96) ou a sair da faixa mais funda do que o taco alcança (132), quase não mudaram: a issue pedia só para os medir, e ficam para uma issue nova. Nas partidas, 159 golos da IA, sem autogolos. A atacar, a IA passou de ~4,8 para ~6,8 µs por tick, por causa da verificação da linha de tiro.

### O que dizer na defesa

- "A IA do hóquei é um NPC adversário (P10 pp.4–5): reage à situação que o jogador cria, com uma FSM, e para defender prevê onde o disco vai cruzar a sua linha correndo a física do próprio jogo para a frente."
- "A previsão corre uma vez por remate e custa 3,7 a 4,8 ms. Em 200 000 ticks contra um jogador ao acaso, a IA marca 156 golos e o jogador nenhum."
- "A atacar, a IA lê onde está o taco do jogador e remata para o lado livre da baliza. Antes rematava ao meio, e um jogador parado nunca sofria golo."

### Perguntas que o júri pode fazer

1. **Como é que a IA sabe onde defender?** Corre a física do jogo num mundo à parte, com o disco sozinho, até ele cruzar a linha de guarda.
2. **Porque não calcular com geometria?** Porque a geometria só via as paredes. A física vê as barras rodadas, o L, a restituição e o atrito, como na partida.
3. **A IA é justa?** Lê o mesmo estado que o jogador vê, mas lê-o com exatidão e prevê na perfeição. Para a tornar mais humana, dava-se-lhe tempo de reação e erro na previsão. Não o fizemos: no hóquei não há níveis de dificuldade (pergunta 6).
4. **Isto é IA a sério?** É IA de jogo, no sentido da P10 p.5: um adversário credível que reage ao jogador. Não aprende; a petanca terá procura (MINIMAX, MCTS) e uma rede neuronal.
5. **A IA marca autogolos?** Marcava: para se pôr atrás do disco, ia em linha reta através dele. Agora dá-lhe a volta, pelo lado onde o taco cabe. Em 2400 jogadas com o disco parado atrás dela, passou de 374 autogolos para 0. Com o disco já a deslizar para a baliza sobram 3 em 2400, e 7 noutras 2400 jogadas, com sementes que a afinação não viu. Na maior parte, o disco começa já a deslizar e quase a tocar no taco. Com o disco rápido junto à baliza ainda há muitos (42 a 132 em 2400 jogadas, conforme o caso); a ferramenta mede-os desde a issue #58, e são o próximo trabalho. Com um remate que já passou o taco, passaram de 157 para 14.
6. **Porque não há níveis de dificuldade no hóquei?** Porque a dificuldade, como matéria, está na petanca (MINIMAX nos níveis fácil e médio, MCTS no difícil). Repeti-la no hóquei era mais código sem matéria nova.

## NPC simples: a IA da petanca, que inverte a física (pp.4–5)

### O conceito

- É o mesmo NPC da secção de cima: percebe (o estado), decide e age (os comandos do teclado). A diferença está no que decide. O do hóquei reage a um disco em movimento; o da petanca joga por turnos e tem tempo para calcular o lançamento inteiro antes de começar.
- É a base da petanca, antes da procura: ainda não escolhe entre jogadas, faz sempre a mesma (pôr a bola à frente do bolim).

### Onde está no nosso código

`party/minigames/petanque/ai.py`, explicado em [`codigo/party/minigames/petanque/ai.md`](codigo/party/minigames/petanque/ai.md).

```python
    reach = (math.sqrt(1.0 + 4.0 * a * max(distance, 0.0)) - 1.0) / (2.0 * a)
    charge = (reach - MIN_RANGE) / (MAX_RANGE - MIN_RANGE)
```

- **Decidir é inverter a física:** a bola para a d = r + a·r² (alcance mais o que rola, P6 p.2). A IA resolve em r com a fórmula resolvente e passa o alcance a carga.
- **Erra de propósito:** soma a cada lançamento um erro pequeno de uma lista que roda (`MISTAKES`). É o "tempo de reação e erro" que a pergunta 3 de cima diz que faltava ao hóquei, aqui num NPC por turnos. Não é ao acaso, para os testes e as medições se repetirem.
- **Dá tempo ao jogador:** espera meio segundo quando chega a sua vez, para se perceber que a vez mudou.

### Porquê assim, e o que ficou de fora

- **Uma fórmula, e não uma procura:** para um só lançamento, a física tem solução exata. A procura (MINIMAX, MCTS, P10 pp.10–15) entra quando a IA tiver de escolher entre jogadas, por exemplo entre apontar e tirar uma bola do adversário.
- **A rede neuronal (P10 p.14)** vai aprender a mesma relação entre carga e distância a partir de lançamentos simulados. Esta fórmula serve de referência para a medir.

### Números

Medido a 30 nov (`tests/test_petanque_ai.py`). A 1.ª bola para a 27,5 do bolim, com 28 planeado, e não lhe toca. Dois jogos IA contra IA acabam aos 105 s de jogo, 5–2, e correm iguais nas duas vezes.

### O que dizer na defesa

- "A IA da petanca é um NPC por turnos: quando é a sua vez, calcula a carga pela inversa da travagem, v²/2f, e erra um pouco de cada vez, de uma lista fixa."

### Perguntas que o júri pode fazer

1. **Porque não usaram já o MINIMAX?** Com uma só jogada possível não há nada a escolher. A procura entra quando houver jogadas diferentes, cada uma avaliada pela pontuação que a ronda daria (P10 p.10).
2. **Os erros são ao acaso?** Não: vêm de uma lista que roda, para o mesmo jogo correr igual nos testes.
