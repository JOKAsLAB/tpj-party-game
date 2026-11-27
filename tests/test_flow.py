import unittest
from collections import deque

from party.core.flow import START, TRANSITIONS, Flow, FlowEvent, ScreenId, next_screen


def _reachable(start: ScreenId) -> set[ScreenId]:
    """Every screen that some sequence of events leads to from `start` (a breadth-first search)."""
    seen = {start}
    queue = deque([start])
    while queue:
        screen = queue.popleft()
        for event in FlowEvent:
            target = next_screen(screen, event)
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return seen


class _Recorder:
    """A screen's object that writes down the life cycle calls it gets."""

    def __init__(self, name: str, log: list[str]) -> None:
        self.name: str = name
        self._log: list[str] = log

    def enter(self) -> None:
        self._log.append(f"enter {self.name}")

    def exit(self) -> None:
        self._log.append(f"exit {self.name}")


def _flow() -> tuple[Flow[_Recorder], list[str]]:
    log: list[str] = []
    return Flow({screen: _Recorder(screen.name, log) for screen in ScreenId}), log


class TransitionTableTest(unittest.TestCase):
    def test_the_flow_starts_on_the_main_menu(self) -> None:
        self.assertIs(START, ScreenId.MAIN_MENU)

    def test_a_match_against_the_ai_is_three_choices_away(self) -> None:
        screen = START
        for event in (FlowEvent.PLAY, FlowEvent.PICKED, FlowEvent.VS_AI):
            screen = next_screen(screen, event)
        self.assertIs(screen, ScreenId.PLAYING)

    def test_back_goes_one_screen_back_in_the_menus(self) -> None:
        self.assertIs(next_screen(ScreenId.CHOOSE_MODE, FlowEvent.BACK), ScreenId.CHOOSE_MINIGAME)
        self.assertIs(next_screen(ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK), ScreenId.MAIN_MENU)

    def test_a_room_is_made_or_found_from_the_mode_and_back_returns_there(self) -> None:
        self.assertIs(next_screen(ScreenId.CHOOSE_MODE, FlowEvent.HOST), ScreenId.HOST_ROOM)
        self.assertIs(next_screen(ScreenId.CHOOSE_MODE, FlowEvent.FIND), ScreenId.FIND_ROOM)
        for room in (ScreenId.HOST_ROOM, ScreenId.FIND_ROOM):
            self.assertIs(next_screen(room, FlowEvent.BACK), ScreenId.CHOOSE_MODE, room)

    def test_the_host_reaches_the_lobby_when_a_guest_joins(self) -> None:
        self.assertIs(next_screen(ScreenId.HOST_ROOM, FlowEvent.JOINED), ScreenId.LOBBY)

    def test_the_guest_reaches_the_lobby_through_the_wait_for_the_room_it_picked(self) -> None:
        self.assertIs(next_screen(ScreenId.FIND_ROOM, FlowEvent.JOIN), ScreenId.JOINING)
        self.assertIs(next_screen(ScreenId.JOINING, FlowEvent.JOINED), ScreenId.LOBBY)

    def test_giving_up_a_join_goes_back_to_the_list_of_rooms(self) -> None:
        self.assertIs(next_screen(ScreenId.JOINING, FlowEvent.BACK), ScreenId.FIND_ROOM)

    def test_leaving_the_lobby_goes_back_to_the_mode(self) -> None:
        self.assertIs(next_screen(ScreenId.LOBBY, FlowEvent.BACK), ScreenId.CHOOSE_MODE)

    def test_losing_focus_in_a_room_changes_nothing(self) -> None:
        for room in (ScreenId.HOST_ROOM, ScreenId.FIND_ROOM, ScreenId.JOINING, ScreenId.LOBBY):
            self.assertIs(next_screen(room, FlowEvent.FOCUS_LOST), room, room)

    def test_back_pauses_a_match_and_resumes_it(self) -> None:
        self.assertIs(next_screen(ScreenId.PLAYING, FlowEvent.BACK), ScreenId.PAUSED)
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.BACK), ScreenId.PLAYING)
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.RESUME), ScreenId.PLAYING)

    def test_the_pause_leads_to_the_main_menu(self) -> None:
        self.assertIs(next_screen(ScreenId.PAUSED, FlowEvent.TO_MENU), ScreenId.MAIN_MENU)

    def test_losing_focus_pauses_a_match_and_nothing_else(self) -> None:
        self.assertIs(next_screen(ScreenId.PLAYING, FlowEvent.FOCUS_LOST), ScreenId.PAUSED)
        for screen in ScreenId:
            if screen is not ScreenId.PLAYING:
                self.assertIs(next_screen(screen, FlowEvent.FOCUS_LOST), screen, screen)

    def test_a_finished_match_offers_a_rematch_or_the_menu(self) -> None:
        self.assertIs(next_screen(ScreenId.PLAYING, FlowEvent.MATCH_ENDED), ScreenId.MATCH_OVER)
        self.assertIs(next_screen(ScreenId.MATCH_OVER, FlowEvent.REMATCH), ScreenId.PLAYING)
        self.assertIs(next_screen(ScreenId.MATCH_OVER, FlowEvent.TO_MENU), ScreenId.MAIN_MENU)
        self.assertIs(next_screen(ScreenId.MATCH_OVER, FlowEvent.BACK), ScreenId.MAIN_MENU)

    def test_quitting_leads_to_exit_from_every_screen(self) -> None:
        for screen in ScreenId:
            self.assertIs(next_screen(screen, FlowEvent.QUIT), ScreenId.EXIT, screen)

    def test_a_pair_left_out_of_the_table_keeps_the_screen(self) -> None:
        """P5 p.8: every pair has one result; the ones the table leaves out are self-loops."""
        for screen in ScreenId:
            for event in FlowEvent:
                if (screen, event) not in TRANSITIONS:
                    self.assertIs(next_screen(screen, event), screen, (screen, event))

    def test_the_table_holds_these_thirty_three_rules_and_no_other(self) -> None:
        """With the self-loops above, every one of the 154 pairs (state, event) is checked: a rule
        too many fails here, one too few fails here and in the tests of the paths."""
        leaving = {(screen, FlowEvent.QUIT): ScreenId.EXIT for screen in ScreenId if screen is not ScreenId.EXIT}
        self.assertEqual(TRANSITIONS, leaving | {
            (ScreenId.MAIN_MENU, FlowEvent.PLAY): ScreenId.CHOOSE_MINIGAME,
            (ScreenId.CHOOSE_MINIGAME, FlowEvent.PICKED): ScreenId.CHOOSE_MODE,
            (ScreenId.CHOOSE_MINIGAME, FlowEvent.BACK): ScreenId.MAIN_MENU,
            (ScreenId.CHOOSE_MODE, FlowEvent.VS_AI): ScreenId.PLAYING,
            (ScreenId.CHOOSE_MODE, FlowEvent.BACK): ScreenId.CHOOSE_MINIGAME,
            (ScreenId.CHOOSE_MODE, FlowEvent.HOST): ScreenId.HOST_ROOM,
            (ScreenId.CHOOSE_MODE, FlowEvent.FIND): ScreenId.FIND_ROOM,
            (ScreenId.HOST_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.HOST_ROOM, FlowEvent.JOINED): ScreenId.LOBBY,
            (ScreenId.FIND_ROOM, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.FIND_ROOM, FlowEvent.JOIN): ScreenId.JOINING,
            (ScreenId.JOINING, FlowEvent.BACK): ScreenId.FIND_ROOM,
            (ScreenId.JOINING, FlowEvent.JOINED): ScreenId.LOBBY,
            (ScreenId.LOBBY, FlowEvent.BACK): ScreenId.CHOOSE_MODE,
            (ScreenId.PLAYING, FlowEvent.BACK): ScreenId.PAUSED,
            (ScreenId.PLAYING, FlowEvent.FOCUS_LOST): ScreenId.PAUSED,
            (ScreenId.PLAYING, FlowEvent.MATCH_ENDED): ScreenId.MATCH_OVER,
            (ScreenId.PAUSED, FlowEvent.RESUME): ScreenId.PLAYING,
            (ScreenId.PAUSED, FlowEvent.BACK): ScreenId.PLAYING,
            (ScreenId.PAUSED, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
            (ScreenId.MATCH_OVER, FlowEvent.REMATCH): ScreenId.PLAYING,
            (ScreenId.MATCH_OVER, FlowEvent.TO_MENU): ScreenId.MAIN_MENU,
            (ScreenId.MATCH_OVER, FlowEvent.BACK): ScreenId.MAIN_MENU,
        })

    def test_no_rule_leaves_exit(self) -> None:
        self.assertEqual([pair for pair in TRANSITIONS if pair[0] is ScreenId.EXIT], [])

    def test_every_screen_can_be_reached_from_the_start(self) -> None:
        self.assertEqual(_reachable(START), set(ScreenId))


class FlowTest(unittest.TestCase):
    def test_the_first_screen_is_entered_at_once(self) -> None:
        flow, log = _flow()
        self.assertIs(flow.current, ScreenId.MAIN_MENU)
        self.assertEqual(log, ["enter MAIN_MENU"])

    def test_a_move_exits_the_old_screen_before_entering_the_new_one(self) -> None:
        flow, log = _flow()
        flow.fire(FlowEvent.PLAY)
        self.assertIs(flow.current, ScreenId.CHOOSE_MINIGAME)
        self.assertEqual(log, ["enter MAIN_MENU", "exit MAIN_MENU", "enter CHOOSE_MINIGAME"])

    def test_an_ignored_event_neither_exits_nor_enters(self) -> None:
        flow, log = _flow()
        flow.fire(FlowEvent.FOCUS_LOST)
        self.assertIs(flow.current, ScreenId.MAIN_MENU)
        self.assertEqual(log, ["enter MAIN_MENU"])

    def test_the_screen_is_the_current_ones_object(self) -> None:
        flow, _ = _flow()
        flow.fire(FlowEvent.PLAY)
        self.assertEqual(flow.screen.name, "CHOOSE_MINIGAME")

    def test_the_flow_finishes_at_exit(self) -> None:
        flow, log = _flow()
        self.assertFalse(flow.finished)
        flow.fire(FlowEvent.QUIT)
        self.assertTrue(flow.finished)
        self.assertEqual(log[-2:], ["exit MAIN_MENU", "enter EXIT"])

    def test_every_screen_needs_an_object(self) -> None:
        with self.assertRaises(ValueError):
            Flow({ScreenId.MAIN_MENU: _Recorder("MAIN_MENU", [])})


if __name__ == "__main__":
    unittest.main()
