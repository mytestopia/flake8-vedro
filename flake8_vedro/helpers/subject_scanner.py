import ast
import os
import pathlib
import re
import string
from typing import AbstractSet, Dict, Iterator, List, NamedTuple, Optional, Set, Tuple

from flake8_vedro.abstract_checkers.scenario_helper import (
    SCENARIOS_FOLDER,
    ScenarioHelper,
    Subject,
    is_scenario_class,
    vedro_scenario_bases,
)


def is_comparable_subject(value: str) -> bool:
    """
    Subject with {subject} placeholder takes its value from params, so it can't be compared
    """
    try:
        fields = [field for _, field, _, _ in string.Formatter().parse(value) if field]
    except ValueError:  # malformed template, e.g. an unbalanced brace
        return True
    # also {subject.name} and {subject[0]}
    return not any(re.match(r'subject\b', field) for field in fields)


class Occurrence(NamedTuple):
    path: str
    lineno: int


class SubjectsMap:
    """
    Index each scenarios folder once per Flake8 worker and run.
    """

    _cache: Dict[str, 'SubjectsMap'] = {}

    def __init__(self, root: str) -> None:
        self._occurrences, self._shadowed = _scan(os.path.abspath(root))

    @classmethod
    def for_root(cls, root: str) -> 'SubjectsMap':
        root = os.path.abspath(root)
        if root not in cls._cache:
            cls._cache[root] = cls(root)
        return cls._cache[root]

    @classmethod
    def clear_cache(cls) -> None:
        cls._cache.clear()

    def find_duplicate_original(self, filename: str, subject: Subject) -> Optional[Occurrence]:
        """
        Return the first occurrence if this subject belongs to a later scenario
        """
        if subject.value is None:
            return None
        occurrences = self._occurrences.get(subject.value)
        if not occurrences:
            return None
        original = occurrences[0]
        current = Occurrence(os.path.abspath(filename), subject.lineno)
        if current == original or current in self._shadowed:
            return None
        if current.path == original.path and current not in occurrences:
            return None
        # A caller may have changed directories since this root was indexed.
        return Occurrence(_relative_to_cwd(original.path), original.lineno)


def _relative_to_cwd(path: str) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:  # Paths on different Windows drives have no relative form.
        return path


def find_scenarios_root(filename: str) -> Optional[str]:
    """
    Return the outermost scenarios folder containing filename, relative to cwd when possible
    """
    path = pathlib.Path(os.path.abspath(filename))
    roots = [parent for parent in path.parents if parent.name == SCENARIOS_FOLDER]
    return _relative_to_cwd(str(roots[-1])) if roots else None


def _scan(root: str) -> Tuple[Dict[str, List[Occurrence]], Set[Occurrence]]:
    result: Dict[str, List[Occurrence]] = {}
    shadowed: Set[Occurrence] = set()

    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            if not name.endswith('.py'):
                continue
            path = os.path.join(dirpath, name)
            for subject, is_shadowed in _subjects_in_file(path):
                if subject.value is None or not is_comparable_subject(subject.value):
                    continue
                occurrence = Occurrence(path, subject.lineno)
                if is_shadowed:
                    shadowed.add(occurrence)
                else:
                    result.setdefault(subject.value, []).append(occurrence)

    for occurrences in result.values():
        occurrences.sort()
    return result, shadowed


def _subjects_in_file(path: str) -> List[Tuple[Subject, bool]]:
    try:
        with open(path, encoding='utf-8') as handle:
            tree = ast.parse(handle.read(), filename=path)
    except (OSError, ValueError, SyntaxError):
        return []

    found = []
    for class_node, is_shadowed in _find_scenario_nodes(tree, vedro_scenario_bases(tree)):
        subject = ScenarioHelper().get_subject(class_node)
        if subject is not None:
            found.append((subject, is_shadowed))
    return found


def _find_scenario_nodes(node: ast.AST, bases: AbstractSet[str]) -> Iterator[Tuple[ast.ClassDef, bool]]:
    """Mark class definitions replaced by a later class of the same name in the same block."""
    for _, block in ast.iter_fields(node):
        if not isinstance(block, list):
            continue
        last_class = {child.name: child for child in block if isinstance(child, ast.ClassDef)}
        for child in block:
            if isinstance(child, ast.ClassDef):
                if is_scenario_class(child, bases):
                    yield child, child is not last_class[child.name]
            elif isinstance(child, ast.AST):
                yield from _find_scenario_nodes(child, bases)
