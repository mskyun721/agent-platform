"""Local diagnostic metadata; configured hooks are never executed as probes."""
import json
import shutil
import subprocess
import time
from pathlib import Path

from agent_platform_mcp import backends, config
from agent_platform_mcp.tools import projects, llm_view


def observation_status(root):
    ctx = config.resolve_project(root)
    workspace = str(ctx.path)
    with llm_view.content_db() as db:
        capture = db.execute('SELECT enabled FROM capture WHERE workspace=?', (workspace,)).fetchone()
        row = db.execute('SELECT payload_json FROM collector_health WHERE name=?', ('native',)).fetchone()
        health = json.loads(row[0]) if row else {}
        once = db.execute('SELECT payload_json FROM collector_health WHERE name=?', ('native_once',)).fetchone()
        once = json.loads(once[0]) if once else None
        rows = db.execute('SELECT payload_json FROM native_runs WHERE workspace=?', (workspace,)).fetchall()
    # observe collect covers the platform root and registered project paths (registry v2).
    in_scope = ctx.path == config.ROOT.resolve() or ctx.project_id is not None
    age = max(0, time.time() - health['checked_at']) if isinstance(health.get('checked_at'), (int, float)) else None
    collector = {'status': 'unknown' if age is None else 'stale' if age > 30 else 'observed',
                 'age_sec': age, 'last_poll': health,
                 'limitation': 'A recent poll is not proof that a particular active session was captured.'}
    if health.get('error') and age is not None and age <= 30:
        collector['status'] = 'error'
    runs = [json.loads(r[0]) for r in rows]
    backends = {}
    for backend in ('claude', 'codex'):
        subset = [r for r in runs if r.get('backend') == backend]
        latest = max(subset, key=lambda r: r.get('ts') or '', default={})
        backends[backend] = {'stored_turns': len(subset), 'latest_turn_at': latest.get('ts'),
                             'latest_session_id': latest.get('session_id'), 'latest_run_id': latest.get('run_id'),
                             'active_session_status': 'unknown'}
    last = None
    if once:
        last = {'age_sec': max(0, time.time() - once['checked_at']) if isinstance(once.get('checked_at'), (int, float)) else None,
                'truncated': once.get('truncated'), 'imported': {b: (once.get(b) or {}).get('imported') for b in ('claude', 'codex')},
                'source': 'observe collect (hook or manual)', 'stale_open_runs': once.get('stale_open_runs')}
        if once.get('stale_open_runs'):  # never attributed; a person ends them (DBA F-7)
            last['stale_open_runs_hint'] = 'open runs older than 7 days get no session usage; end them with `state close-stale`'
    return {'workspace': workspace, 'capture_enabled': bool(capture and capture[0]),
            'collection_scope': 'platform-and-registered-projects', 'supported_workspace': in_scope,
            'collector': collector, 'last_collect': last, 'backends': backends}


def hooks(root):
    result = {}
    for backend, rel in (('claude', '.claude/settings.json'), ('codex', '.codex/hooks.json')):
        path = root / rel
        try:
            projects._safe_storage(path)
            if not path.exists():
                result[backend] = {'status': 'missing', 'runtime_status': 'unknown'}
                continue
            if path.stat().st_size > 1024 * 1024:
                raise ValueError('configuration too large')
            data = json.loads(path.read_text()).get('hooks', {})
            if not isinstance(data, dict):
                raise ValueError('invalid hooks')
            result[backend] = {'status': 'configured' if data else 'missing', 'events': sorted(data),
                               'runtime_status': 'unknown', 'scope': 'project-file-only'}
        except (OSError, ValueError, AttributeError):
            result[backend] = {'status': 'invalid', 'runtime_status': 'unknown'}
    return result


def hosts(root):
    result = {}
    for name in backends.NAMES:
        adapter = backends.get(name)
        present = backends.installed(name)
        files = {}
        for rel in adapter.host_files:
            path = Path(root) / rel
            try:
                projects._safe_storage(path)
                files[rel] = 'present' if path.exists() else 'missing'
            except ValueError:
                files[rel] = 'invalid'
        result[name] = {'installed': present, 'version': backends.version(name) if present else None,
                        'files': files, 'observation': 'supported' if adapter.observed else 'unsupported',
                        'limitation': 'File presence only; runtime loading is not verified.'}
    return result


def diagnose(root):
    if not root:
        raise ValueError('explicit project root required')
    ctx = config.resolve_project(root)
    binaries = {}
    for name in ('claude', 'codex'):
        executable = shutil.which(name)
        item = {'installed': bool(executable), 'version': None}
        if executable:
            try:
                result = subprocess.run([executable, '--version'], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    item['version'] = result.stdout.strip()[:100]
            except (OSError, subprocess.TimeoutExpired):
                pass
        binaries[name] = item
    result = {'workspace': str(ctx.path), 'cli': binaries, 'hooks': hooks(ctx.path), 'hosts': hosts(ctx.path),
              'config_warnings': config.unsupported_settings()}
    try:
        result['observation'] = observation_status(root)
    except Exception as exc:
        result['observation'] = {'status': 'unavailable', 'error': type(exc).__name__}
    return result
