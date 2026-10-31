# ADR 0009: game loop em passo fixo com interpolação, eventos com tipo e comando neutro

Data: 2026-10-31. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR. Emenda o ADR 0008 no tipo dos eventos e do controlador.

Contexto: o M1 pede o game loop com Game Loop, Update Method e Double Buffer (P4 pp.23–26). A simulação corre a 60 ticks por segundo, mas os ecrãs dos portáteis podem ir a 120 ou 144 Hz. No M2, o PC que não é anfitrião recebe estados a 30 por segundo e tem de os desenhar suavemente. Num alt-tab o jogador larga as teclas fora do jogo, e a janela pode ficar parada vários segundos (arrastada, num breakpoint, num engasgo do PC).

Opções do loop: (a) passo fixo com acumulador, a desenhar o último `State`; (b) o mesmo, a desenhar a interpolação entre o `State` anterior e o atual; (c) um tick por frame, preso aos 60 FPS.

Decisão: (b). O acumulador (fora dos slides) junta o tempo real e corre ticks de 1/60 s (16 666 666 ns, arredondado ao ns); o resto, dividido pelo dt, é o `alpha` com que o desenho mistura os dois últimos estados. O par anterior/atual é o Double Buffer: a simulação escreve o próximo e troca-se a referência. O tempo de um frame tem limite (0,25 s), para uma janela parada não disparar centenas de ticks seguidos e para um PC que não chegue aos 60 ticks abrandar em vez de congelar (a espiral da morte). O loop entrega os estados de todos os ticks do frame, para nenhum evento se perder (juntá-los com `|` no loop exigiria um parâmetro de tipo limitado por outro, que as regras de tipos do Python e o pyright não aceitam). A (a) dá solavancos fora dos 60 Hz e a interpolação entrava à mesma no M2; a (c) abranda o jogo quando o PC não chega aos 60 FPS.

Eventos e controlador: `State[E: IntFlag]` e `Controller[S: State]`, para `HockeyEvent.GOAL in state.events` e a IA do hóquei terem o tipo verificado (a alternativa era `int` e conversões à mão em cada leitor).

Intenção neutra: um comando `Neutral`, emitido pelo controlador local na pausa e na perda de foco. Por ser comando, no M2 viaja pela rede e o anfitrião neutraliza o taco do convidado que fez alt-tab. Ficaram de lado o loop repor as intenções (só conhece o foco local) e a simulação tratar a pausa (mistura o fluxo do jogo com as regras). A pausa congela a simulação e zera o acumulador no regresso; passa para o DFA do fluxo do jogo quando ele existir.

Consequências: os objetos criados por tick medem-se com `tracemalloc` e o tempo com `cProfile`; só se otimiza se passar do orçamento, e os números vão para o README. A pausa em rede fica para o M2.
