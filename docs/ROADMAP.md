# Roadmap

Marcos, datas, regras de trabalho e o que se corta se o tempo apertar. As tarefas são as issues do GitHub, uma por tarefa, em milestones com os nomes dos marcos (ADR 0023). Muda-se por PR, como o resto.

Entrega a 21 dez 2026. Dezembro tem entregas de outras cadeiras, por isso o código fecha a 11 dez e o resto é acabamento. Cada tarefa feita tem a explicação em `docs/defesa/`.

## Como se trabalha

Ninguém é dono de nada. Regras para trabalhar sem esperar pelo outro:

- **Issues:** dentro de um milestone, a ordem é a prioridade. Pega-se na primeira issue livre cujas dependências («Depende de») já estão na `main`, e quem pega põe-se como responsável antes de criar o ramo. O PR diz `Closes #N`.
- **Contratos:** `core/commands.py`, `core/state.py`, a API de `physics/body.py` e `physics/world.py` (ADR 0008) e a classe `Minigame`, em `core/minigame.py` (ADR 0021). Mudar um contrato é um PR pequeno só com essa mudança, lido pelos dois e integrado antes do resto.
- `git pull` da `main` antes de cada ramo. Nada entra direto na `main`: PR lido pelo outro.
- Quem escreve o código escreve, no mesmo PR, a explicação dele em `docs/defesa/`; o outro lê-a no PR. Na defesa, os dois explicam tudo.
- Duas dependências entre minijogos fecham no M2: a Pinta precisa do voo em arco e a petanca da camada TCP.

## Marcos

- **M0 Arranque, até 11 out:** os dois PCs descobrem-se por multicast e trocam mensagens por TCP e UDP. Feito, com o protótipo de `prototypes/network/`.
- **M1 Motor e hóquei contra a IA, até 15 nov:** escolhe-se o hóquei no menu, joga-se contra a IA até ao fim, com revanche e modo de debug, e os testes passam. Fechado a 14 nov.
- **M2 Hóquei em rede, até 22 nov:** joga-se o hóquei entre os dois PCs sem escrever IPs.
- **M3 Pinta a arena e petanca, até 11 dez:** os três minijogos escolhem-se no menu e jogam-se em rede e contra a IA, com revanche.
- **M4 Acabamento, até 18 dez:** todas as ações têm resposta no ecrã e som, o README está completo e `docs/defesa/` cobre todos os tópicos.

## Defesa

Data por definir. As explicações que faltam em `docs/defesa/`, a revisão e a simulação são as issues do milestone Defesa. Antes dela, simula-se a apresentação e as perguntas a partir de `docs/defesa/`, com cada um a explicar sobretudo o que o outro escreveu.

## Se o tempo apertar

Corta-se por esta ordem:

1. Imagens em PNG: fica o desenho por código, a partir das formas da física.
2. Rede neuronal da petanca: a procura passa a escolher a direção e a força.
3. Códigos no menu: o NDFA passa para o README.
4. Power-ups em bytecode.
5. Último recurso: o minijogo que não jogar a 11 dez sai do menu, e os outros dois entregam-se.
