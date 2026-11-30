import ast
import pathlib
from typing import AbstractSet, List, NamedTuple, Optional, Set

SCENARIOS_FOLDER = 'scenarios'
SCENARIO_CLASS_NAME = 'Scenario'
DEFAULT_VEDRO_SCENARIO_BASES = frozenset({'vedro.Scenario'})


def vedro_scenario_bases(module: ast.Module) -> Set[str]:
    bases = set(DEFAULT_VEDRO_SCENARIO_BASES)
    for node in module.body:
        if isinstance(node, ast.Import):
            bases.update(f'{alias.asname or alias.name}.Scenario' for alias in node.names if alias.name == 'vedro')
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == 'vedro':
            bases.update(alias.asname or alias.name for alias in node.names if alias.name == 'Scenario')
    return bases


def has_vedro_scenario_base(node: ast.ClassDef, bases: AbstractSet[str]) -> bool:
    return any(ast.unparse(base) in bases for base in node.bases)


def is_scenario_class(node: ast.ClassDef, bases: AbstractSet[str]) -> bool:
    # Keep checking a class called Scenario so VDR102 can report an invalid base.
    return node.name == SCENARIO_CLASS_NAME or has_vedro_scenario_base(node, bases)


class Subject(NamedTuple):
    value: Optional[str]  # None if subject is not a string literal
    lineno: int
    col_offset: int


class ScenarioHelper:

    def get_all_steps(self, class_node: ast.ClassDef) -> List:
        return [
            element for element in class_node.body if (
                isinstance(element, ast.FunctionDef)
                or isinstance(element, ast.AsyncFunctionDef)
            )
        ]

    def get_init_step(self, node: ast.ClassDef) -> Optional[ast.FunctionDef]:
        for element in node.body:
            if isinstance(element, ast.FunctionDef) and element.name == '__init__':
                return element

    def get_subjects(self, node: ast.ClassDef) -> List[Subject]:
        subjects = []
        for element in node.body:
            if not isinstance(element, ast.Assign):
                continue
            target = element.targets[0]
            if not isinstance(target, ast.Name) or target.id != 'subject':
                continue

            value = element.value
            is_literal = isinstance(value, ast.Constant) and isinstance(value.value, str)
            subjects.append(Subject(value=value.value if is_literal else None,
                                    lineno=element.lineno,
                                    col_offset=element.col_offset))
        return subjects

    def get_subject(self, node: ast.ClassDef) -> Optional[Subject]:
        subjects = self.get_subjects(node)
        return subjects[0] if subjects else None

    def get_params_decorators(self, init_node: ast.FunctionDef) -> List[ast.Call]:
        params_decorator = []
        for decorator in init_node.decorator_list:
            if isinstance(decorator, ast.Call):

                # @vedro.params
                if (
                        isinstance(decorator.func, ast.Attribute)
                        and decorator.func.value.id == 'vedro'
                        and decorator.func.attr == 'params'
                ):
                    params_decorator.append(decorator)

                # @params
                elif isinstance(decorator.func, ast.Name) and decorator.func.id == 'params':
                    params_decorator.append(decorator)
        return params_decorator

    def get_when_steps(self, steps: List) -> List:
        return [
            step for step in steps if step.name.startswith('when')
        ]

    def get_then_steps(self, steps: List) -> List:
        return [
            step for step in steps if step.name.startswith('then')
        ]

    def is_file_in_folder(self, filename: str,
                          folder: str = SCENARIOS_FOLDER) -> bool:
        path = pathlib.Path(filename)

        for parent in path.parents:
            if parent.name == folder:
                return True
        return False
