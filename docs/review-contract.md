# Local review contract

This document defines the behavior of the Git-aware `look-mate review`
command. `look-mate lint` still checks the full contents of the paths passed to
it and does not compare a baseline with the working tree. Its text output and
JSON schema version 1 remain unchanged.

## Inputs and file scope

The review compares two explicit inputs:

| Input | Meaning | Identity in a report |
| --- | --- | --- |
| Baseline | The Git tree at `HEAD` by default, or at the commit resolved from `--base REF` | The full resolved commit SHA and each baseline path |
| Candidate | The current working-tree bytes, including staged and unstaged edits | The label `working tree`, each repository-relative path, and a content digest per file |

Resolve the baseline ref once before reading files. The candidate uses the
current on-disk bytes for each path, whether edits are staged, unstaged, or
both; the staged index blob is never a separate input. Include nonignored,
untracked `.lkml` files. The review does not modify the index or any file. The
file set is the union of `.lkml` paths changed between the baseline tree and
working tree, plus nonignored
untracked `.lkml` paths. Include modified, added, deleted, and rename endpoints
so that an omission is visible. Exclude unchanged files and non-LookML files.
Report paths relative to the repository root, never absolute local paths.

For a path present at both inputs, lint the baseline bytes from the selected
Git tree and the candidate bytes from the working tree. A new file has no
baseline bytes. A deleted file has no candidate bytes: report the deletion and
the baseline diagnostics, but do not call those findings `resolved`; the
missing candidate evidence makes the comparison incomplete. A read, decode, or
Git object failure also makes it incomplete.

Use the same Look Mate engine for both sides and use the working-tree
effective configuration snapshot to lint both. Record the engine version and
that snapshot's identity. Separately resolve and compare the baseline and
working-tree effective configurations; any difference makes the overall
result incomplete, even if a V003 comparison can still be displayed. An
invalid or unavailable working-tree config is an error. If the baseline config
cannot be resolved, mark the config comparison incomplete. Configuration files
are not LookML comparison paths. A configured exclude does not erase a
changed path from the review report: mark that path unanalysed with its
exclusion reason and make the result incomplete, even when the exclude setting
is unchanged between inputs.

## Finding identity and labels

Line numbers are navigation hints, never finding identity. For V003, group the
current engine's line-level violations into one conflict per repository path
and named view. Identify a conflict by `(path, view name, V003)`. Its members
are the names and locations of every dimension in that view with
`primary_key: yes` or `primary_key: true`. Show the full member set on both
sides and mark members added to or removed from the candidate. If duplicate or
unnamed view/key declarations make that identity ambiguous, leave the affected
comparison unclassified and mark the report incomplete.

The Python API exposes these groups through `Linter.analyze_string()`. Its
`LintAnalysis.violations` preserve the line-level diagnostics returned by
`Linter.lint_string()`, while `LintAnalysis.review_findings` contains one
`V003Conflict` for each view with more than one explicit primary key. A
conflict's `identity` is `(path, view name, "V003")`; each member includes its
dimension name, name-based identity, and source location. The path passed to
`analyze_string()` should be repository-relative when the result will be used
for a repository comparison. Line numbers are navigation data and do not
participate in either identity. An ambiguous conflict has `identity=None` and
sorted `ambiguities` describing why its members cannot be compared safely.

Use exactly these comparison labels for an identifiable V003 conflict:

| Baseline | Candidate | Label and detail |
| --- | --- | --- |
| No conflict | Conflict | `new`; list all candidate keys as added |
| Conflict | Same conflict remains | `existing`; detail is `unchanged`, `worsened`, or `improved` based on the key set |
| Conflict | No conflict | `resolved` |
| No conflict | No conflict | No V003 finding |

For an `existing` conflict, any newly added primary-key member is a worsening,
even if another member was removed at the same time. Show both added and
removed members. If a third key is added to a view that already has two,
report one `existing` V003 conflict with detail `worsened`, list all three
keys and mark the third as added. Do not report the entire group as a new
conflict or hide it because the rule's line-level diagnostic points at an
older key. A reduction from three keys to two is `existing` and `improved`,
not `resolved`.

V003 is the only rule whose findings this contract classifies. Show findings
from other rules from both lint runs under their original rule code, message,
path, and line as `uncompared`; do not call them new, existing, or resolved.
This includes findings that appear on both sides at different lines. A report
with any such unsupported findings is incomplete. A finding's absence from
one run is never proof of a fix unless the corresponding rule and inputs were
successfully compared.

## Renames and visibility

The path is part of finding identity. Do not transfer identities across a
rename based only on Git's similarity heuristic, matching view names, or
matching diagnostics. Report the old and new paths as an unpaired rename,
show raw diagnostics for each available input, and leave cross-path findings
unclassified. An unpaired rename makes the report incomplete (exit `2`); it
cannot create `resolved` or `new` claims. This also applies when the bytes are
identical, until rename identity has an explicit supported contract.

V003 counts primary-key declarations in the parsed view and does not depend on
field visibility. Visibility changes can alter other rules such as D002,
M002, or M003. Those findings remain visible as `uncompared`; if they are
present on either side, the report is incomplete. Any change to `hidden` or
`fields_hidden_by_default` in a selected LookML path also makes the report
incomplete, even if those rules emit no finding; their changed visibility
semantics are outside the comparison scope. A change to effective
configuration, including `ignore_hidden`, also makes the report incomplete.
Do not treat hidden fields or visibility changes as V003 repairs.

## Incomplete inputs and skipped checks

Keep every diagnostic and error from each side visible, even when the overall
comparison is incomplete. Mark a side unavailable rather than treating it as
empty when its commit, file, config, or contents could not be read or parsed.
Parse failures, Git/read/decode failures, changed effective config,
unsupported findings, skipped checks, excluded changed paths, and unpaired
renames make the overall comparison incomplete. Preserve each skipped check
and its reason from the current lint output; a skipped check is not a clean
result. A `no files found` or `all files excluded` notice is not evidence that
a changed file is clean. If V003 is disabled on either side, the V003 outcome
is unclassified. If it is disabled on both, there is no V003 evidence and the
comparison is incomplete.

## Exit status and mixed results

The review command uses these priorities, from highest to lowest:

| Exit | Meaning |
| --- | --- |
| `2` | An input/config/parse error occurred, or any required comparison is incomplete |
| `1` | The comparison is complete and has at least one `new` V003 conflict or an `existing` conflict whose detail is `worsened` |
| `0` | The comparison is complete and has no new or worsened V003 conflicts; existing unchanged/improved and resolved conflicts are allowed |

Therefore, errors and incompleteness take precedence over findings, and
findings take precedence over a clean result. A mixed report with an error or
unsupported evidence exits `2` while still showing any new, existing,
worsened, or resolved V003 results it could establish. A complete report with
only existing unchanged/improved or resolved conflicts exits `0`. Exit `0`
must never be used when missing evidence could hide an introduced conflict.

## Paired examples

These examples use complete files so the expected full-lint output is
deterministic. Line references below describe the current `lint` engine's
individual outputs; the `review` labels are the comparison behavior emitted by
the command above.

### Existing conflict moved to different lines

Baseline:

```lookml
view: users {
  label: "Users"
  dimension: user_pk {
    primary_key: yes
    description: "User key"
  }
  dimension: account_pk {
    primary_key: yes
    description: "Account key"
  }
}
```

Candidate (only a comment and blank lines were inserted):

```lookml
# Existing user view

view: users {
  label: "Users"
  dimension: user_pk {
    primary_key: yes
    description: "User key"
  }
  dimension: account_pk {
    primary_key: yes
    description: "Account key"
  }
}
```

Current lint reports V003 at baseline line 7 and candidate line 9. Review
reports `existing` with detail `unchanged` for `(users.view.lkml, users,
V003)`, with both key names; the line move does not create a new finding.
Expected exit: `0`.

### A second key inserted before the existing key

Baseline:

```lookml
view: users {
  label: "Users"
  dimension: user_pk {
    primary_key: yes
    description: "User key"
  }
}
```

Candidate:

```lookml
view: users {
  label: "Users"
  dimension: account_pk {
    primary_key: yes
    description: "Account key"
  }
  dimension: user_pk {
    primary_key: yes
    description: "User key"
  }
}
```

Current lint reports no V003 in the baseline and reports V003 at candidate
line 7, on the old `user_pk` declaration. Review groups by view, reports
`new`, and marks `account_pk` as added. Expected exit: `1`.

### Add a third key to an existing conflict

Baseline is the two-key `users` view from the first example. Candidate keeps
`user_pk` and `account_pk` and adds this dimension:

```lookml
  dimension: tenant_pk {
    primary_key: yes
    description: "Tenant key"
  }
```

Current lint emits two V003 lines in the candidate, one for each key after
`user_pk`. Review groups those lines into one `(users.view.lkml, users, V003)`
conflict, labels it `existing` with detail `worsened`, shows all three keys,
and marks `tenant_pk` as added. Expected exit: `1`.

### Repair an existing conflict

Baseline is the two-key `users` view from the first example. Candidate removes
the `account_pk` dimension and keeps `user_pk`. Current lint reports V003 only
for the baseline. Review reports `resolved`; expected exit: `0`.

### Reintroduce a conflict against a clean baseline

Baseline is the one-key `users` view from the second example. Candidate is the
two-key view from that example. The selected baseline is clean even if an
older local edit had a conflict and was repaired in between. Review compares
only the selected baseline and current working tree, reports `new`, and exits
`1`.

### Rename without a provable path identity

Baseline has the two-key `users` view at `users.view.lkml`. The candidate
contains the exact same bytes at `accounts.view.lkml` and no longer has
`users.view.lkml`. Current lint reports V003 on both respective paths. Review
reports an unpaired rename: it shows both lint results, makes no `resolved`
or `new` claim across paths, marks the comparison incomplete, and exits `2`.

## JSON schema version 2

`review --format json` emits one deterministic JSON object, with no timestamp
or absolute local path. Object keys are sorted and arrays use stable path,
rule and identity ordering. The top-level fields are:

| Field | Contents |
| --- | --- |
| `schema_version` | Integer `2`. |
| `engine` | The engine name and Look Mate package version used for both lint runs. |
| `status`, `exit_code` | `passed`/`0`, `findings`/`1`, or `incomplete`/`2`. |
| `baseline` | The requested ref and its resolved full commit SHA, or `null` SHA on resolution failure. |
| `candidate` | The `working tree` label. |
| `file_scope` | Changed path kind, baseline and candidate paths/states, candidate SHA-256 when readable, analysis state, and rename similarity/match when applicable. |
| `configuration` | Effective baseline and candidate config identities and whether they match. |
| `conflicts` | V003 comparison rows with classification, detail, both member sets, added and removed members, and ambiguity/unclassified reason where applicable. |
| `uncompared_findings` | Non-V003 diagnostics from either side with side, rule, path, line and message. |
| `skipped_checks` | Skipped diagnostics from either side with the same location fields. |
| `errors` | Git, config, read, decode, parse or analysis errors. |
| `incomplete_reasons` | Stable codes, optional path and explanation for checks that prevent a complete result. |

A conflict side is `null` when the conflict is absent or that side has no
available conflict evidence. A row is `unclassified` when an identity is
ambiguous or missing evidence prevents a safe comparison. The report retains
all established V003 results even when another error makes the overall exit
status `2`.

## Scope boundary

This contract does not add staged-index input, auto-fixes, CI blocking, or
cross-file/dependency analysis. `review` uses working-tree bytes as the
candidate, including staged and unstaged edits. `lint` and its JSON schema
version 1 stay as they are.
