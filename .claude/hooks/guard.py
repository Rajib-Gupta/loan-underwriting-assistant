#!/usr/bin/env python3
"""Security guard for Claude Code (PreToolUse hook).

Runs before every tool call, including calls made by subagents. A risky call returns
"ask", so the owner must approve it. A safe call prints nothing and follows the normal
permission flow. It prefers asking too often over missing something.

It is a safety net, not a sandbox: it reads command text, so it cannot see what a script
file does once it runs.
"""

from __future__ import annotations  # also runs on the Python 3.9 that macOS ships

import json
import re
import sys

I = re.IGNORECASE
# The rest of one simple command: stops at ; | & and new lines.
REST = r"[^;|&\n]*"
# A program name at the start of a word, also as /bin/name or \name.
START = r"(?:^|[\s;&|()`'\"/\\{])"


def program(names: str) -> str:
    return START + r"(?:" + names + r")(?=$|[\s;&|)'\"`])"


SQL_WRITE = re.compile(
    r"\b(?:delete\s+from|insert\s+into|merge\s+into|replace\s+into|truncate\s+(?:table\s+)?\w"
    r"|update\s+[\w.\"`\[\]]+\s+(?:as\s+\w+\s+)?set\b"
    r"|(?:drop|alter|create)\s+(?:or\s+replace\s+)?(?:unique\s+)?"
    r"(?:table|database|schema|index|view|role|user|extension|function|trigger|type|sequence|policy)"
    r"|grant\s+\w+|revoke\s+\w+|copy\s+\w+\s+from)",
    I,
)

DB_CLIENT = re.compile(
    program(r"psql|pgcli|mysql|mariadb|sqlite3|mongosh|mongo|redis-cli|duckdb"), I
)
# Inline read-only query, e.g. psql -c "SELECT ..." or psql -c "\dt"
DB_READ = re.compile(r"(?:-c|--command[= ])\s*['\"]\s*(?:select\b|show\b|explain\s+select\b|\\d)", I)

COMMAND_RULES: list[tuple[str, str]] = [
    ("git history or remote change",
     r"\bgit\b" + REST + r"\s(?:commit|push|merge|rebase|cherry-pick|revert|am|tag|pull|commit-tree|"
     r"update-ref|filter-branch|filter-repo)\b"),
    ("git command that can discard work",
     r"\bgit\b" + REST + r"\s(?:reset|clean|restore|checkout|switch|stash|rm|branch\s+" + REST + r"-[dDmM]\b|"
     r"worktree\s+remove|config|remote\s+(?:add|set-url|remove|rm)|reflog\s+(?:expire|delete)|gc)\b"),
    ("GitHub change",
     program("gh") + REST + r"\b(?:create|merge|delete|edit|close|reopen|comment|review|upload|set|run|rerun|"
     r"cancel|enable|disable|login|logout|refresh|token|api|sync|fork|rename|archive|transfer)\b"),
    ("package install or removal",
     program(r"npm|pnpm|yarn|bun") + REST
     + r"\s(?:i|in|ins|install|ci|add|create|init|dlx|x|exec|update|upgrade|up|remove|rm|uninstall|un|link|"
     r"install-test|it|import|dedupe|rebuild|publish)\b"),
    ("package install or removal", START + r"yarn\s*(?:$|[;&|\n])"),
    ("running a downloaded package", program(r"npx|bunx|pnpx|uvx|pipx")),
    ("package install or removal", r"\bpip3?(?:\.\d+)?\s+" + REST + r"\b(?:install|uninstall|download)\b"),
    ("package install or removal",
     program("uv") + REST + r"\s(?:add|remove|sync|lock|venv|pip|tool|self|python\s+(?:install|uninstall)|"
     r"publish|--with(?:-\w+)*)\b"),
    ("package install or removal",
     program(r"brew|apt|apt-get|yum|dnf|apk|port|mas|poetry|conda|mamba|gem|cargo|go|composer|corepack|"
             r"nvm|fnm|volta|pyenv|asdf|mise")
     + REST + r"\s(?:install|reinstall|uninstall|add|remove|rm|upgrade|update|get|tap|bundle|enable|prepare|"
     r"use|i|global|sync|autoremove|purge)\b"),
    ("hook or plugin install", program("pre-commit") + REST + r"\b(?:install|uninstall|autoupdate)\b"),
    ("Claude configuration change", program("claude") + REST + r"\b(?:mcp|plugin|config|install|update)\b"),
    ("running a script straight from the internet",
     r"\b(?:curl|wget)\b[^\n]*(?:\|\s*(?:sudo\s+)?(?:env\s+)?(?:ba|z|da)?sh\b|\|\s*(?:sudo\s+)?python|\|\s*node)"),
    ("running a script straight from the internet", r"(?:<\(|\$\()\s*(?:curl|wget)\b"),
    ("file download", program("wget") + r"|" + program("curl") + REST + r"\s(?:-\w*[oO]\b|--output|--remote-name)"),
    ("Docker images or containers being pulled, built or run",
     r"\bdocker\b" + REST + r"\s(?:pull|run|build|buildx|up|create|exec|load|import|login|push)\b"),
    ("Docker containers or data being removed",
     r"\bdocker(?:-compose)?\b" + REST + r"\s(?:rm|rmi|prune|down|kill|stop|restart)\b"),
    ("Docker containers being started", r"\bdocker-compose\b" + REST + r"\s(?:up|pull|build|run|exec)\b"),
    ("file deletion", program(r"rm|rmdir|unlink|shred|srm|trash|truncate")),
    ("file deletion", r"\bfind\b[^\n]*\s-(?:delete|exec\w*|ok\w*)\b|\brsync\b" + REST + r"--delete"),
    ("file deletion or a process started from inline code",
     r"\b(?:shutil\.rmtree|os\.(?:remove|unlink|rmdir|removedirs|system|popen|exec\w+)|\.unlink\(|subprocess\.|"
     r"(?:fs|fsp)\.\w*(?:rm|unlink|rmdir)\w*|(?:rm|unlink|rmdir)Sync|child_process)"),
    ("database change",
     program(r"dropdb|createdb|dropuser|createuser|pg_restore|pg_resetwal|mongorestore|mysqladmin|initdb")),
    ("database migration", r"\balembic\b" + REST + r"\s(?:upgrade|downgrade|stamp)\b"),
    ("database migration",
     r"\b(?:prisma|drizzle-kit|knex|sequelize|typeorm|manage\.py|flyway|liquibase)\b" + REST
     + r"\b(?:migrate|push|reset|seed|flush|drop|undo|rollback|execute|sync|clean|update)"),
    ("database change from inline code",
     r"\.(?:drop_all|create_all|delete_many|delete_one|update_many|update_one|insert_many|insert_one|"
     r"deleteMany|deleteOne|updateMany|updateOne|dropDatabase|flushdb|flushall)\s*\("),
    ("Redis data change", r"\b(?:flushall|flushdb)\b"),
    ("make target that can change data or install things",
     program("make") + REST + r"\b(?:\w*(?:reset|clean|drop|migrate|seed|deploy|install|destroy|setup|down|up)\w*)\b"),
    ("administrator access", program(r"sudo|su|doas")),
    ("file permission change", program(r"chmod|chown|chgrp|chflags|xattr|setfacl")),
    ("cloud or infrastructure access",
     program(r"aws|gcloud|az|kubectl|helm|terraform|tofu|pulumi|cdk|eksctl|vercel|netlify|flyctl|fly|heroku|"
             r"railway|supabase|wrangler|ansible\S*")),
    ("remote access or file transfer", program(r"ssh|scp|sftp|ftp|nc|ncat|telnet|ssh-keygen|ssh-add|rsync")),
    ("secrets or keychain access",
     program(r"security|printenv|gpg|op|vault|pass") + r"|(?:^|[;&|\n(]\s*)(?:env|set|export)\s*(?:$|[;&|\n>])"),
    ("disk or system change",
     program(r"dd|mkfs\S*|diskutil|launchctl|systemctl|crontab|defaults|osascript|pmset|csrutil|nvram|shutdown|"
             r"reboot|halt")),
    ("stopping processes", program(r"kill|pkill|killall")),
    ("hidden command (eval, encoded or piped into a shell)",
     program("eval") + r"|\bbase64\b" + REST + r"\s-\w*[dD]|--decode\b|\|\s*(?:ba|z|da)?sh\b"),
    ("HTTP request that can change data",
     r"\b(?:curl|http|https|xh)\b" + REST + r"(?:\s-X\s*['\"]?|--request[= ]['\"]?|\s)(?:DELETE|PUT|PATCH)\b"),
]
RULES = [(why, re.compile(pattern, I | re.MULTILINE)) for why, pattern in COMMAND_RULES]

HTTP_SEND = re.compile(
    r"\bcurl\b" + REST + r"(?:\s-X\s*['\"]?POST|--request[= ]['\"]?POST|\s-[dFT]\b|\s--(?:data|form|upload-file|json))", I
)
LOCAL_URL = re.compile(r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?=[:/\s'\"]|$)", I)
ANY_URL = re.compile(r"https?://[^\s'\"]+", I)

SECRET_PATH = re.compile(
    r"(?:^|[\s/'\"=<>:(@])\.env(?!\.example\b|\.sample\b|\.template\b)(?:\.[\w-]+)?(?=$|[\s'\"/;|&)<>:*])"
    r"|\.(?:pem|p12|pfx|key|keystore|jks|tfstate)\b"
    r"|\bid_(?:rsa|dsa|ecdsa|ed25519)\b|/\.(?:ssh|aws|gnupg|kube)\b|\.(?:netrc|pgpass|npmrc|pypirc)\b"
    r"|\bcredentials(?:\.json)?\b",
    I,
)
# Files that control the guard, automation or Git itself.
PROTECTED_PATH = re.compile(
    r"(?:^|/)(?:\.claude/|\.git/|\.github/workflows/|\.mcp\.json$|\.claude\.json$|CLAUDE(?:\.local)?\.md$|"
    r"\.pre-commit-config\.yaml$)",
    I,
)
PROTECTED_IN_COMMAND = re.compile(r"\.claude/(?:hooks|settings)|\.git/(?:hooks|config)|\.mcp\.json", I)
READ_ONLY_COMMAND = re.compile(r"^\s*(?:cat|head|tail|less|ls|wc|grep|rg|diff|stat|file)\b[^;&|>`$\n]*$", I)

MCP_RISKY = re.compile(
    r"(?:^|[_\-])(?:delete|remove|drop|update|edit|write|insert|create|upsert|execute|exec|run|merge|push|send|"
    r"publish|deploy|install|upload|transition|call|abort|archive|move|grant|revoke|set_auto_merge)"
    r"|(?:delete|remove|drop|update|insert|execute|create|edit|transition|destructive)(?=[A-Z_]|$)"
    r"|(?<=[a-z])(?:Write|Destructive|Delete|Update)(?=[A-Z_]|$)"
)
# The app's own tools that only change its display (task list, panes, chat widgets).
MCP_DISPLAY_ONLY = re.compile(r"^mcp__(?:ccd_turn|ccd_view|ccd_window|ccd_sidebar|visualize)__")

FILE_WRITERS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
FILE_READERS = {"Read", "Grep"}


def check_command(command: str) -> str | None:
    text = command.replace("\\\n", " ")  # join continued lines
    for why, pattern in RULES:
        if pattern.search(text):
            return why
    if SQL_WRITE.search(text):
        return "database write or schema change"
    if DB_CLIENT.search(text) and not DB_READ.search(text):
        return "database access that is not a simple read"
    if SECRET_PATH.search(text):
        return "access to a secrets file"
    if PROTECTED_IN_COMMAND.search(text) and not READ_ONLY_COMMAND.match(text):
        return "change to the guard, Claude settings or Git hooks"
    if HTTP_SEND.search(text):
        urls = ANY_URL.findall(text)
        if not urls or not all(LOCAL_URL.match(url) for url in urls):
            return "data being sent to an outside server"
    return None


def check(tool: str, data: dict) -> str | None:
    path = str(data.get("file_path") or data.get("notebook_path") or data.get("path") or "")
    if tool in FILE_WRITERS or tool in FILE_READERS:
        if SECRET_PATH.search(path):
            return "access to a secrets file"
        if tool in FILE_WRITERS and PROTECTED_PATH.search(path):
            return "change to the guard, Claude rules, CI or Git files"
        return None
    # Bash, PowerShell, Monitor and terminal tools all carry a command.
    command = data.get("command")
    if isinstance(command, str):
        why = check_command(command)
        if why:
            return why
    if tool.startswith("mcp__") and not MCP_DISPLAY_ONLY.match(tool):
        if MCP_RISKY.search(tool.split("__", 2)[-1]):
            return "connected service that can change data"
        if SQL_WRITE.search(json.dumps(data, ensure_ascii=False)):
            return "database write through a connected service"
    return None


def main() -> None:
    event = json.load(sys.stdin)
    tool = event["tool_name"]
    why = check(tool, event.get("tool_input") or {})
    if not why:
        return
    who = f"Subagent '{event.get('agent_type') or 'unknown'}'" if event.get("agent_id") else "Claude"
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason":
                f"SECURITY GUARD: {who} wants to do this: {why}. Allow it? "
                "| Eta korte apnar permission lagbe. Allow korben?",
        }
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # Never let a guard bug wave a call through.
        print(f"Security guard failed, so the call was blocked: {error!r}", file=sys.stderr)
        sys.exit(2)
