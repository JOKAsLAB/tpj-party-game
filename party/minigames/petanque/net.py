"""A small neural network, written by hand, that learns how to aim and charge a petanque throw."""

import json
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from party.core.data import field
from party.minigames.petanque.simulation import AIM_LIMIT, CIRCLE_X, CIRCLE_Y, STRAIGHT, stop_distance

NET_FILE: Path = Path(__file__).with_name("net.json")
REACH: float = stop_distance(1.0)  # world units: the farthest a throw stops, which scales the inputs to [-1, 1]
INPUTS: int = 2  # where the ball should stop, from the circle: x and y over REACH
OUTPUTS: int = 2  # the aim, off STRAIGHT over AIM_LIMIT, and the charge, from 0..1 to -1..1


@dataclass(frozen=True, slots=True)
class Layer:
    """A layer of neurons, all connected to every value of the layer before (P10 p.14). Neuron i
    adds up the inputs times its row of `weights`, plus its bias."""

    weights: tuple[tuple[float, ...], ...]  # one row a neuron, one weight an input
    biases: tuple[float, ...]  # one a neuron


class NeuralNet:
    """A multilayer perceptron (P10 p.14): the hidden layers pass their sums through tanh, which
    bends them, and the last layer gives its sums as they are. `forward` is all the game runs;
    `learn` is the training, by backpropagation and stochastic gradient descent, which only
    `tools/train_petanque_net` runs (ADR 0052). Pure Python: no NumPy, as the issue asks."""

    __slots__ = ("_weights", "_biases")

    def __init__(self, layers: Sequence[Layer]) -> None:
        """Each layer must take as many inputs as the layer before has neurons, and have a bias for
        each neuron; the first takes INPUTS and the last gives OUTPUTS. ValueError otherwise."""
        if not layers:
            raise ValueError("a network needs at least one layer")
        width = INPUTS
        for layer in layers:
            if not layer.weights or len(layer.biases) != len(layer.weights):
                raise ValueError("a layer needs neurons, and a bias for each")
            if any(len(row) != width for row in layer.weights):
                raise ValueError(f"each neuron of this layer takes {width} inputs")
            width = len(layer.weights)
        if width != OUTPUTS:
            raise ValueError(f"the last layer must give {OUTPUTS} outputs, got {width}")
        self._weights: list[list[list[float]]] = [[list(row) for row in layer.weights] for layer in layers]
        self._biases: list[list[float]] = [list(layer.biases) for layer in layers]

    @classmethod
    def at_random(cls, hidden: Sequence[int], chance: random.Random) -> NeuralNet:
        """A network to train, with `hidden` neurons in each hidden layer, its weights drawn evenly
        within ±1/√(inputs) (a common start, not in the slides: no neuron starts saturated), and
        its biases at 0."""
        sizes = [INPUTS, *hidden, OUTPUTS]
        layers = []
        for inputs, neurons in zip(sizes, sizes[1:]):
            bound = 1.0 / math.sqrt(inputs)
            weights = tuple(tuple(chance.uniform(-bound, bound) for _ in range(inputs)) for _ in range(neurons))
            layers.append(Layer(weights, (0.0,) * neurons))
        return cls(layers)

    @property
    def layers(self) -> tuple[Layer, ...]:
        return tuple(
            Layer(tuple(tuple(row) for row in weights), tuple(biases))
            for weights, biases in zip(self._weights, self._biases)
        )

    def forward(self, inputs: Sequence[float]) -> list[float]:
        """The outputs for `inputs`: layer after layer, each neuron's weighted sum plus its bias,
        through tanh in the hidden layers."""
        return self._activations(inputs)[-1]

    def _activations(self, inputs: Sequence[float]) -> list[list[float]]:
        """What every layer gives, the inputs first: backpropagation needs them all."""
        values = [list(inputs)]
        last = len(self._weights) - 1
        for index, (weights, biases) in enumerate(zip(self._weights, self._biases)):
            before = values[-1]
            sums = [sum(w * x for w, x in zip(row, before)) + bias for row, bias in zip(weights, biases)]
            values.append(sums if index == last else [math.tanh(total) for total in sums])
        return values

    def learn(self, inputs: Sequence[float], targets: Sequence[float], rate: float) -> float:
        """One step of stochastic gradient descent on one example: the error E = ½·Σ(out − target)²,
        and each weight moves `rate` times its share of it, against the gradient. Backpropagation:
        the last layer's error is out − target; a hidden layer's is the next layer's errors, back
        through its weights, times tanh's slope, 1 − a². Returns E before the step."""
        values = self._activations(inputs)
        errors = [out - target for out, target in zip(values[-1], targets)]
        loss = 0.5 * sum(error * error for error in errors)
        for index in range(len(self._weights) - 1, -1, -1):
            weights, biases, before = self._weights[index], self._biases[index], values[index]
            if index > 0:  # the errors of the layer before, worked out before these weights move
                back = [
                    sum(errors[n] * weights[n][i] for n in range(len(weights))) * (1.0 - before[i] * before[i])
                    for i in range(len(before))
                ]
            for neuron, error in enumerate(errors):
                row = weights[neuron]
                for i, value in enumerate(before):
                    row[i] -= rate * error * value
                biases[neuron] -= rate * error
            if index > 0:
                errors = back
        return loss

    def to_json(self) -> str:
        return json.dumps({"layers": [
            {"weights": weights, "biases": biases} for weights, biases in zip(self._weights, self._biases)
        ]})


def load_net(text: str) -> NeuralNet:
    """A network from JSON text, as `to_json` writes it. A missing field or a layer of the wrong
    shape raises ValueError while loading, not a strange throw in the middle of a match."""
    return NeuralNet([
        Layer(
            tuple(tuple(float(weight) for weight in row) for row in field(fields, "weights")),
            tuple(float(bias) for bias in field(fields, "biases")),
        )
        for fields in field(json.loads(text), "layers")
    ])


def encode(x: float, y: float) -> tuple[float, float]:
    """The network's inputs for a point on the field: from the circle, over REACH."""
    return (x - CIRCLE_X) / REACH, (y - CIRCLE_Y) / REACH


def encode_throw(aim: float, charge: float) -> tuple[float, float]:
    """The network's outputs for a throw: the aim off STRAIGHT over AIM_LIMIT, the charge from 0..1
    to -1..1. Both in [-1, 1], where tanh's layers work best."""
    return (aim - STRAIGHT) / AIM_LIMIT, 2.0 * charge - 1.0


def decode_throw(outputs: Sequence[float]) -> tuple[float, float]:
    """The aim and the charge from the network's outputs, the charge kept within 0..1."""
    aim, charge = outputs
    return STRAIGHT + aim * AIM_LIMIT, min(max((charge + 1.0) / 2.0, 0.0), 1.0)


class NetInverse:
    """The aim and the charge that stop a ball at a point, as the network learnt them from throws
    simulated (P10 p.14): what the search asks to turn a point it chose into a throw."""

    __slots__ = ("_net",)

    def __init__(self, net: NeuralNet) -> None:
        self._net: NeuralNet = net

    def __call__(self, x: float, y: float) -> tuple[float, float]:
        return decode_throw(self._net.forward(encode(x, y)))


NET: NeuralNet = load_net(NET_FILE.read_text(encoding="utf-8"))
NET_INVERSE: NetInverse = NetInverse(NET)  # what the AI levels aim with (ADR 0052)
