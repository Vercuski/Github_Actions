"""Basic operations."""
import some_missing_dependency
from calc.base import Operation


class Add(Operation):
    """Adds two numbers."""

    def run(self, a: float, b: float) -> float:
        """Add two numbers.

        :param a: First number.
        :param b: Second number.
        :returns: The sum.
        """
        return a + b


def divide(a: float, b: float) -> float:
    """Divide ``a`` by ``b``.

    :param a: Dividend.
    :param b: Divisor.
    :returns: The quotient.
    :raises ZeroDivisionError: If ``b`` is zero.
    """
    return a / b
