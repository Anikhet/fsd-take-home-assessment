import { IconLabel } from "@/Icon";
import type { Rejected } from "@/types";

export function RejectedRecords({ rejected }: { rejected: Rejected[] }) {
	return (
		<section className="rejected">
			<h2>
				<IconLabel icon="error">Records that could not be read ({rejected.length})</IconLabel>
			</h2>
			<ul>
				{/* The list never changes order, so the index is a stable key. */}
				{rejected.map((record, index) => (
					<li key={index}>
						{record.source} {record.record_id ?? "without an ID"}: {record.reason}
					</li>
				))}
			</ul>
		</section>
	);
}
