import { IconLabel } from "@/Icon";
import { showValue, STATE_NAMES } from "@/labels";
import { SourceTag } from "@/SourceTag";
import type { Meeting, MergedField } from "@/types";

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
							<th key={record.record_id} scope="col">
								<SourceTag source={record.source} /> {record.record_id}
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
				{field.chosen_from.length > 0 && <small>from {field.chosen_from.join(", ")}</small>}
			</td>
			{records.map((record) => (
				<td key={record.record_id}>
					<SourceCell
						field={field}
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

type SourceCellProps = { field: MergedField; recordId: string; inferred: boolean };

export function SourceCell({ field, recordId, inferred }: SourceCellProps) {
	const found = field.values.find((v) => v.record_id === recordId);
	if (found) {
		return (
			<>
				{showValue(found.value)}
				{inferred && <small>inferred from the location</small>}
			</>
		);
	}
	return <span className="muted">{field.empty_in.includes(recordId) ? "Left blank" : "Not in this source"}</span>;
}
