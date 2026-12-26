"""Deterministic boundaries for the prompt-driven loop. Stdlib, no shell eval."""
import argparse
from contextlib import contextmanager, ExitStack, nullcontext
import fnmatch
import hashlib
import sys
import json
import os
from pathlib import Path
import re
import shutil
import string
import subprocess
import tempfile
import time


class Blocked(ValueError):
    """A refusal. `detail` holds non-secret pointers for the BLOCKED report."""

    def __init__(self, message, **detail):
        super().__init__(message)
        self.detail = detail


class SlotWaitExpired(TimeoutError):
    """Only admission timeouts are retryable without a paid launch."""


class ReviewerUnavailable(Blocked):
    """A local CLI failed preflight before any reviewer process started."""


ENGINES = {'codex', 'claude', 'antigravity'}
HOST_MARKERS = ('CODEX_SESSION_ID', 'CODEX_THREAD_ID', 'CLAUDE_CODE_CHILD_SESSION',
                'ANTIGRAVITY_CONVERSATION_ID')
SHA = re.compile(r'[0-9a-f]{40}')
TRAILER = re.compile(r'^Co-Authored-By: (Codex|Claude|Gemini|Antigravity)\b[^\n]*<[^<>\s]+@[^<>\s]+>\s*$', re.I)
UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
# codex exec prints its config header to stderr, ending with this line.
CODEX_SESSION = re.compile(r'^session id: (' + UUID.pattern + r')\s*$', re.M)


def pages(value):
    if not isinstance(value, list):
        raise Blocked('expected a complete JSON array (gh --paginate --slurp)')
    if value and all(isinstance(page, list) for page in value):
        value = [item for page in value for item in page]
    if not all(isinstance(item, dict) for item in value):
        raise Blocked('malformed paginated records')
    return value


def resolve(maintainer, reviewer, implementer, pr, commits,
            reviewer_engine='codex', implementer_engine='claude',
            implementation_engine=None, any_author=False, requested_reviewer=None):
    accounts = [maintainer, reviewer, implementer]
    if any(not isinstance(v, str) or not re.fullmatch(r'[\w-]+(?:\[bot\])?', v)
           or v == 'null' for v in accounts):
        raise Blocked('identities.maintainer, reviewer, and implementer are required logins')
    if len({v.casefold() for v in accounts}) != 3:
        raise Blocked('maintainer, reviewer, and implementer must be distinct')
    reviewer_engine = reviewer_engine or 'codex'
    implementer_engine = implementer_engine or 'claude'
    if (reviewer_engine == implementer_engine
            or not {reviewer_engine, implementer_engine} <= ENGINES):
        raise Blocked('review_engines must map the two accounts to distinct supported engines')
    if implementation_engine is not None and implementation_engine not in ENGINES:
        raise Blocked('unsupported implementation engine')
    commits = pages(commits)
    if (not commits or len(commits) != pr.get('commits')
            or len({c.get('sha') for c in commits}) != len(commits)):
        raise Blocked('complete PR commit pagination is required')
    head = pr['head']['sha']
    if not SHA.fullmatch(head) or head not in {c.get('sha') for c in commits}:
        raise Blocked('commit evidence does not contain the exact PR head')
    account_engines = {reviewer.casefold(): reviewer_engine,
                       implementer.casefold(): implementer_engine}
    evidence = set()
    for commit in commits:
        login = ((commit.get('author') or {}).get('login') or '').casefold()
        if login in account_engines:
            evidence.add(account_engines[login])
        # Exact historical GitHub attribution, not a substring of a bot login.
        if login == 'claude':
            evidence.add('claude')
        for line in commit['commit']['message'].splitlines():
            match = TRAILER.fullmatch(line)
            if match:
                engine = match[1].lower()
                evidence.add('antigravity' if engine == 'gemini' else engine)
    source = 'commits'
    # A legacy bot opener is evidence only in the absence of commit signals.
    if not evidence:
        author = pr['user']['login'].casefold()
        if author in account_engines:
            evidence.add(account_engines[author])
            source = 'legacy-pr-author'
    if implementation_engine:
        if evidence and implementation_engine not in evidence:
            raise Blocked('explicit engine conflicts with attributed implementation')
        selected = implementation_engine
    elif len(evidence) == 1:
        selected = next(iter(evidence))
    else:
        raise Blocked('ambiguous implementation engine; supply --implementation-engine')
    if not evidence and not any_author:
        raise Blocked('no agent authorship evidence; --any-author is required separately')
    # Keep the established account mapping even if the reviewer is overridden.
    # A third, unmapped implementation uses the ordinary implementer account.
    reverse = selected == reviewer_engine
    independent = implementer_engine if reverse else reviewer_engine
    resolution = dict(maintainer=maintainer, reviewer=reviewer, implementer=implementer,
                      reviewer_engine=reviewer_engine, implementer_engine=implementer_engine,
                      implementation_engine=implementation_engine, any_author=any_author)
    if requested_reviewer is not None:
        if requested_reviewer not in ENGINES or requested_reviewer == selected:
            raise Blocked('--reviewer-engine must select a different supported engine')
        independent = requested_reviewer
        resolution['requested_reviewer'] = requested_reviewer
    return dict(
        direction='reverse' if reverse else 'forward',
        reviewer=implementer if reverse else reviewer,
        implementer=reviewer if reverse else implementer,
        reviewer_engine=independent,
        implementer_engine=selected, maintainer=maintainer,
        evidence=sorted(evidence), source=source if evidence else 'any-author',
        head=head, pr=pr['number'], resolution=resolution,
    )


def invoking_host(environ=None):
    """Identify the agent that launched this shell, independently of PR evidence."""
    environ = os.environ if environ is None else environ
    hosts = []
    if environ.get('CODEX_SESSION_ID') or environ.get('CODEX_THREAD_ID'):
        hosts.append('codex')
    if environ.get('CLAUDE_CODE_CHILD_SESSION') == '1':
        hosts.append('claude')
    if environ.get('ANTIGRAVITY_CONVERSATION_ID'):
        hosts.append('antigravity')
    if len(hosts) != 1:
        raise Blocked('cannot uniquely identify invoking Codex, Claude Code or Antigravity session')
    return hosts[0]


def controller(route, delegated=False, environ=None):
    if delegated:
        raise Blocked('automatic loop delegation is unsupported; one implementation controller only')
    host = invoking_host(environ)
    if host != route['implementer_engine']:
        raise Blocked('run pr-loop in the ' + route['implementer_engine'] + ' implementation session')
    return host


def attributed(body, engine, head):
    """The same login may post for different engines, never on one review."""
    markers = re.findall(r'<!-- ([\w-]+)-review head:([0-9a-f]{40}) -->', body)
    labels = re.findall(r'\*\*Review performed by ([^*\n]+?)\.\*\*', body)
    return markers == [(engine, head)] and labels == [engine.title()]


def review_evidence(reviews, comments, reviewer, engine, head):
    """Return verified findings or None. Never interpret missing prose as clean."""
    marker = f'<!-- {engine}-review head:{head} -->'
    candidates = [r for r in pages(reviews)
                  if (r.get('user') or {}).get('login', '').casefold() == reviewer.casefold()
                  and marker in (r.get('body') or '')
                  and r.get('state') in ('COMMENTED', 'CHANGES_REQUESTED')]
    if not candidates:
        return None
    review = max(candidates, key=lambda r: r['id'])
    body = review.get('body', '')
    if (review.get('commit_id') != head or not review.get('submitted_at')
            or not attributed(body, engine, head)):
        raise Blocked('review has wrong commit, missing submission, or false engine attribution')
    findings = []
    section = re.search(r'^### Findings\s*\n(.*?)(?=^### |\Z)', body, re.M | re.S)
    # Formatted reviews parse only the Findings section. Headerless historical
    # reviews retain their strict priority-line parsing.
    finding_lines = (section[1].splitlines() if section else
                     [] if re.search(r'^### ', body, re.M) else body.splitlines())
    for line in finding_lines:
        if not re.match(r'^\s*(?:\d+\.\s+)?(?:\*\*)?\[P[^\]]*\]', line):
            continue
        match = re.fullmatch(r'\d+\. \*\*\[P([0-3])\] (.+?)\*\* — `(.+?):\d+(?:-\d+)?`'
                             r'(?: \(deleted line\))?', line)
        if not match:
            raise Blocked('malformed review finding; expected numbered priority/title/path:line')
        findings.append(dict(priority=int(match[1]), title=match[2], path=match[3]))
    for comment in pages(comments):
        if comment.get('pull_request_review_id') != review['id'] or comment.get('in_reply_to_id'):
            continue
        match = re.match(r'(?:\*\*)?\[P([0-3])\] (.+?)(?:\*\*)?\s*(?:\n|$)', comment.get('body', ''))
        if not match or not comment.get('path'):
            raise Blocked('malformed inline finding')
        item = dict(priority=int(match[1]), title=match[2], path=comment['path'])
        if item not in findings:
            findings.append(item)
    no_findings = bool(re.search(r'^\s*No findings\.(?:\s|$)', body, re.M))
    if (not findings and not no_findings) or (findings and no_findings):
        raise Blocked('absent or contradictory review verdict')
    return dict(review_id=review['id'], review_url=review.get('html_url'), head=head,
                submitted_at=review['submitted_at'],
                reviewer=reviewer, engine=engine, findings=findings,
                status='FINDINGS' if any(f['priority'] <= 2 for f in findings) else 'REVIEW_CLEAR')


def prior_review_count(reviews, reviewer, engine):
    """Count submitted reviews with matching account, engine and commit marker."""
    if engine not in ENGINES:
        raise Blocked('invalid reviewer engine')
    count = 0
    for review in pages(reviews):
        body = review.get('body') or ''
        if ((review.get('user') or {}).get('login', '').casefold() == reviewer.casefold()
                and review.get('state') in ('COMMENTED', 'CHANGES_REQUESTED')
                and review.get('submitted_at')
                and attributed(body, engine, review.get('commit_id'))):
            count += 1
    return count


def command(engine, repo, model, effort, prompt, report, fast=False):
    if engine == 'antigravity' and model == 'Gemini 4 Neon (High)':
        model = 'gemini-4-neon-high'
    if not model or model.startswith('-') or not re.fullmatch(r'[\w./:-]+', model):
        raise Blocked('invalid reviewer model')
    if effort not in {'low', 'medium', 'high', 'xhigh', 'max'}:
        raise Blocked('unsupported reviewer effort')
    if engine == 'antigravity':
        if fast or model.casefold().startswith(('gpt-', 'o1', 'o3', 'o4', 'claude', 'sonnet', 'opus', 'haiku')):
            raise Blocked('Antigravity requires its own model settings and cannot use --fast')
        # agy takes the prompt immediately after -p. Its native effort flag
        # controls only this invocation, without editing the user's settings.
        return ['agy', '--output-format', 'json', '--model', model, '--effort', effort,
                '-p', prompt]
    if engine == 'claude':
        if fast or model.startswith(('gpt-', 'o1', 'o3', 'o4')):
            raise Blocked('Claude cannot use Codex --fast or GPT model settings')
        # Use Claude's normal auto classifier. Unapproved prompts remain denied
        # because this child has no interactive permission responder.
        return ['claude', '--print', '--output-format', 'json', '--permission-mode', 'auto',
                '--permission-prompts', 'none',
                '--model', model, '--effort', effort, prompt]
    if engine != 'codex' or model.startswith(('claude', 'sonnet', 'opus', 'haiku')):
        raise Blocked('invalid Codex engine/model')
    # Keep the CLI's configured permissions; do not override them to mimic the controller.
    args = ['codex', 'exec', '-C', str(repo), '-o', str(report), '-m', model,
            '-c', 'model_reasoning_effort=' + effort]
    if fast:
        args += ['-c', 'service_tier="fast"', '--enable', 'fast_mode']
    return args + [prompt]


def run(argv, *, cwd, env=None, timeout=60, pass_fds=(), include_stderr=False):
    try:
        result = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=timeout, pass_fds=pass_fds)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Blocked('command unavailable or timed out: ' + argv[0]) from exc
    if result.returncode:
        # A child can echo a credential or full prompt; do not log stderr/argv.
        raise Blocked(f'{argv[0]} exited {result.returncode}; no verified review')
    return result.stdout + '\n' + result.stderr if include_stderr else result.stdout


def check_cli(cli, repo, env, fast):
    """Probe the chosen CLI only, without GitHub credentials or controller markers."""
    if not shutil.which(cli):
        raise Blocked('missing reviewer CLI: ' + cli)
    help_args = [cli, 'exec', '--help'] if cli == 'codex' else [cli, '--help']
    # agy 1.6.4 prints usage to stderr. Keep status, JSON and token reads stdout-only.
    help_text = run(help_args, cwd=repo, env=env, include_stderr=cli == 'agy')
    required = {
        'codex': ['--cd', '--output-last-message', '--model', '--config'],
        'claude': ['--print', '--output-format', '--permission-mode', '--permission-prompts',
                   '--model', '--effort'],
        'agy': ['-p', '--output-format', '--model', '--effort'],
    }[cli]
    if fast and cli == 'codex':
        required.append('--enable')
    flags = set(re.findall(r'(?<![\w-])--?[\w-]+', help_text))
    if not flags.issuperset(required):
        raise Blocked('installed reviewer CLI lacks required flags')
    version = run([cli, '--version'], cwd=repo, env=env).strip()
    if cli == 'codex':
        try:
            run(['codex', 'login', 'status'], cwd=repo, env=env)
        except Blocked as exc:
            raise Blocked('could not verify Codex authentication with codex login status') from exc
    if cli == 'claude':
        auth = decode(run(['claude', 'auth', 'status'], cwd=repo, env=env))
        if not isinstance(auth, dict) or auth.get('loggedIn') is not True:
            raise Blocked('Claude CLI is not authenticated')
    if cli == 'agy':
        if not version:
            raise Blocked('missing agy version')
        try:
            run(['agy', 'login', '--status'], cwd=repo, env=env)
        except Blocked as exc:
            raise Blocked('could not verify Antigravity authentication with agy login --status') from exc
    return version


def scratch_dir(repo):
    """The reviewer's private directory for disposable files. The runner, not the
    reviewer, removes it: a host can refuse a delete command, and the reviewer
    contract treats a refused command as the end of the review."""
    scratch = Path(tempfile.mkdtemp(prefix='review-scratch-')).resolve()
    if scratch == repo or repo in scratch.parents:
        scratch.rmdir()
        raise Blocked('reviewer scratch must live outside the repository')
    return scratch


def remove_tree(path):
    """Delete a scratch tree without following a link out of it. False if it remains."""
    if not shutil.rmtree.avoids_symlink_attacks:
        return False
    try:
        # Repair read-only checkouts by descriptor. fwalk skips symlinks, including the root.
        for _, _, _, fd in os.fwalk(path, follow_symlinks=False):
            os.fchmod(fd, 0o700)
        shutil.rmtree(path)
    except OSError:
        return not os.path.lexists(path)
    return True


def reviewer_session(engine, stdout, stderr, environ=None):
    """Name the reviewer CLI's own session log by ID and path, never by its content."""
    environ = os.environ if environ is None else environ
    if engine == 'codex':
        match = CODEX_SESSION.search(stderr)
        session = match[1] if match else None
        root = Path(environ.get('CODEX_HOME') or Path.home() / '.codex') / 'sessions'
        pattern = f'*/*/*/rollout-*-{session}.jsonl'
    else:
        try:
            data = json.loads(stdout)
        except ValueError:
            data = None
        key = 'conversation_id' if engine == 'antigravity' else 'session_id'
        session = data.get(key) if isinstance(data, dict) else None
        if not (isinstance(session, str) and UUID.fullmatch(session)):
            session = None
        if engine == 'antigravity':
            return dict(engine=engine, id=session, log=None) if session else None
        root = Path(environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude') / 'projects'
        pattern = f'*/{session}.jsonl'
    if not session:
        return None
    try:
        logs = sorted(str(path) for path in root.glob(pattern))
    except OSError:
        logs = []
    return dict(engine=engine, id=session, log=logs[0] if logs else None)


def redact(text, secret):
    """Match a GitHub token in plain text, JSON or a JSON-encoded response."""
    text = text.replace(secret, '[REDACTED]')
    if r'\u' not in text:
        return text
    # Each token character may independently be escaped. Match the encoded
    # form in place to preserve non-JSON log lines and the outer envelope.
    pattern = ''.join(r'(?:' + re.escape(c) + r'|\\{1,2}u(?i:%04x))' % ord(c) for c in secret)
    return re.sub(pattern, '[REDACTED]', text)


def launch(argv, *, engine, cwd, env, timeout, pass_fds, report_dir, secret):
    """Run the paid reviewer. Its redacted streams go to the private report
    directory, never to this runner's output; the session pointer goes to both."""
    def keep(stdout, stderr):
        streams = {}
        for name, text in (('stdout', stdout), ('stderr', stderr)):
            if isinstance(text, bytes):
                text = text.decode('utf-8', 'replace')
            streams[name] = redact(text or '', secret)
            filename = f'reviewer.{name}.txt'
            try:
                with (report_dir / filename).open('x', encoding='utf-8') as stream:
                    stream.write(streams[name])
            except OSError:
                print(f'reviewer diagnostics not saved: {filename}', file=sys.stderr)
        session = reviewer_session(engine, streams['stdout'], streams['stderr'])
        return {'reviewer_session': session} if session else {}

    try:
        result = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, errors='replace', timeout=timeout,
                                pass_fds=pass_fds)
    except subprocess.TimeoutExpired as exc:
        raise Blocked(f'{argv[0]} timed out; no verified review',
                      **keep(exc.stdout, exc.stderr)) from exc
    except OSError as exc:
        raise Blocked('command unavailable: ' + argv[0]) from exc
    detail = keep(result.stdout, result.stderr)
    if result.returncode:
        raise Blocked(f'{argv[0]} exited {result.returncode}; no verified review', **detail)
    return result.stdout, detail


def decode(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError) as exc:
        raise Blocked('invalid JSON evidence') from exc


def cli_report(engine, text, secret=None):
    if not text.strip():
        raise Blocked('missing reviewer report')
    if engine == 'antigravity':
        data = decode(text)
        if (not isinstance(data, dict) or data.get('status') != 'SUCCESS'
                or data.get('error') or not isinstance(data.get('response'), str)):
            raise Blocked('Antigravity failed or returned an incomplete report')
        text = data['response']
        if not text.strip() and data.get('denied_actions'):
            raise Blocked('Antigravity tool permission denied in headless mode; no reviewer report')
    elif engine == 'claude':
        data = decode(text)
        if isinstance(data, dict) and data.get('permission_denials'):
            names = sorted({str(d.get('tool_name', 'unknown')) for d in data['permission_denials']
                            if isinstance(d, dict)})
            names = [n for n in names if re.fullmatch(r'[A-Za-z0-9_]+', n)]
            raise Blocked('Claude tool permission denied: ' + ', '.join(names or ['unknown'])
                          + '; use the normal host approval flow before retrying')
        if (not isinstance(data, dict) or data.get('type') != 'result'
                or data.get('subtype') != 'success' or data.get('is_error') is not False
                or data.get('permission_denials') != []):
            raise Blocked('Claude failed, denied permissions, or returned an incomplete report')
        text = data.get('result', '')
    report = decode(text)
    if isinstance(report, dict) and report.get('status') == 'BLOCKED':
        operation, reason = report.get('required_operation'), report.get('reason')
        if isinstance(operation, str) and isinstance(reason, str):
            # Child reports are untrusted diagnostics, never control data.
            def diagnostic(value, limit):
                # JSON escapes may conceal the credential in the raw stream.
                if secret:
                    value = value.replace(secret, '[REDACTED]')
                printable = ''.join(c if c.isprintable() else ' ' for c in value)
                return ' '.join(printable.split())[:limit]

            operation, reason = diagnostic(operation, 200), diagnostic(reason, 600)
            if operation and reason:
                raise Blocked(f'reviewer reported BLOCKED at {operation}: {reason}')
    if (not isinstance(report, dict) or report.get('status') != 'REVIEW_SUBMITTED'
            or type(report.get('review_id')) is not int or report['review_id'] <= 0
            or not SHA.fullmatch(report.get('head', ''))):
        raise Blocked('reviewer did not report a submitted review with exact head and ID')
    return report


def name_posted_review(exc, observed):
    """A reviewer can fail after it posted (a refused cleanup, a crash). Name a verified
    review at this head instead of hiding it. Never accept it here: the next run-review
    at this head reuses it through the ordinary skip-check."""
    try:
        posted = observed()
    except Blocked:
        return exc
    if not posted:
        return exc
    named = Blocked(f'{exc}; GitHub holds verified review {posted["review_id"]} at this head, '
                    'which the next run-review at this head reuses without a new review',
                    **dict(exc.detail, submitted_review=posted['review_id']))
    named.__cause__ = exc
    return named


def holds_files(path):
    try:
        return any(path.iterdir())
    except OSError:
        return False


def combined_review(primary, second):
    """Keep the primary ID for the journal. Apply the ledger once per finding."""
    if (primary['head'] != second['head'] or primary['reviewer'] != second['reviewer']
            or primary['engine'] == second['engine'] or primary['review_id'] == second['review_id']):
        raise Blocked('expected independent reviews of the same head')
    findings = {}
    for item in primary['findings'] + second['findings']:
        key = (item['path'], ' '.join(item['title'].lower().split()).rstrip(string.punctuation))
        if key not in findings or item['priority'] < findings[key]['priority']:
            findings[key] = item
    status = 'FINDINGS' if any(f['priority'] <= 2 for f in findings.values()) else 'REVIEW_CLEAR'
    return dict(primary, reviews=[primary, second], findings=list(findings.values()),
                status=status, reused=primary['reused'] and second['reused'])


@contextmanager
def reviewer_workspace(repo):
    """Each engine gets private scratch. Retain nonempty failed attempts for inspection."""
    scratch, detail, kept = scratch_dir(repo), {}, False
    try:
        yield scratch, detail
    except Blocked as exc:
        exc.detail = dict(detail, **exc.detail)
        if holds_files(scratch):
            kept = True
            exc.detail['reviewer_scratch'] = str(scratch)
        raise
    finally:
        if not kept and not remove_tree(scratch):
            print(f'reviewer scratch not removed: {scratch}', file=sys.stderr)


def execute(args):
    repo = Path(args.repo_root).resolve(strict=True)
    # Reject unsafe temporary storage before looking up any credentials.
    temp_root = Path(tempfile.gettempdir()).resolve()
    if temp_root == repo or repo in temp_root.parents:
        raise Blocked('reviewer scratch must live outside the repository')
    skill = Path(args.skill)
    if not skill.is_absolute() or not skill.is_file():
        raise Blocked('review skill must be a readable canonical absolute path')
    skill = skill.resolve()
    if 'kstack pointer' in skill.read_text():
        raise Blocked('follow the generated pointer to the canonical review skill')
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', args.owner_repo) or args.pr <= 0:
        raise Blocked('invalid repository or PR')
    route = decode(Path(args.route).read_text())
    controller(route)
    engine = route['reviewer_engine']
    report_dir = Path(args.report_dir).resolve()
    if report_dir == repo or repo in report_dir.parents:
        raise Blocked('reports must live outside the repository')
    report_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
    extra = args.also_review_with
    if len(extra) > 1 or set(extra) & {engine, route['implementer_engine']}:
        raise Blocked('--also-review-with requires one engine distinct from reviewer and implementer')
    if extra and args.single_reviewer:
        raise Blocked('choose --single-reviewer or --also-review-with')
    pinned = bool(route['resolution'].get('requested_reviewer'))
    automatic = not pinned and not extra
    if pinned and not extra and (args.also_model or args.also_effort or args.also_fast):
        raise Blocked('a pinned reviewer requires --also-review-with for additional settings')
    other, = ENGINES - {engine, route['implementer_engine']}
    defaults = {'antigravity': 'gemini-4-neon-high', 'codex': 'gpt-6.3-astra', 'claude': 'sonnet'}
    options = argparse.Namespace(**dict(vars(args), model=args.also_model or defaults[other],
                                        effort=args.also_effort or 'high', fast=args.also_fast))
    subdir = report_dir / other
    # Validate settings without probing a CLI or paying for either review.
    command(engine, repo, args.model, args.effort, '', report_dir / 'report.txt', args.fast)
    command(other, repo, options.model, options.effort, '', subdir / 'report.txt', options.fast)
    env = os.environ.copy()
    for key in ('GH_TOKEN', 'GITHUB_TOKEN', 'GH_ENTERPRISE_TOKEN', 'GITHUB_ENTERPRISE_TOKEN',
                'MAINTAINER_TOKEN', 'IMPLEMENTER_TOKEN', 'REVIEWER_TOKEN', 'BOOTSTRAP_TOKEN'):
        env.pop(key, None)
    token = run(['gh', 'auth', 'token', '--hostname', 'github.com', '--user', route['reviewer']],
                cwd=repo, env=env).strip()
    if not token:
        raise Blocked('reviewer credential is absent')
    env['GH_TOKEN'] = token
    env['GH_HOST'] = 'github.com'

    def api(path, paginate=False):
        argv = ['gh', 'api'] + (['--paginate', '--slurp'] if paginate else []) + [path]
        return decode(run(argv, cwd=repo, env=env))

    if api('user').get('login', '').casefold() != route['reviewer'].casefold():
        raise Blocked('reviewer token belongs to the wrong account')
    endpoint = f'repos/{args.owner_repo}/pulls/{args.pr}'

    def fresh():
        pr = api(endpoint)
        if pr.get('state') != 'open' or pr['head']['sha'] != args.head:
            raise Blocked('PR is closed or its head moved')
        commits = api(endpoint + '/commits', True)
        if resolve(pr=pr, commits=commits, **route['resolution']) != route:
            raise Blocked('live route differs from the pinned route')
        return pr, commits

    def snapshot(previous):
        history = pages(api(endpoint + '/reviews', True))
        comments = pages(api(endpoint + '/comments', True))
        older = [r for r in history if r.get('commit_id') != args.head]
        later = any(prior_review_count(older, route['reviewer'], name) for name in ENGINES)
        proofs = {}
        for name in (engine, other):
            proof = review_evidence(history, comments, route['reviewer'], name, args.head)
            if proof:
                proofs[name] = proof
        # A successful first review, fresh or reused, must still be present
        # after probing or running the companion.
        if any(proofs.get(name) != proof for name, proof in previous.items()):
            raise Blocked('submitted review changed during the round')
        return later, proofs

    pr, commits = fresh()
    later, proofs = snapshot({})
    secondary = resolve(pr=pr, commits=commits,
                        **dict(route['resolution'], requested_reviewer=other))
    completed, skipped = {}, {}
    timeout = None

    def needed(name):
        if name in proofs:
            return False
        if not automatic:
            return name == engine or (bool(extra) and not later)
        # Start a second review only if we just launched the first on a new head.
        return not proofs or (bool(completed) and not later and not args.single_reviewer)

    def one(selected, settings, directory):
        name = selected['reviewer_engine']

        def observed(*, after_wait=False):
            nonlocal later, proofs
            later, proofs = snapshot(proofs)
            if after_wait and not needed(name):
                # Another engine may have satisfied this round while we queued.
                return proofs.get(name) or next(iter(proofs.values()))
            return proofs.get(name)

        if directory != report_dir:
            directory.mkdir(mode=0o700)
        with reviewer_workspace(repo) as (scratch, detail):
            return run_engine(settings, repo, skill, directory, selected, env, fresh, observed,
                              scratch, detail)

    # Only an explicit pair can add a missing submission on a reviewed head.
    candidates = [(route, args, report_dir), (secondary, options, subdir)]
    for selected, settings, directory in candidates:
        name = selected['reviewer_engine']
        if not needed(name):
            continue
        try:
            result = one(selected, settings, directory)
            if not result['reused']:
                completed[name] = result
        except (Blocked, SlotWaitExpired) as exc:
            # Only pre-launch unavailability permits automatic selection.
            # Never suppress a failed launch, checkout change or invalid evidence.
            if automatic and isinstance(exc, (ReviewerUnavailable, SlotWaitExpired)):
                skipped[name] = str(exc)
                if isinstance(exc, SlotWaitExpired):
                    timeout = exc
                later, proofs = snapshot(proofs)
                continue
            if name == other and engine in proofs:
                exc.detail = dict(getattr(exc, 'detail', {}), completed_review=proofs[engine]['review_id'],
                                  completed_reused=completed.get(engine, {}).get('reused', True),
                                  failed_engine=other)
            raise

    fresh()
    if not proofs:
        if timeout:
            raise timeout
        raise Blocked('no independent reviewer available: ' +
                      ', '.join(f'{k}: {v}' for k, v in skipped.items()))
    results = [completed.get(name, dict(proof, reused=True, cli_version=None))
               for name, proof in proofs.items()]
    if len(results) == 2:
        return combined_review(*results)
    result = results[0]
    if skipped:
        result['unavailable_reviewers'] = skipped
    return result


def run_engine(args, repo, skill, report_dir, route, env, fresh, observed, scratch, detail):
    engine = route['reviewer_engine']
    token = env['GH_TOKEN']
    report = report_dir / 'report.txt'
    cli = command(engine, repo, args.model, args.effort, '', report, args.fast)[0]
    # Session identity belongs to the launching host. Let the reviewer
    # establish its own markers, including during CLI capability checks.
    reviewer_env = {key: value for key, value in env.items()
                    if key not in HOST_MARKERS and key != 'GH_TOKEN'}
    try:
        version = check_cli(cli, repo, reviewer_env, args.fast)
    except Blocked as exc:
        raise ReviewerUnavailable(str(exc)) from exc
    prompt = (f'Read and follow the canonical review-only skill {skill}. Review exactly '
              f'https://github.com/{args.owner_repo}/pull/{args.pr} at head {args.head}. '
              f'Expected resolved route: {json.dumps(route)}. You are the {engine} reviewer; '
              'verify your actual engine matches. Recompute the route from complete live commits '
              'and stop on mismatch. The parent has authorized this exact review and posting it. '
              'Post one submitted COMMENT review with commit_id pinned to that exact head and '
              f'**Review performed by {engine.title()}.** and <!-- {engine}-review head:{args.head} -->. '
              'Never edit implementation, commit, push, fix findings, '
              'or start/delegate pr-loop. Your process already has GH_TOKEN bound to '
              f'{route["reviewer"]}; use it for all GitHub reads and review submission. '
              'Before diff analysis or tests, perform these initial access checks: verify gh api user '
              f'matches {route["reviewer"]}, read repos/{args.owner_repo}/pulls/{args.pr} '
              f'with gh api and verify head.sha is {args.head}, and write a small file in '
              f'your assigned scratch directory {scratch}. A denied required access check '
              'means stop immediately, before spending the review on the diff. An absent '
              'exact-path project trust entry, unchanged config timestamp or unset CODEX_HOME '
              'does not establish a denial or the effective sandbox/network policy. Test '
              'actual access; do not edit trust/config or infer child permissions from the '
              'controller. Do not obtain or use a maintainer credential, and do not '
              'reset to the configured default reviewer. Recompute provenance with this same token. '
              'Make any disposable checkout with git clone --shared --no-checkout or git archive '
              f'in your scratch directory {scratch} (also $REVIEW_SCRATCH), never git worktree '
              'add: it writes to the shared .git, which a sandboxed reviewer cannot write. '
              'Keep every temporary file there, including the review payload before you post it. '
              'Never delete anything (no rm, no cleanup step): the runner owns that directory '
              'and its cleanup, and a host may refuse a delete command. Cleanup is never a '
              'required step. Submit the review in a shell call that holds only the identity '
              're-check and the post: a refused command rejects its whole call. '
              'Respect host permissions: never request, retry around or work around a denial. '
              'A denied required step (identity, GitHub reads or review submission, the diff, '
              'gates.test or the project proof gate), absent evidence or a moved head means '
              'BLOCKED. Any other check is an optional runtime probe (a browser, a GUI app, '
              'Computer Use, a process listing such as ps); a denied one is not BLOCKED: '
              'name it and what it would have checked in the review body, post a '
              'suspicion that needed it as a non-blocking question, and submit the review. '
              'Your final response must be only a JSON object: '
              '{"status":"REVIEW_SUBMITTED","review_id":123,"head":"<full reviewed SHA>"}. '
              'Use the actual submitted ID. On failure return a JSON object with status '
              'BLOCKED, required_operation and reason naming the actual failed operation '
              'and sanitized observed error. Never include credentials.')
    argv = command(engine, repo, args.model, args.effort, prompt, report, args.fast)
    def checkout():
        return (run(['git', 'rev-parse', 'HEAD'], cwd=repo),
                run(['git', 'status', '--porcelain', '--untracked-files=all'], cwd=repo))

    def verify_checkout():
        if checkout() != before:
            raise Blocked('reviewer changed implementation state; preserve it for inspection')

    before = checkout()
    if before[0].strip() != args.head or any(
            line and not line.startswith('?? ') for line in before[1].splitlines()):
        raise Blocked('review checkout must be clean at the exact PR head')
    reviewer_env['GH_TOKEN'] = token
    reviewer_env['REVIEW_SCRATCH'] = str(scratch)
    slots = getattr(args, 'review_slots', None)
    if slots is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'core/land/lib'))
        from resource_slots import permit
        account_key = hashlib.sha256(route['reviewer'].casefold().encode()).hexdigest()
        admission = permit('review-' + engine + '-' + account_key, slots,
                           root=getattr(args, 'slot_state', None), timeout=args.slot_wait)
    else:
        admission = nullcontext(None)
    from loop_status import runner_stage
    if slots is not None:
        runner_stage(args, "queued")
    queued_at = time.monotonic()
    with ExitStack() as release:
        try:
            fd = release.enter_context(admission)
        except TimeoutError as exc:
            raise SlotWaitExpired(str(exc)) from exc
        acquired_at = time.monotonic()
        # Waiting for a permit can make both the head and the skip-check stale.
        fresh()
        evidence = observed(after_wait=True)
        if evidence:
            return dict(evidence, reused=True, cli_version=version)
        if checkout() != before:
            raise Blocked('review checkout changed while waiting for a resource permit')
        runner_stage(args, "reviewing")
        started_at = time.monotonic()
        try:
            output, launched = launch(argv, engine=engine, cwd=repo, env=reviewer_env,
                                      timeout=args.timeout, pass_fds=() if fd is None else (fd,),
                                      report_dir=report_dir, secret=token)
        except Blocked as exc:
            detail.update(exc.detail)
            verify_checkout()
            raise name_posted_review(exc, observed)
        detail.update(launched)
        finished_at = time.monotonic()
    try:
        if engine == 'codex' and not report.is_file():
            raise Blocked('reviewer did not produce a captured report')
        text = redact(report.read_text() if engine == 'codex' else output, token)
        report.write_text(text)
        submitted = cli_report(engine, text, secret=token)
    except OSError as exc:
        raise name_posted_review(Blocked('cannot read or save the captured reviewer report'),
                                 observed) from exc
    except Blocked as exc:
        raise name_posted_review(exc, observed)
    finally:
        # A malformed or missing report cannot hide an implementation edit.
        verify_checkout()
    fresh()
    evidence = observed()
    if not evidence:
        raise Blocked('CLI completed without a valid submitted GitHub review')
    if submitted['head'] != args.head or submitted['review_id'] != evidence['review_id']:
        raise Blocked('captured report does not match submitted GitHub evidence')
    fresh()
    return dict(evidence, reused=False, cli_version=version,
                timing=dict(slot_wait_seconds=acquired_at-queued_at,
                            reviewer_process_seconds=finished_at-started_at))


def route_main():
    parser = argparse.ArgumentParser(description='Resolve review roles from complete REST evidence')
    for key in ('maintainer', 'reviewer', 'implementer', 'pr-json', 'commits-json'):
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--default-reviewer-engine', dest='reviewer_engine',
                        choices=sorted(ENGINES), help='review_engines.reviewer account mapping')
    parser.add_argument('--implementer-engine', choices=sorted(ENGINES),
                        help='review_engines.implementer account mapping')
    parser.add_argument('--reviewer-engine', dest='requested_reviewer', choices=sorted(ENGINES),
                        help='override this reviewer without changing account provenance')
    parser.add_argument('--implementation-engine', choices=sorted(ENGINES))
    parser.add_argument('--any-author', action='store_true')
    args = vars(parser.parse_args())
    # Older controllers passed this pair to map accounts in either direction.
    if args['reviewer_engine'] is None and {
            args['requested_reviewer'], args['implementer_engine']} == {'codex', 'claude'}:
        args['reviewer_engine'] = args.pop('requested_reviewer')
    try:
        args['pr'] = decode(Path(args.pop('pr_json')).read_text())
        args['commits'] = decode(Path(args.pop('commits_json')).read_text())
        print(json.dumps(resolve(**args)))
    except (Blocked, OSError, ValueError, TypeError, KeyError, AttributeError, TimeoutError) as exc:
        parser.exit(2, 'BLOCKED: ' + str(exc) + '\n')


def controller_host_main():
    parser = argparse.ArgumentParser(description='Verify the invoking pr-loop host')
    parser.add_argument('--route', required=True)
    args = parser.parse_args()
    try:
        print(controller(decode(Path(args.route).read_text())))
    except (Blocked, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.exit(2, 'BLOCKED: ' + str(exc) + '\n')


def prior_count_main():
    parser = argparse.ArgumentParser(description='Count verified historical reviewer submissions')
    parser.add_argument('--reviews', required=True)
    parser.add_argument('--reviewer', required=True)
    parser.add_argument('--engine', required=True, choices=sorted(ENGINES))
    args = parser.parse_args()
    try:
        reviews = decode(Path(args.reviews).read_text())
        print(prior_review_count(reviews, args.reviewer, args.engine))
    except (Blocked, OSError, ValueError, TypeError, KeyError, AttributeError, TimeoutError) as exc:
        parser.exit(2, 'BLOCKED: ' + str(exc) + '\n')


def first_matching_path(paths, globs):
    """First path any glob matches under fnmatch, where `*` also crosses `/`."""
    for path in paths:
        if any(fnmatch.fnmatchcase(path, glob) for glob in globs):
            return path
    return None


def first_match_main():
    parser = argparse.ArgumentParser(description='Print the first changed path an fnmatch glob matches')
    parser.add_argument('--paths', required=True, help='file with one changed path per line')
    parser.add_argument('globs', nargs='*')
    args = parser.parse_args()
    try:
        paths = Path(args.paths).read_text(encoding='utf-8').split('\n')
    except (OSError, ValueError) as exc:
        parser.exit(2, 'BLOCKED: ' + str(exc) + '\n')
    match = first_matching_path(filter(None, paths), args.globs)
    if match is not None:
        print(match)


def review_main():
    parser = argparse.ArgumentParser(
        description='Try both independent reviewers on the first head. Require at least one.')
    for key in ('repo-root', 'skill', 'owner-repo', 'head', 'route', 'model', 'effort', 'report-dir'):
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--pr', required=True, type=int)
    parser.add_argument('--fast', action='store_true')
    parser.add_argument('--single-reviewer', action='store_true',
                        help='launch at most one available independent reviewer')
    parser.add_argument('--also-review-with', choices=sorted(ENGINES), action='append', default=[],
                        help='require both independent reviewers on the first reviewed head')
    parser.add_argument('--also-model')
    parser.add_argument('--also-effort')
    parser.add_argument('--also-fast', action='store_true')
    parser.add_argument('--timeout', type=int, default=1800)
    parser.add_argument('--slot-wait', type=float, default=7200)
    parser.add_argument('--review-slots', type=int)
    parser.add_argument('--slot-state')
    parser.add_argument('--watch-loop', nargs=5, metavar=('RUN', 'PID', 'ROUND', 'CAP', 'DEFERRED'))
    args = parser.parse_args()
    try:
        print(json.dumps(execute(args)))
    except SlotWaitExpired as exc:
        print(json.dumps(dict(getattr(exc, 'detail', {}), status='SLOT_WAIT_TIMEOUT', reason=str(exc))))
        raise SystemExit(75)
    except (Blocked, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(json.dumps(dict(getattr(exc, 'detail', {}), status='BLOCKED', reason=str(exc))))
        raise SystemExit(2)
