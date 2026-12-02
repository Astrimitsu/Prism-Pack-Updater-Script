from functools import partial
from sys import modules
from types import ModuleType
from typing import Any

import pytest

from f_cli import commandtrie as ct


class DummyClass:
    """Dummy Description

    Dummy Help"""

    def dummy_method(self): ...

    @classmethod
    def dummy_classmethod(cls): ...

    @staticmethod
    def dummy_staticmethod(): ...

    unhashable_attr = {}  # noqa: RUF012


def create_dummy_module() -> ModuleType:
    doc = "i am a dummy module\n\nhello."
    module = ModuleType("dummy_module", doc)

    @ct.command(["dummy"])
    def dummy_module_function(): ...

    module.__dict__["dummy_module_function"] = dummy_module_function

    return module


def dummy_function(x, y):
    """some help text

    line 3"""
    return x + y


def dummy_preprocessor(stuff: list[Any]) -> list[Any]:
    return stuff


dummy_partial = partial(dummy_function, 5, 3)


class TestParseHelpText:

    desc = "some help text"

    helptext = "some help text\n\nline 3"

    def function_with_no_docstr(self): ...

    def test__parse_help_text(self):
        res = ct._parse_helptext(dummy_function, None, None)
        expected = (self.desc, self.helptext)
        assert res == expected

        res = ct._parse_helptext(self.function_with_no_docstr, self.desc, None)
        expected = (self.desc, None)
        assert res == expected

        res = ct._parse_helptext(self.function_with_no_docstr, None, self.helptext)
        expected = (self.desc, self.helptext)
        assert res == expected


class TestNamespace:

    def test_namespace(self, monkeypatch):
        registry = {}
        monkeypatch.setattr(ct, "command_registry", registry)

        ct.namespace(["namespace_part_1", "part_2"])(DummyClass)

        description = "Dummy Description"
        help_text = "Dummy Description\n\nDummy Help"
        res = ct.CommandMetadata(("namespace_part_1", "part_2"), description, help_text)

        assert registry[DummyClass] == res


class TestModuleNamespace:

    def test_module_namespace(self, monkeypatch):
        registry = {}
        monkeypatch.setattr(ct, "command_registry", registry)

        mod: ModuleType = create_dummy_module()
        monkeypatch.setitem(modules, mod.__name__, mod)

        docstr = "i am a dummy module\n\nhello."
        desc = "i am a dummy module"

        metadata = ct.CommandMetadata(("module_namespace",), desc, docstr)

        ct.module_namespace(mod, ["module_namespace"])

        assert ct.command_registry[mod] == metadata

        del registry[mod]

        ct.module_namespace(mod.__name__, ["module_namespace"])

        assert ct.command_registry[mod] == metadata

        with pytest.raises(ValueError):
            ct.module_namespace("aaaaaaaaaa", ["umm..._that's_not_a_module_:C"])


class TestCommand:

    def test_command(self, monkeypatch):
        registry = {}
        monkeypatch.setattr(ct, "command_registry", registry)
        cmd_path = ["command", "function"]
        preprocessor = [dummy_preprocessor]
        kwarg_map = {"a keyword": "a value"}

        ct.command(cmd_path, kwarg_map=kwarg_map, preprocessor_fn=preprocessor)(
            dummy_function
        )

        docstr = "some help text\n\nline 3"
        desc = "some help text"

        res = ct.CommandMetadata(
            tuple(cmd_path), desc, docstr, frozendict(kwarg_map), tuple(preprocessor)
        )

        assert registry[ct._unwrap_function(dummy_function)] == res


class TestContainsCommand:

    def dummy_not_in_command_registry(self): ...

    def test__contains_command(self, monkeypatch):
        registry = {}
        monkeypatch.setattr(ct, "command_registry", registry)

        ct.command("dummy-function")(dummy_function)

        assert ct.contains_command(dummy_function)
        assert not ct.contains_command(self.dummy_not_in_command_registry)


class TestUnwrapFunction:

    def test_unwrap_function(self):
        dummy_object = DummyClass()

        assert ct._unwrap_function(dummy_function) is dummy_function

        assert ct._unwrap_function(DummyClass.dummy_method) is DummyClass.dummy_method

        assert ct._unwrap_function(dummy_object.dummy_method) is DummyClass.dummy_method

        assert (
            ct._unwrap_function(DummyClass.dummy_classmethod)
            is DummyClass.dummy_classmethod.__func__
        )

        assert (
            ct._unwrap_function(DummyClass.dummy_staticmethod)
            is DummyClass.dummy_staticmethod
        )

        assert ct._unwrap_function(dummy_partial) is dummy_function


class TestBindMethod:
    def test_bind_method(self):

        dummy_instance = DummyClass()

        expected = dummy_function
        res = ct._bind_method(dummy_function, None)
        assert expected == res

        expected = dummy_instance.dummy_method
        res = ct._bind_method(DummyClass.__dict__["dummy_method"], dummy_instance)
        assert expected == res

        expected = dummy_instance.dummy_staticmethod
        res = ct._bind_method(DummyClass.__dict__["dummy_staticmethod"], dummy_instance)
        assert expected == res

        expected = dummy_instance.dummy_classmethod
        res = ct._bind_method(DummyClass.__dict__["dummy_classmethod"], dummy_instance)
        assert expected == res


class TestTrieNode:
    def test_deepfreeze(self):
        trie = ct.TrieNode()
        node_a = trie.subcommands["a"]
        node_b = trie.subcommands["b"]
        node_c = trie.subcommands["a"].subcommands["c"]
        trie._deepfreeze()

        assert trie._frozen
        assert node_a._frozen
        assert node_b._frozen
        assert node_c._frozen

        assert isinstance(node_a.subcommands, frozendict)

        with pytest.raises(AttributeError):
            node_c.desc = "This should raise an AttributeError."

        with pytest.raises(AttributeError):
            del node_b.help

    def test_add_command_to_trie(self):
        trie = ct.TrieNode()
        cmd_path = ("command", "function")
        preprocessor_fn = (dummy_preprocessor,)
        kwarg_map = frozendict({"a keyword": "a value"})
        helptext = "helptext"
        description = "helptext\n\ndesc"

        metadata = ct.CommandMetadata(
            cmd_path,
            desc=description,
            help=helptext,
            kwarg_map=kwarg_map,
            preprocessor_fn=preprocessor_fn,
        )

        trie.add_command_to_trie(dummy_function, metadata)
        trie._deepfreeze()

        assert "command" in trie.subcommands
        assert "function" in trie.subcommands["command"].subcommands

        node = trie.subcommands["command"].subcommands["function"]

        for k, v in metadata.trienode_properties():
            assert hasattr(node, k)
            assert getattr(node, k) == v


class TestProcessContainerFunctions:

    def test_process_container_functions(self, monkeypatch):
        registry = {}
        trie = ct.TrieNode()

        monkeypatch.setattr(ct, "command_registry", registry)

        dummy_module = create_dummy_module()

        ct.namespace("class")(DummyClass)
        ct.command("function")(DummyClass.dummy_method)

        ct._process_container_functions(dummy_module, trie)
        ct._process_container_functions(DummyClass, trie)

        namespace_node = trie.subcommands.get("class")
        assert namespace_node

        function_node = namespace_node.subcommands.get("function")
        assert function_node
        assert function_node.fn == DummyClass.dummy_method

        function_node = trie.subcommands.get("dummy")
        assert function_node
        assert dummy_module.dummy_module_function == function_node.fn


class TestBuildCommandTrie:

    def test_build_command_trie(self, monkeypatch):
        registry = {}
        monkeypatch.setattr(ct, "command_registry", registry)

        ct.namespace("class", desc="description")(DummyClass)
        ct.command("function")(DummyClass.dummy_method)

        dummy_class_instance = DummyClass()
        dummy_module = create_dummy_module()

        command_objects = [dummy_class_instance, dummy_module]

        trie = ct.build_command_trie(command_objects)

        namespace_node = trie.subcommands.get("class")
        assert namespace_node
        assert namespace_node.desc == "description"

        function_node = namespace_node.subcommands.get("function")
        assert function_node
        assert function_node.fn == dummy_class_instance.dummy_method

        function_node = trie.subcommands.get("dummy")
        assert function_node
        assert dummy_module.dummy_module_function == function_node.fn
        assert function_node._frozen
