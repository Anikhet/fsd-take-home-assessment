import { Icon } from "./Icon";
import { MeetingDetails } from "./MeetingDetails";
import { SourceTag } from "./SourceTag";
import type { Meeting } from "./types";

function formatDate(isoDate: string): string {
	// Read and print in UTC so that the viewer's timezone cannot move the date.
	return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-US", {
		weekday: "short",
		month: "short",
		day: "numeric",
		timeZone: "UTC",
	});
}

export function MeetingRow({ meeting }: { meeting: Meeting }) {
	const { fields } = meeting;
	const who = [fields.client.value, fields.company.value].filter(Boolean).join(", ");
	const whoAndWhere = [who, fields.location.value].filter(Boolean).join(" · ");

	return (
		<li>
			<details>
				<summary>
					<Icon name="chevron" />
					<span className="when">
						{formatDate(meeting.date)}
						<br />
						{fields.start.value ?? "No time"}
					</span>
					<span className="what">
						<strong>{fields.title.value ?? "Untitled"}</strong>
						<br />
						{whoAndWhere || "No client or location"}
					</span>
					<span className="badges">
						{fields.status.value === "cancelled" && (
							<b className="badge cancelled">
								<Icon name="cancelled" />
								Cancelled
							</b>
						)}
						{meeting.conflicts.length > 0 && (
							<b className="badge conflict">
								<Icon name="conflict" />
								Conflict: {meeting.conflicts.join(", ")}
							</b>
						)}
						{meeting.possible_duplicates.length > 0 && (
							<b className="badge">
								<Icon name="duplicate" />
								Possible duplicate
							</b>
						)}
						{meeting.sources.map((source) => (
							<SourceTag key={source} source={source} />
						))}
					</span>
				</summary>
				<MeetingDetails meeting={meeting} />
			</details>
		</li>
	);
}
