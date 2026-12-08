from flake8_plugin_utils import assert_error, assert_not_error

from flake8_vedro.config import DefaultConfig
from flake8_vedro.errors import ApiResponseStatusNotAsserted
from flake8_vedro.visitors.scenario_visitor import ScenarioVisitor
from flake8_vedro.visitors.steps_checkers import ApiResponseAssertsChecker


def test_status_code_asserted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_success_status_code(self):
            assert self.response.status_code == 200

        def and_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_status_code_not_asserted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_status_code_not_asserted_for_local_variable():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="response",
                 config=DefaultConfig())


def test_status_code_not_asserted_for_annotated_assignment():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response: Response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_status_code_not_asserted_for_named_expression():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            log(response := ChatApi().get_user())

        def then_it_should_return_user(self):
            assert response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="response",
                 config=DefaultConfig())


def test_status_code_not_asserted_for_awaited_response():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        async def when_user_requests(self):
            self.response = await ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_status_code_not_asserted_for_aliased_interface():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi as Api

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = Api().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_status_code_not_asserted_for_one_of_responses():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.first_response = ChatApi().get_user()
            self.second_response = ChatApi().get_user()

        def then_it_should_return_success_status_code(self):
            assert self.first_response.status_code == 200
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.second_response",
                 config=DefaultConfig())


def test_status_code_wrapped_in_call():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_success_status_code(self):
            assert str(self.response.status_code) == "200"
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_status_code_compared_without_assert():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_success_status_code(self):
            self.response.status_code == 200

        def and_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_response_checked_by_helper_is_not_trusted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
            self.check_response()
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_response_passed_to_function_is_not_trusted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
            response_is_valid(self.response)
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_response_derived_value():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.user = ChatApi().get_user().json()

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.user",
                 config=DefaultConfig())


def test_response_not_saved():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="ChatApi().get_user",
                 config=DefaultConfig())


def test_awaited_response_not_saved():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        async def when_user_requests(self):
            await ChatApi(self.user).get_user()

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="ChatApi(self.user).get_user",
                 config=DefaultConfig())


def test_response_derived_value_not_saved():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            ChatApi().get_user().json()

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="ChatApi().get_user().json",
                 config=DefaultConfig())


def test_response_saved_into_collection():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.responses.append(ChatApi().get_user())

        def then_it_should_return_user(self):
            assert self.responses[0].status_code == 200
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_unsaved_call_of_non_http_interface():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi
    from interfaces.kafka_api import KafkaApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            KafkaApi().send_message()

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig(non_http_interfaces_list=['KafkaApi']))


def test_response_in_lambda():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.request = lambda: ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.request is not None
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_steps_without_asserts():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            pass
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_non_http_interface():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.kafka_api import KafkaApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = KafkaApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig(non_http_interfaces_list=['KafkaApi']))


def test_rule_is_enabled_by_default():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_non_http_interface_with_other_interface():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi
    from interfaces.kafka_api import KafkaApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.message = KafkaApi().get_message()
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.message == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig(non_http_interfaces_list=['KafkaApi']))


def test_response_derived_value_from_subscript():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.user = ChatApi().get_user().json()["user"]

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.user",
                 config=DefaultConfig())


def test_response_passed_to_function_not_saved():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            log(ChatApi().get_user())

        def then_it_should_return_user(self):
            assert self.user == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="ChatApi().get_user",
                 config=DefaultConfig())


def test_response_saved_into_collection_not_asserted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.responses.append(ChatApi().get_user())

        def then_it_should_return_user(self):
            assert self.responses[0].json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.responses",
                 config=DefaultConfig())


def test_responses_list_not_asserted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.responses = [ChatApi().get_user() for _ in range(3)]

        def then_it_should_return_user(self):
            assert self.responses[0].json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.responses",
                 config=DefaultConfig())


def test_responses_list_asserted_in_loop():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.responses = [ChatApi().get_user() for _ in range(3)]

        def then_it_should_return_success_status_code(self):
            for response in self.responses:
                assert response.status_code == 200
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_responses_list_asserted_in_comprehension():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.responses = [ChatApi().get_user() for _ in range(3)]

        def then_it_should_return_success_status_code(self):
            assert all(r.status_code == 200 for r in self.responses)
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_saved_client():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.api = ChatApi()
            self.response = self.api.get_user()

        def then_it_should_return_success_status_code(self):
            assert self.response.status_code == 200
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_saved_client_response_not_asserted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            api = ChatApi()
            self.response = api.get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_function_interface_response_not_asserted():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces import get_user

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_status_code_compared_without_assert_in_loop():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_success_status_code(self):
            for _ in range(1):
                self.response.status_code == 200

        def and_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_relative_import():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from . import fixtures
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.response = ChatApi().get_user()

        def then_it_should_return_user(self):
            assert self.response.json() == {"id": 123}
    """
    assert_error(ScenarioVisitor, code, ApiResponseStatusNotAsserted, name="self.response",
                 config=DefaultConfig())


def test_responses_asserted_in_loop_over_zip():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.responses = [ChatApi().get_user() for _ in range(3)]

        def then_it_should_return_success_status_code(self):
            for response, expected in zip(self.responses, self.expected):
                assert response.status_code == expected
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())


def test_responses_asserted_in_loop_over_tuple():
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_steps_checker(ApiResponseAssertsChecker)
    code = """
    from interfaces.chat_api import ChatApi

    class Scenario(vedro.Scenario):
        def when_user_requests(self):
            self.first = ChatApi().get_user()
            self.second = ChatApi().get_user()

        def then_it_should_return_success_status_code(self):
            for response in (self.first, self.second):
                assert response.status_code == 200
    """
    assert_not_error(ScenarioVisitor, code, config=DefaultConfig())
