"""Run Claude Code headless for one deck: `claude -p "/build-deck projects/<id> <mode> ..."`.

Least privilege, ported from the video studio's runner (RULINGS R48/R51/R53 there):
--permission-mode dontAsk, project settings only, hooks and auto memory off, no MCP, edits only
inside the deck's own folder, Bash only for the named helpers by absolute path, .env never
readable, file-printing shell commands denied. STUDIO_JOB_DIR names the deck folder; every
helper refuses paths outside it (studio/jobscope.py).

Modes: "plan" (ideas, outline, three opening-slide directions) and "build" (the full deck
after the user's pick). Job records live in logs/jobs.json; a failed or stopped run appends a
`failed` event so the Build Theater stops honestly on the last real event."""
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from studio import deck, events, paths, tools
from studio.atomic import atomic_write
from studio.paths import ROOT

MODES = ('plan', 'build', 'notes')
PYTHONS = ('python', 'python3')
HELPERS = ('scripts/event.py', 'scripts/slide.py', 'scripts/check_slides.py', 'scripts/directions.py')
SECRET_RULES = ('Read(.env)', 'Read(.env.*)', 'Read(.[eE][nN][vV]*)', 'Edit(.env)', 'Edit(.env.*)', 'Edit(.[eE][nN][vV]*)')
FILE_PRINTERS = ('cat', 'head', 'tail', 'less', 'more', 'sed', 'awk', 'strings', 'od', 'xxd', 'hexdump', 'base64',
                 'sort', 'uniq', 'diff', 'cmp', 'comm', 'tac', 'nl', 'rev', 'tr', 'fold', 'paste', 'column',
                 'grep', 'egrep', 'fgrep', 'rg', 'git', 'env', 'printenv', 'export', 'declare', 'unset', 'curl', 'wget')
BASH_DENY = tuple(f'Bash({name}:*)' for name in FILE_PRINTERS) + (
    'Bash(set)', 'Bash(*$*)', 'Bash(*`*)', 'Bash(cd)', 'Bash(cd *)', 'Bash(pushd *)', 'Bash(popd*)')
SESSION_SETTINGS = '{"disableAllHooks":true,"autoMemoryEnabled":false}'
TOOLS = 'Read,Glob,Grep,Edit,Write,Bash'
NO_WRITE_IN_JOB = ('**/*.py', '**/*.pyc', '**/*.js', '**/*.mjs', '**/*.cjs', '**/*.bat', '**/*.cmd', '**/*.exe',
                   '**/*.ps1', '**/*.sh', '**/scripts/**', '**/CLAUDE*.md', '**/AGENTS.md', '**/.claude/**', '**/.mcp.json')
OWNED = ('choice.json', 'events.jsonl', 'notes.json')
LANGUAGE_NAME = {'he': 'Hebrew', 'en': 'English'}
KEEP_CLAUDE_CODE = ('CLAUDE_CODE_USE_', 'CLAUDE_CODE_SKIP_', 'CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CODE_CLIENT_',
                    'CLAUDE_CODE_API_KEY_HELPER_TTL_MS', 'CLAUDE_CODE_GIT_BASH_PATH')
DROP_ENV = ('CLAUDECODE', 'CLAUDE_PID', 'CLAUDE_PROJECT_DIR', 'CLAUDE_ENV_FILE', 'STUDIO_JOB_DIR', 'DECK_CLAUDE')

LOCK = threading.RLock()
_PROCS = {}


class RunnerError(Exception):
    def __init__(self, status, key, details=None):
        super().__init__(key)
        self.status, self.key, self.details = status, key, details or {}


def studio_path(root=None):
    return Path(root if root is not None else ROOT).resolve().as_posix()


def allowed_rules(target, root=None):
    base = studio_path(root)
    rules = ['Read(./**)', f'Edit(./{target}/**)']
    for helper in HELPERS:
        for python in PYTHONS:
            rules.append(f'Bash({python} "{base}/{helper}" *)')
    return rules


def denied_rules(target):
    return (list(SECRET_RULES) + [f'Edit(./{target}/{name})' for name in OWNED] +
            [f'Edit(./{target}/{pattern})' for pattern in NO_WRITE_IN_JOB] + list(BASH_DENY))


def command_for(claude, target, mode, language, root=None):
    if mode not in MODES:
        raise RunnerError(400, 'claude.bad-mode')
    prompt = f'/build-deck {target} {mode} Studio folder: "{studio_path(root)}". Reply in {LANGUAGE_NAME.get(language, "English")}.'
    return [claude, '-p', prompt, '--output-format', 'stream-json', '--verbose',
            '--permission-mode', 'dontAsk', '--strict-mcp-config', '--setting-sources', 'project',
            '--settings', SESSION_SETTINGS, '--tools', TOOLS,
            '--disallowedTools', *denied_rules(target),
            '--allowedTools', *allowed_rules(target, root)]


def child_env(job_dir, environ=None):
    environ = os.environ if environ is None else environ
    env = {}
    for name, value in environ.items():
        upper = name.upper()
        if upper in DROP_ENV or (upper.startswith('CLAUDE_CODE_') and not upper.startswith(KEEP_CLAUDE_CODE)):
            continue
        env[name] = value
    env.setdefault('BASH_DEFAULT_TIMEOUT_MS', '600000')
    env.setdefault('BASH_MAX_TIMEOUT_MS', '3600000')
    env.update({'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8', 'NoDefaultCurrentDirectoryInExePath': '1',
                'CLAUDE_CODE_DISABLE_AUTO_MEMORY': '1', 'STUDIO_JOB_DIR': str(Path(job_dir).resolve()),
                'PYTHONPYCACHEPREFIX': str(paths.data() / 'logs' / 'pycache')})
    return env


def _logs():
    folder = paths.data() / 'logs'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _load():
    path = _logs() / 'jobs.json'
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'jobs': {}}


def _save(data):
    atomic_write(_logs() / 'jobs.json', json.dumps(data, indent=1).encode('utf-8'))


def _alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        if os.name == 'nt':  # os.kill(pid, 0) terminates the process on Windows.
            import _winapi
            handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
            try:
                return _winapi.WaitForSingleObject(handle, 0) == _winapi.WAIT_TIMEOUT
            finally:
                _winapi.CloseHandle(handle)
        os.kill(pid, 0)
    except PermissionError:
        return True  # exists, but another user owns it
    except OSError:
        return False
    return True


def _resolve_claude():
    override = os.environ.get('DECK_CLAUDE')
    if override:
        return override
    try:
        return tools.resolve('claude')
    except tools.ToolMissing:
        raise RunnerError(409, 'claude-missing') from None


def _failure_reason(job):
    # Recognize the CLI's diagnostic only. Never return or publish worker log contents.
    try:
        with (_logs() / f'claude-{job}.log').open('rb') as stream:
            stream.seek(max(0, stream.seek(0, os.SEEK_END) - 8192))
            last = stream.read().rstrip().rsplit(b'\n', 1)[-1].strip()
    except OSError:
        return 'claude.failed'
    message = 'Not logged in · Please run /login'
    if last in (message.encode('utf-8'), message.encode('cp1252')):
        return 'claude.login-required'
    # With --output-format stream-json, only a terminal error result is authoritative;
    # a user, tool or assistant message can quote the exact same string.
    try:
        result = json.loads(last)
    except ValueError:
        return 'claude.failed'
    if (isinstance(result, dict) and result.get('type') == 'result' and
            result.get('is_error') is True and result.get('result') == message):
        return 'claude.login-required'
    return 'claude.failed'


def _finish(job, code):
    with LOCK:
        data = _load()
        record = data['jobs'].get(job)
        if not record:
            return
        if record['state'] == 'stopping':
            record['state'] = 'stopped'
        else:
            record['state'] = 'done' if code == 0 else 'failed'
        record['exit_code'] = code
        record['ended'] = time.time()
        if record['state'] != 'done':
            folder = paths.projects() / record['project']
            log = events.read(folder)
            if not log or log[-1]['type'] not in ('done', 'failed'):
                reason = 'stopped' if record['state'] == 'stopped' else _failure_reason(job)
                events.append(folder, 'failed', reason=reason)
        _save(data)
        _PROCS.pop(job, None)


def _watch(job, proc):
    _finish(job, proc.wait())


def start(project_id, mode):
    folder = deck.folder(project_id)
    target = f'projects/{project_id}'
    command = command_for(_resolve_claude(), target, mode, deck.load(project_id)['lang'])
    with LOCK:
        data = _load()
        for record in data['jobs'].values():
            if record['project'] == project_id and record['state'] in ('running', 'stopping'):
                if record['job'] in _PROCS or _alive(record.get('pid')):
                    raise RunnerError(409, 'busy', {'job': record['job']})
                record['state'] = 'stopped'
        job = uuid.uuid4().hex
        options = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW} if os.name == 'nt' \
            else {'start_new_session': True}
        with open(_logs() / f'claude-{job}.log', 'wb') as log:
            proc = subprocess.Popen(command, cwd=paths.data(), stdin=subprocess.DEVNULL, stdout=log,
                                    stderr=subprocess.STDOUT, env=child_env(folder), **options)
        _PROCS[job] = proc
        data['jobs'][job] = {'job': job, 'project': project_id, 'mode': mode, 'pid': proc.pid, 'state': 'running',
                             'exit_code': None, 'started': time.time()}
        _save(data)
    threading.Thread(target=_watch, args=(job, proc), daemon=True).start()
    return {'job': job}


def status(job):
    with LOCK:
        record = _load()['jobs'].get(job)
    if record is None:
        raise RunnerError(404, 'claude.unknown-job')
    if record['state'] in ('running', 'stopping') and job not in _PROCS and not _alive(record.get('pid')):
        _finish(job, -1)
        with LOCK:
            record = _load()['jobs'][job]
    return {k: record.get(k) for k in ('job', 'project', 'mode', 'state', 'exit_code', 'started')}


def latest(project_id):
    with LOCK:
        jobs = [r for r in _load()['jobs'].values() if r['project'] == project_id]
    if not jobs:
        return None
    return status(max(jobs, key=lambda r: r['started'])['job'])


def cancel(job):
    with LOCK:
        data = _load()
        record = data['jobs'].get(job)
        if not record or record['state'] != 'running':
            return status(job) if record else None
        record['state'] = 'stopping'
        _save(data)
    proc = _PROCS.get(job)
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(record['pid'])], capture_output=True)
        else:
            os.killpg(record['pid'], 15)
    except (OSError, ProcessLookupError):
        pass
    if proc is None:
        _finish(job, -15)
    return status(job)
