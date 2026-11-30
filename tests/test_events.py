import unittest
from dataclasses import replace

import pygame

from party.core.events import GOAL_SCORED, MATCH_OVER, MatchEvents
from party.core.state import Outcome
from party.minigames.hockey.simulation import GOALS_TO_WIN, HockeySimulation
from party.minigames.hockey.state import HockeyState
from tests.doubles import SHARE_START, EventQueue

START: HockeyState = HockeySimulation().initial_state()
GOAL_TICK: int = 300  # any tick after the first


def _goal(seat: int) -> pygame.event.Event:
    return pygame.event.Event(GOAL_SCORED, seat=seat, score=(1, 0), tick=GOAL_TICK)


class GameEventsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.queue: EventQueue = EventQueue()
        self.heard: list[pygame.event.Event] = []

    def test_a_published_event_waits_for_the_loop_before_any_handler_hears_it(self) -> None:
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.assertEqual(self.heard, [])  # queued, not called (P7 p.12)
        self.queue.deliver()
        self.assertEqual([event.seat for event in self.heard], [0])

    def test_every_handler_of_a_type_hears_it_in_the_order_they_subscribed(self) -> None:
        order: list[str] = []
        self.queue.events.subscribe(GOAL_SCORED, lambda _event: order.append("hud"))
        self.queue.events.subscribe(GOAL_SCORED, lambda _event: order.append("sound"))
        self.queue.events.publish(_goal(1))
        self.queue.deliver()
        self.assertEqual(order, ["hud", "sound"])

    def test_a_handler_hears_only_its_own_type(self) -> None:
        self.queue.events.subscribe(MATCH_OVER, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        self.assertEqual(self.heard, [])

    def test_a_handler_that_unsubscribed_hears_nothing_more(self) -> None:
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.unsubscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        self.assertEqual(self.heard, [])

    def test_subscribing_the_same_handler_twice_raises(self) -> None:
        """P7 p.25: opening a screen twice must not make its reaction run twice."""
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        with self.assertRaises(ValueError):
            self.queue.events.subscribe(GOAL_SCORED, self.heard.append)

    def test_unsubscribing_a_handler_that_never_subscribed_raises(self) -> None:
        with self.assertRaises(ValueError):
            self.queue.events.unsubscribe(GOAL_SCORED, self.heard.append)

    def test_a_handler_may_unsubscribe_another_while_the_event_is_handed_out(self) -> None:
        """A handler that takes others off its own list mid-delivery: no handler of the game does
        it today, and the copy `dispatch` runs over keeps that delivery whole when one does."""

        def leave(_event: pygame.event.Event) -> None:
            self.queue.events.unsubscribe(GOAL_SCORED, self.heard.append)
            self.queue.events.unsubscribe(GOAL_SCORED, leave)  # the screen that left takes its own handler too

        self.queue.events.subscribe(GOAL_SCORED, leave)
        self.queue.events.subscribe(GOAL_SCORED, self.heard.append)
        self.queue.events.publish(_goal(0))
        self.queue.deliver()  # the copy of the list still calls the second handler this time
        self.queue.events.publish(_goal(0))
        self.queue.deliver()
        self.assertEqual(len(self.heard), 1)

    def test_only_game_events_are_dispatched(self) -> None:
        self.assertTrue(self.queue.events.dispatch(_goal(0)))
        self.assertFalse(self.queue.events.dispatch(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d)))

    def test_a_type_that_is_not_a_game_event_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.queue.events.publish(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d))
        with self.assertRaises(ValueError):
            self.queue.events.subscribe(pygame.KEYDOWN, self.heard.append)

    def test_the_two_types_are_ours_and_not_the_windows(self) -> None:
        self.assertNotEqual(GOAL_SCORED, MATCH_OVER)
        self.assertGreater(min(GOAL_SCORED, MATCH_OVER), pygame.USEREVENT)


class MatchEventsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.queue: EventQueue = EventQueue()
        self.producer: MatchEvents = MatchEvents(self.queue.events)
        self.producer.start(START)

    def _types(self) -> list[int]:
        return [event.type for event in self.queue.posted]

    def test_a_state_with_nothing_new_publishes_nothing(self) -> None:
        self.producer.watch(replace(START, tick=1))
        self.assertEqual(self.queue.posted, [])

    def test_a_goal_is_published_once_with_its_seat_score_and_tick(self) -> None:
        scored = replace(START, tick=GOAL_TICK, score=(0, 1))
        self.producer.watch(scored)
        self.producer.watch(replace(scored, tick=GOAL_TICK + 1))  # the score stays up: no second goal
        self.assertEqual(self._types(), [GOAL_SCORED])
        goal = self.queue.posted[0]
        self.assertEqual((goal.seat, goal.score, goal.tick), (1, (0, 1), GOAL_TICK))

    def test_a_goal_comes_from_the_score_so_a_lost_state_does_not_lose_it(self) -> None:
        """The guest may lose the goal's datagram (ADR 0027); the next state has the score, not the bit."""
        later = replace(START, tick=GOAL_TICK + 5, score=(1, 0))  # no GOAL bit in its events
        self.producer.watch(later)
        self.assertEqual([event.seat for event in self.queue.posted], [0])

    def test_the_winning_goal_comes_before_the_end(self) -> None:
        nearly = replace(START, tick=GOAL_TICK, score=(GOALS_TO_WIN - 1, 2))
        won = replace(nearly, tick=GOAL_TICK + 1, score=(GOALS_TO_WIN, 2), outcome=Outcome.SEAT_0_WON)
        self.producer.watch(nearly)
        self.queue.posted.clear()
        self.producer.watch(won)
        self.assertEqual(self._types(), [GOAL_SCORED, MATCH_OVER])
        end = self.queue.posted[1]
        self.assertEqual((end.outcome, end.score, end.tick), (Outcome.SEAT_0_WON, (GOALS_TO_WIN, 2), GOAL_TICK + 1))

    def test_the_end_is_published_once(self) -> None:
        won = replace(START, tick=GOAL_TICK, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON)
        self.producer.watch(won)
        self.producer.watch(replace(won, tick=GOAL_TICK + 1))  # the host's minigame goes on ticking after the end
        self.assertEqual(self._types().count(MATCH_OVER), 1)

    def test_a_new_match_starts_from_its_own_first_state(self) -> None:
        self.producer.watch(replace(START, tick=GOAL_TICK, score=(GOALS_TO_WIN, 0), outcome=Outcome.SEAT_0_WON))
        self.queue.posted.clear()
        self.producer.start(START)  # the rematch, from 0-0
        self.producer.watch(replace(START, tick=GOAL_TICK, score=(1, 0)))
        self.assertEqual(self._types(), [GOAL_SCORED])

    def test_a_share_that_goes_up_is_not_a_goal(self) -> None:
        """The Pinta's score is the area painted (ADR 0037): it goes up and down every few ticks."""
        self.producer.start(SHARE_START)
        self.producer.watch(replace(SHARE_START, tick=GOAL_TICK, score=(12, 0)))
        self.producer.watch(replace(SHARE_START, tick=GOAL_TICK + 1, score=(10, 7)))
        self.assertEqual(self.queue.posted, [])

    def test_a_match_that_ends_on_time_publishes_its_end(self) -> None:
        self.producer.start(SHARE_START)
        self.producer.watch(replace(SHARE_START, tick=GOAL_TICK, score=(40, 40), outcome=Outcome.DRAW))
        self.assertEqual(self._types(), [MATCH_OVER])
        self.assertIs(self.queue.posted[0].outcome, Outcome.DRAW)

    def test_watching_before_a_match_started_raises(self) -> None:
        with self.assertRaises(RuntimeError):
            MatchEvents(self.queue.events).watch(START)
