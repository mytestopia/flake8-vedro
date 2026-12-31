import ast
import os
import textwrap
from unittest.mock import patch

import pytest
from flake8.options.manager import OptionManager

from flake8_vedro.config import DefaultConfig
from flake8_vedro.errors import SubjectDuplicatedAcrossScenarios
from flake8_vedro.helpers.subject_scanner import SubjectsMap
from flake8_vedro.plugins import VedroScenarioStylePlugin
from flake8_vedro.visitors import ScenarioVisitor
from flake8_vedro.visitors.scenario_checkers import DuplicateSubjectChecker

CONFIG = DefaultConfig()


@pytest.fixture(autouse=True)
def scenarios_tree(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ScenarioVisitor.deregister_all()
    ScenarioVisitor.register_scenario_checker(DuplicateSubjectChecker)
    SubjectsMap.clear_cache()
    return tmp_path


def _write(path, code):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(code))
    return path


def _create_scenario(scenarios_tree, path, subject):
    return _write(scenarios_tree / path, f'''
    class Scenario:
        subject = {subject!r}
    ''')


def _errors(path, config):
    visitor = ScenarioVisitor(config=config, filename=str(path))
    visitor.visit(ast.parse(path.read_text()))
    return visitor.errors


def _assert_error(path, config, first_file, first_lineno):
    errors = _errors(path, config)
    assert len(errors) == 1, f'expected one error in {path}, got {[e.message for e in errors]}'
    error = errors[0]
    assert isinstance(error, SubjectDuplicatedAcrossScenarios)
    expected = SubjectDuplicatedAcrossScenarios.formatted_message(
        first_file=os.path.normpath(first_file), first_lineno=first_lineno,
    )
    assert error.message == expected, f'Expected "{expected}", got "{error.message}"'


def _assert_not_error(path, config):
    errors = _errors(path, config)
    assert not errors, f'unexpected error in {path}: {[e.message for e in errors]}'


def test_unique_subjects(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'login user')
    _assert_not_error(a, CONFIG)
    _assert_not_error(b, CONFIG)


def test_duplicated_subject(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)


def test_duplicate_subject_in_named_scenarios(scenarios_tree):
    a = _write(scenarios_tree / 'scenarios/a.py', '''
    import vedro as vd

    class FirstExample(vd.Scenario):
        subject = 'register user'
    ''')
    b = _write(scenarios_tree / 'scenarios/b.py', '''
    from vedro import Scenario as VedroScenario

    class SecondExample(VedroScenario):
        subject = 'register user'
    ''')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=5)


def test_named_scenarios_with_same_subject_in_one_file(scenarios_tree):
    path = _write(scenarios_tree / 'scenarios/a.py', '''
    from vedro import Scenario

    class RegisterAdmin(Scenario):
        subject = 'register user'

    class RegisterGuest(Scenario):
        subject = 'register user'
    ''')
    errors = _errors(path, CONFIG)
    expected = SubjectDuplicatedAcrossScenarios.formatted_message(
        first_file=os.path.normpath('scenarios/a.py'), first_lineno=5,
    )
    assert [(type(error), error.lineno, error.message) for error in errors] == [
        (SubjectDuplicatedAcrossScenarios, 8, expected),
    ]


def test_redefined_scenario_is_not_the_first_subject(scenarios_tree):
    a = _write(scenarios_tree / 'scenarios/a.py', '''
    from vedro import Scenario

    class Register(Scenario):
        subject = 'register admin'

    class Register(Scenario):
        subject = 'register guest'
    ''')
    b = _write(scenarios_tree / 'scenarios/b.py', '''
    from vedro import Scenario

    class RegisterAdmin(Scenario):
        subject = 'register admin'
    ''')
    _assert_not_error(a, CONFIG)
    _assert_not_error(b, CONFIG)


def test_first_subject_by_sorted_path_is_not_reported(scenarios_tree):
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)


def test_every_duplicated_subject_is_reported(scenarios_tree):
    paths = [_create_scenario(scenarios_tree, f'scenarios/{name}.py', 'register user') for name in ('a', 'b', 'c')]

    _assert_not_error(paths[0], CONFIG)
    for path in paths[1:]:
        _assert_error(path, CONFIG, first_file='scenarios/a.py', first_lineno=3)


def test_same_subject_in_one_file_is_not_reported(scenarios_tree):
    path = _write(scenarios_tree / 'scenarios/a.py', '''
    class Scenario:
        subject = 'register user'


    class Scenario:
        subject = 'register user'
    ''')
    _assert_not_error(path, CONFIG)


def test_different_parametrization_placeholders(scenarios_tree):
    error = _create_scenario(scenarios_tree, 'scenarios/get_names_by_error.py', 'get names with {error}')
    locale = _create_scenario(scenarios_tree, 'scenarios/get_names_by_locale.py', 'get names with {locale}')
    _assert_not_error(error, CONFIG)
    _assert_not_error(locale, CONFIG)


def test_same_parametrization_template(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'get names with {error}')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'get names with {error}')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)


@pytest.mark.parametrize('subject', [
    'delete reaction on {subject} photo by author',
    '{subject}',
    '{subject.name} with {error}',
])
def test_subject_placeholder_is_not_compared(scenarios_tree, subject):
    paths = [_create_scenario(scenarios_tree, f'scenarios/{name}.py', subject)
             for name in ('a', 'b', 'c')]

    for path in paths:
        _assert_not_error(path, CONFIG)


def test_placeholder_similar_to_subject_is_compared(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'get {subject_id} photo')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'get {subject_id} photo')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)


@pytest.mark.parametrize('subject', [
    'some_variable',
    "f'register {user}'",
    "'register' + ' user'",
])
def test_subject_is_not_a_string_literal(scenarios_tree, subject):
    a = _write(scenarios_tree / 'scenarios/a.py', f'''
    class Scenario:
        subject = {subject}
    ''')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_not_error(b, CONFIG)


def test_scenario_outside_scenarios_folder(scenarios_tree):
    inside = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    outside = _create_scenario(scenarios_tree, 'not_scenarios/b.py', 'register user')
    _assert_not_error(inside, CONFIG)
    _assert_not_error(outside, CONFIG)


def test_run_from_repository_root(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'tests/e2e/scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'tests/e2e/scenarios/b.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='tests/e2e/scenarios/a.py', first_lineno=3)


def test_same_subject_in_separate_projects_is_not_a_duplicate(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'app/scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'api/scenarios/b.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_not_error(b, CONFIG)


def test_interleaved_projects_report_their_own_first_occurrence(scenarios_tree):
    _create_scenario(scenarios_tree, 'app/scenarios/a.py', 'register user')
    app = _create_scenario(scenarios_tree, 'app/scenarios/b.py', 'register user')
    _create_scenario(scenarios_tree, 'api/scenarios/a.py', 'login user')
    api = _create_scenario(scenarios_tree, 'api/scenarios/b.py', 'login user')

    _assert_error(app, CONFIG, first_file='app/scenarios/a.py', first_lineno=3)
    _assert_error(api, CONFIG, first_file='api/scenarios/a.py', first_lineno=3)
    _assert_error(app, CONFIG, first_file='app/scenarios/a.py', first_lineno=3)


def test_relative_roots_resolve_from_current_directory(scenarios_tree, monkeypatch):
    _create_scenario(scenarios_tree, 'app/scenarios/a.py', 'register user')
    app = _create_scenario(scenarios_tree, 'app/scenarios/b.py', 'register user')
    api = _create_scenario(scenarios_tree, 'api/scenarios/b.py', 'register user')

    monkeypatch.chdir(scenarios_tree / 'app')
    _assert_error(app, CONFIG, first_file='scenarios/a.py', first_lineno=3)
    app_index = SubjectsMap.for_root('scenarios')
    monkeypatch.chdir(scenarios_tree / 'api')
    _assert_not_error(api, CONFIG)
    monkeypatch.chdir(scenarios_tree)
    _assert_error(app, CONFIG, first_file='app/scenarios/a.py', first_lineno=3)
    assert SubjectsMap.for_root('app/scenarios') is app_index


def test_nested_scenarios_still_belong_to_outermost_root(scenarios_tree):
    _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/group/scenarios/b.py', 'register user')
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)


def test_project_on_another_drive_reports_an_absolute_path(scenarios_tree):
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    with patch('os.path.relpath', side_effect=ValueError('different drives')):
        _assert_error(b, CONFIG, first_file=str(a), first_lineno=3)


def test_new_flake8_run_picks_up_subject_changes(scenarios_tree):
    manager = OptionManager(version='', plugin_versions='', parents=[], formatter_names=[])
    VedroScenarioStylePlugin.add_options(manager)
    _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    config = VedroScenarioStylePlugin.parse_options_to_config(manager, manager.parse_args([]), [])
    _assert_error(b, config, first_file='scenarios/a.py', first_lineno=3)

    _create_scenario(scenarios_tree, 'scenarios/a.py', 'login user')
    config = VedroScenarioStylePlugin.parse_options_to_config(manager, manager.parse_args([]), [])
    _assert_not_error(b, config)


@pytest.mark.parametrize(('cwd', 'first_file'), [
    ('scenarios', 'a/a.py'),
    ('scenarios/a', 'a.py'),
    ('scenarios/b', '../a/a.py'),
])
def test_run_from_inside_scenarios_folder(scenarios_tree, monkeypatch, cwd, first_file):
    a = _create_scenario(scenarios_tree, 'scenarios/a/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b/b.py', 'register user')
    monkeypatch.chdir(scenarios_tree / cwd)
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file=first_file, first_lineno=3)


def test_scenario_nested_in_class_is_not_the_first_subject(scenarios_tree):
    _write(scenarios_tree / 'scenarios/A_nested.py', '''
    class Outer:
        class Scenario:
            subject = 'register user'
    ''')
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)


def test_scenario_nested_in_function_is_the_first_subject(scenarios_tree):
    nested = _write(scenarios_tree / 'scenarios/A_nested.py', '''
    def make_scenario():
        class Scenario:
            subject = 'register user'
        return Scenario
    ''')
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    _assert_not_error(nested, CONFIG)
    _assert_error(a, CONFIG, first_file='scenarios/A_nested.py', first_lineno=4)


def test_other_class_attributes_do_not_hide_the_subject(scenarios_tree):
    _write(scenarios_tree / 'scenarios/A_attributes.py', '''
    class Scenario:
        FIRST, SECOND = 1, 2
        tags = ['smoke']
        env = 'prod'
        subject = 'register user'
    ''')
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    _assert_error(a, CONFIG, first_file='scenarios/A_attributes.py', first_lineno=6)


def test_file_with_syntax_error_is_skipped(scenarios_tree):
    _write(scenarios_tree / 'scenarios/A_broken.py', '''
    class Scenario
        subject = 'register user'
    ''')
    a = _create_scenario(scenarios_tree, 'scenarios/a.py', 'register user')
    b = _create_scenario(scenarios_tree, 'scenarios/b.py', 'register user')
    _assert_not_error(a, CONFIG)
    _assert_error(b, CONFIG, first_file='scenarios/a.py', first_lineno=3)
