# Multimédia, ficha e PyGame 101, no nosso código

**Em resumo:** a ficha da UC põe a representação de som, imagem e animação na matéria, e a PyGame 101 mostra como o pygame toca um som. Aqui está como o party game faz os seus sons: não os lê de ficheiros, faz-os com contas no arranque e dá-os ao pygame para tocar. No hóquei, cada toque do disco, o power-up, o serviço e a IA a mudar de ideias têm um som, tirado do que o estado de cada tick diz. Por agora há a secção do som; as imagens e a animação entram quando o código delas entrar.

## Som (PyGame 101 p.14; ficha)

### O conceito

O slide da PyGame 101 (p.14) mostra só como tocar um som com o pygame. A ficha põe a representação de som na matéria, mas os slides dados não a explicam. Por isso, o que se segue sobre amostras, taxa, bits e envelope vem de fora dos slides, e diz-se assim na defesa.

- **Um som digital é uma lista de números.** O som é o ar a vibrar. Para o guardar, mede-se a vibração muitas vezes por segundo, e cada medida é uma **amostra**: um número que diz quanto o ar está empurrado para um lado ou para o outro naquele instante. Tocar é dar essas medidas à placa de som, ao mesmo ritmo, para ela mexer a coluna.
- **A taxa de amostragem** é quantas amostras há por segundo. O nosso jogo usa 22 050; um CD usa 44 100. Mais amostras guardam sons mais agudos, mas ocupam mais memória e demoram mais a fazer.
- **O tamanho da amostra** diz quantos valores diferentes cada medida pode ter. Com 16 bits com sinal, vai de −32 768 a 32 767. É o formato que o pygame pede com `size=-16`: o 16 são os bits, o sinal de menos diz que há valores negativos.
- **Os canais da placa:** mono é uma lista só; estéreo são duas, esquerda e direita, intercaladas (esquerda, direita, esquerda, direita…).
- **O tom** é quantas vezes por segundo a onda se repete, em hertz (Hz). 440 Hz é o lá do diapasão. Uma onda que se repete mais depressa soa mais aguda.
- **O pygame toca sons com o mixer** (PyGame 101 p.14). O mixer mistura vários sons ao mesmo tempo, cada um num canal seu. O slide abre o mixer com `mixer.init()`, toca um som lido de um ficheiro com `Sound("filename").play()` e cala tudo com `mixer.stop()`. O mesmo, escrito por extenso:

```python
pygame.mixer.init()                       # starts the sound system
jump_sound = pygame.mixer.Sound("jump.wav")
jump_sound.play()                         # plays the effect
pygame.mixer.stop()                       # silences every effect
```

- O slide não pede formato nenhum ao `mixer.init()`; o pygame escolhe. Nós pedimos um (a taxa, os 16 bits, mono), porque as nossas amostras têm de bater com ele.

- O mesmo `Sound` também se cria a partir das amostras, em vez de um ficheiro: `pygame.mixer.Sound(buffer=amostras)`. É o que o nosso jogo faz. Um exemplo pequeno, fora do nosso código, com um bip de 440 Hz numa onda quadrada (testado):

```python
from array import array

import pygame

RATE = 22_050  # samples per second
pygame.mixer.init(frequency=RATE, size=-16, channels=1)
period = RATE / 440  # samples in one cycle of 440 Hz
samples = array("h", (8_000 if (i % period) < period / 2 else -8_000 for i in range(RATE // 4)))
beep = pygame.mixer.Sound(buffer=samples)  # a quarter of a second
beep.play()
pygame.time.wait(250)  # the program must not end before the sound does
```

- A onda quadrada salta entre dois valores, metade do vaivém em cima e metade em baixo. É o som dos jogos de 8 bits.

### Onde está no nosso código

O caminho de um som, do ficheiro de dados até à placa:

1. **`party/core/sounds.json`**: os números de cada som. Explicação em [`codigo/party/core/synth.md`](codigo/party/core/synth.md).

```json
"MENU_CONFIRM": {"wave": "square", "start_hz": 660, "end_hz": 990, "attack": 0.002, "sustain": 0.04, "decay": 0.06, "volume": 0.5, "group": "ui"},
```

- Uma onda quadrada que sobe de 660 para 990 Hz: sobe, por isso soa a «sim». O `MENU_BACK` faz o contrário, de 660 para 440, e soa a «para trás».
- O **envelope** é o volume ao longo do tempo: 2 ms a subir do silêncio (`attack`), 40 ms no máximo (`sustain`), 60 ms a descer até ao silêncio (`decay`). Sem ele, o som começava e acabava de repente, com um estalo.
- Cada som é um tipo lido de dados, o Type Object da P4 pp.30–31 ([`p04_padroes.md`](p04_padroes.md#type-object-pp3031)).

2. **`party/core/synth.py`**: o sintetizador, que faz as amostras a partir desses números. É a ideia do sfxr, um gerador de efeitos que as issues do M4 citam: uma onda, um envelope e um tom que desliza.

```python
    for i in range(count):
        hz = (shape.start_hz + (shape.end_hz - shape.start_hz) * i / count) * pitch
        phase += hz / rate
        if phase >= 1.0:
            phase -= math.floor(phase)
            held = noise.uniform(-1.0, 1.0)
        ...
        samples[i] = round(loudest * envelope * _wave(shape.wave, phase, held))
```

- Em cada amostra, o tom anda em linha reta do início ao fim. A **fase** diz em que ponto do vaivém a onda está, de 0 a 1, e soma-se amostra a amostra. Com a fase somada, o tom desliza sem saltos na onda, e sem estalos.
- O valor da onda nessa fase, vezes o envelope e o volume, é a amostra. O pico de cada som fica a metade da escala (−6 dBFS), para dois sons juntos não passarem do máximo.

3. **`party/core/mixer_audio.py`**: o `MixerAudio`, que dá as amostras ao mixer e toca. Explicação em [`codigo/party/core/mixer_audio.md`](codigo/party/core/mixer_audio.md).

```python
MIXER_RATE: int = 22_050  # samples per second: plenty for short beeps, and quick to make
MIXER_SIZE: int = -16  # signed 16-bit samples, what synthesize makes
MIXER_BUFFER: int = 512  # samples the mixer fills at a time: blocks of about 23 ms, so a key is heard at least that late
MONO: int = 1  # what the synthesizer makes; MixerAudio copies it to every channel the card gives
PITCHES: tuple[float, ...] = (1.0, 1.04, 0.96)  # each sound in three pitches (±4%), played in turn
GROUP_VOLUME: dict[Group, float] = {Group.UI: 0.6, Group.GAME: 1.0}  # the interface under the game
CHANNELS: int = 16  # sounds at once; the mixer starts with 8
UI_CHANNEL: int = 0  # kept for the interface: the next menu sound cuts the last one, never a game sound
```

- **O formato do mixer** pede-se antes do `pygame.init`, com o `pre_init`, porque é o `init` que abre a placa. A placa pode dar outro (estéreo, por exemplo), e o `MixerAudio` adapta-se: repete cada amostra em cada canal.
- **O buffer** são as amostras que o mixer prepara de uma vez. 512 a 22 050 por segundo são cerca de 23 ms de som, e o som de uma tecla sai pelo menos esse tempo depois. Somam-se o buffer da placa e do sistema, que não medimos, e até um frame entre a tecla e o momento em que o jogo a lê.
- **Três tons por som**, à vez. Um som repetido muitas vezes, como o passo do menu, cansa menos se não for sempre igual.
- **O canal da interface** fica guardado (`set_reserved`): os sons do menu tocam sempre nele, e o seguinte corta o anterior. Correr o menu depressa nunca tira canais aos sons do jogo.
- **Os grupos:** a interface toca a 0,6 do volume do jogo, para um golo nunca ficar tapado por um menu.

4. **`party/app.py`** e **`party/screens.py`**: quem pede os sons. O arranque dá o `MixerAudio` ao Service Locator; o golo, o fim e os menus pedem o seu som com `services.get_audio().play(...)`, sem saber quem toca ([`p04_padroes.md`](p04_padroes.md#service-locator-pp3637)).

### Os sons do hóquei (#42)

O hóquei tem seis sons novos, todos no `sounds.json`, no grupo do jogo. Cada um foi escolhido para se distinguir dos outros sem olhar (o [AUDIO], o especialista de som que consultámos):

| Ação | Som | Porquê assim |
|---|---|---|
| O disco bate num taco | quadrada, 520 → 260 Hz, 61 ms, volume 0,45 | um «toc» com tom; desce, como uma pancada. Cerca de 28 por minuto: curto e baixo, para não cansar |
| O disco bate numa parede ou num obstáculo | ruído, 46 ms, volume 0,4 | sem tom, um estalo seco: a parede não é um jogador. Cerca de 29 por minuto |
| O disco apanha um power-up | serra, 300 → 1500 Hz, 0,2 s, volume 0,55 | sobe muito, como um prémio. Cerca de 1 por minuto |
| O disco espera pelo serviço | seno, 1320 Hz, 0,39 s, volume 0,6 | o único som limpo do jogo, um «ping» que se ouve por cima dos toques. Cerca de 1 por minuto |
| A IA vai buscar o disco | serra grave, 110 → 220 Hz, 0,11 s, volume 0,35 | sobe: «vou lá». Grave e baixo, para ficar atrás das ações dos jogadores |
| Um remate manda a IA defender | serra grave, 220 → 110 Hz, 0,11 s, volume 0,35 | o mesmo ao contrário, desce: «volta atrás» |

As contagens por minuto são de uma partida IA contra IA, medidas (ver Números). O golo e o fim já tinham som (#41) e não mudam.

**De onde sai cada som: dos estados.** A simulação não pede sons. Ela avança um tick e publica uma fotografia imutável do jogo, o estado, que o desenho lê (ADR 0008). Os sons leem o mesmo estado, como o desenho, num objeto à parte: o `HockeySounds`, em `party/minigames/hockey/sounds.py` ([explicação](codigo/party/minigames/hockey/sounds.md)). Assim ouvem-se nos dois PCs de uma partida em rede: o convidado não corre a simulação, só recebe os estados.

- Cada estado traz uns bits a dizer o que aconteceu nesse tick (`events`): o disco bateu num taco, numa parede, apanhou um power-up (os eventos do hóquei, [`p05_fsm.md`](p05_fsm.md)).
- **Um som por toque, e não por tick.** Um taco que empurra o disco toca-lhe em vários ticks seguidos, e o bit fica ligado esses ticks todos. Tocar em cada um era um zumbido de até 60 sons por segundo. Por isso o som sai só no primeiro tick do contacto: quando o bit estava desligado no estado anterior e está ligado neste. Chama-se a isto a **subida** (*rising edge*): `started |= state.events & ~last_events`, os bits ligados agora (`state.events`) e desligados antes (`~last_events`, o «não» de cada bit).
- **Todos os estados do frame.** Num frame lento, o game loop corre dois ou três ticks antes de desenhar (Game Loop, P4 p.24), e um toque pode estar só no do meio. O loop guarda todos os estados desse frame (`frame_states`), e o `hear` lê-os pela ordem. Cada som toca no máximo uma vez por frame.

```python
    def hear(self, states: Sequence[HockeyState]) -> None:
        """Play what started in the states of one frame, given oldest first."""
        started = HockeyEvent(0)  # the bits that were off in the state before and are on now
        served = False
        last_events, last_waiting = self._last_events, self._last_waiting
        for state in states:
            started |= state.events & ~last_events
            waiting = waiting_server(state.puck) is not None
            served = served or (waiting and not last_waiting)
            last_events, last_waiting = state.events, waiting
        self._last_events, self._last_waiting = last_events, last_waiting
        audio = services.get_audio()
        for event, sound in HIT_SOUNDS:
            if event in started:
                audio.play(sound)
        if served:
            audio.play(Sound.PUCK_SERVED)
```

**O sinal do serviço, que se ouve e se vê.** Depois de um golo, ou quando o disco fica parado onde ninguém lhe chega, o jogo põe-no parado à frente do taco de quem serve, num salto. A #42 pede que isso se ouça e se veja, e que não dependa só do som: quem joga sem som tem de o perceber na mesma (o [ACESSIBILIDADE]).

- **Como se sabe que o disco espera:** pelo próprio disco, com a função `waiting_server` (em `simulation.py`): está parado e num dos dois pontos de serviço. Só um serviço o põe lá parado, e só um toque o tira de lá.
- **Porque não pelo bit `SERVE`**, que o estado também tem: esse bit só vem no tick do salto. Em rede, o convidado recebe os estados por UDP, que pode perder pacotes (P8). Se perdesse o do salto, não ouvia o serviço. Pelo disco, qualquer estado seguinte diz o mesmo. É a razão pela qual o golo se lê do placar e não de um bit (ADR 0033).
- **O que se ouve:** o «ping» do serviço, no primeiro estado em que o disco espera.
- **O que se vê:** um anel na cor de quem serve, que sai do disco e se alarga até perto do taco, a afinar, e recomeça, enquanto o disco espera (`renderer.py`, [explicação](codigo/party/minigames/hockey/renderer.md)). Uma volta dura 0,8 s: 1,25 vezes por segundo, longe das 3 por segundo a partir das quais uma luz a piscar pode provocar crises em quem tem epilepsia fotossensível (a regra 2.3.1 das WCAG, as normas de acessibilidade da web, fora dos slides). É uma linha que se mexe, e não um clarão. A cor não é o único sinal: o lado do campo onde o disco espera também diz de quem é o serviço.
- O [UX] pediu o anel no disco, onde os olhos já estão, e sem texto: um «SERVE» no ecrã tapava o jogo e lia-se tarde.

**O som da IA, que mostra Mealy.** A IA do hóquei é uma máquina de estados (Defender, Atacar, Recuperar). Numa máquina de Mealy, a saída depende do estado e da entrada; numa de Moore, só do estado (P5 pp.14–15). O som da IA está numa tabela ao lado da das transições, indexada pelo estado de partida e pelo sinal que dispara a transição. Entrar em Defender por ter chegado a casa é silencioso; entrar em Defender porque o adversário rematou toca o alarme. O estado de chegada é o mesmo e o som é diferente, por isso o som não é de Moore. A explicação completa está em [`p05_fsm.md`](p05_fsm.md#moore-e-mealy-pp1415).

### Porquê assim, e o que ficou de fora

- **Ficaram de fora os ficheiros `.wav`**, como no slide (ADR 0055). Feitos à mão num gerador de fora, eram binários no repositório, um ficheiro por tom, e cada mudança era refazê-los lá. Com o sintetizador, um som muda-se num número do JSON, e não há sons de terceiros nem licenças.
- **Ficou de fora gravar `.wav` por script** e lê-los no arranque: era o mesmo sintetizador com um passo e uns ficheiros a mais, para poupar 20 a 30 ms no arranque.
- **Fazer tudo no arranque, e não ao tocar:** fazer um som demora milissegundos; fazê-lo ao carregar na tecla atrasava o frame. O `play` só começa um som já feito.
- **Sem `numpy`:** em Python puro, com o `array` da biblioteca padrão, cada som demora uns milissegundos a fazer, e só se faz uma vez. Uma dependência a mais não compensava.
- **Num PC sem placa de som**, o `MixerAudio` não se cria (`pygame.error`), e o jogo fica com o serviço nulo: corre mudo em vez de parar.
- **Nada depende só do som.** Muita gente joga sem som. Cada ação com som tem também resposta no ecrã: a escolha que muda de linha, o número do marcador que pulsa no golo, o disco que muda de direção num toque, o anel do serviço.
- **Os sons do hóquei não vêm da simulação** (ADR 0056). Pedidos lá dentro, só se ouviam no anfitrião, porque o convidado não corre a simulação, e a simulação deixava de ser pura: avançar um tick passava a fazer barulho, também nos testes. Lidos dos estados, ouvem-se igual nos dois PCs.
- **Ficou de fora ler o serviço pelo bit `SERVE`.** Era mais simples, mas o convidado perdia o som sempre que o UDP perdesse o estado desse tick. O disco parado no ponto de serviço diz o mesmo em todos os estados seguintes.
- **Ficou de fora o volume a seguir a força do toque.** Um toque forte mais alto do que um de raspão dava mais informação, mas o contrato `play(sound)` não tem volume (ADR 0055), e mudá-lo mexia nos dois serviços e em todos os que pedem sons. Os três tons à vez já variam a repetição.
- **O som da IA não tem um sinal no ecrã próprio.** O que ele diz, a IA a mudar de ideias, vê-se no taco, que muda de caminho. Não é informação de que o jogador precise para jogar.

### Números

Medidos com `python -m tools.measure_sounds` ([`codigo/tools/measure_sounds.md`](codigo/tools/measure_sounds.md)), sem placa de som (driver `dummy`). Com os 6 sons do hóquei (#42), a 2026-12-02:

- 11 sons × 3 tons = 33 sons, 6,85 s de som ao todo (antes, 5 × 3 = 15 e 4,08 s).
- Fazer as amostras: 37 a 41 ms, uma vez, no arranque (antes, cerca de 20 ms; numa corrida com os dois lado a lado, 19,9 e 37,3 ms).
- O `MixerAudio` inteiro, com os `Sound` do pygame: 37 a 41 ms numa placa mono e 53 a 63 ms numa estéreo, onde cada amostra se copia para os dois lados (antes, 21 e 30 ms). A placa do PC onde medimos abre em estéreo.
- Memória: 295 KiB em mono, 590 KiB em estéreo (antes, 176 e 352 KiB).

Os sons do hóquei durante o jogo, medidos a 2026-12-02 com um script à parte, que não ficou no repositório:

- Numa partida IA contra IA, com as duas IAs a tocar, sons por minuto: toque no taco 28,4, na parede 29,1, ataque da IA 13,7, alarme da IA 2,2, power-up 1,1, serviço 1,1. Contra uma pessoa só uma IA toca, e os sons dela devem ficar perto de metade; não medimos.
- Ler os estados de um frame e decidir os sons (`hear`, com um estado por frame): 1,4 µs.
- Desenhar o hóquei com o anel do serviço: 64,1 µs por frame, contra 62,0 µs sem ele, cerca de 0,01% do frame.

### O que dizer na defesa

- "Um som digital é uma lista de amostras, medidas a uma taxa fixa. Os nossos são 22 050 por segundo, de 16 bits, o formato que pedimos ao mixer do pygame, o da PyGame 101 p.14."
- "Não lemos ficheiros: um sintetizador nosso, à maneira do sfxr, faz as amostras no arranque a partir dos números do `sounds.json` (onda, tom, envelope), e o pygame toca-as com `mixer.Sound(buffer=…)`."
- "A interface tem um canal só dela e toca mais baixo do que o jogo; cada som tem três tons, à vez, para não cansar."
- "No hóquei, os sons leem os estados, como o desenho: cada toque soa na subida do bit, uma vez por contacto, e lemos todos os estados do frame. O serviço lê-se do disco parado no ponto de serviço, e não do bit, para o convidado o ouvir mesmo que perca esse estado por UDP; e vê-se num anel na cor de quem serve."

### Perguntas que o júri pode fazer

1. **Porque não usaram ficheiros de som, como no slide?** Porque um som feito por contas muda-se num número, sem ferramentas de fora nem binários no repositório, e não traz licenças. O custo são 20 a 30 ms no arranque, medidos (ADR 0055).
2. **Porque 22 050 amostras por segundo, e não 44 100, como um CD?** Uma taxa guarda tons até metade dela (fora dos slides: o teorema da amostragem, de Nyquist e Shannon), aqui 11 025 Hz. O tom de base mais agudo dos nossos sons fica perto dos 1 100 Hz, muito abaixo. Mas as ondas quadrada e serra têm harmónicos, múltiplos do tom, que sobem sem fim: o 11.º de 1 047 Hz já está nos 11,5 kHz. Sem filtro, esses harmónicos rebatem para tons mais graves que não estavam no som (*aliasing*). A 22 050 Hz, isso faz parte do timbre áspero dos bips de 8 bits, e aceitámo-lo. Com 44 100, rebatia menos, mas os sons ocupavam o dobro da memória e demoravam o dobro a fazer.
3. **O que é o envelope e porque é preciso?** É o volume ao longo do som: sobe do silêncio, fica, e desce até ao silêncio. Sem ele, a onda começava e acabava a meio de um vaivém, e ouvia-se um estalo.
4. **Como é que o menu não tapa o golo?** O menu toca num canal guardado só para ele e a 0,6 do volume. Os sons do jogo têm os outros 15 canais, e o volume todo.
5. **E num PC sem colunas?** O jogo arranca na mesma, mudo: sem mixer, o arranque fica com o serviço nulo. E nada do jogo se percebe só pelo som.
6. **Porque é que um taco a empurrar o disco não faz um zumbido?** Porque o som sai na subida do bit do toque: no primeiro tick do contacto, quando o bit estava desligado no estado anterior. Os ticks seguintes do mesmo contacto não tocam nada.
7. **Num frame que corre dois ticks, perde-se o som de um toque?** Não. O loop guarda todos os estados do frame, e os sons leem-nos todos, pela ordem. Cada som toca no máximo uma vez por frame.
8. **Porque não pediram os sons dentro da simulação, onde o toque acontece?** Porque em rede o convidado não corre a simulação: só recebe os estados. E porque a simulação é pura, só regras (ADR 0008); com sons lá dentro, cada teste e cada tick fazia barulho.
9. **Como é que o convidado ouve o serviço, se o UDP perde estados?** O serviço lê-se do disco: parado e no ponto de serviço de um dos lados. Só um serviço o põe lá parado, e o disco fica lá até um toque, por isso qualquer estado seguinte chega. Com o bit `SERVE`, que só vem no tick do salto, um estado perdido calava o som.
10. **O anel não pode fazer mal a quem tem epilepsia?** É uma linha que se alarga 1,25 vezes por segundo, sem clarões, abaixo das 3 vezes por segundo da regra 2.3.1 das WCAG (fora dos slides).
11. **Como sabe quem é daltónico de quem é o serviço?** O anel é da cor de quem serve, mas o disco espera do lado de quem serve, à frente do taco dele. A cor nunca é o único sinal.
