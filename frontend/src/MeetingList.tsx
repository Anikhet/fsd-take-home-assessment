import { useState } from "react";
import { FilterBar } from "@/FilterBar";
import { FILTERS } from "@/filters";
import { MeetingRow } from "@/MeetingRow";
import type { Meeting } from "@/types";

export function MeetingList({ meetings }: { meetings: Meeting[] }) {
	const [filter, setFilter] = useState(FILTERS[0]);
	const shown = meetings.filter(filter.keep);

	return (
		<>
			<FilterBar meetings={meetings} selected={filter} onSelect={setFilter} />
			{shown.length === 0 && <p>No meetings match this filter.</p>}
			<ul className="meetings">
				{shown.map((meeting) => (
					<MeetingRow key={meeting.id} meeting={meeting} />
				))}
			</ul>
		</>
	);
}
