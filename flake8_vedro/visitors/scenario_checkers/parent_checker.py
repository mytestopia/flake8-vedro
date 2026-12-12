from typing import List

from flake8_plugin_utils import Error

from flake8_vedro.abstract_checkers import ScenarioChecker
from flake8_vedro.abstract_checkers.scenario_helper import has_vedro_scenario_base
from flake8_vedro.errors import ScenarioNotInherited
from flake8_vedro.visitors.scenario_visitor import Context, ScenarioVisitor


@ScenarioVisitor.register_scenario_checker
class ParentChecker(ScenarioChecker):

    def check_scenario(self, context: Context, *args) -> List[Error]:
        if not has_vedro_scenario_base(context.scenario_node, context.scenario_bases):
            return [ScenarioNotInherited(context.scenario_node.lineno, context.scenario_node.col_offset)]
        return []
