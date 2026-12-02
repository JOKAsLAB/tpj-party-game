# `tests/test_petanque_renderer.py`

**Em resumo:** desenha estados da petanca numa superfície sem janela e lê a cor de píxeis escolhidos: o campo, o círculo, as pedras, o bolim, a sombra das bolas no ar, o ponto nas bolas do lugar 1, as bolas que faltam, a mira, o anel de onde cai, a interpolação e o anel dos pontos.

Os testes do desenho da petanca (`party/minigames/petanque/renderer.py`, [explicação](../party/minigames/petanque/renderer.md)). Comando: `python -m unittest tests.test_petanque_renderer`, na raiz e com o `.venv` ativo. São 15 testes.

## O código, bloco a bloco

### Ajudas

**Problema:** um teste de desenho precisa de um estado de partida, de um frame e de ler a cor de um ponto.

```python
def _frame(renderer: PetanqueRenderer, state: PetanqueState, previous: PetanqueState | None = None) -> pygame.Surface:
    surface = pygame.Surface((WIDTH, HEIGHT))
    renderer.draw(surface, state if previous is None else previous, state, HALFWAY)
    return surface
```

- Desenha numa `Surface` em memória, a meio caminho entre dois estados (`alpha` 0,5). Sem janela, corre em qualquer PC.
- `_rolling` e `_round_over` fazem estados na fase MOVING e ROUND_OVER, com bolas e bolim à escolha. `_spare` diz onde fica cada bola por lançar.

### Os testes

**Problema:** cada coisa desenhada prova-se com a cor de um píxel que só ela pinta.

```python
        self.assertEqual(_colour(frame, x, y), SHADOW_COLOUR)
        self.assertEqual(_colour(frame, x, y - z * BALL_LIFT), PLAYER_COLOURS[0])
```

- **Campo, círculo e bolim:** a cor da terra num sítio vazio, a do círculo no contorno, a do bolim no seu centro. O bolim fora não se desenha.
- **Pedras:** o centro de cada pedra do `stones.json` tem a cor da pedra; um desenho sem pedras (`stones=()`) tem lá a terra. Prova que o desenho usa as pedras que recebe.
- **Sombra:** uma bola a 60 de altura tem a sombra no chão e a bola 30 px acima.
- **O ponto:** a bola do lugar 1 tem o centro escuro e a borda azul; a do lugar 0 é lisa.
- **Bolas que faltam:** com (3, 1), três vermelhas à esquerda, uma com ponto à direita e terra no 2.º lugar da direita.
- **Bola na mão:** com cada lugar a apontar, o centro do círculo tem a bola dele (com o ponto no lugar 1) e a sua fila perde a última bola; a do outro fica. Na MOVING, o círculo está vazio. O teste das bolas que faltam usa a MOVING, para a bola na mão não se misturar com a fila.
- **Mira:** a linha tem a cor de quem lança, para os dois lugares.
- **Anel de onde cai:** com meia carga, o anel está no `landing_point`; sem carga, não está.
- **Interpolação:** a meio de dois ticks de MOVING, a bola e o bolim aparecem a meio caminho, e não onde o tick atual os tem. Logo depois de um lançamento, a bola nova aparece onde o tick atual a tem. Numa ronda nova, o bolim aparece logo no sítio novo, e não a meio caminho do sítio onde a ronda anterior o deixou.
- **Anel dos pontos:** passa pela melhor bola de quem perdeu (a 80), e não pela pior (a 150). Não há anel com o bolim fora, num empate, nem com quem perdeu sem bolas.
- **Debug:** com o F3 ligado, o frame muda (o anel de onde cai aparece sempre).

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Double Buffer e interpolação | P4 p.23 | a bola a meio entre dois ticks |
| Balística | ficha da UC | a sombra e a bola acima dela |

## O que dizer na defesa

- "O desenho testa-se a ler píxeis: cada coisa tem um píxel que só ela pinta. Assim, o teste prova que a sombra, a mira e o anel dos pontos estão onde as regras dizem."

## Perguntas que o docente pode fazer

1. **Como se testa um desenho sem ver o ecrã?** Desenha-se numa superfície em memória e compara-se a cor de píxeis escolhidos com a cor esperada.
2. **O que é que estes testes não apanham?** Se o jogo se percebe bem a jogar: cores, tamanhos e legibilidade sentem-se a jogar, não se testam.
