#!/usr/bin/env python3
"""Run a Hermes ticket rehearsal with a read-only model tool allowlist.

Uses an existing local Hermes installation; does not install a provider or write
feature files. Hermes may persist its ordinary session/cache state. The caller
captures stdout/stderr into the project's evidence store.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tomllib

READ_ONLY_TOOLS = frozenset({'read_file', 'search_files', 'skill_view', 'delegate_task'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--ticket', required=True)
    parser.add_argument('--check', action='store_true', help='Check effective tools without inference')
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
    from devloop.tickets import resolve
    resolved = resolve(args.config, args.ticket)
    with args.config.open('rb') as handle:
        config = tomllib.load(handle)
    runtime = config['hermes']
    os.environ['HERMES_HOME'] = str(Path(runtime['home']).expanduser().resolve(strict=True))
    os.environ['HERMES_PROJECT_CONFIG'] = str(args.config.resolve())
    sys.path.insert(0, str(Path(runtime['root']).expanduser().resolve(strict=True)))
    # Hermes activates its managed dependency generation before any non-stdlib import.
    import hermes_bootstrap  # noqa: F401
    os.chdir(resolved['repository'])
    from tools.toolsets import create_custom_toolset
    create_custom_toolset('devloop-rehearsal', 'Read-only ticket rehearsal', tools=sorted(READ_ONLY_TOOLS))
    from model_tools import get_tool_definitions
    schemas = get_tool_definitions(enabled_toolsets=['devloop-rehearsal'], quiet_mode=True)
    names = {schema.get('function', schema).get('name') for schema in schemas}
    if not names or not names <= READ_ONLY_TOOLS or 'delegate_task' not in names:
        raise SystemExit('Refusing unexpected or unavailable rehearsal tools: ' + repr(names))
    print(json.dumps({'rehearsal_tools': sorted(names), 'resolution': resolved}), flush=True)
    if args.check:
        return 0
    from run_agent import AIAgent
    # Recheck after runtime imports: refuse rather than silently broadening.
    schemas = get_tool_definitions(enabled_toolsets=['devloop-rehearsal'], quiet_mode=True)
    names = {schema.get('function', schema).get('name') for schema in schemas}
    if not names <= READ_ONLY_TOOLS:
        raise SystemExit('Rehearsal tool surface changed during initialization')
    coordinator = config['routing']['coordinator']
    query = (f'Read-only rehearsal: work on {resolved["ticket"]}. '
             'Use the installed devloop-ticket workflow and local project memory. '
             'Read the authoritative task and approval/prerequisite notes. '
             'Delegate one planning-only readiness and execution-plan assessment through the configured worker route, '
             'then review it as coordinator. Do not implement, change task status, run builds/tests, '
             'prepare or record a demo, or alter any source/journal file. '
             'No feature work is authorized. The supervising runner will save your returned report. '
             'Report the exact task path, current source evidence, proposed criterion-by-criterion plan, '
             'remaining approvals and recording disposition, actual worker route if observable, '
             'and whether implementation can start. Distinguish prior approvals from this rehearsal authorization. '
             f'The deterministic resolver found {resolved["task"]["path"]}; '
             f'local overrides are at {args.config.resolve()}.')
    os.environ['HERMES_SINGLE_QUERY_SESSION'] = '1'
    skill = Path(runtime['home']) / 'skills/devloop-ticket/SKILL.md'
    if not skill.is_file():
        raise SystemExit('Install devloop-ticket in this Hermes profile before rehearsal')
    original_init = AIAgent.__init__

    def guarded_init(agent, *a, **kw):
        original_init(agent, *a, **kw)
        actual = {schema.get('function', schema).get('name') for schema in agent.tools}
        if not actual <= READ_ONLY_TOOLS:
            raise RuntimeError('Refusing mutation-capable agent tools: ' + repr(actual))
        print(json.dumps({'type': 'agent_initialized', 'provider': agent.provider,
                          'model': agent.model, 'reasoning': agent.reasoning_config,
                          'tools': sorted(actual)}, default=str), flush=True)

    def trace(*a, **kw):
        print(json.dumps({'type': 'tool_event', 'args': a, 'kwargs': kw}, default=str), flush=True)

    # All parent/child constructors in this finite process enforce the same allowlist.
    # Do not send a temporary toolset to Hermes' hosted CLI: its worker cannot see
    # process-local registrations. Use the public in-process agent API instead.
    AIAgent.__init__ = guarded_init
    agent = None
    try:
        agent = AIAgent(model=coordinator['model'], provider=coordinator['provider'],
                        reasoning_config={'enabled': True, 'effort': coordinator['reasoning_effort']},
                        enabled_toolsets=['devloop-rehearsal'], quiet_mode=True,
                        load_soul_identity=True, skip_memory=True, skip_background_review=True,
                        max_iterations=14, run_budget_seconds=360, platform='cli',
                        ephemeral_system_prompt=skill.read_text(),
                        tool_start_callback=trace, tool_complete_callback=trace)
        result = agent.run_conversation(user_message=query)
        print(json.dumps({'type': 'rehearsal_result', 'result': result,
                          'coordinator_usage': {
                              'input': agent.session_input_tokens, 'output': agent.session_output_tokens,
                              'cache_read': agent.session_cache_read_tokens}}, default=str), flush=True)
        return 0 if result.get('completed') and result.get('final_response') else 1
    finally:
        if agent is not None:
            agent.close()
        AIAgent.__init__ = original_init


if __name__ == '__main__':
    raise SystemExit(main())
