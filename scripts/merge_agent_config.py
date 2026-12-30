"""Merge shared settings without discarding runtime-owned agent state.

Prints "changed" or "unchanged" first; --report adds one line per changed key.
"""
import argparse
import copy
import datetime
import json
import shlex
from pathlib import Path
import tomllib

# Tables the agent apps write at runtime: live entries win, template entries
# only supply missing defaults.
RUNTIME = {'toml': {'plugins', 'marketplaces', 'projects', 'desktop'}, 'json': {'enabledPlugins', 'extraKnownMarketplaces'}}
# Server definitions are atomic; merging fields across two definitions could
# combine a stdio command with an HTTP url.
ATOMIC = {'toml': {'mcp_servers'}, 'json': {'mcpServers'}}
# Never replace local access choices on sync. Leave the two Claude rule lists
# additive so installing a baseline cannot discard a user's restrictions.
SEED = {
    'toml': {'model', 'model_reasoning_effort', 'service_tier', 'approval_policy', 'approvals_reviewer', 'sandbox_mode'},
    'json': {'model'},
}
# Cursor stores credentials and runtime state alongside preferences. Only these
# two switches belong to dotfiles, even if a template includes other fields.
CURSOR_FLAGS = ('attributeCommitsToAgent', 'attributePRsToAgent')

# Only retire former template values. Preserve subsequent local choices; use
# Ellipsis for obsolete keys that are invalid regardless of their value.
RETIRED = {
    'toml': {
        ('personality',): 'pragmatic',
        ('agents', 'max_threads'): ...,  # legacy alias of max_concurrent_threads_per_session
        ('agents', 'job_max_runtime_seconds'): ...,
        ('shell_environment_policy', 'set', 'BUF'): ...,
        ('shell_environment_policy', 'set', 'GRN'): ...,
        ('shell_environment_policy', 'set', 'LET'): '__TOOLS_HOME__/let/let',
        ('shell_environment_policy', 'set', 'PDF'): ...,
        ('model_context_window',): 300000,
        ('model_auto_compact_token_limit',): 270000,
        ('model_verbosity',): 'low',
        ('shell_environment_policy', 'inherit'): 'all',
        ('history', 'persistence'): 'save-all',
        ('review_model',): 'gpt-5.5',
        ('model_supports_reasoning_summaries',): ...,
        ('features', 'apply_patch_freeform'): True,
        ('features', 'external_migration'): False,
        ('features', 'js_repl'): False,
        ('features', 'terminal_resize_reflow'): True,
        ('features', 'multi_agent'): True,
        **{('features', key): True for key in (
            'apps', 'fast_mode', 'goals', 'guardian_approval', 'hooks', 'shell_snapshot', 'unified_exec',
        )},
    },
    'json': {
        ('outputStyle',): 'Explanatory',
        ('viewMode',): 'verbose',
        ('skipDangerousModePermissionPrompt',): True,
        ('env', 'DISABLE_AUTO_COMPACT'): '1',
        ('autoCompactEnabled',): True,
        ('alwaysThinkingEnabled',): True,
        ('autoUpdatesChannel',): 'latest',
        ('sandbox', 'enabled'): False,
        ('statusLine', 'padding'): 0,
        ('teammateMode',): 'in-process',
        ('theme',): 'dark',
        ('extraKnownMarketplaces', 'claude-plugins-official'): {
            'source': {'source': 'github', 'repo': 'anthropics/claude-plugins-official'},
        },
    },
}


def merge(base, overlay):
    result = dict(base)
    for key, value in overlay.items():
        result[key] = merge(result[key], value) if isinstance(value, dict) and isinstance(result.get(key), dict) else value
    return result


def retire(data, path, previous):
    key, *rest = path
    value = data.get(key)
    if rest:
        if isinstance(value, dict) and value:
            retire(value, rest, previous)
            if not value:
                del data[key]
    elif previous is ... or (type(value) is type(previous) and value == previous):
        data.pop(key, None)


def compose(live, managed, kind, *, tools_home='__TOOLS_HOME__'):
    if kind == 'cursor':
        flags = managed.get('attribution')
        if not isinstance(flags, dict) or not all(isinstance(flags.get(key), bool) for key in CURSOR_FLAGS):
            raise ValueError('Cursor template must specify both attribution booleans')
        current = live.get('attribution', {})
        if not isinstance(current, dict) or any(key in current and not isinstance(current[key], bool) for key in CURSOR_FLAGS):
            raise ValueError('Invalid Cursor attribution settings')
        return {**live, 'attribution': {**current, **{key: flags[key] for key in CURSOR_FLAGS}}}

    # Deep copy: retiring keys below must never mutate the caller's live data.
    result = merge(copy.deepcopy(live), managed)
    for key in RUNTIME[kind] & live.keys():
        result[key] = merge(managed.get(key, {}), live[key]) if isinstance(live[key], dict) else live[key]
    for key in ATOMIC[kind] & live.keys():
        template = managed.get(key, {})
        if isinstance(live[key], dict) and isinstance(template, dict):
            result[key] = {**template, **live[key]}
    for key in SEED[kind] & live.keys():
        result[key] = live[key]
    if kind == 'json':
        # Leave an independent status line alone. Upgrade only our ccstatusline command.
        current_status = live.get('statusLine')
        if isinstance(current_status, dict) and 'command' in current_status:
            command = current_status['command']
            if not isinstance(command, str) or 'ccstatusline' not in command:
                result['statusLine'] = copy.deepcopy(current_status)
        for group, key in (('permissions', 'deny'), ('autoMode', 'soft_deny')):
            if group not in managed or group not in live:
                continue
            current = live[group]
            if not isinstance(current, dict):
                raise ValueError(f'Invalid Claude {group} settings')
            if group == 'permissions' and 'defaultMode' in current:
                result[group]['defaultMode'] = current['defaultMode']
            if key in current and key in managed[group]:
                rules = current[key]
                if not isinstance(rules, list) or not all(isinstance(rule, str) for rule in rules):
                    raise ValueError(f'Invalid Claude {group}.{key} rules')
                result[group][key] = list(dict.fromkeys([*managed[group][key], *rules]))
    for path, previous in RETIRED[kind].items():
        if isinstance(previous, str):
            previous = previous.replace('__TOOLS_HOME__', tools_home)
        retire(result, path, previous)
    return result


def render(text, variables):
    """Replace __NAME__ placeholders with values escaped for JSON and TOML strings."""
    for name, value in variables.items():
        text = text.replace(f'__{name}__', json.dumps(value, ensure_ascii=False)[1:-1])
    return text


def toml_value(value):
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, list):
        return '[' + ', '.join(toml_value(item) for item in value) + ']'
    if isinstance(value, dict):
        return '{' + ', '.join(json.dumps(key) + ' = ' + toml_value(item) for key, item in value.items()) + '}'
    raise ValueError(f'Unsupported TOML value: {type(value)}')


def toml_dump(data):
    lines = ['# dotfiles-managed: codex-config', '# Shared preferences merged with local runtime state.']

    def table(value, path):
        if path:
            lines.append('\n[' + '.'.join(json.dumps(key) for key in path) + ']')
        for key, item in value.items():
            if not isinstance(item, dict):
                lines.append(json.dumps(key) + ' = ' + toml_value(item))
        for key, item in value.items():
            if isinstance(item, dict):
                table(item, path + [key])

    table(data, [])
    text = '\n'.join(lines) + '\n'
    if tomllib.loads(text) != data:
        raise ValueError('TOML round-trip failed')
    return text


def changes(before, after, path=()):
    """Report changed preference names without printing private values."""
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            yield from changes(before.get(key), after.get(key), path + (key,))
    elif before != after:
        yield '.'.join(path)


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate JSON key; refusing to discard a value')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['json', 'toml', 'cursor'])
    parser.add_argument('managed', type=Path)
    parser.add_argument('live', type=Path)
    parser.add_argument('output', type=Path, nargs='?', help='omit to check without writing a copy')
    parser.add_argument('--var', action='append', default=[], metavar='NAME=VALUE', help='placeholder value for __NAME__ in the template')
    parser.add_argument('--report', action='store_true', help='list changed keys after the status line')
    args = parser.parse_args()

    def parse(text, origin):
        value = tomllib.loads(text) if args.kind == 'toml' else json.loads(text, object_pairs_hook=unique_object)
        if not isinstance(value, dict):
            raise ValueError(f'{origin}: configuration must be an object')
        return value

    variables = dict(item.split('=', 1) for item in args.var)
    if args.kind == 'json':
        status = args.managed.resolve().parents[1] / 'node_modules/.bin/ccstatusline'
        variables['CCSTATUSLINE_COMMAND'] = shlex.quote(str(status))
    managed = parse(render(args.managed.read_text(), variables), args.managed)
    live = parse(args.live.read_text(), args.live) if args.live.exists() else {}
    result = compose(live, managed, args.kind, tools_home=variables.get('TOOLS_HOME', '__TOOLS_HOME__'))
    output = toml_dump(result) if args.kind == 'toml' else json.dumps(result, indent=2, allow_nan=False) + '\n'
    if args.output is not None:
        args.output.write_text(output)

    print('unchanged' if args.live.exists() and result == live else 'changed')
    if args.report:
        for key in changes(live, result):
            print(key)


if __name__ == '__main__':
    main()
