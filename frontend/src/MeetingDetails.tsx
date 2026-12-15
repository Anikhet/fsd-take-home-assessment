import { ComparisonTable } from "@/ComparisonTable";
import type { Meeting } from "@/types";

export function MeetingDetails({ meeting }: { meeting: Meeting }) {
	return (
		<div className="details">
			{meeting.warnings.length > 0 && (
				<>
					<h3>Values that contradict each other</h3>
					<ul>
						{meeting.warnings.map((warning) => (
							<li key={warning}>{warning}</li>
						))}
					</ul>
				</>
			)}
			<ComparisonTable meeting={meeting} />
			<MatchReasons meeting={meeting} />
			{meeting.issues.length > 0 && <DataIssues issues={meeting.issues} />}
			<details>
				<summary>Original records</summary>
				<pre>{JSON.stringify(meeting.records.map((record) => record.raw), null, 2)}</pre>
			</details>
		</div>
	);
}

const MATCH_HEADINGS: Record<Meeting["match"]["status"], string> = {
	matched: "Why these records were matched",
	ambiguous: "Why this was not matched: two records fit equally well",
	possible_match: "Why this was not matched: the evidence is too weak",
	unmatched: "Why this is in one source only",
};

function MatchReasons({ meeting }: { meeting: Meeting }) {
	const duplicates = meeting.possible_duplicates;
	return (
		<>
			<h3>{MATCH_HEADINGS[meeting.match.status]}</h3>
			<ul>
				{meeting.match.reasons.map((reason) => (
					<li key={reason}>{reason}</li>
				))}
				{duplicates.length > 0 && (
					<li>
						{duplicates.join(" and ")} overlap and share an organizer and a client, so they are treated as one
						meeting. This is an assumption.
					</li>
				)}
			</ul>
		</>
	);
}

function DataIssues({ issues }: { issues: Meeting["issues"] }) {
	return (
		<>
			<h3>Data issues</h3>
			<ul>
				{issues.map((issue, index) => (
					<li key={index}>
						{issue.record_id}, {issue.field}: {issue.message}
					</li>
				))}
			</ul>
		</>
	);
}
