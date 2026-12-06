from inspect import Parameter, signature

import pytest

from f_cli import sig_utils
from f_cli.consts import ANY_KWARGS
from f_cli.exception_classes import InvalidCommandArgCount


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


class TestGetFunctionKwargs:

    @pytest.mark.parametrize(
        "fn, expected",
        [
            (fn_with_no_args, {}),
            (fn_with_one_arg, {"a": Parameter.empty}),
            (
                fn_with_three_args,
                {"a": Parameter.empty, "b": Parameter.empty, "kw1": Parameter.empty},
            ),
            (fn_with_four_args, {"kw1": False, "kw2": None}),
            (fn_kwargs_only, {ANY_KWARGS: Parameter.empty}),
        ],
    )
    def test_get_function_kwargs(self, fn, expected):
        assert sig_utils.get_function_kwargs(signature(fn)) == expected


class TestAssertPositionalArgCountWithinBounds:

    @pytest.mark.parametrize("fn, args", [
        (fn_with_no_args, ()),
        (fn_with_one_arg, (0,)),
        (fn_with_three_args, tuple(range(2))),
        (fn_with_four_args, tuple(range(20))),
        (fn_optional_positional, tuple(range(2)))
    ])
    def test_within_bounds(self, fn, args):
        sig_utils.assert_positional_arg_count_within_bounds(signature(fn), args)


    @pytest.mark.parametrize("fn, args", [
        (fn_with_no_args, (0,)),
        (fn_with_one_arg, ()),
        (fn_kwargs_only, (1,)),
        (fn_with_two_args, tuple(range(3))),
        (fn_with_four_args, ())
    ])
    def test_out_of_bounds(self, fn, args):
        with pytest.raises(InvalidCommandArgCount):
            sig_utils.assert_positional_arg_count_within_bounds(signature(fn), args) 
