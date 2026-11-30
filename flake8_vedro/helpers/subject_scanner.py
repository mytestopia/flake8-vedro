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
    Subjects of all scenarios in a scenarios folder, built once per process
    """

    _cache: Optional['SubjectsMap'] = None

    def __init__(self, root: str) -> None:
        self._occurrences, self._shadowed = _scan(root)

    @classmethod
    def for_root(cls, root: str) -> 'SubjectsMap':
        if cls._cache is None:
            cls._cache = cls(root)
        return cls._cache

    @classmethod
    def clear_cache(cls) -> None:
        cls._cache = None

    def find_duplicate_original(self, filename: str, subject: Subject) -> Optional[Occurrence]:
        """
        Return the first occurrence if this subject belongs to a later scenario
        """
        occurrences = self._occurrences.get(subject.value)
        current = Occurrence(os.path.relpath(filename), subject.lineno)
        if not occurrences or current == occurrences[0] or current in self._shadowed:
            return None
        if current.path == occurrences[0].path and current not in occurrences:
            return None
        return occurrences[0]


def find_scenarios_root(filename: str) -> Optional[str]:
    """
    Return the outermost scenarios folder containing filename, relative to cwd
    """
    path = pathlib.Path(os.path.abspath(filename))
    roots = [parent for parent in path.parents if parent.name == SCENARIOS_FOLDER]
    return os.path.relpath(roots[-1]) if roots else None


def _scan(root: str) -> Tuple[Dict[str, List[Occurrence]], Set[Occurrence]]:
    result: Dict[str, List[Occurrence]] = {}
    shadowed: Set[Occurrence] = set()

    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            if not name.endswith('.py'):
                continue
            path = os.path.relpath(os.path.join(dirpath, name))
            for subject, is_shadowed in _subjects_in_file(path):
                occurrence = Occurrence(path, subject.lineno)
                if is_shadowed:
                    shadowed.add(occurrence)
                else:
                    result.setdefault(subject.value, []).append(occurrence)

    for occurrences in result.values():
        occurrences.sort(key=lambda occurrence: (os.path.abspath(occurrence.path), occurrence.lineno))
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
        if subject is not None and subject.value is not None and is_comparable_subject(subject.value):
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
