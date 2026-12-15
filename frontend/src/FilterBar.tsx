import { FILTERS, type Filter } from "@/filters";
import type { Meeting } from "@/types";

type FilterBarProps = { meetings: Meeting[]; selected: Filter; onSelect: (filter: Filter) => void };

/** One toggle button per filter, each showing how many meetings it keeps. */
export function FilterBar({ meetings, selected, onSelect }: FilterBarProps) {
	return (
		<div className="filters" role="group" aria-label="Filter meetings">
			{FILTERS.map((filter) => (
				<button key={filter.label} aria-pressed={filter === selected} onClick={() => onSelect(filter)}>
					{filter.label} ({meetings.filter(filter.keep).length})
				</button>
			))}
		</div>
	);
}
