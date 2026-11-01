# ADR 0010: teclado com fila de teclas e eixos só quando mudam; IA que guarda a baliza

Data: 2026-11-01. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: o M1 pede que o teclado, a IA e a rede deem os mesmos comandos (Command, P4 pp.3–7). As teclas chegam a cada frame, e os comandos aplicam-se a cada tick: a 120 FPS, metade dos frames não corre nenhum tick, e um frame lento corre vários. O disco só se mexe quando entrar a física, por isso uma IA com FSM (Defender, Atacar, Recuperar) ainda não se pode testar nem sentir.

Opções do teclado: (a) a `app.py` passa ao controlador cada tecla premida e largada; ele guarda as teclas premidas e uma fila de comandos à espera do próximo tick, e as teclas de cada ação vêm de um `KeyBindings` em dados; (b) o controlador lê `pygame.key.get_pressed()` em cada `poll` e compara com o tick anterior.

Decisão: (a). Premir e largar o espaço no mesmo frame dá um `Charge` e um `Release` no mesmo tick, pela ordem em que chegaram; com a (b), perdia-se. O `Move` e o `Aim` só saem quando mudam, porque a intenção guarda os últimos. Na rede, isso só serve num canal fiável: em UDP, um `Move` perdido deixava o taco a andar até à mudança seguinte, e o M2 decide como mandar os eixos. Duas teclas opostas anulam-se. Na perda de foco, o `let_go` esquece as teclas e põe na fila um `Neutral` (ADR 0009). A (b) prendia o controlador ao estado global do pygame, que os testes teriam de imitar, e esse estado não está definido depois de um alt-tab.

IA: por agora só guarda a baliza. Fica no sítio onde o taco começa, à altura do disco, e trava antes do alvo com um controlador proporcional (fora dos slides). A FSM cresce a partir daqui quando a física entrar. Fazê-la já ficou de lado, porque nada nela se podia ver a funcionar.

Consequências: o Esc (`QUIT_KEY`) fica reservado à `app.py`, que sai antes de o passar ao teclado, e o `KeyBindings` recusa-o. Os eixos são o que está premido quando o tick corre: um toque no W, A, S ou D mais curto do que um tick não mexe o taco (o espaço passa pela fila e não se perde). O teclado lembra-se dos eixos que mandou, por isso uma revanche com o mesmo teclado (ADR 0005) tem de o pôr a zero; fica para o fluxo do jogo (DFA). Medido: o tick passou de 4,0 para 4,4 µs e a memória temporária ficou nos 648 bytes. Os dois controladores reutilizam a lista que devolvem, como o `PhysicsWorld.step`. Se o sistema mandar os `KEYUP` de um alt-tab num frame anterior ao da perda de foco, um carregamento ainda dispara: está por verificar.
