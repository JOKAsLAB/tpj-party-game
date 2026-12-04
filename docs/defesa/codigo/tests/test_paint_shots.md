# `tests/test_paint_shots.py`

**Em resumo:** confirma que o ficheiro dos tipos de disparo dá os três tipos pela ordem certa, com o tempo de voo e as direções das gotas calculados, que um erro no ficheiro é apanhado ao ler, e que um clone é uma cópia do protótipo para um jogador, sem mexer no protótipo.

Os testes dos protótipos de disparo (`party/minigames/paint/shots.py`, [explicação](../party/minigames/paint/shots.md)). Comando: `python -m unittest tests.test_paint_shots`, na raiz e com o `.venv` ativo. São 7 testes. Foram escritos logo a seguir ao `shots.py`, e não antes: passaram à primeira.

## O código, bloco a bloco

### `_data`: o ficheiro, para estragar

**Problema:** para provar que cada erro no ficheiro dos disparos é apanhado ao ler, cada teste tem de o poder estragar à sua maneira sem mexer no ficheiro verdadeiro.

```python
def _data() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SHOTS_FILE.read_text(encoding="utf-8"))
    return data
```

- Lê o `shots.json` verdadeiro como um dicionário, que cada teste pode estragar à vontade sem tocar no ficheiro.

### `LoadShotsTest`

- **Os três tipos:** normal, rápido e largo, com os números 0, 1 e 2, e nenhum protótipo tem dono (`NO_SEAT`).
- **Calculado ao ler:** o tempo de voo de cada tipo é o da balística, e cada direção das gotas tem comprimento 1. O rápido voa menos, o largo tem uma mancha maior e mais gotas.
- **Os lugares do estado chegam:** cada tipo voa menos do que 4 intervalos entre disparos, por isso um jogador nunca tem mais de 4 bolas no ar, qualquer que seja o tipo.
- **Os erros no ficheiro:** quatro maneiras de o estragar (um raio em falta, uma velocidade 0, um tipo só, nenhum sítio), e todas dão `ValueError` ao ler. Cada uma é uma função pequena, para o `subTest` dizer qual falhou.
- **Um sítio fora da arena:** quatro sítios, cada um 1 para lá de uma borda (x = −1, y = −1, x = 801, y = 601), dão `ValueError` no `check_spots`; os cantos de dentro, (0, 0) e (800, 600), passam. O canto (800, 600) também apanha a largura trocada com a altura, porque 800 não cabe em 600. Escrito antes do `check_spots`, falhava: o método ainda não existia, e um sítio negativo só rebentava no `pack` do estado.

### `CloneTest`

- **O clone é do jogador:** é outro objeto, tem o lugar de quem atira, e tem os mesmos números do protótipo.
- **Copia sem calcular:** as direções do clone são o mesmo tuplo do protótipo (`assertIs`): o clone não as calculou outra vez.
- **O protótipo fica como estava:** dois clones, de dois lugares, e o protótipo continua sem dono.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| Prototype | P4 pp.15–17 | o `clone`: outro objeto, os mesmos valores, o protótipo intacto |
| Type Object: os tipos como dados | P4 pp.30–31 | o ficheiro lido e verificado |

## O que dizer na defesa

- "Os testes provam o que o Prototype promete: o clone é outro objeto com os valores do modelo, não recalcula nada, e mudar o clone não muda o modelo."

## Perguntas que o docente pode fazer

1. **Porque testam com `assertIs` as direções?** Para provar que o clone é uma cópia e não uma construção nova: se o `clone` recalculasse, o tuplo seria outro objeto.
2. **Porque testam o tempo de voo contra os lugares do estado?** Porque o estado tem 4 lugares de bolas por jogador. Se alguém pusesse no ficheiro um tipo que voa mais de 1 s, este teste falhava antes de o estado rebentar a meio do jogo.
