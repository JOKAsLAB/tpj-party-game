# Multimédia, ficha e PyGame 101, no nosso código

**Em resumo:** a ficha da UC põe a representação de som, imagem e animação na matéria, e a PyGame 101 mostra como o pygame toca um som. Aqui está como o party game faz os seus sons: como no slide, lê-os de ficheiros WAV no arranque e dá-os ao pygame para tocar. Os WAV fá-los um script nosso, fora do jogo. No hóquei, cada toque do disco, o power-up, o serviço e a IA a mudar de ideias têm um som, tirado do que o estado de cada tick diz. As imagens seguem o mesmo caminho: um script nosso desenha dois PNG, o jogo lê-os uma vez depois de abrir a janela e converte-os para o formato dela. Os menus têm um fundo, e cada toque do disco do hóquei solta uma faísca animada, um sprite com seis frames tirados de uma sprite sheet.

## Som (PyGame 101 p.14; ficha)

### O conceito

O slide da PyGame 101 (p.14) mostra só como tocar um som com o pygame. A ficha põe a representação de som na matéria, mas os slides dados não a explicam. Por isso, o que se segue sobre amostras, taxa, bits e envelope vem de fora dos slides, e diz-se assim na defesa.

- **Um som digital é uma lista de números.** O som é o ar a vibrar. Para o guardar, mede-se a vibração muitas vezes por segundo, e cada medida é uma **amostra**: um número que diz quanto o ar está empurrado para um lado ou para o outro naquele instante. Tocar é dar essas medidas à placa de som, ao mesmo ritmo, para ela mexer a coluna.
- **A taxa de amostragem** é quantas amostras há por segundo. O nosso jogo usa 22 050; um CD usa 44 100. Mais amostras guardam sons mais agudos, mas ocupam mais memória e demoram mais a fazer.
- **O tamanho da amostra** diz quantos valores diferentes cada medida pode ter. Com 16 bits com sinal, vai de −32 768 a 32 767. É o formato que o pygame pede com `size=-16`: o 16 são os bits, o sinal de menos diz que há valores negativos.
- **Os canais da placa:** mono é uma lista só; estéreo são duas, esquerda e direita, intercaladas (esquerda, direita, esquerda, direita…).
- **O tom** é quantas vezes por segundo a onda se repete, em hertz (Hz). 440 Hz é o lá do diapasão. Uma onda que se repete mais depressa soa mais aguda.
- **O pygame toca sons com o mixer** (PyGame 101 p.14). O mixer mistura vários sons ao mesmo tempo, cada um num canal seu. O slide abre o mixer com `mixer.init()`, toca um som lido de um ficheiro com `Sound("filename").play()` e cala tudo com `mixer.stop()`. O mesmo, escrito por extenso:

**Problema:** tocar um efeito lido de um ficheiro, e calá-lo; o mixer abre-se uma vez, e cada `Sound` toca num canal seu.

```python
import pygame

pygame.mixer.init()                       # starts the sound system
jump_sound = pygame.mixer.Sound("jump.wav")  # needs a jump.wav beside the script
jump_sound.play()                         # plays the effect
pygame.mixer.stop()                       # silences every effect
```

- O slide não pede formato nenhum ao `mixer.init()`; o pygame escolhe. Nós pedimos um (a taxa, os 16 bits, mono), o mesmo em que os nossos WAV estão gravados: assim, carregá-los não converte nada.

- Um WAV guarda exatamente isto: as amostras, com a taxa, os bits e os canais num cabeçalho. O mesmo `Sound` também se cria a partir das amostras, sem ficheiro: `pygame.mixer.Sound(buffer=amostras)`. O jogo fazia assim até à Simplificação (#154); hoje é o script dos sons que faz as amostras e as grava em WAV. Um exemplo pequeno, fora do nosso código, com um bip de 440 Hz numa onda quadrada (testado):

**Problema:** fazer um som sem ficheiro nenhum; calculam-se as amostras de uma onda quadrada e dão-se ao `Sound`.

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

O caminho de um som, do ficheiro até à placa:

1. **`party/assets/sounds/`**: os 12 sons do jogo, um WAV cada, de 16 bits, mono, a 22 050 amostras por segundo. Fá-los o `tools/make_sounds.py`, um sintetizador pequeno à maneira do sfxr (uma onda, um tom que desliza e um envelope, que é o volume ao longo do som), com os números de cada som no `tools/sounds.json`. Corre-se uma vez (`python -m tools.make_sounds`) e dá sempre os mesmos ficheiros. Como as ferramentas de medição, fica fora do jogo e não se explica (ADR 0062): o sintetizador não é matéria. É o mesmo caminho das imagens, que o `tools/make_images.py` desenha e grava em PNG.

2. **`party/core/mixer_audio.py`**: o `MixerAudio`, que lê os WAV no arranque e toca-os. Explicação em [`codigo/party/core/mixer_audio.md`](codigo/party/core/mixer_audio.md).

**Problema:** os ficheiros têm de bater com o formato que o mixer abre, e o som de uma tecla tem de sair depressa; o formato, o buffer, o volume da interface e os canais ficam em constantes com nome.

```python
MIXER_RATE: int = 22_050  # samples per second, in the files and in the mixer asked for: plenty for short beeps
MIXER_SIZE: int = -16  # signed 16-bit samples, as the files hold them
MIXER_BUFFER: int = 512  # samples the mixer fills at a time: blocks of about 23 ms, so a key is heard at least that late
MONO: int = 1  # the files' channels
UI_SOUNDS: frozenset[Sound] = frozenset({Sound.MENU_MOVE, Sound.MENU_CONFIRM, Sound.MENU_BACK, Sound.CODE_ACCEPTED})
UI_VOLUME: float = 0.6  # the interface under the game, which plays at full volume
CHANNELS: int = 16  # sounds at once; the mixer starts with 8
UI_CHANNEL: int = 0  # kept for the interface: the next menu sound cuts the last one, never a game sound
```

- **O formato do mixer** pede-se antes do `pygame.init`, com o `pre_init`, porque é o `init` que abre a placa. A placa pode dar outro (estéreo, por exemplo); nesse caso, o pygame converte cada ficheiro ao carregá-lo.
- **O buffer** são as amostras que o mixer prepara de uma vez. 512 a 22 050 por segundo são cerca de 23 ms de som, e o som de uma tecla sai pelo menos esse tempo depois. Somam-se o buffer da placa e do sistema, que não medimos, e até um frame entre a tecla e o momento em que o jogo a lê.
- **Carregar tudo no arranque:** cada `pygame.mixer.Sound(caminho)` lê um ficheiro, uma vez. O `play` só começa um som que já está em memória.
- **O canal da interface** fica guardado (`set_reserved`): os sons do menu tocam sempre nele, e o seguinte corta o anterior. Correr o menu depressa nunca tira canais aos sons do jogo.
- **O volume da interface:** os quatro sons de `UI_SOUNDS` tocam a 0,6, para um golo nunca ficar tapado por um menu.

3. **`party/app.py`** e **`party/screens/screen.py`**: quem pede os sons. O arranque dá o `MixerAudio` ao Service Locator; o golo, o fim e os menus pedem o seu som com `services.get_audio().play(...)`, sem saber quem toca ([`p04_padroes.md`](p04_padroes.md#service-locator-pp3637)).

### Os sons do hóquei (#42)

O hóquei tem seis sons só dele, feitos pelo script como os outros, e tocados ao volume do jogo. Cada um foi escolhido para se distinguir dos outros sem olhar (o [AUDIO], o especialista de som que consultámos):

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

- Cada estado traz uns bits a dizer o que aconteceu nesse tick (`events`): o disco bateu num taco, numa parede, apanhou um power-up (os eventos do hóquei, [`hockey/state.md`](codigo/party/minigames/hockey/state.md); estado e evento, P7 p.4).
- **Um som por toque, e não por tick.** Um taco que empurra o disco toca-lhe em vários ticks seguidos, e o bit fica ligado esses ticks todos. Tocar em cada um era um zumbido de até 60 sons por segundo. Por isso o som sai só no primeiro tick do contacto: quando o bit estava desligado no estado anterior e está ligado neste. Chama-se a isto a **subida** (*rising edge*): `started |= state.events & ~last_events`, os bits ligados agora (`state.events`) e desligados antes (`~last_events`, o «não» de cada bit).
- **Todos os estados do frame.** Num frame lento, o game loop corre dois ou três ticks antes de desenhar (Game Loop, P4 p.24), e um toque pode estar só no do meio. O loop guarda todos os estados desse frame (`frame_states`), e o `hear` lê-os pela ordem. Cada som toca no máximo uma vez por frame.

**Problema:** cada toque tem de soar uma vez, mesmo que dure vários ticks ou caia a meio de um frame lento; o `hear` lê todos os estados do frame e toca só os bits que acabaram de ligar.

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

### A Pinta e a petanca, sem sons próprios (#150)

A Pinta e a petanca chegaram a ter sons seus (#43 e #44): o disparo, a mancha e as gotas; o lançamento, a queda, os choques e a bola fora. Saíram na Simplificação (#150, ADR 0062). Ler os estados, tocar na subida de um bit ou em cada estado que o traz, ler um facto do que o estado mostra: tudo isso já está no hóquei. Os sons dos outros dois minijogos repetiam o mesmo tópico, e cada um era mais código para explicar na defesa sem matéria nova. Com eles saíram os bits de evento que só o som lia: a Pinta ficou com `SPLAT` e `DRIP`, que dizem quando o chão mudou, e a petanca com nenhum ([`paint/state.md`](codigo/party/minigames/paint/state.md), [`petanque/state.md`](codigo/party/minigames/petanque/state.md)).

O que fica:

- **O fim da partida soa nos três**, e na petanca a ronda com pontos toca o golo, porque o placar sobe. São eventos de jogo, iguais para todos os minijogos (#41; [`p07_eventos.md`](p07_eventos.md)).
- **Os sinais no ecrã ficaram.** Na Pinta e na petanca, a carga cheia vê-se num ponto claro no meio do anel do alvo (com um aro escuro na petanca, onde o alvo pode cair numa bola), e a ronda sem pontos da petanca escreve «SEM PONTOS» sobre um fundo escuro. Tinham nascido para quem joga sem som; agora são o único aviso ([`paint/renderer.md`](codigo/party/minigames/paint/renderer.md), [`petanque/renderer.md`](codigo/party/minigames/petanque/renderer.md)).

### Porquê assim, e o que ficou de fora

- **WAV feitos por um script nosso, lidos no arranque** (ADR 0055 e 0062). Até à Simplificação, o jogo fazia as amostras no arranque, com um sintetizador seu. O sintetizador não é matéria: o tópico é carregar e tocar sons (PyGame 101 p.14). Agora o jogo faz o que o slide mostra, e o sintetizador ficou no `tools/make_sounds.py`, como o `make_images.py` faz com os PNG. Continua a não haver sons de terceiros nem licenças, e um som ainda se muda num número do `tools/sounds.json`, correndo o script outra vez.
- **Ficaram de fora os WAV feitos à mão** num gerador de fora: cada mudança era refazê-los lá, e não se repetia igual.
- **Sem variação de tom.** Antes, cada som tinha três tons, à vez, para não cansar. O pygame não muda o tom de um som ao tocá-lo; para o manter, eram três WAV por som, e isso ficou de fora: mais ficheiros para um efeito que não é matéria. Os sons repetidos do hóquei são curtos e baixos (a tabela de cima).
- **Carregar tudo no arranque, e não ao tocar:** ler um ficheiro ao carregar na tecla atrasava o frame. O `play` só começa um som que já está em memória.
- **Num PC sem placa de som**, o mixer não abre, e o `start_audio` deixa o serviço nulo: o jogo corre mudo em vez de parar. **Se faltar um WAV, ou estiver estragado**, o `MixerAudio` levanta o erro (`FileNotFoundError` ou `pygame.error`), e o `start_audio` escreve no terminal o aviso `SOUNDS_NOT_LOADED`, com o comando que refaz os sons, e deixa também o serviço nulo ([`codigo/party/app.md`](codigo/party/app.md)). É tudo ou nada, como nas imagens.
- **Nada depende só do som.** Muita gente joga sem som. Cada ação com som tem também resposta no ecrã: a escolha que muda de linha, o número do marcador que pulsa no golo, o disco que muda de direção num toque, o anel do serviço.
- **Os sons do hóquei não vêm da simulação** (ADR 0056). Pedidos lá dentro, só se ouviam no anfitrião, porque o convidado não corre a simulação, e a simulação deixava de ser pura: avançar um tick passava a fazer barulho, também nos testes. Lidos dos estados, ouvem-se igual nos dois PCs.
- **Ficou de fora ler o serviço pelo bit `SERVE`.** Era mais simples, mas o convidado perdia o som sempre que o UDP perdesse o estado desse tick. O disco parado no ponto de serviço diz o mesmo em todos os estados seguintes.
- **Ficou de fora o volume a seguir a força do toque.** Um toque forte mais alto do que um de raspão dava mais informação, mas o contrato `play(sound)` não tem volume (ADR 0055), e mudá-lo mexia nos dois serviços e em todos os que pedem sons.
- **O som da IA não tem um sinal no ecrã próprio.** O que ele diz, a IA a mudar de ideias, vê-se no taco, que muda de caminho. Não é informação de que o jogador precise para jogar.

### Números

O arranque do áudio, antes e depois de passar aos WAV (#154), medido no PC 1 com `python -m tools.measure_sounds`, sem placa de som (driver `dummy`). Antes, o jogo fazia no arranque os 12 sons com três tons cada; depois, lê 12 ficheiros:

| | Antes (sintetizador) | Depois (WAV) |
|---|---|---|
| Arranque do áudio, mono | 44,2 ms | 0,5 ms |
| Arranque do áudio, estéreo | 62,5 ms | 0,4 ms |
| Memória, mono / estéreo | 341 / 681 KiB | 114 / 227 KiB |

- O arranque desce porque ler um WAV curto é muito mais rápido do que calcular as amostras em Python.
- A memória desce a um terço porque cada som tem agora um tom, e não três. Em estéreo, cada amostra copia-se para os dois lados, e por isso ocupa o dobro.

Os sons do hóquei durante o jogo, medidos a 2026-12-02 com um script à parte, que não ficou no repositório:

- Numa partida IA contra IA, com as duas IAs a tocar, sons por minuto: toque no taco 28,4, na parede 29,1, ataque da IA 13,7, alarme da IA 2,2, power-up 1,1, serviço 1,1. Contra uma pessoa só uma IA toca, e os sons dela devem ficar perto de metade; não medimos.
- Ler os estados de um frame e decidir os sons (`hear`, com um estado por frame): 1,4 µs.
- Desenhar o hóquei com o anel do serviço: 64,1 µs por frame, contra 62,0 µs sem ele, cerca de 0,01% do frame.

### O que dizer na defesa

- "Um som digital é uma lista de amostras, medidas a uma taxa fixa. Os nossos são 22 050 por segundo, de 16 bits, mono, gravados em WAV, e pedimos ao mixer do pygame esse mesmo formato, para carregar não converter nada."
- "Como na PyGame 101 p.14, o jogo lê cada WAV uma vez, no arranque, com `mixer.Sound`, e toca-o com `play`. Os WAV fá-los um script nosso, fora do jogo; carregar em vez de calcular baixou o arranque do áudio de 44 para 0,5 ms."
- "A interface tem um canal só dela e toca mais baixo do que o jogo. Sem placa de som, ou com um WAV em falta, o jogo corre mudo, com um aviso, através do serviço nulo do Service Locator."
- "No hóquei, os sons leem os estados, como o desenho: cada toque soa na subida do bit, uma vez por contacto, e lemos todos os estados do frame. O serviço lê-se do disco parado no ponto de serviço, e não do bit, para o convidado o ouvir mesmo que perca esse estado por UDP; e vê-se num anel na cor de quem serve."
- "A Pinta e a petanca não têm sons próprios: repetiam o tópico do hóquei, ler os estados. Ficaram o golo e o fim, que são de todos, e os sinais no ecrã."

### Perguntas que o júri pode fazer

1. **Os sons são ficheiros WAV. De onde vêm?** De um script nosso, o `tools/make_sounds.py`, que calcula as amostras de cada som a partir de uns números (onda, tom, envelope) e as grava. Corre-se uma vez, fora do jogo, e dá sempre os mesmos ficheiros. O jogo só os lê, como o slide mostra. Antes da Simplificação, o jogo fazia as amostras no arranque; o sintetizador não é matéria, e saiu do jogo (ADR 0062).
2. **Porque 22 050 amostras por segundo, e não 44 100, como um CD?** Uma taxa guarda tons até metade dela (fora dos slides: o teorema da amostragem, de Nyquist e Shannon), aqui 11 025 Hz. O tom mais agudo dos nossos sons chega aos 1 760 Hz, muito abaixo. Mas as ondas quadrada e serra têm harmónicos, múltiplos do tom, que sobem sem fim: o 11.º de 1 047 Hz já está nos 11,5 kHz. Sem filtro, esses harmónicos rebatem para tons mais graves que não estavam no som (*aliasing*). A 22 050 Hz, isso faz parte do timbre áspero dos bips de 8 bits, e aceitámo-lo. Com 44 100, rebatia menos, mas os ficheiros e a memória ocupavam o dobro.
3. **O que é o envelope e porque é preciso?** É o volume ao longo do som: sobe do silêncio, fica, e desce até ao silêncio. Sem ele, a onda começava e acabava a meio de um vaivém, e ouvia-se um estalo. Está nos números de cada som, e o script aplica-o antes de gravar o WAV.
4. **Como é que o menu não tapa o golo?** O menu toca num canal guardado só para ele e a 0,6 do volume. Os sons do jogo têm os outros 15 canais, e o volume todo.
5. **E num PC sem colunas, ou se faltar um WAV?** O jogo arranca na mesma, mudo: sem mixer, o arranque fica com o serviço nulo. Com um ficheiro em falta ou estragado, também, e o terminal diz o que falhou e como refazer os sons. E nada do jogo se percebe só pelo som.
6. **Porque é que um taco a empurrar o disco não faz um zumbido?** Porque o som sai na subida do bit do toque: no primeiro tick do contacto, quando o bit estava desligado no estado anterior. Os ticks seguintes do mesmo contacto não tocam nada.
7. **Num frame que corre dois ticks, perde-se o som de um toque?** Não. O loop guarda todos os estados do frame, e os sons leem-nos todos, pela ordem. Cada som toca no máximo uma vez por frame.
8. **Porque não pediram os sons dentro da simulação, onde o toque acontece?** Porque em rede o convidado não corre a simulação: só recebe os estados. E porque a simulação é pura, só regras (ADR 0008); com sons lá dentro, cada teste e cada tick fazia barulho.
9. **Como é que o convidado ouve o serviço, se o UDP perde estados?** O serviço lê-se do disco: parado e no ponto de serviço de um dos lados. Só um serviço o põe lá parado, e o disco fica lá até um toque, por isso qualquer estado seguinte chega. Com o bit `SERVE`, que só vem no tick do salto, um estado perdido calava o som.
10. **O anel não pode fazer mal a quem tem epilepsia?** É uma linha que se alarga 1,25 vezes por segundo, sem clarões, abaixo das 3 vezes por segundo da regra 2.3.1 das WCAG (fora dos slides).
11. **Como sabe quem é daltónico de quem é o serviço?** O anel é da cor de quem serve, mas o disco espera do lado de quem serve, à frente do taco dele. A cor nunca é o único sinal.
12. **Porque é que o mesmo som soa sempre igual? Não cansa?** O pygame não muda o tom de um som ao tocá-lo. Antes, cada som tinha três tons, à vez; com ficheiros, eram três WAV por som, e isso ficou de fora, porque a variação não é matéria. Os sons que mais se repetem, os toques no taco e na parede, são curtos e baixos. O jogo ainda não tem volume nem mudo; é dívida registada.
13. **Porque é que a Pinta e a petanca não têm sons próprios?** Tinham (#43 e #44), e saíram na Simplificação (#150, ADR 0062). Ler os estados, tocar na subida de um bit, ler um facto do que o estado mostra: o hóquei já mostra tudo isso, e os outros dois só repetiam o tópico. O golo e o fim continuam a soar nos três, e os sinais no ecrã, o ponto da carga cheia e o «SEM PONTOS», ficaram.

## Imagens, transparência e animação (PyGame 101 pp.5–9; ficha)

A issue #49 e o ADR 0060. Até aqui, tudo se desenhava por código a partir das formas da física (ADR 0003), e dois tópicos da ficha ficavam sem código: imagens com transparência, e animação. Agora há uma imagem por tópico, o mínimo que os cobre.

### O conceito

- **Uma imagem é uma grelha de píxeis.** Cada píxel guarda uma cor em três números de 0 a 255: vermelho, verde e azul. No pygame, uma imagem é uma `Surface`, e a janela também é uma (PyGame 101 p.5). Desenhar uma imagem é copiar os píxeis dela para outra surface, numa posição: o `blit`.
- **Cada surface guarda os píxeis num formato.** O formato diz quantos bytes tem cada píxel e por que ordem vêm as cores. Um PNG lido do disco vem no formato do ficheiro, e a janela tem o seu. Se forem diferentes, cada `blit` converte píxel a píxel, em cada frame. O `convert()` converte a imagem uma vez, ao carregar, e os `blit` seguintes só copiam (PyGame 101 p.7). Precisa do formato da janela, por isso só funciona depois do `set_mode`.
- **Transparência** (ficha; os slides não a explicam). Um quarto número por píxel, o **alfa**, diz quanto ele tapa: 0 é invisível, 255 tapa tudo. Num `blit`, o pygame mistura as duas cores: com alfa 128, o resultado fica a meio caminho entre a cor nova e a que lá estava. O pygame tem três formas de transparência:
  - a **colorkey**: uma cor que nunca se desenha, como o verde de um ecrã de cinema. Ou tapa ou não tapa, por isso as bordas ficam em escada;
  - o **alfa da surface inteira** (`set_alpha`): a imagem toda meio transparente, como um fantasma;
  - o **alfa por píxel** (surfaces `SRCALPHA`, e o `convert_alpha()` ao carregar): cada píxel com o seu alfa. As bordas podem ser meio transparentes, e ficam suaves.
- **Sprite e Group** (PyGame 101 pp.6–9). Um `Sprite` é um objeto que se desenha: o `image` diz o quê, o `rect` diz onde, e o `update` muda-o de um frame para o outro (pp.6–7). Um `Group` junta sprites: o `update` do grupo chama o de cada um, e o `draw` cola o `image` de cada um no seu `rect` (pp.8–9). O `kill` tira um sprite de todos os grupos onde está.
- **Animação por frames** (ficha; fora dos slides). Uma animação 2D é uma lista de imagens, mostradas uma a seguir à outra, como um livro de folhear. Uma **sprite sheet** junta os frames lado a lado numa só imagem, e o jogo corta-a. O ritmo tem de vir do tempo, e não do número de frames que o jogo desenha: senão, num ecrã de 240 Hz, a animação acabava quatro vezes mais depressa do que num de 60 Hz.
- **Antialiasing por supersampling** (fora dos slides). Uma linha desenhada píxel a píxel fica em escada. Desenhar a imagem quatro vezes maior e reduzi-la com `smoothscale`, que faz a média de cada bloco de 4×4 píxeis, dá a um píxel que a borda corta uma cor a meio caminho, e numa imagem transparente um alfa a meio caminho. A borda fica suave.

### Onde está no nosso código

O caminho de uma imagem, do script até ao ecrã:

1. **`tools/make_images.py`** desenha as duas imagens com o pygame e grava-as como PNG em `party/assets/images/`: o fundo dos menus e a sprite sheet da faísca. Corre-se à mão (`python -m tools.make_images`), e os PNG vão para o git. Como o script dos sons, fica fora do jogo e não se explica (ADR 0062).
   - Cada imagem desenha-se 4 vezes maior e reduz-se (o supersampling acima).
   - O que é ao calhas (onde ficam os anéis do fundo, a direção dos riscos da faísca) sai de uma semente fixa, a 49. E o `smoothscale` corre na versão em C simples do pygame, e não na que usa as instruções vetoriais do processador, que noutro processador podia arredondar de outra forma. No PC 1, as duas versões deram os mesmos bytes: é uma precaução, verificada só nesse PC. Assim, o script dá os mesmos píxeis em qualquer corrida, e um teste confirma que os PNG guardados são o que ele desenha.
2. **`party/core/services.py`** ganha o serviço das imagens, ao lado do áudio ([`codigo/party/core/services.md`](codigo/party/core/services.md)): a interface `Images`, o serviço nulo `NullImages`, que não tem imagens, e o `provide_images` e o `get_images` do locator (Service Locator, P4 pp.36–37; [`p04_padroes.md`](p04_padroes.md#service-locator-pp3637)).

**Problema:** o desenho tem de pedir imagens sem saber de onde vêm, e o jogo tem de correr sem elas; a interface diz o que um serviço de imagens dá, e cada serviço dá-o à sua maneira.

```python
class Images(ABC):
    @abstractmethod
    def menu_background(self) -> Surface | None:
        """What the menus outside a match go over, as big as the window."""

    @abstractmethod
    def spark_frames(self, spark: Spark) -> tuple[Surface, ...]:
        """The frames of `spark`'s animation, in the order they show."""
```

Excerto sem a docstring da classe nem o `__slots__`. O corpo de cada método é só a docstring: quem dá o código é cada serviço.

3. **`party/core/images.py`** lê os PNG, uma vez ([`codigo/party/core/images.md`](codigo/party/core/images.md)):

**Problema:** ler os PNG uma só vez, já no formato da janela, para colar depressa em cada frame; o `convert` e o `convert_alpha` convertem-nos ao carregar, e a folha da faísca corta-se em frames.

```python
    menu_background = pygame.image.load(directory / MENU_BACKGROUND_FILE).convert()
    sheet = pygame.image.load(directory / SPARK_SHEET_FILE).convert_alpha()
    frames = slice_sheet(sheet, SPARK_FRAME_SIZE)
    sparks = {spark: _scaled(frames, scale) for spark, scale in SPARK_SCALES.items()}
```

- O fundo tapa a janela toda e não tem nada transparente: `convert()`, como no slide. A folha da faísca é transparente à volta das formas: `convert_alpha()`, que guarda o alfa de cada píxel.
- O `slice_sheet` corta a folha em 6 frames com `subsurface`: cada frame é uma janela sobre os píxeis da folha, e cortar não copia nada.
- O `_scaled` amplia os frames uma vez para cada tamanho de faísca (`SPARK_SCALES`): a da parede fica do tamanho da folha, a do taco 1,25 vezes.
- O `frame_at` diz que frame mostrar ao fim de um tempo: o tempo a dividir pela duração de um frame (25 ms), arredondado para baixo, ou `None` antes de começar e depois do último.

4. **`party/app.py`**: o `run` dá as imagens ao locator logo depois de abrir a janela, porque o `convert` precisa do formato dela, e põe o serviço nulo de volta no fim, como faz com o áudio. Se um PNG faltar ou estiver estragado, o `start_images` avisa no terminal e deixa o serviço nulo, e o jogo desenha por código ([`codigo/party/app.md`](codigo/party/app.md)).
5. **O fundo dos menus**, no `draw_menu_background` de `party/screens/screen.py`: os menus fora da partida colam o fundo no canto da janela, sem escalar, porque já tem o tamanho dela. Com o serviço nulo, pintam a cor lisa de antes ([`codigo/party/screens/screen.md`](codigo/party/screens/screen.md)).
6. **A faísca**, no renderer do hóquei ([`codigo/party/minigames/hockey/renderer.md`](codigo/party/minigames/hockey/renderer.md)):

**Problema:** a faísca tem de passar os seus frames ao ritmo do jogo, a qualquer taxa do ecrã, e desaparecer no fim; o `update` escolhe o frame pelo tempo desde o toque, e o `kill` tira-a do grupo.

```python
class SparkSprite(pygame.sprite.Sprite):
    def update(self, shown_tick: float) -> None:
        seconds = max(shown_tick - self._born_tick, 0.0) / TICK_RATE
        index = frame_at(seconds, SPARK_FRAME_SECONDS, len(self._frames))
        if index is None:
            self.kill()
        else:
            self.image = self._frames[index]
```

- Cada toque do disco num taco ou numa parede cria uma `SparkSprite` no ponto do disco, num `Group` do renderer. É o momento em que o som do toque toca (#42): no primeiro tick do contacto, na subida do bit, e por isso um taco a empurrar o disco faz uma faísca só.
- O `update` recebe o tick que o frame mostra, entre os dois estados (`lerp` com o `alpha`), e escolhe o frame pelo tempo que passou desde o toque. O tempo vem do jogo, e não dos frames desenhados: a faísca dura 0,15 s a 60 Hz e a 240 Hz.
- Depois do último frame, o `kill` tira o sprite do grupo, e o grupo esquece-o.
- O grupo desenha-se por baixo do disco e dos tacos: a faísca nunca tapa o que o jogador segue.
- Um toque numa parede ou num obstáculo tem a faísca do tamanho da folha, 64×64 px; num taco, 1,25 vezes, 80×80 px. É a mesma folha, ampliada uma vez ao carregar, e nunca durante o jogo.

### Porquê assim, e o que ficou de fora

- **Uma imagem por tópico** (ADR 0060, opção b). A issue pedia também texturas do gelo e da terra e a tinta a rebentar. A arte não é avaliada, e as imagens são o primeiro corte do roadmap: o que fica cobre os tópicos todos com o mínimo de código.
- **PNG no disco, e não desenhados no arranque.** O tópico é carregar imagens: ler um ficheiro e convertê-lo, como no slide. Desenhá-las no arranque saltava esse passo. Ficam no git, e o teste que as compara com o script apanha um PNG esquecido depois de mudar o desenho.
- **Feitas por script, e não à mão nem por IA.** Mudam-se num número, saem iguais em qualquer PC e não trazem licenças.
- **Pelo Service Locator, e não pelo construtor** de cada ecrã e renderer. Assim nenhum construtor muda. O custo é mais estado global, o da P9 p.5, que o ADR 0028 já aceitou para o áudio. O serviço nulo deixa os testes e as ferramentas sem janela a desenhar como antes.
- **Alfa por píxel, e não colorkey**, na faísca. Com a colorkey, cada píxel ou tapa ou não tapa, e as bordas ficavam em escada.
- **O fundo só nos menus fora da partida.** O ecrã do fim e a pausa desenham-se por cima da partida, e um fundo tapava-a.
- **Os avatares do HUD saíram** na Simplificação (#149, ADR 0062). Eram mais duas imagens com alfa por píxel, o tópico que a faísca já cobre. O HUD já não pede nada ao Service Locator. O alfa da surface inteira continua nos números do marcador, com `set_alpha` ([`codigo/party/core/hud.md`](codigo/party/core/hud.md)).
- **A faísca não é um clarão perigoso.** A regra 2.3.1 das WCAG tem duas saídas: nada pisca mais de 3 vezes por segundo, ou os clarões ficam abaixo do limiar, que é ocuparem até 25% de um campo de visão de 10°. Num jogo rápido, o disco pode bater mais de 3 vezes num segundo, por isso a faísca conta com a segunda. A W3C estima esse campo em 341×256 px num ecrã de 1024×768, e 25% dele são uns 21 800 px²; num ecrã de resolução maior são mais píxeis ([W3C, técnica G176](https://www.w3.org/WAI/WCAG21/Techniques/general/G176)). A faísca maior ocupa 80×80 px, 6400 px², e duas ao mesmo tempo ficam nos 12 800.
- **A faísca da parede tem o tamanho da folha, e a do taco 1,25 vezes.** Com a da parede a 3/4 (48 px), os riscos ficavam escondidos debaixo do disco de 24 px, e só o clarão se via ([ARTE], a 2026-12-03). A do taco continua a maior, porque é a ação do jogador e o taco tapa o lado de onde bateu. Ampliar 64 para 80 deixa as bordas um pouco mais macias, o que não se nota em 0,15 s.
- **Num frame com três ou mais ticks perde-se a faísca do meio.** O renderer só vê os dois últimos estados do frame. É o mesmo limite do som, e só acontece com o jogo muito atrasado. No convidado perde-se também a de um tick perdido por UDP.
- **A `SparkSprite` não tem `__slots__`**, ao contrário das nossas classes. O `Sprite` do pygame guarda os campos num dicionário, e os slots não poupavam nada.

### Números

Medido a 2026-12-06, já sem os avatares (#149), com `python -m tools.measure_draw`, três corridas: cada parte sem imagens (como antes da #49) e com as imagens do jogo, na mesma corrida. A parte do frame usa o pior valor com imagens.

| Desenho | Sem imagens | Com imagens | Parte de um frame a 60 Hz (16,7 ms) | A 240 Hz (4,17 ms) |
|---|---|---|---|---|
| Menu principal | 91,4–94,3 µs | 99,1–102,7 µs | 0,62% | 2,5% |
| HUD, marcador | 2,8–2,9 µs | 2,9 µs | 0,02% | 0,07% |
| HUD, marcador e «TU» | 3,7–3,8 µs | 3,7–3,9 µs | 0,02% | 0,09% |
| HUD, marcador e resultado | 88,8–90,5 µs | 89,3–90,5 µs | 0,54% | 2,2% |
| Hóquei, logo a seguir a um toque | 65,0–65,4 µs | 72,6 µs | 0,44% | 1,7% |

- Com imagens, cada parte fica abaixo de 1% de um frame a 60 Hz e de 3% a 240 Hz: não se otimiza.
- O que pesa é o fundo do menu, uma imagem do tamanho da janela: +6 a +11 µs em cada corrida. A faísca soma +7 a +8 µs.
- O HUD custa o mesmo com e sem imagens, porque já não desenha nenhuma.
- Os dois PNG ocupam 44 KiB: o fundo 34 KiB e a folha da faísca 10 KiB.

### O que dizer na defesa

- "Um script nosso desenha as imagens e grava-as em PNG. O jogo lê-as uma vez, depois de abrir a janela, e converte-as para o formato dela: `convert` no fundo, que é opaco, e `convert_alpha` na folha da faísca, que tem alfa por píxel. Assim, cada `blit` só copia."
- "As imagens chegam pelo Service Locator, como o som. Com o serviço nulo, os testes desenham como antes."
- "A faísca é um `Sprite` num `Group`. Os seis frames vêm de uma sprite sheet, cortada com `subsurface`, sem copiar píxeis. O frame escolhe-se pelo tempo do jogo, por isso a animação dura o mesmo a 60 e a 240 Hz."

### Perguntas que o júri pode fazer

1. **Porque é que o `convert` tem de vir depois do `set_mode`?** Porque converte para o formato de píxeis da janela, e antes de a janela existir não há formato. Um teste confirma que o `load_images` sem janela dá erro.
2. **Qual a diferença entre `convert` e `convert_alpha`?** O `convert` deita fora o alfa: serve a imagens que tapam tudo, como o fundo. O `convert_alpha` guarda o alfa de cada píxel, para as bordas suaves da faísca.
3. **Porque não carregam a imagem cada vez que a desenham?** Ler do disco e converter custa muito mais do que um `blit`. Carregar uma vez e partilhar é o espírito do Flyweight (P4 pp.8–11): as duas faíscas de taco usam as mesmas surfaces.
4. **O que é uma sprite sheet, e como a cortam?** São os frames de uma animação lado a lado numa só imagem. O `subsurface` dá uma janela sobre os píxeis da folha, de 64 px de largura por frame, sem os copiar. Um teste pinta a folha e vê a cor mudar no frame.
5. **Como é que a animação não fica mais rápida num ecrã de 240 Hz?** O frame sai do tempo, e não do número de frames desenhados: o tempo desde o toque a dividir por 25 ms. Um ecrã mais rápido mostra cada frame mais vezes, e a faísca dura os mesmos 0,15 s. Há um teste para 60 e 240 Hz.
6. **De onde vem esse tempo?** Do tick que o frame mostra, entre os dois estados: o `lerp` dos ticks com o `alpha` do Double Buffer. É o tempo do jogo, e por isso a faísca anda com o disco, mesmo quando o jogo atrasa.
7. **Um taco a empurrar o disco não faz uma chuva de faíscas?** Não. A faísca nasce na subida do bit do toque, no primeiro tick do contacto, como o som. Os ticks seguintes do mesmo contacto não fazem nada.
8. **Porque desenham a faísca por baixo do disco?** O disco é o que o jogador segue. A faísca diz onde o toque aconteceu, e não o pode tapar.
9. **Porque não usaram uma colorkey, que é mais simples?** Com a colorkey, cada píxel ou se vê ou não se vê, e as bordas ficam em escada. O alfa por píxel deixa as bordas meio transparentes.
10. **Porque é que os PNG são iguais em todos os PCs?** O que é ao calhas sai de uma semente fixa, e a redução usa a versão do `smoothscale` em C simples, que não depende das instruções do processador. No PC 1, a versão SSE2 deu os mesmos bytes, por isso a escolha é uma precaução, verificada só nesse PC. Um teste compara os ficheiros com o que o script desenha, píxel a píxel.
11. **E se faltar um PNG?** O jogo arranca na mesma e desenha por código, como antes das imagens. O `start_images` da `app.py` apanha o erro do `load_images` (`FileNotFoundError` se faltar um ficheiro, `pygame.error` se estiver estragado), escreve no terminal o que falhou e como refazer os PNG, e deixa o serviço nulo. É tudo ou nada: nenhum ecrã fica com metade das imagens. Há um teste para cada caso.
12. **Porque é que a faísca não é um perigo para quem tem epilepsia?** A regra 2.3.1 das WCAG passa de duas maneiras: nada pisca mais de 3 vezes por segundo, ou os clarões ficam abaixo de 25% de um campo de visão de 10°. Num jogo rápido o disco pode bater mais de 3 vezes num segundo, por isso conta a segunda. A W3C estima esse campo em 341×256 px num ecrã de 1024×768 (técnica G176), e 25% são uns 21 800 px². A faísca maior tem 80×80 px, 6400 px², e dura 0,15 s.
