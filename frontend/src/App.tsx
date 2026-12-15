import { MeetingList } from "@/MeetingList";
import { RejectedRecords } from "@/RejectedRecords";
import { useMeetings } from "@/useMeetings";

export function App() {
	const result = useMeetings();

	// The heading stays put while loading, so nothing above the list moves when the data arrives.
	return (
		<main>
			<h1>Meetings</h1>
			<p>Merged from the CRM and the calendar. Open a meeting to see what each source says. Times are US Eastern.</p>

			{result.status === "loading" && <p role="status">Loading meetings…</p>}
			{result.status === "error" && <p role="alert">Could not load the meetings: {result.message}</p>}
			{result.status === "ready" && result.rejected.length > 0 && <RejectedRecords rejected={result.rejected} />}
			{result.status === "ready" && <MeetingList meetings={result.meetings} />}
		</main>
	);
}
