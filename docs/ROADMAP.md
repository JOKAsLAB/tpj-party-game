# Roadmap

Marcos, datas e tarefas, divididos por trabalho. Rascunho de 2026-09-30; muda-se por PR, como o resto.

Entrega a 21 dez 2026. Dezembro tem entregas de outras cadeiras, por isso o código fecha a 11 dez e o resto é acabamento. Cada tarefa marcada aqui tem a explicação em `docs/defesa/`.

## M0 Arranque, até 11 out

Pronto quando os dois PCs se descobrem por multicast e trocam mensagens por TCP e UDP.

- [X] Repositório, regras comuns (`CLAUDE.md`) e este roadmap
- [ ] Nos dois PCs: repo clonado, `.venv` criado e o `CLAUDE.md` visível no `/context` do Claude Code
- [X] Protótipo descartável de TCP, UDP e multicast entre os dois PCs
- [X] Escolher a rede: Wi-Fi da UA, hotspot ou cabo (ADR 0007: hotspot de um telemóvel)

## M1 Motor e hóquei contra a IA, até 15 nov

Pronto quando se escolhe o hóquei no menu, se joga contra a IA até ao fim, com revanche e modo de debug, e os testes passam.

Primeiro:

- [X] Interfaces: comandos, API da física e formato do estado (ADR 0008)

Motor:

- [X] Game loop em passo fixo, Update Method e Double Buffer (P4) (ADR 0009)
- [ ] Fluxo do jogo como DFA, com o padrão State: menu, escolha do minijogo e do modo, fim com revanche ou sair (P4, P5)
- [X] Controladores com Command: teclado e IA dão os mesmos comandos (P4) (ADR 0010; o da rede está no M2)
- [ ] `Minigame` com Subclass Sandbox e entidades com componentes (P4, P9)
- [ ] Eventos: Observer, Event Queue e eventos PyGame (P4, P7)
- [ ] Serviços por Service Locator, com `NullAudio` para os testes (P4, P9)
- [ ] UI como scene graph (P9)

Física e colisões:

- [ ] Corpos circulares, atrito e impulsos (P6)
- [ ] Narrow phase e SAT (P6)
- [ ] Peça em L: convex hull e decomposição (P6)
- [ ] Deteção contínua com time of impact (P6)
- [ ] Modo de debug: hitboxes e normais

Hóquei:

- [ ] Obstáculos e power-ups em JSON (Type Object) e power-ups em bytecode (P4)
- [ ] IA com FSM (Defender, Atacar, Recuperar); Moore e Mealy (P5, P10)

## M2 Hóquei em rede, até 22 nov

Pronto quando se joga o hóquei entre os dois PCs sem escrever IPs.

- [ ] Confirmar a autoridade no anfitrião (ADR)
- [ ] Salas anunciadas por multicast, com o minijogo escolhido (P8)
- [ ] Lobby e revanche em TCP; a revanche espera pelo sim dos dois (P8)
- [ ] Estado em UDP, com mensagens binárias em `struct` (P8)
- [ ] Controlador da rede: os comandos do outro PC chegam ao anfitrião como os do teclado (P4, P8)

## M3 Pinta a arena e petanca, até 11 dez

Pronto quando os três minijogos se escolhem no menu e se jogam em rede e contra a IA, com revanche.

Primeiro, porque a Pinta e a petanca precisam dele:

- [ ] Voo em arco com gravidade e sombra, no módulo da física (ficha)

Pinta a arena:

- [ ] Broad phase com grelha e AABB, medida antes e depois (P6)
- [ ] Gotas em ECS com arrays, comparadas com sprites (P9)
- [ ] Flyweight na grelha do chão e Prototype nos disparos (P4)
- [ ] Arena gerada por semente (PCG) e IA com A* (P10)
- [ ] Rede: só as casas que mudaram, em pacotes abaixo do MTU (P8)

Petanca:

- [ ] GJK contra as pedras, comparado com o SAT (P6)
- [ ] MINIMAX nos níveis fácil e médio e MCTS no difícil, comparados em jogos IA contra IA (P10)
- [ ] Rede neuronal que dá a direção e a força (P10)
- [ ] Desfazer o último lançamento contra a IA (P4)
- [ ] Turnos por TCP (P8)

Menu:

- [ ] Códigos de teclas com NDFA (P5)

## M4 Acabamento, até 18 dez

Pronto quando todas as ações têm imagem e som, o README está completo e `docs/defesa/` cobre todos os tópicos.

- [ ] Imagens, sprite sheets feitas por script e game feel
- [ ] Som: um efeito por ação
- [ ] README final: arquitetura, subsistemas, porquê PyGame e SDL, limitações do hardware, medições, créditos
- [ ] Revisão de `docs/defesa/` inteira, para os dois saberem explicar tudo

Entrega: 21 dez 2026.

## Defesa

Data por definir. Antes dela, simula-se a apresentação e as perguntas a partir de `docs/defesa/`.

## Se o tempo apertar

Corta-se por esta ordem:

1. Rede neuronal da petanca: a procura passa a escolher a direção e a força.
2. Códigos no menu: o NDFA passa para o README.
3. Power-ups em bytecode.
