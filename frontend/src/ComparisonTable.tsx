import { IconLabel } from "@/Icon";
import { SOURCE_NAMES, showValue, STATE_NAMES } from "@/labels";
import type { Meeting, MergedField, Source } from "@/types";

/** One row for each field, and one column for each source record. */
export function ComparisonTable({ meeting }: { meeting: Meeting }) {
	return (
		<div className="scroll">
			<table>
				<thead>
					<tr>
						<th scope="col">Field</th>
						<th scope="col">Shown</th>
						{meeting.records.map((record) => (
							<th key={`${record.source}:${record.record_id}`} scope="col">
								{SOURCE_NAMES[record.source]} · {record.record_id}
							</th>
						))}
						<th scope="col">Comparison</th>
					</tr>
				</thead>
				<tbody>
					{Object.entries(meeting.fields).map(([name, field]) => (
						<FieldRow key={name} name={name} field={field} records={meeting.records} />
					))}
				</tbody>
			</table>
		</div>
	);
}

type FieldRowProps = { name: string; field: MergedField; records: Meeting["records"] };

function FieldRow({ name, field, records }: FieldRowProps) {
	return (
		<tr className={field.state}>
			<th scope="row">{name}</th>
			<td>
				{showValue(field.value)}
				{field.chosen_from.length > 0 && <small>from {field.chosen_from.map(describeRef).join(", ")}</small>}
			</td>
			{records.map((record) => (
				<td key={`${record.source}:${record.record_id}`}>
					<SourceCell
						field={field}
						source={record.source}
						recordId={record.record_id}
						inferred={name === "format" && record.source === "calendar"}
					/>
				</td>
			))}
			<td>
				<IconLabel icon={field.state} className={`state state-${field.state}`}>
					{STATE_NAMES[field.state]}
				</IconLabel>
				{field.conflict_scope === "within_source" && <small>between calendar entries</small>}
			</td>
		</tr>
	);
}

type SourceCellProps = { field: MergedField; source: Source; recordId: string; inferred: boolean };

export function SourceCell({ field, source, recordId, inferred }: SourceCellProps) {
	// Match on the source too: a CRM record and a calendar record can share an ID.
	const found = field.values.find((v) => v.source === source && v.record_id === recordId);
	if (found) {
		return (
			<>
				{showValue(found.value)}
				{inferred && <small>inferred from the location</small>}
			</>
		);
	}
	const ref = `${source}:${recordId}`;
	if (field.unusable_in.includes(ref)) return <span className="muted">No usable value (see data issues)</span>;
	return <span className="muted">{field.empty_in.includes(ref) ? "Left blank" : "Not in this source"}</span>;
}

/** Turn the API's "calendar:CAL-A2" into "Calendar · CAL-A2", keeping the source in view. */
function describeRef(ref: string): string {
	const colon = ref.indexOf(":");
	const source = ref.slice(0, colon) as Source;
	return `${SOURCE_NAMES[source]} · ${ref.slice(colon + 1)}`;
}
