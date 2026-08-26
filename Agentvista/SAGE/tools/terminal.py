"""创建限定工作目录的只读终端工具。"""

from __future__ import annotations

import glob
import os
import re
import shlex
import subprocess
from pathlib import Path
from time import monotonic
from typing import Any

from .base import Tool


ALLOWED_COMMANDS = {
    "ls", "dir", "tree",
    "cat", "head", "tail", "less", "more",
    "find", "grep", "egrep", "fgrep",
    "wc", "sort", "uniq", "cut", "awk", "sed", "tr",
    "pwd", "cd",
    "file", "stat", "du", "df",
    "echo", "which", "whereis",
}

_FORBIDDEN_ARGUMENT_PREFIXES = {
    "awk": ("-f", "--file"),
    "du": ("-L", "--dereference"),
    "find": (
        "-delete", "-exec", "-fprint", "-fprintf", "-H", "-L", "-ok", "-follow",
    ),
    "grep": ("-R", "--dereference-recursive"),
    "egrep": ("-R", "--dereference-recursive"),
    "fgrep": ("-R", "--dereference-recursive"),
    "less": ("-o", "-O", "--log-file", "--LOG-FILE"),
    "sed": ("-f", "-i", "--file", "--in-place"),
    "sort": ("-o", "--compress-program", "--output"),
    "tree": ("-l", "-o", "--output"),
}
_FIND_PATTERNS = {
    "-ilname", "-iname", "-ipath", "-iregex",
    "-lname", "-name", "-path", "-regex",
}
_PATH_OPTIONS = {
    "--exclude-from", "--file", "--files0-from",
    "--magic-file", "--random-source",
}


class TerminalTool(Tool):
    """在限定工作目录内执行只读终端命令。"""

    def __init__(
        self,
        workspace: str | Path,
        timeout: float = 30,
        max_output_chars: int = 20000,
    ) -> None:
        """设置允许访问的工作目录和单次执行限制。"""

        workspace_path = Path(workspace).expanduser().resolve()
        if not workspace_path.is_dir():
            raise ValueError("terminal workspace must be an existing directory.")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout <= 0
        ):
            raise ValueError("terminal timeout must be positive.")
        if (
            isinstance(max_output_chars, bool)
            or not isinstance(max_output_chars, int)
            or max_output_chars <= 0
        ):
            raise ValueError(
                "terminal max_output_chars must be a positive integer."
            )

        self.workspace = workspace_path
        self.current_dir = workspace_path
        self.timeout = float(timeout)
        self.max_output_chars = max_output_chars

        super().__init__(
            name="terminal",
            description="在限定工作目录内执行只读终端命令。",
            parameters={
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "需要执行的只读终端命令。",
                    },
                },
                "required": ["command"],
                "additionalProperties": False,
            },
            function=self.execute,
        )

    def execute(self, command: str) -> dict[str, Any]:
        """检查命令，并返回输出、错误和退出状态。"""

        if not isinstance(command, str) or not command.strip():
            raise ValueError("terminal command cannot be empty.")

        command = command.strip()
        commands = self._parse_pipeline(command)
        if commands[0][0] == "cd":
            if len(commands) != 1:
                raise ValueError("cd cannot be used in a pipeline.")
            return self._change_directory(command, commands[0])

        prepared = []
        for arguments in commands:
            self._validate_command(arguments)
            prepared.append(self._prepare_arguments(arguments))
        return self._run_pipeline(command, prepared)

    def _parse_pipeline(self, command: str) -> list[list[str]]:
        """把管道表达式拆成需要依次执行的命令参数。"""

        if "\n" in command or "\r" in command:
            raise ValueError("terminal command must use one line.")
        if "`" in command or "$(" in command:
            raise ValueError("terminal command substitution is not allowed.")

        lexer = shlex.shlex(
            command,
            posix=True,
            punctuation_chars="|;&<>",
        )
        lexer.whitespace_split = True
        lexer.commenters = ""
        try:
            tokens = list(lexer)
        except ValueError as exc:
            raise ValueError("terminal command has invalid quoting.") from exc

        commands: list[list[str]] = [[]]
        for token in tokens:
            if token == "|":
                if not commands[-1]:
                    raise ValueError("terminal pipeline contains an empty command.")
                commands.append([])
            elif token and all(char in "|;&<>" for char in token):
                raise ValueError("terminal only supports the pipe shell operator.")
            else:
                commands[-1].append(token)
        if not commands[-1]:
            raise ValueError("terminal pipeline cannot end with a pipe.")
        return commands

    def _validate_command(self, arguments: list[str]) -> None:
        """检查白名单和明确会执行或写入内容的参数。"""

        command = arguments[0]
        if command not in ALLOWED_COMMANDS:
            raise PermissionError(f"terminal command is not allowed: {command}.")
        if command == "cd":
            raise ValueError("cd cannot be used in a pipeline.")

        forbidden_prefixes = _FORBIDDEN_ARGUMENT_PREFIXES.get(command, ())
        if any(
            argument.startswith(forbidden_prefixes)
            for argument in arguments[1:]
        ):
            raise PermissionError(
                f"terminal command uses an unsafe argument: {command}."
            )

        expression = " ".join(arguments[1:])
        if command == "awk" and (
            re.search(r"\bsystem\s*\(", expression)
            or re.search(r"\bgetline\b", expression)
            or ">" in expression
            or "|" in expression
        ):
            raise PermissionError("awk cannot execute commands or access extra files.")
        if command == "sed" and re.search(
            r"(?:^|[;{}])\s*(?:\d+\s*)?[erw](?:\s|$)",
            expression,
        ):
            raise PermissionError("sed cannot access external files or commands.")
        if command == "uniq":
            operands = [
                argument
                for argument in arguments[1:]
                if not argument.startswith("-")
            ]
            if len(operands) > 1:
                raise PermissionError("uniq cannot write to an output file.")

    def _prepare_arguments(self, arguments: list[str]) -> list[str]:
        """展开文件通配符，并检查参数中的实际路径。"""

        command = arguments[0]
        prepared = [command]
        search_expression_seen = False

        for index, argument in enumerate(arguments[1:], start=1):
            previous = arguments[index - 1]
            is_search_expression = (
                command == "find" and previous in _FIND_PATTERNS
            )
            if command in {"grep", "egrep", "fgrep", "awk", "sed"}:
                is_file_option_value = previous in {
                    "-f", "--file", "--exclude-from",
                }
                if (
                    not search_expression_seen
                    and not is_file_option_value
                    and not argument.startswith("-")
                ):
                    is_search_expression = True
                    search_expression_seen = True
            if command in {"echo", "tr", "which", "whereis"}:
                is_search_expression = True

            if argument.startswith("-"):
                self._check_option_path(command, argument)
                if command in {"grep", "egrep", "fgrep"} and (
                    argument == "-f"
                    or argument == "--file"
                    or argument.startswith("-f")
                    or argument.startswith("--file=")
                    or argument.startswith("-e") and argument != "-e"
                    or argument.startswith("--regexp=")
                ):
                    search_expression_seen = True
                prepared.append(argument)
                continue

            if is_search_expression:
                prepared.append(argument)
                continue
            self._require_workspace_path(argument)
            if glob.has_magic(argument):
                pattern = Path(argument)
                if not pattern.is_absolute():
                    pattern = self.current_dir / pattern
                matches = glob.glob(str(pattern), recursive=True)
                if matches:
                    prepared.extend(
                        str(self._require_workspace_path(match))
                        for match in matches
                    )
                    continue
            prepared.append(argument)
        return prepared

    def _check_option_path(self, command: str, argument: str) -> None:
        """检查选项内部携带的文件路径。"""

        if command in {"grep", "egrep", "fgrep"} and (
            argument.startswith("-f") and argument != "-f"
        ):
            self._require_workspace_path(argument[2:])
        if "=" not in argument:
            return
        option, value = argument.split("=", 1)
        if option in _PATH_OPTIONS:
            self._require_workspace_path(value)

    def _require_workspace_path(self, path: str | Path) -> Path:
        """解析路径，并拒绝工作目录之外的目标。"""

        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            candidate = self.current_dir / candidate
        resolved = candidate.resolve()
        try:
            resolved.relative_to(self.workspace)
        except ValueError as exc:
            raise PermissionError(
                f"terminal path is outside workspace: {resolved}."
            ) from exc
        return resolved

    def _change_directory(
        self,
        command: str,
        arguments: list[str],
    ) -> dict[str, Any]:
        """切换当前目录，但不允许离开初始化工作目录。"""

        if len(arguments) > 2:
            raise ValueError("cd accepts at most one path.")
        if len(arguments) == 1:
            target = self.current_dir
        elif arguments[1] == "~":
            target = self.workspace
        else:
            target = self._require_workspace_path(arguments[1])
        if not target.is_dir():
            raise ValueError(f"terminal directory does not exist: {target}.")

        self.current_dir = target
        return {
            "command": command,
            "cwd": str(target),
            "stdout": str(target),
            "stderr": "",
            "exit_code": 0,
            "timed_out": False,
            "truncated": False,
        }

    def _run_pipeline(
        self,
        command: str,
        commands: list[list[str]],
    ) -> dict[str, Any]:
        """依次传递各命令输出，并限制总执行时间。"""

        deadline = monotonic() + self.timeout
        standard_input: str | None = None
        errors = []
        exit_code: int | None = 0
        truncated = False
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "LESS": "FRX",
            "LESSSECURE": "1",
        }

        for arguments in commands:
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            try:
                result = subprocess.run(
                    arguments,
                    cwd=self.current_dir,
                    input=standard_input,
                    capture_output=True,
                    text=True,
                    timeout=remaining,
                    env=environment,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                standard_input = exc.stdout or standard_input or ""
                if isinstance(standard_input, bytes):
                    standard_input = standard_input.decode(errors="replace")
                break
            except FileNotFoundError:
                errors.append(f"command not found: {arguments[0]}")
                stdout, stderr, output_truncated = self._limit_output(
                    "",
                    "\n".join(errors),
                )
                return {
                    "command": command,
                    "cwd": str(self.current_dir),
                    "stdout": stdout,
                    "stderr": stderr,
                    "exit_code": 127,
                    "timed_out": False,
                    "truncated": output_truncated,
                }

            standard_input = result.stdout
            exit_code = result.returncode
            if result.stderr:
                errors.append(f"[{arguments[0]}]\n{result.stderr.rstrip()}")
            if len(standard_input) > self.max_output_chars:
                standard_input = standard_input[:self.max_output_chars]
                truncated = True
        else:
            stdout, stderr, output_truncated = self._limit_output(
                standard_input or "",
                "\n".join(errors),
            )
            return {
                "command": command,
                "cwd": str(self.current_dir),
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": exit_code,
                "timed_out": False,
                "truncated": truncated or output_truncated,
            }

        errors.append(f"command timed out after {self.timeout:g} seconds.")
        stdout, stderr, output_truncated = self._limit_output(
            standard_input or "",
            "\n".join(errors),
        )
        return {
            "command": command,
            "cwd": str(self.current_dir),
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": None,
            "timed_out": True,
            "truncated": truncated or output_truncated,
        }

    def _limit_output(self, stdout: str, stderr: str) -> tuple[str, str, bool]:
        """在字符限制内依次保留标准输出和标准错误。"""

        if len(stdout) + len(stderr) <= self.max_output_chars:
            return stdout, stderr, False
        stdout = stdout[:self.max_output_chars]
        stderr = stderr[:self.max_output_chars - len(stdout)]
        return stdout, stderr, True
