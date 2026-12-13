import csv
import json
from dataclasses import asdict, dataclass
from html import escape
from pathlib import Path

from .gates import check
from .models import (
    ChangeRecord,
    ErrorRecord,
    GroupSummary,
    Metadata,
    PolicyExplanation,
    TransitionSummary,
)


def safe(s: str) -> str:
    stripped = s.lstrip()
    if stripped.startswith(("=", "+", "-", "@")) or any(
        ord(c) < 32 or 127 <= ord(c) <= 159 for c in s[: len(s) - len(stripped) + 1]
    ):
        return "'" + s
    return s


def percent(v: float | None) -> str:
    return "N/A" if v is None else f"{v:.2%}"


@dataclass(frozen=True)
class ImpactReport:
    summary: TransitionSummary
    groups: tuple[GroupSummary, ...]
    changes: tuple[ChangeRecord, ...]
    errors: tuple[ErrorRecord, ...]
    metadata: Metadata
    policy_explanations: tuple[PolicyExplanation, ...]
    schema_version: str = "1"

    def _text(self) -> str:
        s = self.summary
        m = self.metadata
        lines = [
            f"Rows {s.total_rows} | evaluated {s.evaluated_rows} | failed {s.failed_rows}",
            f"TT {s.tt} | TF {s.tf} | FT {s.ft} | FF {s.ff}",
            f"Eligible {s.old_eligible} -> {s.new_eligible} | {s.changed} reversal{'s' if s.changed != 1 else ''} ({percent(s.change_rate)})",
            f"Loss {percent(s.loss_rate)} | gain {percent(s.gain_rate)} | net {percent(s.net_rate_delta)} | retention {percent(s.retention_rate)}",
        ]
        if s.weighted:
            w = s.weighted
            lines.append(
                f"Eligible value ({json.dumps(w.field)}) | lost {w.lost_value} | gained {w.gained_value} | net {w.net_change}"
            )
        if m.group_by is not None:
            lines.append(
                "Group | evaluated | failed | TT TF FT FF | loss"
                + (" | lost value | gained value | net" if s.weighted else "")
            )
            for g in self.groups:
                label = "<missing>" if g.missing else json.dumps(g.group)
                t = g.summary
                extra = (
                    f" | {t.weighted.lost_value} | {t.weighted.gained_value} | {t.weighted.net_change}"
                    if t.weighted
                    else ""
                )
                lines.append(
                    f"{label} | {t.evaluated_rows} | {t.failed_rows} | {t.tt} {t.tf} {t.ft} {t.ff} | {percent(t.loss_rate)}{extra}"
                )
        if m.policy:
            lines.append(
                f"Masked {m.masked_changes} | explanations evaluated {m.evaluated_explanations} | skipped {m.skipped_explanations} | latent reversals found {m.latent_reversals}"
            )
        return "\n".join(lines)

    def show(self) -> None:
        print(self._text())

    def to_json(self, path: str | Path | None = None) -> str:
        data = asdict(self)
        if self.summary.weighted is None:
            del data["summary"]["weighted"]
            for group in data["groups"]:
                del group["summary"]["weighted"]
        if not self.metadata.include_details:
            for k in ("changes", "errors", "policy_explanations"):
                del data[k]
        else:
            for e in data["policy_explanations"]:
                e["changed_predicate_count"] = len(e["changed_rules"])
        result = json.dumps(
            data, ensure_ascii=False, allow_nan=False, indent=2, default=str
        )
        if path is not None:
            Path(path).write_text(result, encoding="utf-8")
        return result

    def to_csv(self, path: str | Path) -> None:
        if not self.metadata.include_details:
            raise ValueError("CSV requires include_details=True")
        with Path(path).open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "id",
                    "group",
                    "old_decision",
                    "new_decision",
                    "changed_rules",
                    "minimal_sets",
                    "explanation_status",
                ]
            )
            for c in self.changes:
                writer.writerow(
                    [
                        safe(str(c.id)),
                        safe(
                            "<missing>"
                            if c.group_missing
                            else str(c.group)
                            if self.metadata.group_by is not None
                            else ""
                        ),
                        c.old_decision,
                        c.new_decision,
                        json.dumps(c.changed_rules),
                        json.dumps(c.minimal_sets),
                        c.explanation_status,
                    ]
                )

    def to_html(self, path: str | Path) -> None:
        parts = [
            '<!doctype html><meta charset="utf-8"><title>RuleDelta</title><style>body{font:16px system-ui;margin:3rem;color:#123}td,th{padding:.5rem;border-bottom:1px solid #ccc}pre{line-height:1.7}</style><h1>RuleDelta</h1><pre>',
            escape(self._text()),
            "</pre>",
        ]
        if self.changes:
            parts.append(
                "<h2>Changed decisions</h2><table><tr><th>ID</th><th>Group</th><th>Old</th><th>New</th><th>Changed rules</th><th>Minimal sufficient change sets</th><th>Status</th></tr>"
            )
            for c in self.changes:
                fields = (
                    c.id,
                    "<missing>"
                    if c.group_missing
                    else json.dumps(c.group, ensure_ascii=False),
                    c.old_decision,
                    c.new_decision,
                    c.changed_rules,
                    c.minimal_sets,
                    c.explanation_status,
                )
                parts.append(
                    "<tr>"
                    + "".join(f"<td>{escape(str(v))}</td>" for v in fields)
                    + "</tr>"
                )
            parts.append("</table>")
        Path(path).write_text("".join(parts), encoding="utf-8")

    def assert_limits(
        self,
        *,
        max_change_rate: float | None = None,
        max_loss_rate: float | None = None,
        max_failed_rows: int | None = 0,
        max_group_loss_rate: float | None = None,
        min_group_size: int = 1,
    ) -> None:
        check(
            self,
            max_change_rate,
            max_loss_rate,
            max_failed_rows,
            max_group_loss_rate,
            min_group_size,
        )
