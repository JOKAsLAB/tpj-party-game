# `tests/test_codes.py`

**Em resumo:** testa a máquina que reconhece os códigos secretos do menu, sem janela e sem pygame. Verifica a tabela (que uma letra partilhada leva a vários estados ao mesmo tempo) e a simulação: que cada código se reconhece na última letra, que uma letra errada só mata as hipóteses que contradiz, e que um código pode começar logo na letra que estragou outro. São 19 testes.

O código testado explica-se em [`codigo/party/core/codes.md`](../party/core/codes.md); a matéria, o NDFA da P5 pp.11–13, em [`p05_fsm.md`](../../p05_fsm.md).

## O código, bloco a bloco

### Os códigos e o auxiliar

**Problema:** os testes precisam de códigos com prefixos comuns, e de uma maneira curta de escrever uma palavra inteira e ver o que se reconheceu.

```python
CODES: tuple[str, ...] = ("coral", "cobre", "ciano")  # all start with C, and two with CO


def _type(recogniser: CodeRecogniser, symbols: Iterable[str]) -> list[str]:
    """Every code recognised while `symbols` are read, in order."""
    return [code for symbol in symbols for code in recogniser.read(symbol)]
```

- São os três códigos do jogo: os três começam por C, e dois por CO. É com prefixos comuns que o não determinismo aparece.
- `_type` lê os símbolos um a um e junta numa lista todos os códigos reconhecidos pelo caminho. Uma palavra é um texto, e percorrer um texto dá as letras uma a uma, por isso `_type(codes, "coral")` escreve as cinco letras.
- A compreensão com dois `for` lê-se como dois ciclos encaixados: para cada símbolo, para cada código que esse símbolo completou.

### A tabela

**Problema:** confirmar que a tabela δ é a de um NDFA, com conjuntos nas células (P5 p.12).

```python
    def test_a_shared_first_letter_has_several_next_states(self) -> None:
        self.assertEqual(
            self.table[(START, "c")],
            {START, CodeState("coral", 1), CodeState("cobre", 1), CodeState("ciano", 1)},
        )
```

- O teste central: a célula (q₀, «c») tem quatro estados. É o «vários próximos estados para o mesmo par» da P5 p.11.
- Um `frozenset` compara-se com `==` a um `set` com os mesmos valores, por isso o lado direito pode ser um conjunto normal.

**Problema:** provar as duas regras da tabela: q₀ volta a si em todos os símbolos, e dentro de um ramo só a letra seguinte avança.

```python
    def test_the_start_goes_back_to_itself_on_every_symbol(self) -> None:
        for symbol in ALPHABET:
            with self.subTest(symbol=symbol):
                self.assertIn(START, self.table[(START, symbol)])

    def test_inside_a_branch_only_the_next_letter_goes_on(self) -> None:
        self.assertEqual(self.table[(CodeState("cobre", 2), "b")], {CodeState("cobre", 3)})
        self.assertNotIn((CodeState("cobre", 2), "r"), self.table)  # "cor": that path dies, coral's lives
```

- O laço de q₀ em todos os 27 símbolos é o que deixa um código começar em qualquer tecla. O `subTest` diz qual dos símbolos falhou, se algum falhar ([bases: testes](../../bases.md#testes-com-unittest)).
- Dentro de um ramo, só a letra seguinte do código tem regra. O par (cobre:2, «r») não está na tabela: leva a nenhum estado (zero próximos estados, P5 p.11).

**Problema:** provar que um código completo não tem saída e que a tabela tem só as regras que devia; conta-se cada entrada contra a conta das regras.

```python
    def test_a_complete_code_has_no_way_on(self) -> None:
        done = CodeState("coral", len("coral"))
        self.assertFalse([pair for pair in self.table if pair[0] == done])

    def test_the_table_has_the_start_row_and_one_rule_per_letter_after_the_first(self) -> None:
        rules = len(ALPHABET) + sum(len(code) - 1 for code in CODES)
        self.assertEqual(len(self.table), rules)
```

- O estado de um código completo não tem regras: na tecla seguinte, sai do conjunto.
- A tabela tem exatamente 27 + 3 × 4 = 39 entradas: nem regras a mais, nem a menos.

### A simulação

**Problema:** confirmar que o conjunto dos estados ativos muda como no traço da P5 p.13, e que os códigos se reconhecem quando devem.

```python
    def test_the_trace_holds_every_code_still_possible(self) -> None:
        """As the trace of P5 p.13: the set after each symbol."""
        self.codes.read("c")
        self.assertEqual(
            self.codes.active, {START, CodeState("coral", 1), CodeState("cobre", 1), CodeState("ciano", 1)}
        )
        self.codes.read("o")
        self.assertEqual(self.codes.active, {START, CodeState("coral", 2), CodeState("cobre", 2)})
        self.codes.read("b")
        self.assertEqual(self.codes.active, {START, CodeState("cobre", 3)})
```

- É o traço do slide, com os nossos códigos: depois de cada letra, o conjunto tem as hipóteses ainda vivas e q₀.

**Problema:** provar que um código se reconhece mesmo quando começa na letra que estragou outro; é o caso que justifica o NDFA.

```python
    def test_a_code_can_start_on_the_letter_that_broke_another(self) -> None:
        """No reset: q0 is always in the set, so the C that breaks "co" starts every code again."""
        self.assertEqual(_type(self.codes, "cocoral"), ["coral"])
```

- O teste que mostra porque é que se escolheu um NDFA (ADR 0061). O segundo C estraga «co», mas o laço de q₀ começa os ramos outra vez na mesma letra. Uma árvore de prefixos com recomeço à mão perdia este código.

Os outros testes da simulação, cada um com uma ideia:

- `test_it_starts_in_the_start_state_only`: o conjunto começa em {q₀}, como o traço começa em {A}.
- `test_each_code_typed_alone_is_recognised_on_its_last_letter`: nenhuma letra antes da última reconhece nada, e a última reconhece o código.
- `test_a_wrong_letter_kills_only_the_paths_it_breaks`: «cobral» não é nenhum código, e no fim só resta q₀.
- `test_a_code_inside_other_keys_is_recognised`: teclas antes e depois não atrapalham.
- `test_another_key_in_the_middle_breaks_the_code`: uma tecla que não é letra (`OTHER_KEY`) a meio de «coral» parte-o.
- `test_a_code_typed_twice_is_recognised_twice` e `test_a_complete_code_leaves_the_set_on_the_next_symbol`: um código reconhece-se uma vez por vez que se escreve.
- `test_a_code_that_ends_another_is_recognised_with_it`: com «bre» e «cobre», escrever «cobre» reconhece os dois, pela ordem da lista.
- `test_reset_goes_back_to_the_start`: depois do `reset`, as letras de antes já não contam.
- `test_with_no_codes_nothing_is_ever_recognised`: sem códigos, a máquina é só q₀ com o laço.
- `test_a_symbol_outside_the_alphabet_is_refused` e `test_a_code_must_be_a_word_of_small_letters_given_once`: os erros de quem chama dão `ValueError` logo.

## Matéria usada

| Tópico | Slides | No teste |
|---|---|---|
| NDFA: vários próximos estados, ou nenhum | P5 p.11 | `test_a_shared_first_letter_has_several_next_states`, `test_inside_a_branch_only_the_next_letter_goes_on` |
| A tabela do NDFA, com conjuntos | P5 p.12 | `TransitionsTest` |
| O traço com o conjunto dos estados alcançáveis | P5 p.13 | `test_the_trace_holds_every_code_still_possible` |
| Aceitar se um caminho chega ao F | P5 p.11 | `test_each_code_typed_alone_is_recognised_on_its_last_letter` |

Fora dos slides: o `subTest` e a compreensão com dois `for`.

## Perguntas que o docente pode fazer

1. **Como provam que a máquina é não determinística?** Com o primeiro teste da tabela: a célula (q₀, «c») tem quatro estados.
2. **Como provam que a simulação é a do slide?** O teste do traço confirma o conjunto depois de cada letra de «cob», como a tabela da P5 p.13.
3. **Qual é o caso que justifica o NDFA?** «cocoral»: o C que estraga «co» começa logo os códigos outra vez, e «coral» é reconhecido. Há um teste para ele.
4. **E as teclas que não são letras?** São todas o símbolo `?`. Um teste mostra que a meio de um código o partem, e outro que antes ou depois não atrapalham.
