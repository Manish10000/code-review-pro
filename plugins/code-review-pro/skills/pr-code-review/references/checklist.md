# The 14-point checklist

Answer every row for every PR. Allowed answers are **Yes / No / NA** (row 10 is **Yes / No** only).

Scope: new and modified **source files** in the PR. Ignore generated code, lockfiles, vendored code,
binaries, snapshots, and pure data/config/markdown unless a row says otherwise. If the repo documents
its own rule for a row (header template, log level, naming, line limit), the repo wins over the
defaults below.

How to answer:
- **Yes**: every in-scope place passes.
- **No**: at least one in-scope place fails. Put the file(s) and line(s) in the Evidence column and
  leave an inline comment on the first or worst instance (say "+N more" if there are many).
- **NA**: the PR has nothing the row applies to (e.g. no DB writes for row 8). Never use NA to dodge
  a judgement call.

| # | Check | Decide Yes / No / NA like this |
|---|-------|--------------------------------|
| 1 | Does each file have a completed Program header? | Look at line 1 of every in-scope file (read the full file at the PR head when the diff does not show it). Expect the repo's header template; if none is documented, copy the shape of existing files; if still none, expect a top-of-file comment/docstring with program/module name, purpose, author and date. "Completed" means no blank fields or placeholders (`TODO`, `<name>`, `XXX`). No in-scope files means NA. |
| 2 | Do headers explain in plain English what the module does? | The header's purpose text must be understandable by someone who does not know the code: what the module is for and why it exists, not just its filename or jargon restated. |
| 3 | Does code follow the algorithmic description in comments? | Where a header or comment lists steps ("1. validate, 2. fetch, 3. merge"), the code must do those steps in that order and nothing contradicts them. A stale or misleading comment is a No. NA when no comment describes an algorithm or flow. |
| 4 | Do headers explain what the code does? | New or changed functions, methods and classes carry a header (docstring / JSDoc / Javadoc) saying what they do, their inputs, outputs and what they raise. Trivial one-liners and private helpers under about 5 lines may be skipped. |
| 5 | Do names (class, variable) adhere to project conventions? | Use the documented convention, else the dominant style in nearby files (snake_case vs camelCase, PascalCase classes, UPPER_CASE constants, file naming). Also flag names that hide meaning (`data2`, `tmp`, `handle`). |
| 6 | All exceptions caught with INFO-level logging + clear message? | Every `try/except/catch` in the diff logs at INFO level with a message that says what failed and with what context (ids, inputs). Fails: empty `except: pass`, bare re-raise with no log, `print` instead of the logger, a vague "error occurred", or a level other than INFO when the repo has no documented alternative. NA when the diff has no exception handling and none is needed. |
| 7 | Inputs validated early (no null/empty crashes)? | Public functions, API handlers, CLI entry points and message consumers check for null/None, empty, wrong type and out-of-range values at the top (guard clauses), before the value is used. NA if the PR adds no code that receives external or caller-supplied input. |
| 8 | Do all DB/File write operations have INFO logging with dynamic parameters? | Each insert/update/delete/commit/upsert and each file write/move/delete is accompanied by an INFO log that includes the real values (ids, table, path, row count), not a static string. Never log secrets or personal data. NA when the PR has no writes. |
| 9 | Do all external interface calls have exception handling and INFO logging? | Every HTTP/gRPC/queue/SDK/LLM/third-party call is wrapped in exception handling and logs at INFO (target, key params, outcome or status). NA when the PR makes no outbound calls. |
| 10 | Are there unit/integration tests for new logic? | **Yes/No only.** Yes when the PR adds or updates tests that exercise the new logic, including at least one failure path. No otherwise. If the PR has no new logic at all (docs/config only) answer Yes and write "no new logic" in Evidence. |
| 11 | Is code easy to read (short methods < 70 lines)? | Count each new or changed function/method from signature to last line. All under 70 means Yes. Otherwise No, listing the offenders with line counts. Also flag deep nesting (more than 3 levels). NA when the PR adds no functions. |
| 12 | No hardcoded secrets; inputs sanitized? | Scan for API keys, tokens, passwords, private keys, connection strings with credentials. Also check injection paths: SQL built by string concatenation, shell commands from input, path traversal, unescaped HTML, unsafe deserialization, unvalidated URLs (SSRF). **Never repeat a secret's value** in a comment; say "hardcoded credential at line N" and tell them to rotate it. |
| 13 | No System/console for debug prints? | No `print()`, `console.log/debug`, `System.out/err.println`, `fmt.Println`, `puts`, `var_dump`, `dbg!` or similar left in for debugging; use the project logger. Output that is the program's purpose (a CLI printing its result) is fine. |
| 14 | Code refactored by AI for SRP, SOC and DRY with best practices? | Judge the observable result, not who wrote it: each function/class has one responsibility (SRP), I/O, business logic and presentation are separated (SoC), and logic is not copy-pasted (DRY). Note in Evidence if the PR description mentions an AI refactor pass. Violations are No, with a concrete refactor suggested inline. |

## Language cheat sheet

| Concept | Python | JS / TS | Java / Kotlin | Go | C# |
|---|---|---|---|---|---|
| Catch | `except` | `catch` | `catch` | `if err != nil` | `catch` |
| Logger INFO | `logger.info(...)` | `logger.info(...)` | `log.info(...)` | `log.Printf` / `slog.Info` | `_logger.LogInformation` |
| Debug print | `print(` | `console.log(` | `System.out.println(` | `fmt.Println(` | `Console.WriteLine(` |
| Docstring / header | `"""..."""` | `/** ... */` | `/** ... */` | `// Package ...` | `/// <summary>` |
| Writes | `.save() .commit() open(..,"w")` | `fs.writeFile`, ORM `save` | `repository.save`, `Files.write` | `db.Exec`, `os.WriteFile` | `SaveChanges`, `File.Write*` |

## Evidence column rules

- Keep it to one short line: `file.py:42, 88 (+3 more)` or `all files pass`.
- For NA, say why: `no DB or file writes`.
- Every **No** must have a matching inline comment so the author can find and fix it.
