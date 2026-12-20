import unittest
from functools import partial
from typing import Any, cast

from party.core.state import MinigameId
from party.matches import AGAINST_AI, AGAINST_AI_LABEL, AIOption, MinigameChoice, clearing_targets, petanque_levels
from party.minigames.petanque.mcts import NO_CHOICE, MctsPlanner, MctsTargets
from party.minigames.petanque.search import MinimaxPlanner
from party.minigames.petanque.simulation import PetanqueSimulation


def _planner(option: AIOption) -> Any:
    """A new planner like the one `option`'s match gives its AI."""
    make = option.make
    if not isinstance(make, partial):
        raise AssertionError(f"{option.label} does not give its match a planner")
    return cast(partial[Any], make).keywords["planner"]()


class MinigameChoiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.choice: MinigameChoice = MinigameChoice(AGAINST_AI)

    def test_the_petanque_has_three_levels_and_the_others_one_option(self) -> None:
        labels = {minigame: [option.label for option in self.choice.options(minigame)] for minigame in AGAINST_AI}
        self.assertEqual(
            labels[MinigameId.PETANQUE], ["Contra a IA: fácil", "Contra a IA: médio", "Contra a IA: difícil"]
        )
        self.assertEqual(labels[MinigameId.HOCKEY], [AGAINST_AI_LABEL])
        self.assertEqual(labels[MinigameId.PAINT], [AGAINST_AI_LABEL])

    def test_the_petanque_levels_that_show_the_mcts_search_are_the_same_levels(self) -> None:
        showing = [option.label for option in petanque_levels(MctsTargets())]
        self.assertEqual(showing, [option.label for option in AGAINST_AI[MinigameId.PETANQUE]])

    def test_the_petanque_levels_go_from_mcts_to_minimax_looking_further_ahead(self) -> None:
        easy, medium, hard = (_planner(option) for option in AGAINST_AI[MinigameId.PETANQUE])
        self.assertIsInstance(easy, MctsPlanner)  # the weakest, measured (ADR 0066)
        self.assertIsInstance(medium, MinimaxPlanner)
        self.assertIsInstance(hard, MinimaxPlanner)
        start = PetanqueSimulation().initial_state()
        for planner in (medium, hard):
            for _ in planner.plan(start):
                pass
        self.assertLess(medium.cost, hard.cost)  # the hard level also looks at the throw after each of its own

    def test_picking_a_minigame_goes_back_to_its_first_level(self) -> None:
        self.choice.choose(MinigameId.PETANQUE)
        self.choice.choose_level(1)
        self.choice.choose(MinigameId.PETANQUE)
        self.assertEqual(self.choice.level, 0)

    def test_a_level_the_minigame_does_not_have_is_refused(self) -> None:
        for level in (-1, 1):  # the hockey has one option
            with self.subTest(level=level), self.assertRaises(ValueError):
                self.choice.choose_level(level)

    def test_a_minigame_with_no_option_against_the_ai_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            MinigameChoice({MinigameId.HOCKEY: ()})


class PetanqueSearchTargetsTest(unittest.TestCase):
    def test_the_easy_level_writes_its_search_into_the_targets_it_is_given(self) -> None:
        targets = MctsTargets()
        planner = _planner(petanque_levels(targets)[0])  # what the easy match's AI plans with
        for _ in planner.plan(PetanqueSimulation().initial_state()):
            pass
        self.assertTrue(targets.points)
        self.assertNotEqual(targets.chosen, NO_CHOICE)

    def test_each_match_starts_with_no_search_to_show(self) -> None:
        targets = MctsTargets()
        targets.points.append((300.0, 200.0))
        targets.visits.append(4)
        targets.chosen = 0
        seen: list[tuple[list[tuple[float, float]], list[int], int]] = []

        def make(number: int) -> int:
            seen.append((list(targets.points), list(targets.visits), targets.chosen))
            return number

        self.assertEqual(clearing_targets(targets, make)(7), 7)
        self.assertEqual(seen, [([], [], NO_CHOICE)])


if __name__ == "__main__":
    unittest.main()
