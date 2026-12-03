from inspect import signature

import pytest

from f_cli import sig_utils


def fn_with_no_args() -> None:
    pass


def fn_with_one_arg(a: int) -> None:
    pass


def fn_with_two_args(a: int, b: str):
    pass


def fn_with_three_args(a: int, b: str, *, kw1: bool):
    pass


def fn_with_four_args(a: int, /, *b: str, kw1: bool = False, kw2: dict | None = None):
    pass


def fn_kwargs_only(**kwargs: object):
    pass


def fn_optional_positional(a: int, b: bool, c: list[int] | None = None):
    pass


class TestMinMaxPositionalArgs:

    @pytest.mark.parametrize(
        "fn, expected",
        [
            (fn_with_no_args, (0, 0)),
            (fn_with_one_arg, (1, 1)),
            (fn_with_two_args, (2, 2)),
            (fn_with_three_args, (2, 2)),
            (fn_with_four_args, (1, None)),
            (fn_kwargs_only, (0, 0)),
            (fn_optional_positional, (2, 3)),
        ],
    )
    def test_get_fn_min_max_positional_args(self, fn, expected):
        assert sig_utils.get_fn_min_max_positional_args(signature(fn)) == expected
