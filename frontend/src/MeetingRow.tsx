import { Icon, IconLabel } from "@/Icon";
import { MeetingDetails } from "@/MeetingDetails";
import { SourceTag } from "@/SourceTag";
import type { Meeting } from "@/types";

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
							<IconLabel icon="cancelled" className="badge cancelled">
								Cancelled
							</IconLabel>
						)}
						{meeting.conflicts.length > 0 && (
							<IconLabel icon="conflict" className="badge conflict">
								Conflict: {meeting.conflicts.join(", ")}
							</IconLabel>
						)}
						{meeting.match.status === "ambiguous" && (
							<IconLabel icon="conflict" className="badge conflict">
								Ambiguous match
							</IconLabel>
						)}
						{meeting.match.status === "possible_match" && (
							<IconLabel icon="duplicate" className="badge">
								Possible match
							</IconLabel>
						)}
						{meeting.warnings.length > 0 && (
							<IconLabel icon="error" className="badge conflict">
								Check format and location
							</IconLabel>
						)}
						{meeting.possible_duplicates.length > 0 && (
							<IconLabel icon="duplicate" className="badge">
								Possible duplicate
							</IconLabel>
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
