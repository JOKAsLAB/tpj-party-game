# P2 História e hardware, no nosso código

**Em resumo:** os primeiros jogos tinham de caber em máquinas muito pequenas, e a P2 conta que aproveitar o hardware foi uma das chaves da indústria. No nosso PC os limites têm outra cara: o tempo de cada imagem, o tamanho de uma mensagem de rede e a placa de som, que pode faltar. Este ficheiro diz o que o código faz com cada um.

Os slides são os da P2, «Breve história da programação de jogos», de Diogo Gomes (11 páginas). A aula é contexto. O primeiro objetivo da cadeira, na P1 p.3, é este: «Identificar as limitações técnicas do dispositivo alvo do jogo e adequar o desenvolvimento do mesmo à plataforma em causa».

## As limitações do hardware, e o que fizemos com elas (pp.5–7, 9, 11)

### O conceito

- **O Atari 2600** (p.5) tinha um microprocessador (6502/6507), e o código do jogo ficava numa ROM, o que permitia trocar de jogo. **(fora dos slides)** A ROM vinha num cartucho, que se encaixava na consola. Os jogos estavam limitados por três coisas:
  - **a velocidade do canhão de eletrões** do ecrã de tubo (CRT). **(fora dos slides)** O feixe do canhão desenha a imagem linha a linha, ao seu ritmo, e não espera pelo programa;
  - **não havia framebuffer**, a zona de memória com um valor por píxel, onde se guarda a imagem inteira;
  - **2K de memória** e uma resolução de 228 × 160 (PAL).
  - **(fora dos slides)** Os 2K (ou 4K) eram a ROM do cartucho; a RAM da consola tinha 128 bytes. Como a imagem não cabia, o programa preparava cada linha mesmo antes de o feixe a desenhar (*racing the beam*).
- **O PC** (p.6): o C aproveitava melhor a máquina e a placa gráfica VGA. O **Mode 13h** dava 320 × 200 píxeis, 256 cores e **memória de vídeo linear**: um byte por píxel. **(fora dos slides)** Os bytes seguem as linhas do ecrã, por isso o píxel (x, y) é o byte `y × 320 + x`.
- **A rede** (p.7): primeiro jogos locais, depois redes locais com o protocolo IPX e, a partir do Windows 95, com TCP/IP e a Internet.
- **O telemóvel** (p.9) traz de volta limites que pareciam vencidos: CPU e memória limitados, ecrã de baixa resolução e bateria.
- **O impacto** (p.11): os padrões e os algoritmos que fizeram a indústria resolveram quatro desafios. Aproveitar todos os aspetos do hardware; fazer para várias plataformas; o multiplayer, que é um **sistema distribuído** (vários computadores que têm de concordar sobre o mesmo jogo); e o 3D e a VR/AR.

Os termos que o resto do ficheiro usa, pela ordem em que aparecem:

- **Frame:** uma imagem do jogo. Um ecrã de **60 Hz** mostra 60 imagens por segundo, por isso cada frame tem 1000 / 60 = 16,67 ms para ficar pronto.
- **Vsync** (sincronização vertical), **(fora dos slides)**: o jogo só entrega a imagem nova quando o ecrã acaba de mostrar a anterior, como quem espera que o outro acabe a frase. O ecrã passa a marcar o ritmo dos frames (ADR 0059).
- **Double Buffer** (P4 p.23): há duas imagens. O ecrã mostra uma, e o jogo desenha na outra, a de trás; quando ela fica pronta, trocam. Assim, o ecrã nunca mostra um desenho a meio.
- **Datagrama** (P8 pp.5–6): um pacote de dados que viaja sozinho pela rede, com o endereço no cabeçalho, como um postal. O UDP manda datagramas sem ligação e não repete os que se perdem (P8 p.11).
- **MTU** (P8 p.7): o maior bloco de dados que uma rede física leva de uma vez; na Ethernet, 1500 bytes. Um datagrama IP pode ter até 65 535 bytes, mas o IP parte em fragmentos os que passam o MTU (P8 p.7).

Um exemplo pequeno: as três contas que marcam os nossos limites.

**Problema:** saber quanto tempo dá um frame a 60 e a 240 Hz, e quantos bytes cabem num datagrama UDP sem o IP o partir; são três contas.

```python
FRAME_60_HZ_MS = 1000 / 60    # a screen showing 60 images a second leaves this much per frame
FRAME_240_HZ_MS = 1000 / 240  # ours shows 240
ETHERNET_MTU = 1500           # the largest packet an Ethernet network carries, in bytes
UDP_PAYLOAD = ETHERNET_MTU - 20 - 8  # less the IPv4 header (20) and the UDP header (8)

print(f"{FRAME_60_HZ_MS:.2f} ms, {FRAME_240_HZ_MS:.2f} ms, {UDP_PAYLOAD} bytes")  # 16.67 ms, 4.17 ms, 1472 bytes
```

- `1000 / 60`: um segundo tem 1000 ms; a 60 imagens por segundo, cada uma tem 16,67 ms.
- `1000 / 240`: o ecrã do PC 1 mostra 240 imagens por segundo, e cada uma tem 4,17 ms.
- `ETHERNET_MTU = 1500`: o MTU da Ethernet (P8 p.7).
- `- 20 - 8`: cada datagrama leva à frente o cabeçalho IPv4, de 20 bytes (P8 p.7), e o do UDP, de 8 bytes **(fora dos slides)**. Sobram 1472 bytes para os dados: o maior datagrama que passa numa rede Ethernet sem ser partido.
- `print(f"…")`: o `:.2f` escreve o número com duas casas decimais.

### O nosso dispositivo alvo

Um PC com Windows, teclado e Python. As medições de hoje, na tabela «O jogo hoje» do README, fizeram-se todas no PC 1:

| | PC 1 |
|---|---|
| Processador | Intel Core Ultra 9 285H |
| Memória | 64 GB |
| Placas gráficas | NVIDIA GeForce RTX 5090 Laptop e Intel Arc 140T |
| Ecrã | 240 Hz |
| Sistema | Windows 11 Home |
| Software | Python 3.14.7, pygame-ce 2.5.8, SDL 2.32.10 |

As medições por tarefa, mais antigas, fizeram-se em mais de um PC, e o README nem sempre diz em qual. Por isso, os números de linhas diferentes não se comparam entre si; dentro de cada linha, o antes e o depois são do mesmo PC.

### Onde está no nosso código

| Limite (slide) | No nosso jogo | O que o código faz |
|---|---|---|
| A velocidade do canhão (p.5); CPU limitado (p.9) | Cada frame tem 16,67 ms a 60 Hz e 4,17 ms a 240 Hz | Game loop em passo fixo, separado do desenho (ADR 0009); vsync (ADR 0059); a IA da petanca pensa aos bocados, um passo por tick |
| Sem framebuffer (p.5); memória de vídeo linear (p.6) | **(fora dos slides)** O SDL dá uma superfície com um valor por píxel e um segundo buffer | Desenha-se no buffer de trás e o `flip` mostra-o (Double Buffer, P4 p.23); o chão da Pinta fica numa superfície guardada e só se pintam as casas que mudam |
| 2K de memória (p.5); memória limitada (p.9) | Com 64 GB, a memória não aperta | Mesmo assim, medimos o Flyweight do chão da Pinta (ADR 0042) e as gotas em arrays (ADR 0040) |
| Rede (p.7); multiplayer distribuído (p.11) | Numa rede Ethernet, um datagrama UDP com mais de 1472 bytes de dados é partido; num hotspot perdem-se 0 a 2% (ADR 0007) | A Pinta manda só as casas que mudaram (ADR 0048); o estado vai por UDP e o convidado mostra-o com um pequeno atraso, para aguentar as perdas (ADR 0027) |
| **(fora dos slides)** A placa de som | Pode ser mono, estéreo, ou não existir | O SDL_mixer converte cada som para os canais que a placa dá, ao carregá-lo; sem placa, o serviço nulo deixa o jogo mudo em vez de parar (ADR 0055) |
| Várias plataformas (p.11) | O SDL corre em Windows, macOS e Linux (P11 p.14) | Testámos no Windows 11 do PC 1; o sistema do PC 2 ainda não ficou registado |

**A IA não pode gastar o frame inteiro.** A petanca simula lançamentos para escolher o melhor, e um lançamento simulado custa ~3,4 ms. O difícil simula 81 por jogada: cerca de 0,28 s de seguida congelariam o jogo. Por isso a procura é um **gerador**, uma função que pode parar a meio e continuar depois ([`bases.md`](bases.md#geradores-yield-e-yield-from)). Para a cada 60 ticks da simulação ([`search.md`](codigo/party/minigames/petanque/search.md)):

**Problema:** simular de seguida todos os lançamentos de uma jogada congelava o jogo; a simulação para a cada 60 ticks simulados com um `yield` e continua no frame seguinte.

```python
        while simulation.roll():
            self.ticks += 1
            if self.ticks % ROLL_TICKS == 0:
                yield
        return simulation.table()
```

- `while simulation.roll():` avança o lançamento simulado um tick de cada vez, até as bolas pararem.
- `self.ticks += 1` conta os ticks simulados. A cada `ROLL_TICKS` (60), o `yield` devolve o controlo ao jogo a meio da procura. Na chamada seguinte, a procura continua onde parou.
- `return simulation.table()`: quando as bolas param, devolve a mesa final. Quem chamou com `yield from` (o MINIMAX ou o MCTS) recebe-a como resultado.

Em cada tick do jogo, a IA dá-lhe um passo (`THINK_STEPS = 1`) e devolve o controlo ([`ai.md`](codigo/party/minigames/petanque/ai.md)):

**Problema:** a IA tem de avançar a procura um pouco em cada tick e saber quando ela acabou; cada `next` dá um passo, e o `StopIteration` traz o plano.

```python
    def _think(self, thinking: Thinking) -> tuple[float, float] | None:
        """THINK_STEPS steps of the planner: the plan if it came, None if it needs more ticks."""
        for _ in range(THINK_STEPS):
            try:
                next(thinking)
            except StopIteration as done:
                self._thinking = None
                return done.value
        return None
```

- `for _ in range(THINK_STEPS)`: com `THINK_STEPS = 1`, um passo por tick.
- `next(thinking)` corre a procura até ao próximo `yield`.
- `try` e `except StopIteration as done` ([`bases.md`](bases.md#erros-raise-try-e-with)): quando a procura acaba, o Python lança `StopIteration`, com a jogada escolhida em `done.value`. A IA larga o gerador (`self._thinking = None`) e devolve a jogada.
- `return None`: a procura ainda não acabou, e a IA continua a pensar no tick seguinte.
- É a mesma ideia do *racing the beam*: o trabalho divide-se em pedaços que cabem no tempo que o ecrã dá.

**A 240 Hz, medido (#114).** Segundo o ADR 0050, um passo custava 3,5 a 7 ms: cabia nos 16,67 ms de um frame a 60 Hz, mas não nos 4,17 ms de um frame a 240 Hz. O game loop faz 60 ticks por segundo, por isso, a 240 Hz, um frame em cada quatro corre um tick, e esperava-se que esse frame ficasse dois refreshes no ecrã enquanto a IA pensa. O `measure_vsync` mediu-o com a IA do MCTS (hoje o nível fácil, ADR 0066), numa janela real do PC 1 (`tools/measure_vsync.py`), e a hipótese não se confirmou:

- Um passo, cronometrado dentro do frame, levou 2,2 ms de mediana e 6 ms no máximo. Com o resto do frame, cerca de 1 ms, cabe nos 4,17 ms.
- Com o PC sem outro trabalho, o jogo deu 240 FPS, e nenhum dos 600 frames que pensaram ficou dois refreshes no ecrã (4,16 ms de mediana).
- Com o PC ocupado, os frames que pensam são os primeiros a atrasar, porque têm menos folga: numa ronda, 73% deles, contra 18% dos outros.
- Mediram-se só os primeiros 6 s de cada partida. Em partidas inteiras, no PC do António, o tick do MCTS chegou aos 6,4 ms no percentil 99: 1 tick em cada 100 da partida passa os 6,4 ms, e o frame dele perde pelo menos um refresh.

**O datagrama não pode passar o MTU.** Um datagrama maior do que o MTU é partido em fragmentos pelo IP (P8 p.7). **(fora dos slides)** Do outro lado, o IP só o entrega com os fragmentos todos: se um se perder, perde-se o datagrama inteiro, e num hotspot as perdas crescem. A Pinta mede o seu antes de mandar ([`codec.md`](codigo/party/minigames/paint/codec.md)):

**Problema:** um estado maior do que o MTU seria partido em fragmentos, e perder um perdia o datagrama inteiro; o limite fica numa constante, já sem o espaço do número da partida.

```python
MAX_UDP_PAYLOAD: int = 1472  # Ethernet MTU 1500 (P8 p.7) minus the IPv4 and UDP headers
MAX_PAYLOAD: int = MAX_UDP_PAYLOAD - MATCH_HEADER.size  # what a state may take after the match number
```

- `MAX_UDP_PAYLOAD: int = 1472`: o maior datagrama que passa numa rede Ethernet sem ser partido, numa constante com nome. O `: int` é um type hint ([`bases.md`](bases.md#variáveis-e-type-hints)).
- `MAX_PAYLOAD = MAX_UDP_PAYLOAD - MATCH_HEADER.size`: cada datagrama começa com o número da partida, num byte (`MATCH_HEADER`, um `struct`; [`bases.md`](bases.md#bytes-e-struct)). O estado só pode usar o que sobra, 1471 bytes.
- O chão da Pinta tem 1200 casas. Mandar todas em cada estado chegava aos 1468 bytes, quase no limite. Só as que mudaram dão 300 bytes em média (P8 p.20; ADR 0048).

### Porquê assim, e o que ficou de fora

- O nosso limite real é o tempo, não a memória: 64 GB chegam para tudo. Fizemos o Flyweight e o ECS por serem matéria (P4, P9) e medimos o que pouparam, mas não eram precisos neste PC.
- Não medimos num ecrã de 60 Hz, o mais comum. Essa medição chegou a estar prevista antes da entrega e caiu a 11 dez (ADR 0059): só servia para decidir a flag `--no-vsync`, e com o código fechado nesse dia nenhum resultado a podia mudar. A IA da petanca a pensar a 240 Hz mediu-se só no início de cada partida (ver acima).
- O PC mais lento em que medimos foi o dos tacos redondos, a 9 nov: um tick de 340 a 366 µs, cerca de 2% do frame a 60 Hz. As características dele não ficaram registadas, e não procurámos de propósito um PC fraco.
- Não fazemos previsão no cliente para esconder o atraso da rede: o convidado mostra o estado do anfitrião com um pequeno atraso (ADR 0027).

### Números

- Um tick, a 3 dez no PC 1: 139,6 a 143,2 µs no hóquei (0,84 a 0,86% do frame a 60 FPS), 93,1 a 96,0 µs na Pinta, 46,5 a 48,5 µs na petanca.
- A IA da petanca a pensar: o tick fica nos 5,4 ms no percentil 99, um terço do frame a 60 Hz (ADR 0050).
- O MCTS da petanca a pensar, a 240 Hz com vsync, no PC 1: um passo de 2,2 ms de mediana; com o PC sem outro trabalho, 240 FPS e nenhum frame que pensou com um refresh perdido (#114).
- Rede: datagramas da Pinta de 300 bytes em média e 1469 no máximo, abaixo dos 1472 (ADR 0048).
- Memória: o chão da Pinta com Flyweight gasta 1,3 KiB de objetos e 4,7 KiB de píxeis, contra 314 KiB e 1875 KiB com um objeto e um ladrilho por casa (ADR 0042).

### O que dizer na defesa

- «A P2 mostra que os jogos sempre tiveram de caber no hardware: o 2600 não tinha framebuffer e desenhava cada linha à frente do feixe. No nosso PC, o limite é o tempo de cada frame: 16,67 ms a 60 Hz.»
- «Por isso o game loop corre em passo fixo e a IA da petanca pensa aos bocados, com um gerador, para o jogo não congelar. E a Pinta manda datagramas de 1472 bytes ou menos, o máximo que passa na Ethernet sem ser partido.»
- «A memória não nos limita: fizemos o Flyweight e o ECS por serem matéria e medimos o que poupam.»

### Perguntas que o júri pode fazer

1. **Que limitação do hardware mais mudou o vosso código?** O tempo de cada frame. A IA da petanca precisa de segundos para pensar; com um gerador, pensa aos bocados, um passo por tick. No PC 1, um passo leva 2,2 ms de mediana e cabe num frame mesmo a 240 Hz: com o PC sem outro trabalho, nenhum frame que pensou perdeu um refresh. Com o PC ocupado, são esses frames os primeiros a perdê-lo.
2. **O vosso jogo tem framebuffer?** Tem dois: o SDL dá-nos o buffer de trás, onde se desenha, e o `flip` troca-o pelo da frente (Double Buffer, P4 p.23). O 2600 não tinha nenhum.
3. **Porquê 1472 bytes?** É o maior datagrama que passa numa rede Ethernet sem ser partido: o MTU (1500) menos os cabeçalhos IPv4 (20) e UDP (8). O IP aceita mais, até 65 535 bytes, mas parte-o em fragmentos (P8 p.7). **(fora dos slides)** Se um fragmento se perder, perde-se o datagrama todo.
4. **E num telemóvel (p.9)?** No PC 1, o tick e o desenho juntos levam até ~1,5% do frame a 60 Hz, na Pinta, a mais cara (o desenho sozinho chega a 2,4% no percentil 99). Num telemóvel, a bateria pedia o vsync, para não desenhar mais frames do que o ecrã mostra. Não o testámos.
5. **Precisavam do Flyweight com 64 GB?** Não. Usámo-lo por ser matéria e medimos: o chão gasta ~6 KiB, contra ~2,1 MiB com um objeto e um ladrilho por casa.
