# Roadmap

Marcos, datas e tarefas, em duas frentes que avançam em paralelo (ADR 0011). Muda-se por PR, como o resto.

Entrega a 21 dez 2026. Dezembro tem entregas de outras cadeiras, por isso o código fecha a 11 dez e o resto é acabamento. Cada tarefa marcada aqui tem a explicação em `docs/defesa/`.

## Frentes

- **Frente A, Joaquim Martins:** motor (`party/app.py`, `party/core/`), rede e Pinta a arena.
- **Frente B, @AntoniovonHafe:** física (`party/physics/`), hóquei (`party/minigames/hockey/`) e petanca.

Regras para trabalhar sem esperar pelo outro:

- **Contratos:** `core/commands.py`, `core/state.py`, a API de `physics/body.py` e `physics/world.py` (ADR 0008) e a classe `Minigame`, em `core/minigame.py` (ADR 0021). Mudar um contrato é um PR pequeno só com essa mudança, lido pelos dois e integrado antes do resto.
- Cada um mexe só nos ficheiros da sua frente. Se precisar de mexer nos do outro, avisa e faz um PR à parte.
- Quem começa uma tarefa marca-a com `[~]` e o nome do ramo, no próprio ramo.
- `git pull` da `main` antes de cada ramo. Nada entra direto na `main`: PR lido pelo outro.
- Cada um escreve em `docs/defesa/` a explicação do seu código; o outro lê-a no PR. Na defesa, os dois explicam tudo.
- Dependências entre frentes, todas resolvidas até ao fim do M2: a Pinta precisa do voo em arco (B) e a petanca da camada TCP (A).

## Marcos

- **M0 Arranque, até 11 out:** os dois PCs descobrem-se por multicast e trocam mensagens por TCP e UDP.
- **M1 Motor e hóquei contra a IA, até 15 nov:** escolhe-se o hóquei no menu, joga-se contra a IA até ao fim, com revanche e modo de debug, e os testes passam.
- **M2 Hóquei em rede, até 22 nov:** joga-se o hóquei entre os dois PCs sem escrever IPs.
- **M3 Pinta a arena e petanca, até 11 dez:** os três minijogos escolhem-se no menu e jogam-se em rede e contra a IA, com revanche.
- **M4 Acabamento, até 18 dez:** todas as ações têm resposta no ecrã e som, o README está completo e `docs/defesa/` cobre todos os tópicos.

## Feito

- [X] Repositório, regras comuns (`CLAUDE.md`) e este roadmap
- [X] Protótipo descartável de TCP, UDP e multicast entre os dois PCs
- [X] Escolher a rede: Wi-Fi da UA, hotspot ou cabo (ADR 0007: hotspot de um telemóvel)
- [X] Interfaces: comandos, API da física e formato do estado (ADR 0008)
- [X] Game loop em passo fixo, Update Method e Double Buffer (P4) (ADR 0009)
- [X] Controladores com Command: teclado e IA dão os mesmos comandos (P4) (ADR 0010; o da rede está na frente A, M2)

## Os dois

- [ ] M0: nos dois PCs, repo clonado, `.venv` criado, testes e smoke test a passar e o `CLAUDE.md` visível no `/context` do Claude Code
- [ ] M4: README final: arquitetura, subsistemas, porquê PyGame e SDL, limitações do hardware, medições, créditos
- [ ] M4: revisão de `docs/defesa/` inteira, para os dois saberem explicar tudo

## Frente A: motor, rede e Pinta a arena

M1:

- [X] `Minigame` com Subclass Sandbox (P4), com o marcador e o fim da partida no estado. Primeiro, porque é contrato: o PR adapta o hóquei e é lido pelos dois (ADR 0021)
- [X] Hóquei: balizas, golos e fim da partida, a 5 golos (`design.md`), com o `_award_point` da base. Faz a frente A, num PR à parte, que o outro lê (ADR 0022)
- [X] Fluxo do jogo como DFA, com o padrão State: menu, escolha do minijogo e do modo, pausa, fim com revanche ou sair (P4, P5) (ADR 0024)

M2 (os eventos, os serviços e a UI vêm do M1, para o hóquei contra a IA fechar a tempo):

- [ ] Eventos: Observer, Event Queue e eventos PyGame (P4, P7)
- [ ] Serviços por Service Locator, com `NullAudio` para os testes (P4, P9)
- [ ] UI como scene graph (P9)
- [ ] Confirmar a autoridade no anfitrião (ADR)
- [ ] Salas anunciadas por multicast, com o minijogo escolhido (P8)
- [ ] Lobby e revanche em TCP; a revanche espera pelo sim dos dois (P8)
- [ ] Estado em UDP, com mensagens binárias em `struct` (P8)
- [ ] Controlador da rede: os comandos do outro PC chegam ao anfitrião como os do teclado (P4, P8)

M3:

- [ ] Broad phase com grelha e AABB, medida antes e depois (P6)
- [ ] Jogador da Pinta feito de componentes (P4 pp.32–33, P9) (ADR 0021)
- [ ] Gotas em ECS com arrays, comparadas com sprites (P9)
- [ ] Flyweight na grelha do chão e Prototype nos disparos (P4)
- [ ] Arena gerada por semente (PCG) e IA com A* (P10)
- [ ] Rede: só as casas que mudaram, em pacotes abaixo do MTU (P8)
- [ ] Menu: códigos de teclas com NDFA (P5)

M4:

- [ ] Som do menu, da interface e da Pinta: um efeito por ação
- [ ] Extra: imagens do menu, da interface e da Pinta em PNG gerados por script

## Frente B: física, hóquei e petanca

M1:

- [ ] Corpos circulares, atrito e impulsos (P6)
- [ ] Narrow phase e SAT (P6)
- [ ] Peça em L: convex hull e decomposição (P6)
- [ ] Deteção contínua com time of impact (P6)
- [ ] Modo de debug: hitboxes e normais
- [ ] Hóquei: obstáculos e power-ups em JSON (Type Object) e power-ups em bytecode (P4)
- [ ] Hóquei: IA com FSM (Defender, Atacar, Recuperar); Moore e Mealy (P5, P10)
- [X] Hóquei: tacos redondos, como no hóquei de mesa, que já não rodam com Q e E

M2 (o que sobrar do M1 acaba aqui):

- [ ] Voo em arco com gravidade e sombra, no módulo da física (ficha). Antes do M3, porque a Pinta precisa dele

M3:

- [ ] GJK contra as pedras, comparado com o SAT (P6)
- [ ] MINIMAX nos níveis fácil e médio e MCTS no difícil, comparados em jogos IA contra IA (P10)
- [ ] Rede neuronal que dá a direção e a força (P10)
- [ ] Desfazer o último lançamento contra a IA (P4)
- [ ] Turnos por TCP, com a camada da frente A (P8)

M4:

- [ ] Som do hóquei e da petanca: um efeito por ação
- [ ] Extra: imagens do hóquei e da petanca em PNG gerados por script

Entrega: 21 dez 2026.

## Defesa

Data por definir. Antes dela, simula-se a apresentação e as perguntas a partir de `docs/defesa/`, com cada um a explicar a frente do outro.

## Se o tempo apertar

Corta-se por esta ordem:

1. Imagens em PNG: fica o desenho por código, a partir das formas da física.
2. Rede neuronal da petanca: a procura passa a escolher a direção e a força.
3. Códigos no menu: o NDFA passa para o README.
4. Power-ups em bytecode.
5. Último recurso: o minijogo que não jogar a 11 dez sai do menu, e os outros dois entregam-se.
