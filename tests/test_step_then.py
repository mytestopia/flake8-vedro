import ast
from textwrap import dedent

import pytest
from flake8_plugin_utils import assert_error, assert_not_error

from flake8_vedro.errors import StepThenDuplicated, StepThenNotFound
from flake8_vedro.visitors.scenario_checkers import ParentChecker
from flake8_vedro.visitors.scenario_visitor import ScenarioVisitor
from flake8_vedro.visitors.steps_checkers import SingleThenChecker


def test_scenario_without_then():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(SingleThenChecker)
    code = """
    class Scenario(vedro.Scenario):
        def given(): pass
        def when(): pass
    """
    assert_error(ScenarioVisitor, code, StepThenNotFound)


def test_scenario_with_then_long_name():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(SingleThenChecker)
    code = """
    class Scenario(vedro.Scenario):
        def then_it_should_return(): assert foo == var
    """
    assert_not_error(ScenarioVisitor, code)


def test_scenario_with_duplicated_then():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(SingleThenChecker)
    code = """
    class Scenario(vedro.Scenario):
        def then(): assert foo == var
        def then_another(): assert foo == var
    """
    assert_error(ScenarioVisitor, code, StepThenDuplicated)


@pytest.mark.parametrize(('imports', 'base'), [
    ('import vedro', 'vedro.Scenario'),
    ('import vedro as vd', 'vd.Scenario'),
    ('from vedro import Scenario', 'Scenario'),
    ('from vedro import Scenario as VedroScenario', 'VedroScenario'),
])
def test_named_scenarios_are_checked_independently(imports, base):
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(SingleThenChecker)
    ScenarioVisitor.register_scenario_checker(ParentChecker)
    code = f"""
    {imports}
    from another_framework import Scenario as OtherScenario

    class HelperScenario(OtherScenario):
        def then_first(self): pass
        def then_second(self): pass

    class FirstExample({base}):
        def given_input(self): pass

    class SecondExample({base}):
        async def then_result(self): pass
        async def then_details(self): pass
    """
    tree = ast.parse(dedent(code))
    visitor = ScenarioVisitor()
    visitor.visit(tree)
    assert [(type(error), error.lineno) for error in visitor.errors] == [
        (StepThenNotFound, tree.body[-2].lineno),
        (StepThenDuplicated, tree.body[-1].lineno),
    ]
