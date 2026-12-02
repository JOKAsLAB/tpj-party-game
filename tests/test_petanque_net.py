import math
import random
import unittest

from party.minigames.petanque.net import (
    INPUTS,
    NET,
    NET_INVERSE,
    OUTPUTS,
    REACH,
    Layer,
    NeuralNet,
    decode_throw,
    encode,
    encode_throw,
    load_net,
)
from party.minigames.petanque.search import formula_inverse
from party.minigames.petanque.simulation import AIM_LIMIT, CIRCLE_X, CIRCLE_Y, STRAIGHT, stop_distance

# A network small enough to work out by hand: two hidden neurons, then the two outputs.
HIDDEN: Layer = Layer(((0.5, -1.0), (2.0, 0.0)), (0.1, -0.2))
OUT: Layer = Layer(((1.0, 1.0), (-1.0, 0.5)), (0.0, 0.3))
STEP: float = 1e-6  # for the slope by finite differences
RATE: float = 0.01
SEED: int = 52
# Where the shipped network may miss the formula: its aim and its charge on points it never saw.
# The training tool measures the miss in world units; these bound the network's raw answer.
AIM_TOLERANCE: float = 0.015  # radians: twice the most it gave, 0.0076, when this net was trained
CHARGE_TOLERANCE: float = 0.01  # twice the most it gave, 0.0047
NEAR, FAR = 0.3, 0.9  # shares of REACH: the points tested, from near the circle to almost the farthest


def _loss(net: NeuralNet, inputs: tuple[float, float], targets: tuple[float, float]) -> float:
    return 0.5 * sum((out - target) ** 2 for out, target in zip(net.forward(inputs), targets))


class ForwardTest(unittest.TestCase):
    def test_a_forward_pass_is_the_weighted_sums_through_tanh_then_as_they_are(self) -> None:
        x, y = 0.4, -0.2
        first = math.tanh(0.5 * x - 1.0 * y + 0.1)
        second = math.tanh(2.0 * x - 0.2)
        expected = [first + second, -first + 0.5 * second + 0.3]
        outputs = NeuralNet([HIDDEN, OUT]).forward((x, y))
        for got, want in zip(outputs, expected):
            self.assertAlmostEqual(got, want)

    def test_layers_that_do_not_fit_are_refused(self) -> None:
        bad = (
            [],  # no layer
            [Layer(((1.0, 1.0, 1.0),), (0.0,)), OUT],  # three inputs, not INPUTS
            [Layer(((1.0, 1.0), (1.0, 1.0)), (0.0,)), OUT],  # a neuron without a bias
            [HIDDEN, Layer(((1.0, 1.0),), (0.0,))],  # one output, not OUTPUTS
        )
        for layers in bad:
            with self.subTest(layers=layers), self.assertRaises(ValueError):
                NeuralNet(layers)


class LearnTest(unittest.TestCase):
    def test_each_weight_moves_against_the_slope_of_the_error(self) -> None:
        """Backpropagation, checked by finite differences: the change `learn` makes to a weight is
        −RATE times the slope of the error, measured by nudging that weight alone."""
        inputs, targets = (0.3, -0.6), (0.2, -0.4)
        net = NeuralNet.at_random((3, 3), random.Random(SEED))
        for layer, neuron, weight in ((0, 1, 0), (1, 2, 1), (2, 0, 2)):
            with self.subTest(layer=layer, neuron=neuron, weight=weight):
                slope = (self._nudged(net, layer, neuron, weight, STEP, inputs, targets)
                         - self._nudged(net, layer, neuron, weight, -STEP, inputs, targets)) / (2 * STEP)
                learner = load_net(net.to_json())
                learner.learn(inputs, targets, RATE)
                moved = learner.layers[layer].weights[neuron][weight] - net.layers[layer].weights[neuron][weight]
                self.assertAlmostEqual(moved, -RATE * slope, places=7)

    @staticmethod
    def _nudged(net: NeuralNet, layer: int, neuron: int, weight: int, by: float,
                inputs: tuple[float, float], targets: tuple[float, float]) -> float:
        layers = list(net.layers)
        rows = [list(row) for row in layers[layer].weights]
        rows[neuron][weight] += by
        layers[layer] = Layer(tuple(tuple(row) for row in rows), layers[layer].biases)
        return _loss(NeuralNet(layers), inputs, targets)

    def test_learning_the_same_example_again_and_again_brings_the_error_down(self) -> None:
        net = NeuralNet.at_random((4,), random.Random(SEED))
        inputs, targets = (0.5, -0.5), (0.3, 0.7)
        first = _loss(net, inputs, targets)
        for _ in range(200):
            net.learn(inputs, targets, 0.1)
        self.assertLess(_loss(net, inputs, targets), first / 100)

    def test_the_same_seed_and_examples_train_the_same_weights(self) -> None:
        def train() -> str:
            net = NeuralNet.at_random((4, 4), random.Random(SEED))
            for step in range(50):
                net.learn((step / 50, -step / 100), (0.1, -0.1), RATE)
            return net.to_json()

        self.assertEqual(train(), train())


class FileTest(unittest.TestCase):
    def test_a_network_written_and_read_back_is_the_same(self) -> None:
        net = NeuralNet.at_random((5,), random.Random(SEED))
        self.assertEqual(load_net(net.to_json()).layers, net.layers)

    def test_a_file_with_a_missing_field_is_refused(self) -> None:
        for text in ('{}', '{"layers": [{"weights": [[1, 2]]}]}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                load_net(text)

    def test_the_shipped_network_takes_and_gives_two_values(self) -> None:
        self.assertEqual(len(NET.layers[0].weights[0]), INPUTS)
        self.assertEqual(len(NET.layers[-1].weights), OUTPUTS)


class CodingTest(unittest.TestCase):
    def test_a_throw_coded_and_decoded_is_the_same(self) -> None:
        for aim, charge in ((STRAIGHT, 0.0), (STRAIGHT - AIM_LIMIT, 1.0), (STRAIGHT + 0.3, 0.4)):
            with self.subTest(aim=aim, charge=charge):
                got = decode_throw(encode_throw(aim, charge))
                self.assertAlmostEqual(got[0], aim)
                self.assertAlmostEqual(got[1], charge)

    def test_a_charge_past_the_ends_is_kept_within_them(self) -> None:
        self.assertEqual(decode_throw((0.0, 1.5))[1], 1.0)
        self.assertEqual(decode_throw((0.0, -1.5))[1], 0.0)

    def test_the_farthest_stop_is_one_away(self) -> None:
        self.assertAlmostEqual(math.hypot(*encode(CIRCLE_X, CIRCLE_Y - stop_distance(1.0))), 1.0)
        self.assertEqual(REACH, stop_distance(1.0))


class ShippedNetworkTest(unittest.TestCase):
    def test_it_aims_and_charges_close_to_the_formula_across_the_field(self) -> None:
        for share in (NEAR, (NEAR + FAR) / 2, FAR):
            for off in (-0.8, -0.4, 0.0, 0.4, 0.8):  # radians off straight ahead
                angle = STRAIGHT + off
                x, y = CIRCLE_X + share * REACH * math.cos(angle), CIRCLE_Y + share * REACH * math.sin(angle)
                with self.subTest(share=share, off=off):
                    aim, charge = NET_INVERSE(x, y)
                    want_aim, want_charge = formula_inverse(x, y)
                    self.assertLess(abs(aim - want_aim), AIM_TOLERANCE)
                    self.assertLess(abs(charge - want_charge), CHARGE_TOLERANCE)


if __name__ == "__main__":
    unittest.main()
