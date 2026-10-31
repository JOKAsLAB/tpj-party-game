# ADR 0008: o minijogo é uma simulação pura e só o estado imutável se lê de fora

Data: 2026-10-31. Quem decidiu: Joaquim Martins, por confirmar pelo grupo no PR.

Contexto: o M1 começa pelas interfaces: comandos, API da física e formato do estado. Em rede, o anfitrião simula e o outro PC só recebe o estado, sem física. O teclado, a IA e a rede têm de dar os mesmos comandos (Command, P4).

Opções: (a) o minijogo recebe comandos, avança um tick e publica um `State` congelado, que o desenho, a IA e a rede leem; (b) o desenho e a rede leem as entidades do minijogo diretamente; (c) ECS em todas as entidades.

Decisão: (a). Há um só caminho de desenho, com ou sem rede: o outro PC desenha o `State` que recebe, como o anfitrião desenha o seu. A (b) obrigava a um segundo desenho no PC que não tem entidades e prendia a rede aos campos internos de cada minijogo (content coupling, P3 p.9). A (c) compensa com milhares de entidades iguais; o hóquei tem uns dez corpos, e o ECS fica só para as gotas da Pinta (P9).

Consequências: as regras, a física e a IA testam-se sem pygame. A IA lê o mesmo `State` que o jogador vê, por isso não sabe mais do que ele. Os comandos são dataclasses congeladas com o número do tick, que escrevem a intenção do jogador; os eixos vão em [-1, 1] e as velocidades ficam no minijogo, num só sítio para afinar. O estado vai em binário (`struct`, `float32`), com tamanho fixo por minijogo. Os eventos do tick (golo, choque) vão num campo de bits, para o outro PC tocar o som (Mealy, P5). Como a simulação corre a 60 ticks por segundo e o estado vai a 30, o anfitrião junta com `|` os eventos desde o último estado enviado; se um pacote se perder, perde-se esse som, e o golo tira-se também da mudança do marcador, que vem em todos os estados. Cada tick cria um `State` novo: com dez corpos é barato, e na Pinta mede-se. O tick nos comandos deixa o M2 descartar repetidos e, se entrar, prever o taco do jogador que não é anfitrião, corrigido a cada estado que chega. Limitação conhecida: o tamanho fixo serve o hóquei e a petanca, mas não a Pinta, que manda só as casas que mudaram; o corpo do estado passa a tamanho variável no M3.
