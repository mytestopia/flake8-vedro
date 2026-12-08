import ast
from typing import List, Optional, Set, Tuple

from flake8_plugin_utils import Error

from flake8_vedro.abstract_checkers import StepsChecker
from flake8_vedro.errors import ApiResponseStatusNotAsserted
from flake8_vedro.helpers import get_imported_from_dir_functions
from flake8_vedro.visitors.scenario_visitor import Context, ScenarioVisitor

COLLECTION_METHODS = ('append', 'extend', 'insert', 'add')


@ScenarioVisitor.register_steps_checker
class ApiResponseAssertsChecker(StepsChecker):

    @staticmethod
    def _walk(nodes):
        # nested functions and lambdas are not executed in the step itself
        pending = list(nodes)
        while pending:
            node = pending.pop()
            yield node
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                pending.extend(ast.iter_child_nodes(node))

    @staticmethod
    def _get_variable_name(node: ast.expr) -> Optional[str]:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'self':
            return f'self.{node.attr}'
        return None

    @staticmethod
    def _unwrap_await(node: Optional[ast.expr]) -> Optional[ast.expr]:
        return node.value if isinstance(node, ast.Await) else node

    @staticmethod
    def _is_client(node: ast.expr, interfaces: Set[str]) -> bool:
        # ChatApi(...) creates a client, get_user(...) is a request
        return (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in interfaces
            and node.func.id[:1].isupper()
        )

    def _get_clients(self, steps, interfaces: Set[str]) -> Set[str]:
        clients = set()
        for step in steps:
            for node in self._walk(step.body):
                if isinstance(node, ast.Assign) and self._is_client(self._unwrap_await(node.value), interfaces):
                    clients.update(filter(None, map(self._get_variable_name, node.targets)))
        return clients

    def _is_request(self, node: ast.AST, interfaces: Set[str], clients: Set[str]) -> bool:
        if not isinstance(node, ast.Call):
            return False
        if isinstance(node.func, ast.Name):
            return node.func.id in interfaces and not self._is_client(node, interfaces)

        receiver = node.func
        while isinstance(receiver, ast.Attribute):
            receiver = receiver.value
            if self._get_variable_name(receiver) in clients:
                return True
        # ChatApi().get_user() or ChatApi.get_user()
        return (
            self._is_client(receiver, interfaces)
            or isinstance(receiver, ast.Name) and receiver.id in interfaces
        )

    def _has_request(self, node: Optional[ast.expr], interfaces: Set[str], clients: Set[str]) -> bool:
        return node is not None and any(self._is_request(n, interfaces, clients) for n in self._walk([node]))

    def _is_request_chain(self, node: ast.expr, interfaces: Set[str], clients: Set[str]) -> bool:
        # ChatApi().get_user().json()
        while isinstance(node, (ast.Call, ast.Attribute, ast.Subscript)):
            if self._is_request(node, interfaces, clients):
                return True
            node = node.func if isinstance(node, ast.Call) else node.value
        return False

    def _get_responses(self, step, interfaces: Set[str], clients: Set[str]) -> List[Tuple[str, ast.AST]]:
        responses = []
        for node in self._walk(step.body):
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
                targets = [node.target]
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in COLLECTION_METHODS
            ):
                # self.responses.append(ChatApi().get_user())
                targets = [node.func.value]
                if not any(self._has_request(arg, interfaces, clients) for arg in node.args):
                    continue
            else:
                continue

            if not isinstance(node, ast.Call) and not self._has_request(node.value, interfaces, clients):
                continue

            for target in targets:
                if name := self._get_variable_name(target):
                    responses.append((name, node))
        return responses

    def _get_unsaved_requests(self, step, interfaces: Set[str], clients: Set[str]) -> List[ast.Call]:
        requests = []
        for node in self._walk(step.body):
            if not isinstance(node, ast.Expr):
                continue
            value = self._unwrap_await(node.value)
            if isinstance(value, ast.Call) and self._is_request_chain(value, interfaces, clients):
                requests.append(value)
                continue
            if (
                isinstance(value, ast.Call)
                and isinstance(value.func, ast.Attribute)
                and value.func.attr in COLLECTION_METHODS
                and self._get_variable_name(value.func.value)
            ):
                continue

            # log(ChatApi().get_user()), but not log(response := ChatApi().get_user())
            pending = [value]
            while pending:
                sub_node = pending.pop()
                if isinstance(sub_node, (ast.NamedExpr, ast.Lambda)):
                    continue
                if self._is_request(sub_node, interfaces, clients):
                    requests.append(sub_node)
                    continue
                pending.extend(ast.iter_child_nodes(sub_node))
        return requests

    def _get_status_expressions(self, steps: List) -> List[ast.expr]:
        expressions = []
        for step in steps:
            for node in self._walk(step.body):
                if isinstance(node, ast.Assert):
                    expressions.append(node.test)
            # top-level comparison without assert is reported by VDR309
            for node in step.body:
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Compare):
                    expressions.append(node.value)
        return expressions

    def _is_status_checked(self, steps: List, expressions: List[ast.expr], response_name: str) -> bool:
        # for r in self.responses: assert r.status_code == 200
        # for r, expected in zip(self.responses, ...), for r in (self.first, self.second)
        names = {response_name}
        for step in steps:
            for node in self._walk(step.body):
                if (
                    isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension))
                    and any(self._get_variable_name(n) == response_name for n in ast.walk(node.iter))
                ):
                    names.update(n.id for n in ast.walk(node.target) if isinstance(n, ast.Name))

        for expression in expressions:
            for node in ast.walk(expression):
                if not isinstance(node, ast.Attribute) or node.attr != 'status_code':
                    continue
                value = node.value
                # self.responses[0].status_code
                if isinstance(value, ast.Subscript):
                    value = value.value
                if self._get_variable_name(value) in names:
                    return True
        return False

    def check_steps(self, context: Context, config) -> List[Error]:
        interfaces = {
            name
            for interface in get_imported_from_dir_functions(context.import_from_nodes, 'interfaces')
            if interface.name not in config.non_http_interfaces_list
            for name in (interface.name, interface.asname)
            if name
        }
        if not interfaces:
            return []

        assert_steps = [
            step for step in context.steps
            if step.name.startswith(('then', 'and', 'but'))
        ]
        # steps without asserts are reported by VDR307
        if not any(isinstance(node, ast.Assert) for step in assert_steps for node in self._walk(step.body)):
            return []

        clients = self._get_clients(context.steps, interfaces)
        expressions = self._get_status_expressions(assert_steps)
        errors = []
        reported = set()
        for step in self.get_when_steps(context.steps):
            for response_name, node in self._get_responses(step, interfaces, clients):
                if response_name in reported or self._is_status_checked(assert_steps, expressions, response_name):
                    continue

                reported.add(response_name)
                errors.append(ApiResponseStatusNotAsserted(node.lineno, node.col_offset, name=response_name))

            for request in self._get_unsaved_requests(step, interfaces, clients):
                errors.append(ApiResponseStatusNotAsserted(request.lineno, request.col_offset,
                                                           name=ast.unparse(request.func)))
        return errors
