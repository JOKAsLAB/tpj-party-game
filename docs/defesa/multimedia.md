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
| O disco espera pelo serviço | seno, 1320 Hz, 0,39 s, volume 0,6 | o único som limpo do hóquei, um «ping» que se ouve por cima dos toques. Cerca de 1 por minuto |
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

### Os sons da Pinta (#43)

A Pinta tem seis sons novos e usa um do hóquei. A Pinta soa muito mais do que o hóquei: numa partida IA contra IA, cerca de 12 sons por segundo, contra pouco mais de 1. Por isso os sons frequentes são curtos e baixos, e os raros, que pedem atenção, ficam por cima (o [AUDIO]). O volume do `sounds.json` é só o pico. O que se ouve mediu-se nas amostras, e a ordem vale nas duas medidas (secção Números):

| Ação | Som | Porquê assim |
|---|---|---|
| Uma bola sai de um jogador | quadrada, 330 → 660 Hz, 51 ms, volume 0,2 | um «pop» que sobe. Cerca de 260 por minuto: dos mais curtos do jogo. A quadrada tem mais energia do que o ruído com o mesmo pico, por isso o volume é baixo, para ficar abaixo da mancha |
| A bola cai e pinta | ruído, 900 → 250 Hz, 0,15 s, volume 0,4 | grave e surdo, mais longo do que o estalo da parede do hóquei. Pintar é pontuar, por isso é o mais alto dos frequentes. Cerca de 260 por minuto |
| As gotas do salpico caem e pintam | ruído agudo, 36 ms, volume 0,2 | um «plic» um terço de segundo depois da mancha, só textura. O mais baixo do jogo |
| Aparece um pick-up no chão | seno, 880 → 1760 Hz, 0,32 s, volume 0,5 | um chamamento que sobe. Raro (6 por minuto), por isso acima dos frequentes |
| Um jogador apanha o pick-up | o `POWERUP_TAKEN` do hóquei | é o mesmo facto, ganhar um poder por algum tempo: o mesmo som nos dois minijogos |
| O tipo de tiro apanhado acaba | serra, 1500 → 300 Hz, 0,2 s, volume 0,5 | o power-up ao contrário: desce, «perdeste-o» |
| A carga chega ao máximo | seno, 1760 Hz, 91 ms, volume 0,55 | um «ting»: segurar mais já não leva a bola mais longe. É curto, por isso precisa de um pico mais alto para ficar acima dos frequentes |

O fim da partida já soava (#41). A Pinta não tem golos: o marcador é a percentagem pintada (ADR 0037).

Os sons leem os estados, como no hóquei, num objeto à parte: o `PaintSounds`, em `party/minigames/paint/sounds.py` ([explicação](codigo/party/minigames/paint/sounds.md)). Há duas diferenças, e as duas vêm do que o estado diz.

- **Os bits da Pinta são factos de um tick.** No hóquei, o bit do toque fica ligado enquanto o taco empurra o disco, e por isso o som sai na subida. Na Pinta, `SHOT` só está ligado no tick em que a bola sai. Dois disparos em ticks seguidos (um de cada jogador) são dois factos, e a subida calava o segundo. Por isso conta cada estado que traz o bit, no máximo uma vez por frame: `happened |= state.events`.
- **O pick-up, o tipo de tiro e a carga não têm bit.** Leem-se do que cada estado mostra, como o serviço do hóquei se lê do disco: o pick-up apareceu se o chão passou a ter um; foi apanhado se o chão o perdeu (um pick-up só sai do chão assim); o tipo acabou se o jogador voltou ao tiro de sempre; a carga encheu se chegou a `FULL_CHARGE`. Assim, o convidado ouve-os mesmo que perca por UDP o estado da mudança.

**A carga cheia também se vê.** Os outros seis sons já tinham um par no ecrã: a bola, a tinta, as gotas, a marca no chão, o anel do jogador que a apanhou. A carga cheia não tinha: o anel do alvo só parava de andar. Agora, com a carga cheia, um ponto claro enche o meio do anel ([`renderer.py`](codigo/party/minigames/paint/renderer.md)). O som e o ponto saem do mesmo `FULL_CHARGE` do estado. O [UX] pediu o sinal no anel, onde o jogador já está a olhar enquanto aponta. O [ACESSIBILIDADE] confirmou que muda a forma, e não só a cor, e que não pisca. Um disco cheio ficou de fora porque parecia a marca de um pick-up. O ponto é claro, e não da cor do jogador, por causa do contraste. Da cor do jogador, sobre a tinta, ficava em 1,6 a 2,0:1. A regra 1.4.11 das WCAG pede 3:1 para um gráfico de que o jogador precisa, e no fim da partida o chão está quase todo pintado. Claro, fica em 5,6 a 13,2:1 sobre o chão nu e as duas tintas, e há um teste que o confere.

### Os sons da petanca (#44)

A petanca tem sete sons novos e usa três dos outros minijogos. Soa pouco: numa partida IA contra IA, cerca de 67 sons por minuto, perto do hóquei e longe da Pinta. Os dois mais frequentes, lançar e cair, ficam baixos; os choques, que mudam a jogada, ficam por cima (o [AUDIO]):

| Ação | Som | Porquê assim |
|---|---|---|
| A bola sai da mão | ruído, 400 → 1600 Hz, 0,13 s, ataque de 20 ms, volume 0,3 | um «fuu» que sobe, de algo que corta o ar. Cerca de 20 por minuto |
| A bola cai na terra | ruído grave, 500 → 150 Hz, 91 ms, volume 0,4 | um baque surdo. Cerca de 20 por minuto |
| Bola contra bola | quadrada aguda, 1800 → 1500 Hz, 74 ms, volume 0,5 | um «clac» metálico, o som da petanca a sério. Cerca de 18 por minuto |
| Bola contra o bolim | seno, 990 → 660 Hz, 66 ms, volume 0,65 | um «toc» mais grave e mais redondo: o bolim é de madeira. Mexer no bolim muda quem tem o ponto, por isso tem de se distinguir do «clac» |
| Bola ou bolim contra uma pedra | o `PUCK_HIT_WALL` do hóquei | o mesmo facto, bater em algo parado: o mesmo som |
| Bola ou bolim sai do campo | seno, 660 → 165 Hz, 0,24 s, volume 0,5 | cai duas oitavas: algo que se perde |
| Desfazer um lançamento | quadrada, 990 → 330 Hz, 0,12 s, volume 0,45 | desce depressa, como uma fita a andar para trás |
| A carga chega ao máximo | o `CHARGE_FULL` da Pinta | o mesmo «ting»: segurar mais já não leva a bola mais longe |
| A ronda acaba sem pontos | quadrada grave, 330 → 165 Hz, 0,36 s, volume 0,35 | um «buu» que desce uma oitava. Abaixo do golo, que é o momento maior |
| Começa uma ronda nova | o `PUCK_SERVED` do hóquei | o mesmo facto: o jogo para e espera que alguém jogue |

A ronda com pontos já soava: o placar sobe e toca o golo, pelo evento de jogo (#41). O fim da partida também (#41).

Os sons leem os estados num objeto à parte, o `PetanqueSounds`, em `party/minigames/petanque/sounds.py` ([explicação](codigo/party/minigames/petanque/sounds.md)). Junta as duas maneiras de ler bits que vieram antes:

- **Lançar, cair, sair e desfazer são factos de um tick**, como na Pinta: soam em cada estado que os traz, no máximo uma vez por frame.
- **Os choques soam na subida**, como no hóquei. Quando uma bola bate num monte, o choque passa de bola em bola, e o bit fica ligado até 7 ticks seguidos. Contado em cada estado, era um zumbido.
- **A carga cheia, a ronda sem pontos e a ronda nova leem-se da carga e da fase** de cada estado, para o convidado as ouvir mesmo que perca o estado da mudança por UDP.

**Os choques vêm da física.** A petanca não tinha bits para eles. A física já devolve, em cada passo, os contactos que resolveu; o `_hits` da simulação liga um bit por tipo ([`simulation.md`](codigo/party/minigames/petanque/simulation.md)). Conta como choque só o que se afasta a 20 u/s ou mais, ou seja, uma bola que chega a outra ou ao bolim a ~33 u/s ou mais (a restituição é 0,6), ou a uma pedra a 50 (0,4): duas bolas encostadas tocam-se em cada tick, sem bater.

**O que não se via passou a ver-se.** O lançamento, a queda, os choques e a bola fora veem-se no movimento, e o desfazer vê-se no campo a voltar atrás. Dois sons não tinham par no ecrã ([`renderer.md`](codigo/party/minigames/petanque/renderer.md)):

- **A carga cheia** ganhou o ponto da Pinta, no meio do anel do alvo, com um aro escuro. Na Pinta o alvo cai no chão ou na tinta; aqui pode cair numa bola azul, onde o claro só dá 2,8:1. O escuro dá 4,4:1 ou mais contra as bolas e o bolim. Com os dois tons, há sempre um acima dos 3:1 da regra 1.4.11 das WCAG, e um teste mede-o contra cada fundo.
- **A ronda sem pontos** passou a escrever «SEM PONTOS» debaixo do placar, durante a pausa de 3 s. Antes, a pausa passava sem nada e o placar não mudava. Ficaram as palavras, e não uma cruz onde o bolim saiu, porque a cruz não serve o empate, em que o bolim fica no campo. Texto grande, branco, sobre um fundo escuro como o do resultado do HUD: 18:1, muito acima dos 3:1 que a WCAG pede para texto grande. Sem o fundo, dava ~6,0:1 sobre a terra e ~3,8:1 sobre uma pedra, mas só 2,8:1 sobre uma bola azul e 1,3:1 sobre o bolim, e as palavras podem cair em cima deles (apontado pelo `qa`). Um teste põe as duas bolas e o bolim debaixo das palavras e confirma que nenhuma das cores deles aparece entre as letras.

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
- **Na Pinta, ficou de fora um som que sobe enquanto se carrega** (ADR 0057). Era o mais expressivo, mas tinha de parar quando o jogador larga cedo e de mudar de tom: o serviço só tem `play`. Um `stop` e um tom mudavam a interface do áudio e os dois providers. O «ting» da carga cheia diz a parte que importa.
- **Também ficaram de fora os passos e a mira**, que são contínuos e só fariam ruído, e o choque entre os dois jogadores, que o estado não diz.
- **A Pinta não tem IA com sons.** A IA da Pinta não é uma máquina de estados: procura o caminho com A\* e escolhe um alvo de meio em meio segundo (P10). Não há transições para fazer soar.
- **Na petanca, passar a vez não tem som** (ADR 0058). Acontece depois de cada lançamento, sempre ao mesmo ritmo, e a bola na mão já mostra de quem é a vez. Um som a cada vez cansava sem dizer nada de novo. Também ficaram de fora a mira a rodar e a carga a subir, contínuas, como na Pinta.
- **Na petanca, o volume também não segue a força do choque.** Uma bola de raspão soa como um tiro de frente. É o mesmo contrato `play(sound)`.
- **A pedra soa baixo.** O estalo da parede do hóquei é curto (46 ms), e em 400 ms fica abaixo dos sons frequentes da petanca. Ficou assim pela coerência entre os minijogos; se não se ouvir, sobe no `sounds.json` e sobe nos dois.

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

Com os 6 sons da Pinta (#43), a 2026-12-02, no mesmo portátil:

- 17 sons × 3 tons = 51 sons, 9,39 s de som ao todo.
- O `MixerAudio` inteiro, lado a lado com os 11 sons da `main` no mesmo processo: de 37,8 para 53,5 ms numa placa mono e de 52,7 para 74,0 ms numa estéreo. Continua abaixo dos 100 ms que pediriam otimização ([`measure_sounds.md`](codigo/tools/measure_sounds.md)).
- Memória: 404 KiB em mono, 809 KiB em estéreo.
- Numa partida IA contra IA, sons por minuto (sementes 0 e 5): disparo 254 e 272, mancha 248 e 267, gotas 242 e 256, pick-up que aparece, apanhado e que acaba 6 cada; a carga cheia nenhum, porque a IA larga antes. Com um script à parte, que não ficou no repositório.
- O `hear` da Pinta com um estado por frame: 1,2 µs. O ponto da carga cheia não se distingue do ruído no desenho (42,5 a 44,8 µs sem ele, 43,7 a 45,1 µs com ele).

O que se ouve de cada som da Pinta, medido nas amostras do `synthesize`, com outro script à parte. São duas medidas, as duas sem ponderação de frequência:

- o RMS no comprimento do próprio som, a média da energia enquanto toca;
- a energia numa janela fixa de 400 ms, em que um som mais curto, com o mesmo pico, conta menos.

O ouvido faz algo parecido com a segunda: um som de 50 ms soa mais baixo do que o mesmo som com 200 ms (fora dos slides: a integração temporal da audição). Fica a ordem que vale nas duas. A última palavra é ao ouvido.

| Som | Quantos | RMS no som | Em 400 ms |
|---|---|---|---|
| Gotas | ~250 por minuto | −28,4 dBFS | −38,9 dBFS |
| Disparo | ~260 por minuto | −23,3 dBFS | −32,3 dBFS |
| Mancha | ~260 por minuto | −22,2 dBFS | −26,4 dBFS |
| Carga cheia | ao segurar | −18,1 dBFS | −24,6 dBFS |
| Tipo que acaba | 6 por minuto | −19,6 dBFS | −22,5 dBFS |
| Pick-up apanhado | 6 por minuto | −18,7 dBFS | −21,7 dBFS |
| Pick-up que aparece | 6 por minuto | −18,4 dBFS | −19,5 dBFS |

Os três frequentes ficam abaixo dos quatro raros nas duas medidas. Com os volumes da primeira versão, o disparo, a quadrada, ficava acima da mancha no RMS (−19,8 contra −21,2 dBFS), e a carga cheia abaixo do disparo em 400 ms (−29,8 contra −28,8). A revisão independente apontou o primeiro; o segundo apareceu ao medir. Mudaram só os volumes: o disparo de 0,3 para 0,2, a mancha de 0,45 para 0,4, o fim do tipo de 0,35 para 0,5 e a carga cheia de 0,3 para 0,55. O número de amostras não muda, por isso os tempos e a memória de cima continuam a valer.

Com os 7 sons da petanca (#44), a 2026-12-03, no mesmo portátil ([`measure_sounds.md`](codigo/tools/measure_sounds.md)):

- 24 sons × 3 tons = 72 sons, 12,62 s de som ao todo.
- O `MixerAudio` inteiro: 74,3 ms numa placa mono e 105,3 ms numa estéreo (antes, 54,1 e 74,9). **Em estéreo, passou os 100 ms.** São seis frames, uma vez, antes de a janela mostrar alguma coisa. Não se otimizou; se for preciso, a cópia para estéreo, em Python, é ~31 ms desses 105.
- Memória: 544 KiB em mono, 1087 KiB em estéreo.
- Numa partida IA contra IA (105 s, 5–1), sons por minuto: lançamento e queda 20 cada, bola contra bola 18, bolim 4,6, ronda nova 2,9, pedra, bola fora e ronda sem pontos 0,6 cada; a carga cheia nenhum, porque a IA não carrega até ao fim. Com um script à parte, que não ficou no repositório.
- O `hear` da petanca com um estado por frame: 2,1 µs. O `_hits` na simulação, chamado só nos ticks com contactos, não mexe no custo da procura da IA (medido à vez com a `main`; [`simulation.md`](codigo/party/minigames/petanque/simulation.md)).

O que se ouve de cada som da petanca, com as mesmas duas medidas e, ao lado, os de outros minijogos que servem de régua:

| Som | Quantos | RMS no som | Em 400 ms |
|---|---|---|---|
| Pedra (a parede do hóquei) | 0,6 por minuto | −22,5 dBFS | −31,9 dBFS |
| Lançamento | 20 por minuto | −24,3 dBFS | −29,2 dBFS |
| Queda | 20 por minuto | −22,1 dBFS | −28,6 dBFS |
| Bolim | 4,6 por minuto | −16,9 dBFS | −24,8 dBFS |
| Carga cheia (a da Pinta) | ao segurar | −18,1 dBFS | −24,6 dBFS |
| Bola contra bola | 18 por minuto | −16,5 dBFS | −23,8 dBFS |
| Desfazer | a pedido, contra a IA | −16,5 dBFS | −21,7 dBFS |
| Bola fora | 0,6 por minuto | −17,6 dBFS | −19,9 dBFS |
| Ronda sem pontos | 0,6 por minuto | −17,3 dBFS | −17,7 dBFS |
| Ronda nova (o serviço do hóquei) | 2,9 por minuto | −17,4 dBFS | −17,5 dBFS |
| Golo, a ronda com pontos | ao pontuar | −15,1 dBFS | −15,0 dBFS |

Lançar e cair, os mais frequentes, ficam abaixo de tudo menos da pedra. Os dois choques ficam juntos, e o golo por cima de todos. Na primeira versão, a ronda sem pontos ficava acima do golo (−13,8 dBFS) e o bolim abaixo do «clac» (−27,0); os picos acertaram-se a 0,35 e a 0,65. A última palavra é ao ouvido.

### O que dizer na defesa

- "Um som digital é uma lista de amostras, medidas a uma taxa fixa. Os nossos são 22 050 por segundo, de 16 bits, o formato que pedimos ao mixer do pygame, o da PyGame 101 p.14."
- "Não lemos ficheiros: um sintetizador nosso, à maneira do sfxr, faz as amostras no arranque a partir dos números do `sounds.json` (onda, tom, envelope), e o pygame toca-as com `mixer.Sound(buffer=…)`."
- "A interface tem um canal só dela e toca mais baixo do que o jogo; cada som tem três tons, à vez, para não cansar."
- "No hóquei, os sons leem os estados, como o desenho: cada toque soa na subida do bit, uma vez por contacto, e lemos todos os estados do frame. O serviço lê-se do disco parado no ponto de serviço, e não do bit, para o convidado o ouvir mesmo que perca esse estado por UDP; e vê-se num anel na cor de quem serve."
- "Na Pinta, os bits são factos de um tick, por isso soam em cada estado que os traz, e não na subida. O pick-up, o tipo de tiro e a carga cheia leem-se do que o estado mostra. A carga cheia vê-se num ponto claro no meio do anel do alvo. Os frequentes soam abaixo dos raros, medidos pela energia, e não pelo volume, que é só o pico."
- "Na petanca juntam-se as duas: lançar, cair, sair e desfazer são factos de um tick; os choques, que passam de bola em bola durante vários ticks, soam na subida. Os choques vêm dos contactos que a física já resolveu, e só contam a partir de 20 u/s. A carga cheia e a ronda sem pontos também se veem: o ponto com aro escuro e as palavras «SEM PONTOS», sobre um fundo escuro."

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
12. **Porque é que os sons da Pinta não usam a subida do bit, como os do hóquei?** Porque os bits dizem coisas diferentes. O bit do toque do hóquei fica ligado enquanto o contacto dura; o `SHOT` da Pinta só no tick em que a bola sai. Dois disparos em ticks seguidos são dois, e a subida calava o segundo.
13. **A Pinta faz 12 sons por segundo. Não cansa?** Pode cansar, e por isso os três frequentes (disparo, mancha, gotas) são curtos e ficam abaixo dos raros, medido pela energia de cada um, e cada som alterna três tons. O jogo ainda não tem volume nem mudo; é dívida registada.
14. **Porque é que apanhar o pick-up da Pinta soa como o power-up do hóquei?** Porque é o mesmo facto. Os minijogos coerentes entre si são um pilar do projeto, e o mesmo som diz o mesmo nos dois.
15. **O disparo tem volume 0,2 e a carga cheia 0,55. Então a carga cheia soa quase três vezes mais alto?** Não. O volume é o pico da onda, e o que se ouve depende também da forma e da duração. Uma quadrada tem mais energia do que um seno com o mesmo pico, e um som curto conta menos do que um longo. Por isso medimos a energia de cada som e acertámos os picos até a ordem estar certa (secção Números).
16. **Em rede, os dois PCs ouvem a carga cheia do outro?** Ouvem. Como no hóquei, os sons dizem o que acontece na arena, e não de quem é. Ouvir a carga do outro cheia é informação: vem aí um tiro longo. O ponto mostra de quem é, no anel da cor do jogador.
17. **Na petanca, porque é que os choques usam a subida e as quedas não?** Uma queda acontece num tick: duas seguidas são duas bolas. Um choque num monte passa de bola em bola durante vários ticks, e ao ouvido é um «clac» só.
18. **Como é que a petanca sabe que houve um choque, se não tinha bit para isso?** A física devolve os contactos que resolveu em cada passo. A simulação olha para a velocidade a que os dois corpos se afastam ao longo da normal, depois do impulso: a partir de 20 u/s é um choque (~33 u/s à chegada entre bolas, 50 contra uma pedra), e duas bolas encostadas, que se afastam a 0, não contam.
19. **Porque é que a ronda nova da petanca toca o serviço do hóquei, e a pedra a parede?** Porque dizem o mesmo facto: o jogo espera que alguém jogue; bateu-se em algo parado. Os minijogos coerentes entre si são um pilar, e o mesmo som diz o mesmo nos três.
20. **O arranque passou os 100 ms em estéreo. Não é um problema?** São 105 ms, uma vez, antes de a janela mostrar alguma coisa. Medimos e decidimos não otimizar; se um dia for preciso, sabemos onde: a cópia para estéreo, em Python, é ~31 ms desses 105.
