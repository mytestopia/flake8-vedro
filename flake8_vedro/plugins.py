import argparse
import ast
import re
from typing import Callable, List, Optional

from flake8.options.manager import OptionManager
from flake8_plugin_utils import Plugin, Visitor

from flake8_vedro.helpers.subject_scanner import SubjectsMap
from flake8_vedro.visitors import ContextVisitor, ScenarioVisitor

from .config import Config
from .defaults import Defaults


def str_to_bool(string):
    return string.lower() in ('true', 'yes', 't', '1')


class PluginWithFilename(Plugin):
    def __init__(self, tree: ast.AST, filename: str, *args, **kwargs):
        super().__init__(tree)
        self.filename = filename

    def run(self):
        for visitor_cls in self.visitors:
            visitor = self._create_visitor(visitor_cls, filename=self.filename)
            visitor.visit(self._tree)
            for error in visitor.errors:
                yield self._error(error)

    @classmethod
    def _create_visitor(cls, visitor_cls: Callable, filename: Optional[str] = None) -> Visitor:
        if cls.config is None:
            return visitor_cls(filename=filename)
        return visitor_cls(config=cls.config, filename=filename)


class VedroScenarioStylePlugin(PluginWithFilename):
    name = 'flake8_vedro'
    version = '1.3.0'
    visitors = [
        ScenarioVisitor,
        ContextVisitor
    ]

    def __init__(self, tree: ast.AST, filename: str, *args, **kwargs):
        super().__init__(tree, filename)

    @classmethod
    def add_options(cls, option_manager: OptionManager):
        option_manager.add_option(
            '--is-context-assert-optional',
            default='true',
            type=str,
            parse_from_config=True,
            help='If contexts should have specific assertions (rule VDR400)',
        )
        option_manager.add_option(
            '--scenario-params-max-count',
            default=Defaults.MAX_PARAMS_COUNT,
            type=int,
            parse_from_config=True,
            help='Maximum allowed parameters in vedro parametrized scenario. '
                 '(Default: %(default)s) (rule VDR109)',
        )
        option_manager.add_option(
            '--allowed-to-redefine-list',
            comma_separated_list=True,
            parse_from_config=True,
            help='List of scope variables allowed to redefine (rule VDR311)',
        )
        option_manager.add_option(
            '--allowed-interfaces-list',
            comma_separated_list=True,
            parse_from_config=True,
            help='List of interfaces allowed to use in any steps (rule VDR302)',
        )
        option_manager.add_option(
            '--allow-partial-redefinitions-in-one-step',
            default='false',
            type=str,
            parse_from_config=True,
            help='Allow partial redefinitions in one step (rule VDR312)',
        )
        option_manager.add_option(
            '--allow-unused-with-block-attributes',
            default='true',
            type=str,
            parse_from_config=True,
            help='Allow unused with block attributes (rule VDR313)',
        )
        option_manager.add_option(
            '--ignore-variables-pattern',
            default=None,
            type=str,
            parse_from_config=True,
            help='Regex pattern for variable names to ignore (rule VDR313)',
        )
        option_manager.add_option(
            '--allow-ifs-in-steps',
            comma_separated_list=True,
            parse_from_config=True,
            help='List of steps where branching is allowed: init, given, when, then (rule VDR314)',
        )
        option_manager.add_option(
            '--skip-ticket-pattern',
            default=None,
            type=str,
            parse_from_config=True,
            help='Regex pattern for ticket IDs in vedro.skip reasons, enables rule VDR111',
        )
        option_manager.add_option(
            '--non-http-interfaces-list',
            comma_separated_list=True,
            parse_from_config=True,
            help='List of interfaces without a status code, e.g. gRPC or Kafka (rule VDR315)',
        )

    @classmethod
    def parse_options_to_config(
        cls, option_manager: OptionManager, options: argparse.Namespace, args: List[str]
    ) -> Config:
        # Flake8 may be invoked again in the same interpreter after files change.
        SubjectsMap.clear_cache()
        return Config(
            is_context_assert_optional=str_to_bool(options.is_context_assert_optional),
            max_params_count=options.scenario_params_max_count,
            allowed_to_redefine_list=options.allowed_to_redefine_list,
            allowed_interfaces_list=options.allowed_interfaces_list,
            allow_partial_redefinitions_in_one_step=str_to_bool(options.allow_partial_redefinitions_in_one_step),
            allow_unused_with_block_attributes=str_to_bool(options.allow_unused_with_block_attributes),
            ignore_variables_pattern=cls.parse_ignore_variables_pattern(options.ignore_variables_pattern),
            allow_ifs_in_steps=cls.parse_allow_ifs_in_steps(options.allow_ifs_in_steps),
            skip_ticket_pattern=cls.parse_skip_ticket_pattern(options.skip_ticket_pattern),
            non_http_interfaces_list=options.non_http_interfaces_list
        )

    @staticmethod
    def _parse_pattern(pattern: str | None, option_name: str) -> re.Pattern | None:
        if pattern is None:
            return pattern

        try:
            return re.compile(pattern)
        except re.error as e:
            raise ValueError(f"Invalid regex pattern for {option_name}: '{pattern}' ({e})")

    @classmethod
    def parse_ignore_variables_pattern(cls, ignore_variables_pattern: str | None) -> re.Pattern | None:
        return cls._parse_pattern(ignore_variables_pattern, '--ignore-variables-pattern')

    @classmethod
    def parse_allow_ifs_in_steps(cls, allow_ifs_in_steps: list[str] | None) -> tuple | None:
        if allow_ifs_in_steps is None:
            return tuple()

        prefix_map = {
            "init": ["__init__"],
            "given": ["given"],
            "when": ["when"],
            "then": ["then", "and", "but"],
        }

        allowed_step_prefixes = []
        for step_key in allow_ifs_in_steps:
            allowed_step_prefixes.extend(prefix_map[step_key.strip()])

        return tuple(allowed_step_prefixes)

    @classmethod
    def parse_skip_ticket_pattern(cls, skip_ticket_pattern: str | None) -> re.Pattern | None:
        return cls._parse_pattern(skip_ticket_pattern, '--skip-ticket-pattern')
