# P11 Engines e bibliotecas, no nosso código

**Em resumo:** um engine é um programa que já traz feito quase tudo o que um jogo precisa; uma biblioteca de base faz só uma parte, como abrir a janela e ler o teclado. Nós usámos uma biblioteca de base, o SDL, através do pygame-ce, e escrevemos o resto do motor. Assim, cada tópico da matéria está em código nosso, que podemos explicar na defesa.

Os slides são os da P11, «Game Engines Analysed», de Diogo Gomes (14 páginas). A 3 dez a aula ainda não tinha sido dada; o que aqui está assenta só nos slides.

## Engine ou biblioteca de base: porquê PyGame e SDL (pp.2–10, 14)

### O conceito

- Um **engine** (motor de jogo) é como uma cozinha montada: o fogão, o forno e os tachos já lá estão, e só se escolhe o que cozinhar. A P11 compara vários (p.2): Unity, Unreal, Godot, CryEngine, O3DE, Cocos, Frostbite, RAGE e Decima.
  - O Godot (p.5) é livre, leve e bom em 2D, e cada elemento do jogo é um nó.
  - O Unity (p.3) programa-se em C#, com um sistema de componentes.
  - O Unreal (p.4) tem gráficos de topo, física (Chaos) e ferramentas de IA já feitas, mas é mais difícil de aprender e pede mais da máquina.
  - O Cocos (p.8) é feito para 2D e é leve, mas programa-se em C++, Lua, JavaScript ou TypeScript.
- Uma **biblioteca de base** (*base library*, p.10) é uma peça só: «os blocos com que se constroem os engines». A p.10 divide-as em quatro tipos:
  - gráficos: DirectX, OpenGL, Vulkan (pp.11–13);
  - input (teclado, rato, comando): SDL, GLFW;
  - som: OpenAL, FMOD;
  - física: Box2D, Bullet.
- O **SDL** (*Simple DirectMedia Layer*, p.14) é uma biblioteca multimédia de Sam Lantinga. Corre em Windows, macOS, Linux, Android e iOS. Dá input de teclado, rato e comandos, desenho 2D simples e som. Os usos que o slide dá: jogos 2D simples e «input e gestão de eventos para engines feitos à medida».
- **(fora dos slides)** O **pygame-ce** é uma biblioteca de Python que embrulha o SDL: cada `pygame.display`, `pygame.event` ou `pygame.mixer` acaba numa chamada ao SDL, escrito em C. A P11 não fala dele. O som do pygame-ce vem do SDL_mixer e o texto do SDL_ttf, duas bibliotecas irmãs do SDL.

Um exemplo pequeno: que versão do SDL está por baixo do nosso pygame-ce.

**Problema:** saber que versão do SDL está por baixo do pygame-ce que o jogo usa.

```python
import pygame

print(pygame.version.ver, pygame.get_sdl_version())  # 2.5.8 (2, 32, 10)
```

- `import pygame` carrega o pygame-ce e, com ele, o SDL. Ao carregar, o pygame-ce escreve logo uma linha com as versões: `pygame-ce 2.5.8 (SDL 2.32.10, Python 3.14.7)`.
- `pygame.version.ver` é a versão do pygame-ce; `pygame.get_sdl_version()`, a do SDL por baixo, em três números (maior, menor, correção).

### Onde está no nosso código

A tabela segue os quatro tipos da p.10. O SDL faz três deles, os gráficos, o input e o som; a física é nossa.

| Tipo da p.10 | Exemplos do slide | No nosso jogo |
|---|---|---|
| Gráficos | DirectX, OpenGL, Vulkan | O SDL, pelo pygame-ce: a janela, o vsync (esperar pelo ecrã antes de mostrar a imagem seguinte; ver «A janela», abaixo), as superfícies onde se desenha e o texto. Não chamamos nenhuma API gráfica diretamente. |
| Input | SDL, GLFW | O SDL: a fila de eventos com as teclas e o foco da janela. Os nossos eventos de jogo (o golo, o fim) entram na mesma fila. |
| Som | OpenAL, FMOD | O SDL_mixer, pelo `pygame.mixer`, que lê os nossos WAV e os toca (ADR 0055 e 0062). |
| Física | Box2D, Bullet | Nossa, em `party/physics/` (P6). O pygame tem colisões (`colliderect`, máscaras), e não as usamos. |

**A janela.** O SDL abre a janela e diz se o ecrã dá vsync. O resto do jogo só recebe a superfície onde desenhar ([`app.md`](codigo/party/app.md)):

**Problema:** nem todos os PCs dão vsync, e o jogo não pode deixar de abrir por isso; pede-se a janela com vsync e, se o SDL a recusar, abre-se sem ele, com um limite de frames.

```python
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings("error", message=NO_FAST_RENDERER)
            return pygame.display.set_mode(WINDOW_SIZE, vsync=1), VSYNC_GUARD_FPS
    except (pygame.error, Warning):
        return pygame.display.set_mode(WINDOW_SIZE), MAX_FPS
```

- `try:` e `except (pygame.error, Warning):` ([`bases.md`](bases.md#erros-raise-try-e-with)): tenta abrir a janela com vsync; se falhar com um erro do pygame ou com um aviso, abre-a sem ele.
- `with warnings.catch_warnings():` guarda as regras dos avisos do Python e repõe-nas à saída do bloco `with` ([`bases.md`](bases.md#erros-raise-try-e-with)). Assim, a regra da linha seguinte só vale aqui dentro.
- `warnings.filterwarnings("error", message=NO_FAST_RENDERER)`: um aviso não para o programa, só escreve uma linha. Esta regra transforma o aviso «no fast renderer available» num erro, para o `except` o apanhar.
- `return pygame.display.set_mode(WINDOW_SIZE, vsync=1), VSYNC_GUARD_FPS` pede a janela com **vsync** **(fora dos slides)**: o SDL espera que o ecrã acabe uma imagem antes de mostrar a seguinte (ADR 0059). Devolve também um limite de guarda de 500 FPS, que só trava um driver que aceita o vsync e não espera.
- `return pygame.display.set_mode(WINDOW_SIZE), MAX_FPS`: a janela sem vsync, com um limite de 120 FPS.
- Quando falha: num PC sem vsync, o SDL dá um `pygame.error`; sem placa gráfica (os testes), dá o aviso.

**O ciclo do jogo.** Em cada frame, três linhas chamam o SDL diretamente, e o `draw` usa-o por dentro, para desenhar nas superfícies. O resto é nosso:

**Problema:** em cada frame, o jogo tem de tratar os eventos, avançar e desenhar sem esperar por teclas; só três linhas chamam o SDL, e o resto é nosso.

```python
        while not flow.finished:
            deliver_events(pygame.event.get(), events, flow, renderer)  # never waits: the game moves without input
            now = time.perf_counter_ns()
            update_screen(flow, now - last)  # the match advances only on its own screen
            last = now
            flow.screen.draw(window)
            pygame.display.flip()  # Double Buffer (P4 p.23): the finished frame goes on screen at once
            clock.tick(frame_cap)
```

- `while not flow.finished:` repete o frame até o jogador sair do jogo.
- `pygame.event.get()` esvazia a fila de eventos do SDL (Event Queue, P4; P7 p.13).
- `now = time.perf_counter_ns()` lê o relógio em nanossegundos ([`bases.md`](bases.md#tempo-em-nanossegundos)); `now - last` diz ao game loop quanto tempo passou desde o frame anterior.
- `flow.screen.draw(window)` desenha o ecrã de agora no buffer de trás.
- `pygame.display.flip()` mostra o frame acabado (Double Buffer, P4 p.23): a imagem de trás passa para a frente.
- `clock.tick` mede o tempo e trava o ritmo dos frames (P7 p.6).
- O `update_screen` (o game loop em passo fixo, ADR 0009) e o `draw` (o scene graph, ADR 0035) são nossos.

**O som.** O SDL_mixer abre a placa de som no formato em que os nossos WAV estão gravados ([`mixer_audio.md`](codigo/party/core/mixer_audio.md)):

**Problema:** carregar os WAV sem os converter pede que a placa de som abra no formato deles; pede-se esse formato antes de o `pygame.init` abrir o mixer.

```python
def ask_for_mixer() -> None:
    """Ask for the mixer the files are written in, so loading them converts nothing. It must run
    before pygame.init, which opens the mixer; a sound device that gives another format gets each
    file converted to it as it loads."""
    pygame.mixer.pre_init(MIXER_RATE, MIXER_SIZE, MONO, MIXER_BUFFER)
```

- 22 050 amostras por segundo, de 16 bits, num canal (mono), em blocos de 512.
- A placa pode dar outro formato, por exemplo estéreo. Aí, o SDL_mixer converte cada ficheiro ao carregá-lo, uma vez, no arranque.

Fora da janela e do ciclo (`party/app.py`) e do som (`party/core/mixer_audio.py`), o pygame entra em mais dez ficheiros, só para desenhar, ler o teclado ou usar a fila de eventos:

- o desenho de cada minijogo (os três `renderer.py`) e o modo de debug do hóquei (`party/minigames/hockey/debug.py`, que desenha a grelha da broad phase);
- o HUD (`party/core/hud.py`) e a árvore da interface (`party/ui/node.py`);
- os ecrãs do fluxo (`party/screens.py`): as fontes, as superfícies dos menus e as teclas de cada menu;
- o teclado (`party/core/keyboard.py`);
- os eventos de jogo (`party/core/events.py`): o golo e o fim são eventos nossos, com um tipo que o `pygame.event.custom_type()` reserva, e o `pygame.event.post` mete-os na fila do SDL, ao lado das teclas (Observer e Event Queue, P4; P7 pp.16–17);
- o arranque (`party/__main__.py`): as teclas que o smoke test carrega e o driver `dummy` do SDL, que desenha sem janela.

As regras, a física, o game loop, a tabela do fluxo, a rede e a IA são Python puro e testam-se sem pygame.

### Porquê assim, e o que ficou de fora

- **A matéria é o interior de um engine.** A cadeira pede que expliquemos o game loop, os padrões, as máquinas de estados, a física, os eventos, a rede, o scene graph e a IA. Num engine como o Godot, quase tudo isto vem feito: a árvore de nós (p.5) e, **(fora dos slides)**, o ciclo, a física e a rede. Na defesa estaríamos a explicar o Godot, não o nosso código. O SDL é o caso de uso da p.14: input e eventos para um engine feito à medida. O nosso engine feito à medida é o `party/`.
- **O roteiro da cadeira.** Os projetos das aulas são em Python com PyGame, e o Unreal só entra no fim do semestre (P1 p.7).
- **O Cocos** (p.8) também é leve e feito para 2D, mas programa-se em C++, Lua, JavaScript ou TypeScript, e não na linguagem das aulas.
- **Física nossa, não Box2D** (p.10). A física é matéria (P6). **(fora dos slides)** Com o Box2D, o broad phase, o SAT, o GJK e a deteção contínua seriam dele. O nosso `p06_fisica.md` explica onde a nossa segue outro caminho (por exemplo, a restituição, ADR 0012).
- **pygame-ce e não pygame.** **(fora dos slides)** São duas bibliotecas com a mesma origem e quase a mesma API: o pygame-ce é um fork do pygame, feito pela comunidade, e o código diz `import pygame` nas duas. O pygame-ce está no `requirements.txt` desde o primeiro commit do projeto, a 30 set, e já era o do `.venv` das aulas. A 3 dez verificámos o que hoje o mantém: o `pip` não encontrou nenhuma versão já compilada do `pygame` para Python 3.14 no Windows («No matching distribution found», com `--only-binary=:all:`), e o pygame-ce tem. Sem ela, cada PC teria de compilar a biblioteca a partir do código em C.
- **O que custa.** Tudo o que um engine daria, escrevemo-lo e testámo-lo nós: 1258 testes na `main`, a 3 dez. **(fora dos slides)** O Python é mais lento do que o C++ dos engines, mas um tick custa menos de 1% do frame (ver Números). Onde o Python pesa é na IA da petanca, que pensa durante segundos; por isso a procura avança um passo por tick, para o jogo não parar (ADR 0050). Não temos programação visual (Visual Scripting, pp.3–5) nem exportação para consolas (pp.3–5), que o Unity, o Unreal e o Godot dão, e **(fora dos slides)** não temos editor de cenas.
- **Multiplataforma** (p.14 e P2 p.11). O SDL corre em Windows, macOS e Linux, e o README diz como instalar nos três. Testámos no Windows 11 do PC 1; o sistema do PC 2 ainda não ficou registado.

### Números

- Versões, a 3 dez: Python 3.14.7, pygame-ce 2.5.8, SDL 2.32.10 (o exemplo acima, no PC 1).
- Um tick, a 3 dez no PC 1, com o game loop, os controladores e a simulação: 139,6 a 143,2 µs no hóquei (0,84 a 0,86% do frame a 60 FPS), 93,1 a 96,0 µs na Pinta, 46,5 a 48,5 µs na petanca. A tabela do README tem o resto.
- Com o vsync do SDL, num ecrã de 240 Hz: 240 FPS, com 2,6 a 5,4 ms entre frames, contra 118 a 119 FPS sem ele e com o limite de 120 (ADR 0059).
- Numa placa estéreo, o arranque do áudio fica em 0,4 ms, contra 0,5 ms em mono (PC 1, `measure_sounds`). Quem converte cada WAV para os dois canais é o SDL_mixer, ao carregá-lo; a memória passa de 114 para 227 KiB ([números](multimedia.md#números)).

### O que dizer na defesa

- «Usámos o pygame-ce, que embrulha o SDL, uma biblioteca de base da P11 p.10 e p.14. O SDL dá-nos a janela, o vsync, a fila de eventos, o desenho 2D e o som; o motor do jogo é nosso.»
- «Não usámos um engine como o Godot ou o Unity porque traziam feito o que a cadeira nos pede para fazer: o game loop, a física, a árvore de nós e a rede. Assim, cada tópico da matéria está no nosso código.»
- «Usamos o pygame-ce desde o início do projeto, um fork do pygame com a mesma API: o código diz `import pygame`. Hoje é também o único dos dois com versão compilada para Python 3.14 no Windows.»

### Perguntas que o júri pode fazer

1. **O pygame é um engine?** Não. É uma biblioteca sobre o SDL: janela, eventos, desenho 2D, som. O nosso motor é o `party/`, feito sobre ela: o game loop, a física, a máquina de estados do fluxo, os eventos de jogo, a rede, a árvore da interface e a IA.
2. **A P1 p.3 pede «Saber usar um motor de jogos para desenvolver um jogo de pequena complexidade em 2D». Cumprem?** Sim. A P1 p.7 liga esse jogo ao PyGame («Desenvolvimento de um pequeno jogo em Python (PyGame)»), e o engine comercial só vem depois, com o Unreal. O nosso motor de jogos é o `party/`, sobre o pygame: os três minijogos usam o mesmo game loop, a mesma física, o mesmo fluxo e a mesma rede.
3. **Porquê não o Godot, se é leve e bom em 2D?** Porque o Godot traz o game loop, a física, a árvore de nós e a rede feitos. A matéria pede que os expliquemos, e explicar o código do Godot não é o mesmo que tê-los feito. Para um jogo comercial, com exportação para várias plataformas e editor, escolhíamos um engine.
4. **Que partes do SDL usam?** Três dos quatro tipos da p.10: os gráficos (a janela com vsync, o desenho em superfícies e o texto), o input (a fila de eventos, onde também pomos os nossos eventos de jogo) e o som (o mixer). A física é nossa; a do pygame (`colliderect`) não a usamos.
5. **Usam DirectX, OpenGL ou Vulkan?** Diretamente, não. Desenhamos em superfícies do pygame, e o SDL põe a imagem no ecrã. O aviso «no fast renderer available» mostra quando o SDL desenha sem placa gráfica, como nos testes (ADR 0059).
6. **Porquê pygame-ce?** Está no projeto desde o primeiro commit, a 30 set, como já estava no `.venv` das aulas, e tem a mesma API do pygame. A 3 dez verificámos que é também o único dos dois com versão compilada para Python 3.14 no Windows: o pygame teria de se compilar em cada PC.
7. **O jogo corre em Linux ou macOS?** O SDL corre lá, e o README diz como instalar. Jogámos e medimos no Windows 11 do PC 1; em Linux e macOS, não o sabemos dizer.

## Tópicos da P11 que não estão no código

- As APIs gráficas (DirectX, OpenGL, Vulkan, pp.11–13): o SDL esconde-as.
- Os engines comerciais e internos (Frostbite, RAGE, Decima, pp.7 e 9): só como comparação.
