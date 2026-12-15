import { useEffect, useState } from "react";
import { Icon } from "./Icon";
import { MeetingRow } from "./MeetingRow";
import type { Meeting, Rejected } from "./types";

const FILTERS: { label: string; keep: (meeting: Meeting) => boolean }[] = [
	{ label: "All", keep: () => true },
	{ label: "Conflicts", keep: (m) => m.conflicts.length > 0 },
	{ label: "CRM only", keep: (m) => m.sources.join() === "crm" },
	{ label: "Calendar only", keep: (m) => m.sources.join() === "calendar" },
];

async function getJson<T>(url: string): Promise<T> {
	const response = await fetch(url);
	if (!response.ok) throw new Error(`${url} returned ${response.status}`);
	return response.json();
}

export function App() {
	const [data, setData] = useState<{ meetings: Meeting[]; rejected: Rejected[] }>();
	const [error, setError] = useState("");
	const [filter, setFilter] = useState(FILTERS[0]);

	useEffect(() => {
		let ignore = false;
		Promise.all([getJson<Meeting[]>("/api/meetings"), getJson<Rejected[]>("/api/rejected")])
			.then(([meetings, rejected]) => {
				if (!ignore) setData({ meetings, rejected });
			})
			.catch((e: Error) => {
				if (!ignore) setError(e.message);
			});
		return () => {
			ignore = true;
		};
	}, []);

	if (error) return <main role="alert">Could not load the meetings: {error}</main>;
	if (!data) return <main>Loading meetings</main>;

	const shown = data.meetings.filter(filter.keep);

	return (
		<main>
			<h1>Meetings</h1>
			<p>Merged from the CRM and the calendar. Open a meeting to see what each source says. Times are US Eastern.</p>

			<div className="filters" role="group" aria-label="Filter meetings">
				{FILTERS.map((f) => (
					<button key={f.label} aria-pressed={f === filter} onClick={() => setFilter(f)}>
						{f.label} ({data.meetings.filter(f.keep).length})
					</button>
				))}
			</div>

			{data.rejected.length > 0 && (
				<section className="rejected">
					<h2>
						<Icon name="error" />
						Records that could not be read ({data.rejected.length})
					</h2>
					<ul>
						{data.rejected.map((r, i) => (
							<li key={i}>
								{r.source} {r.record_id ?? "without an ID"}: {r.reason}
							</li>
						))}
					</ul>
				</section>
			)}

			{shown.length === 0 && <p>No meetings match this filter.</p>}
			<ul className="meetings">
				{shown.map((m) => (
					<MeetingRow key={m.id} meeting={m} />
				))}
			</ul>
		</main>
	);
}
