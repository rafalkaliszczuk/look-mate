"""Git-aware review reporting for the ``look-mate review`` command."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import lkml

from look_mate import __version__
from look_mate.config import (
    ConfigurationError,
    LookMateConfig,
    parse_config_text,
    resolve_config_data,
)
from look_mate.git_inputs import GitFileInput, GitInputError, GitInputs, read_git_inputs
from look_mate.linter import LintAnalysis, Linter
from look_mate.review import V003Conflict


@dataclass(frozen=True)
class _ConfigSnapshot:
    config: LookMateConfig | None
    identity: str | None
    source: str
    error: str | None = None


@dataclass(frozen=True)
class _SideResult:
    conflicts: tuple[V003Conflict, ...]
    findings: tuple[dict[str, Any], ...]
    skipped: tuple[dict[str, Any], ...]
    errors: tuple[dict[str, Any], ...]
    parsed: bool


def _sanitize(message: str, root: Path | None = None) -> str:
    result = message
    for path in (root, Path.cwd()):
        if path is not None:
            result = result.replace(str(path), ".")
    return result


def _requested_directory(inputs: GitInputs) -> Path:
    if not inputs.config_files:
        return inputs.root
    first_path = Path(inputs.config_files[0].path)
    return (inputs.root / first_path.parent).resolve()


def _config_identity(config: LookMateConfig, repository_root: Path) -> str:
    model = config.model_dump(mode="json")
    project_root = Path(config.project_root).resolve()
    root_identity = Path(os.path.relpath(project_root, repository_root)).as_posix()
    payload = {
        "project_root": root_identity,
        "settings": {
            key: value for key, value in model.items() if key != "project_root"
        },
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _effective_config(inputs: GitInputs, side: str) -> _ConfigSnapshot:
    requested_directory = _requested_directory(inputs)
    for item in inputs.config_files:
        value: GitFileInput = getattr(item, side)
        if value.path is None:
            continue
        source = value.path
        if value.error:
            return _ConfigSnapshot(
                None, None, source, _sanitize(value.error, inputs.root)
            )
        if value.text is None:
            return _ConfigSnapshot(
                None, None, source, f"Cannot read {side} configuration {source!r}."
            )

        source_path = Path(source)
        project_root = (inputs.root / source_path.parent).resolve()
        try:
            parsed = parse_config_text(value.text, source_path)
            config = resolve_config_data(
                parsed,
                project_root=project_root,
                source=source,
            )
        except ConfigurationError as error:
            return _ConfigSnapshot(
                None, None, source, _sanitize(str(error), inputs.root)
            )
        return _ConfigSnapshot(config, _config_identity(config, inputs.root), source)

    try:
        config = resolve_config_data(None, project_root=requested_directory)
    except ConfigurationError as error:
        return _ConfigSnapshot(
            None, None, "built-in defaults", _sanitize(str(error), inputs.root)
        )
    return _ConfigSnapshot(
        config, _config_identity(config, inputs.root), "built-in defaults"
    )


def _input_state(value: GitFileInput) -> dict[str, Any]:
    if value.error:
        state = "unavailable"
    elif value.path is None:
        state = "absent"
    else:
        state = "available" if value.text is not None else "unavailable"
    result: dict[str, Any] = {"path": value.path, "state": state}
    if value.error:
        result["error"] = value.error
    if value.text is not None and value.path is not None:
        result["sha256"] = hashlib.sha256(value.text.encode("utf-8")).hexdigest()
    return result


def _side_analysis_state(
    value: GitFileInput,
    exclusion: str | None,
    result: _SideResult | None,
) -> dict[str, str]:
    if exclusion is not None:
        return {"state": "skipped", "reason": f"excluded by {exclusion}"}
    if value.path is None:
        return {"state": "absent"}
    if result is None:
        return {"state": "unavailable"}
    if not result.parsed:
        return {"state": "error"}
    return {"state": "analyzed"}


def _diagnostic(side: str, violation: Any, path: str | None = None) -> dict[str, Any]:
    return {
        "side": side,
        "rule": violation.rule_code,
        "path": path if path is not None else violation.filename,
        "line": violation.line,
        "line_end": violation.line_end,
        "message": violation.message,
    }


def _analyze_side(
    side: str, value: GitFileInput, linter: Linter, root: Path
) -> _SideResult | None:
    if not value.available:
        if value.error:
            return _SideResult(
                (),
                (),
                (),
                (
                    {
                        "side": side,
                        "kind": "input",
                        "rule": None,
                        "path": value.path,
                        "line": None,
                        "line_end": None,
                        "message": _sanitize(value.error, root),
                    },
                ),
                False,
            )
        return None

    assert value.path is not None and value.text is not None
    try:
        analysis: LintAnalysis = linter.analyze_string(value.text, filename=value.path)
    except Exception as error:  # Keep a broken analysis visible in the report.
        return _SideResult(
            (),
            (),
            (),
            (
                {
                    "side": side,
                    "kind": "analysis",
                    "rule": None,
                    "path": value.path,
                    "line": None,
                    "line_end": None,
                    "message": _sanitize(str(error), root),
                },
            ),
            False,
        )

    findings: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    parsed = True
    for violation in analysis.violations:
        diagnostic = _diagnostic(side, violation, value.path)
        if violation.rule_code == "L000":
            errors.append({**diagnostic, "kind": "parse"})
            parsed = False
        elif violation.severity == "warning":
            skipped.append(diagnostic)
        elif violation.rule_code != "V003":
            findings.append({**diagnostic, "classification": "uncompared"})
    findings.sort(key=_diagnostic_key)
    skipped.sort(key=_diagnostic_key)
    errors.sort(key=_diagnostic_key)
    return _SideResult(
        tuple(analysis.review_findings),
        tuple(findings),
        tuple(skipped),
        tuple(errors),
        parsed,
    )


def _diagnostic_key(item: dict[str, Any]) -> tuple[Any, ...]:
    return (
        item.get("path") or "",
        item.get("line") is None,
        item.get("line") or 0,
        item.get("rule") or "",
        item.get("message", ""),
        item.get("side", ""),
    )


def _visibility_signature(source: str) -> tuple[tuple[str, ...], ...]:
    document = lkml.parse(source)
    values: list[tuple[str, ...]] = []

    def visit(container: Any, parents: tuple[str, ...]) -> None:
        for node in container.items:
            node_type = node.type.value
            if hasattr(node, "container"):
                name = node.name.value if node.name is not None else ""
                visit(node.container, (*parents, f"{node_type}:{name}"))
            elif node_type in {"hidden", "fields_hidden_by_default"}:
                values.append((*parents, node_type, node.value.value))

    visit(document.container, ())
    return tuple(sorted(values))


def _member(member: Any) -> dict[str, Any]:
    return {
        "name": member.name,
        "identity": member.identity,
        "path": member.location.path,
        "line": member.location.line,
    }


def _conflict_side(conflict: V003Conflict | None) -> dict[str, Any] | None:
    if conflict is None:
        return None
    return {
        "path": conflict.location.path,
        "view": conflict.view_name,
        "line": conflict.location.line,
        "members": [_member(member) for member in conflict.members],
        "ambiguities": list(conflict.ambiguities),
    }


def _conflict_row(
    baseline: V003Conflict | None,
    candidate: V003Conflict | None,
    *,
    classification: str,
    detail: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    conflict = candidate or baseline
    assert conflict is not None
    baseline_members = (
        {item.identity: item for item in baseline.members} if baseline else {}
    )
    candidate_members = (
        {item.identity: item for item in candidate.members} if candidate else {}
    )
    if classification == "unclassified" or any(
        item.identity is None
        for side in (baseline, candidate)
        if side is not None
        for item in side.members
    ):
        added = []
        removed = []
    else:
        added = [
            candidate_members[key]
            for key in sorted(
                key
                for key in candidate_members.keys() - baseline_members.keys()
                if key is not None
            )
        ]
        removed = [
            baseline_members[key]
            for key in sorted(
                key
                for key in baseline_members.keys() - candidate_members.keys()
                if key is not None
            )
        ]
    row: dict[str, Any] = {
        "rule": "V003",
        "path": conflict.identity[0] if conflict.identity else conflict.location.path,
        "view": conflict.view_name,
        "classification": classification,
        "baseline": _conflict_side(baseline),
        "candidate": _conflict_side(candidate),
        "added_members": [_member(item) for item in added],
        "removed_members": [_member(item) for item in removed],
    }
    if detail is not None:
        row["detail"] = detail
    if reason is not None:
        row["reason"] = reason
    ambiguities = sorted(
        {item for side in (baseline, candidate) if side for item in side.ambiguities}
    )
    if ambiguities:
        row["ambiguities"] = ambiguities
    return row


def _case_insensitive(path: Path) -> bool:
    alias = path.with_name(path.name.swapcase())
    try:
        return alias.name != path.name and path.samefile(alias)
    except OSError:
        return False


def _excluded(
    path: str, patterns: list[str], repository_root: Path, project_root: Path
) -> str | None:
    candidate = (repository_root / path).resolve()
    try:
        relative = candidate.relative_to(project_root.resolve())
    except ValueError:
        relative = candidate
    for pattern in patterns:
        if relative.match(pattern):
            return pattern
    folded = Path(str(relative).casefold())
    for pattern in patterns:
        if folded.match(pattern.casefold()) and _case_insensitive(candidate):
            return pattern
    return None


def _compare_conflicts(
    baseline: _SideResult | None,
    candidate: _SideResult | None,
    *,
    allow_classification: bool,
    reason: str,
) -> list[dict[str, Any]]:
    before = (
        {
            item.identity: item
            for item in baseline.conflicts
            if item.identity is not None
        }
        if baseline
        else {}
    )
    after = (
        {
            item.identity: item
            for item in candidate.conflicts
            if item.identity is not None
        }
        if candidate
        else {}
    )
    rows: list[dict[str, Any]] = []

    for side_result in (baseline, candidate):
        if side_result is None:
            continue
        for conflict in side_result.conflicts:
            if conflict.identity is None:
                rows.append(
                    _conflict_row(
                        conflict if side_result is baseline else None,
                        conflict if side_result is candidate else None,
                        classification="unclassified",
                        reason="ambiguous_identity",
                    )
                )

    for identity in sorted(before.keys() | after.keys()):
        old = before.get(identity)
        new = after.get(identity)
        if not allow_classification:
            rows.append(
                _conflict_row(old, new, classification="unclassified", reason=reason)
            )
        elif old is None:
            rows.append(_conflict_row(None, new, classification="new"))
        elif new is None:
            rows.append(_conflict_row(old, None, classification="resolved"))
        else:
            old_members = {member.identity for member in old.members}
            new_members = {member.identity for member in new.members}
            added = new_members - old_members
            removed = old_members - new_members
            detail = "worsened" if added else "improved" if removed else "unchanged"
            rows.append(
                _conflict_row(old, new, classification="existing", detail=detail)
            )

    return rows


def _incomplete(reason: str, message: str, path: str | None = None) -> dict[str, Any]:
    return {"code": reason, "path": path, "message": message}


def _build_report(base_ref: str) -> tuple[dict[str, Any], int]:
    errors: list[dict[str, Any]] = []
    try:
        inputs = read_git_inputs(Path.cwd(), base_ref=base_ref)
    except GitInputError as error:
        message = _sanitize(str(error))
        git_error_report: dict[str, Any] = {
            "schema_version": 2,
            "engine": {"name": "look-mate", "version": __version__},
            "status": "incomplete",
            "exit_code": 2,
            "baseline": {"ref": base_ref, "commit": None},
            "candidate": {"label": "working tree"},
            "file_scope": [],
            "configuration": {"baseline": None, "candidate": None, "equal": None},
            "conflicts": [],
            "uncompared_findings": [],
            "skipped_checks": [],
            "errors": [
                {
                    "side": "input",
                    "kind": "git",
                    "rule": None,
                    "path": None,
                    "line": None,
                    "line_end": None,
                    "message": message,
                }
            ],
            "incomplete_reasons": [_incomplete("git_input", message)],
        }
        return git_error_report, 2

    before_config = _effective_config(inputs, "baseline")
    after_config = _effective_config(inputs, "working_tree")
    for side, snapshot in (("baseline", before_config), ("working_tree", after_config)):
        if snapshot.error:
            errors.append(
                {
                    "side": side,
                    "kind": "configuration",
                    "rule": None,
                    "path": snapshot.source,
                    "line": None,
                    "line_end": None,
                    "message": snapshot.error,
                }
            )

    config_equal = (
        before_config.identity == after_config.identity
        if before_config.identity is not None and after_config.identity is not None
        else None
    )
    report: dict[str, Any] = {
        "schema_version": 2,
        "engine": {"name": "look-mate", "version": __version__},
        "status": "passed",
        "exit_code": 0,
        "baseline": {"ref": inputs.base_ref, "commit": inputs.base_sha},
        "candidate": {"label": "working tree"},
        "file_scope": [],
        "configuration": {
            "baseline": {
                "source": before_config.source,
                "sha256": before_config.identity,
            }
            if before_config.identity
            else None,
            "candidate": {
                "source": after_config.source,
                "sha256": after_config.identity,
            }
            if after_config.identity
            else None,
            "equal": config_equal,
        },
        "conflicts": [],
        "uncompared_findings": [],
        "skipped_checks": [],
        "errors": errors,
        "incomplete_reasons": [],
    }
    incomplete: list[dict[str, Any]] = []
    if before_config.error:
        incomplete.append(
            _incomplete(
                "baseline_config_unavailable",
                "The baseline effective configuration could not be resolved.",
            )
        )
    if after_config.error:
        incomplete.append(
            _incomplete(
                "working_tree_config_invalid",
                "The working-tree effective configuration could not be resolved.",
            )
        )
    if config_equal is False:
        incomplete.append(
            _incomplete(
                "configuration_drift",
                "The effective baseline and working-tree configurations differ.",
            )
        )
    if after_config.config is None:
        for change in inputs.changes:
            report["file_scope"].append(
                {
                    "change": change.kind,
                    "baseline": _input_state(change.baseline),
                    "candidate": _input_state(change.working_tree),
                    "analysis": {
                        "state": "unavailable",
                        "reason": "working-tree configuration could not be resolved",
                    },
                }
            )
        report["incomplete_reasons"] = incomplete
        report["status"] = "incomplete"
        report["exit_code"] = 2
        return report, 2

    try:
        linter = Linter(config=after_config.config)
    except Exception as error:
        message = _sanitize(str(error), inputs.root)
        report["errors"].append(
            {
                "side": "working_tree",
                "kind": "analysis",
                "rule": None,
                "path": None,
                "line": None,
                "line_end": None,
                "message": message,
            }
        )
        report["incomplete_reasons"] = [
            *incomplete,
            _incomplete(
                "review_engine_error", "The review engine could not be initialized."
            ),
        ]
        report["file_scope"] = [
            {
                "change": change.kind,
                "baseline": _input_state(change.baseline),
                "candidate": _input_state(change.working_tree),
                "analysis": {"state": "unavailable", "reason": "review engine error"},
            }
            for change in inputs.changes
        ]
        report["status"] = "incomplete"
        report["exit_code"] = 2
        return report, 2
    baseline_v003_enabled = (
        before_config.config is not None
        and before_config.config.rules.get("V003") is not None
        and before_config.config.rules["V003"].enabled
    )
    candidate_v003_enabled = (
        after_config.config.rules.get("V003") is not None
        and after_config.config.rules["V003"].enabled
    )
    if not baseline_v003_enabled or not candidate_v003_enabled:
        incomplete.append(
            _incomplete(
                "v003_disabled",
                "V003 is disabled or unavailable on at least one comparison side.",
            )
        )

    for change in inputs.changes:
        row: dict[str, Any] = {
            "change": change.kind,
            "baseline": _input_state(change.baseline),
            "candidate": _input_state(change.working_tree),
        }
        if change.rename_similarity is not None:
            row["rename_similarity"] = change.rename_similarity
        if change.kind == "renamed":
            row["rename_match"] = (
                "uncertain" if change.rename_uncertain else "identical_content"
            )
        report["file_scope"].append(row)

        primary_path = change.baseline.path or change.working_tree.path
        if change.kind == "renamed":
            incomplete.append(
                _incomplete(
                    "unpaired_rename",
                    "Renamed paths are not paired for finding classification.",
                    primary_path,
                )
            )
        if change.kind == "deleted":
            incomplete.append(
                _incomplete(
                    "deleted_path",
                    "The candidate file is absent; baseline findings are not called resolved.",
                    primary_path,
                )
            )

        baseline_exclusion = (
            _excluded(
                change.baseline.path,
                after_config.config.exclude,
                inputs.root,
                after_config.config.project_root,
            )
            if change.baseline.path is not None
            else None
        )
        candidate_exclusion = (
            _excluded(
                change.working_tree.path,
                after_config.config.exclude,
                inputs.root,
                after_config.config.project_root,
            )
            if change.working_tree.path is not None
            else None
        )
        for side, path, exclusion in (
            ("baseline", change.baseline.path, baseline_exclusion),
            ("working_tree", change.working_tree.path, candidate_exclusion),
        ):
            if exclusion is not None:
                incomplete.append(
                    _incomplete(
                        "excluded_path",
                        f"{side} path is excluded by {exclusion!r}.",
                        path,
                    )
                )

        before_result = (
            None
            if baseline_exclusion is not None
            else _analyze_side("baseline", change.baseline, linter, inputs.root)
        )
        after_result = (
            None
            if candidate_exclusion is not None
            else _analyze_side("working_tree", change.working_tree, linter, inputs.root)
        )
        for result in (before_result, after_result):
            if result is None:
                continue
            report["uncompared_findings"].extend(result.findings)
            report["skipped_checks"].extend(result.skipped)
            report["errors"].extend(result.errors)
            for item in result.errors:
                incomplete.append(
                    _incomplete("analysis_error", item["message"], item["path"])
                )
            for item in result.skipped:
                incomplete.append(
                    _incomplete(
                        "skipped_check",
                        f"{item['rule']} skipped: {item['message']}",
                        item["path"],
                    )
                )
            for item in result.findings:
                incomplete.append(
                    _incomplete(
                        "uncompared_finding",
                        f"{item['rule']} is not classified by review.",
                        item["path"],
                    )
                )
            if any(conflict.identity is None for conflict in result.conflicts):
                incomplete.append(
                    _incomplete(
                        "ambiguous_v003_identity",
                        "A V003 conflict has an ambiguous view or key identity.",
                        primary_path,
                    )
                )

        paired = change.kind != "renamed" and change.kind != "deleted"
        before_usable = baseline_exclusion is None and (
            change.baseline.path is None
            or (
                change.baseline.available
                and before_result is not None
                and before_result.parsed
            )
        )
        after_usable = (
            candidate_exclusion is None
            and change.working_tree.available
            and after_result is not None
            and after_result.parsed
        )
        before_state = _side_analysis_state(
            change.baseline, baseline_exclusion, before_result
        )
        after_state = _side_analysis_state(
            change.working_tree, candidate_exclusion, after_result
        )
        present_states = [
            state["state"]
            for state in (before_state, after_state)
            if state["state"] != "absent"
        ]
        analysis_state = (
            "partial"
            if change.kind == "deleted"
            else "analyzed"
            if present_states and all(state == "analyzed" for state in present_states)
            else "skipped"
            if present_states and all(state == "skipped" for state in present_states)
            else "partial"
        )
        row["analysis"] = {
            "state": analysis_state,
            "baseline": before_state,
            "candidate": after_state,
        }
        v003_skipped = any(
            diagnostic["rule"] == "V003"
            for result in (before_result, after_result)
            if result is not None
            for diagnostic in result.skipped
        )
        allow_classification = (
            paired
            and before_usable
            and after_usable
            and baseline_v003_enabled
            and candidate_v003_enabled
            and not v003_skipped
        )
        reason = "comparison_incomplete"
        if not allow_classification:
            if change.kind == "renamed":
                reason = "unpaired_rename"
            elif change.kind == "deleted":
                reason = "candidate_deleted"
            elif baseline_exclusion is not None or candidate_exclusion is not None:
                reason = "excluded_path"
            elif not before_usable or not after_usable:
                reason = "input_or_parse_error"
            elif not baseline_v003_enabled or not candidate_v003_enabled:
                reason = "v003_disabled_or_unknown"
            elif v003_skipped:
                reason = "v003_check_skipped"
            else:
                reason = "comparison_incomplete"
            if change.kind != "renamed" and change.kind != "deleted":
                incomplete.append(
                    _incomplete(
                        "unclassified_v003",
                        "V003 conflicts on this path cannot be compared safely.",
                        primary_path,
                    )
                )
        if (
            paired
            and change.baseline.available
            and change.working_tree.available
            and before_result is not None
            and after_result is not None
            and before_result.parsed
            and after_result.parsed
        ):
            try:
                if _visibility_signature(
                    change.baseline.text or ""
                ) != _visibility_signature(change.working_tree.text or ""):
                    incomplete.append(
                        _incomplete(
                            "visibility_change",
                            "hidden or fields_hidden_by_default changed; visibility semantics are outside V003 comparison.",
                            primary_path,
                        )
                    )
            except Exception as error:
                incomplete.append(
                    _incomplete(
                        "visibility_unavailable",
                        f"Visibility settings could not be compared: {_sanitize(str(error), inputs.root)}",
                        primary_path,
                    )
                )

        report["conflicts"].extend(
            _compare_conflicts(
                before_result,
                after_result,
                allow_classification=allow_classification,
                reason=reason,
            )
        )

    report["file_scope"].sort(
        key=lambda item: (
            item["baseline"]["path"] or item["candidate"]["path"] or "",
            item["candidate"]["path"] or "",
            item["change"],
        )
    )
    report["conflicts"].sort(
        key=lambda item: (
            item["path"] or "",
            item.get("view") or "",
            item["classification"],
            item.get("reason", ""),
        )
    )
    report["uncompared_findings"].sort(key=_diagnostic_key)
    report["skipped_checks"].sort(key=_diagnostic_key)
    report["errors"].sort(key=_diagnostic_key)
    report["incomplete_reasons"] = sorted(
        incomplete,
        key=lambda item: (item.get("path") or "", item["code"], item["message"]),
    )

    has_failing_conflict = any(
        item["classification"] == "new"
        or (item["classification"] == "existing" and item.get("detail") == "worsened")
        for item in report["conflicts"]
    )
    if report["incomplete_reasons"] or report["errors"]:
        report["status"] = "incomplete"
        report["exit_code"] = 2
    elif has_failing_conflict:
        report["status"] = "findings"
        report["exit_code"] = 1
    return report, report["exit_code"]


def _format_member_list(side: dict[str, Any] | None) -> str:
    if side is None:
        return "none"
    return ", ".join(
        f"{member['name'] or '<unnamed>'} ({member['path']}:{member['line'] or '?'})"
        for member in side["members"]
    )


def _render_text(report: dict[str, Any]) -> str:
    lines = [
        "Look Mate review",
        f"Engine: look-mate {report['engine']['version']}",
        f"Baseline: {report['baseline']['ref']} ({report['baseline']['commit'] or 'unresolved'})",
        f"Candidate: {report['candidate']['label']}",
        f"Changed LookML paths: {len(report['file_scope'])}",
    ]
    if report["file_scope"]:
        lines.append("File scope:")
        for item in report["file_scope"]:
            before_path = item["baseline"]["path"] or "<absent>"
            after_path = item["candidate"]["path"] or "<absent>"
            detail = f": {item['rename_match']}" if item.get("rename_match") else ""
            lines.append(f"  [{item['change']}{detail}] {before_path} -> {after_path}")
    config = report["configuration"]
    if config["equal"] is True:
        lines.append(f"Effective configuration: same ({config['candidate']['sha256']})")
    elif config["equal"] is False:
        lines.append("Effective configuration: different")
    else:
        lines.append("Effective configuration: unavailable")

    lines.append("V003 conflicts:")
    if not report["conflicts"]:
        lines.append("  none")
    for item in report["conflicts"]:
        label = f"{item['classification']}" + (
            f" ({item['detail']})" if item.get("detail") else ""
        )
        lines.append(f"  [{label}] {item['path']}: view {item['view'] or '<unnamed>'}")
        if item.get("reason"):
            lines.append(f"    Reason: {item['reason']}")
        lines.append(f"    Baseline keys: {_format_member_list(item['baseline'])}")
        lines.append(f"    Candidate keys: {_format_member_list(item['candidate'])}")
        if item["added_members"]:
            lines.append(
                "    Added keys: "
                + _format_member_list({"members": item["added_members"]})
            )
        if item["removed_members"]:
            lines.append(
                "    Removed keys: "
                + _format_member_list({"members": item["removed_members"]})
            )

    if report["uncompared_findings"]:
        lines.append("Other findings (uncompared):")
        for item in report["uncompared_findings"]:
            lines.append(
                f"  [{item['side']} {item['rule']}] {item['path']}:{item['line'] or '?'} {item['message']}"
            )
    if report["skipped_checks"]:
        lines.append("Skipped checks:")
        for item in report["skipped_checks"]:
            lines.append(
                f"  [{item['side']} {item['rule']}] {item['path']}:{item['line'] or '?'} {item['message']}"
            )
    if report["errors"]:
        lines.append("Errors:")
        for item in report["errors"]:
            lines.append(
                f"  [{item['side']} {item.get('rule') or item.get('kind')}] {item.get('path') or '<input>'}: {item['message']}"
            )
    if report["incomplete_reasons"]:
        lines.append("Incomplete comparisons:")
        for item in report["incomplete_reasons"]:
            location = f" {item['path']}" if item.get("path") else ""
            lines.append(f"  - {item['code']}{location}: {item['message']}")
    lines.append(f"Status: {report['status']} (exit {report['exit_code']})")
    return "\n".join(lines) + "\n"


def run_review(base_ref: str, output_format: str = "text") -> int:
    report, exit_code = _build_report(base_ref)
    if output_format == "json":
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(_render_text(report))
    return exit_code
