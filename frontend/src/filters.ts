import type { Meeting, Source } from "@/types";

const onlyFrom = (source: Source) => (meeting: Meeting) =>
	meeting.sources.length === 1 && meeting.sources[0] === source;

export const FILTERS = [
	{ label: "All", keep: () => true },
	{ label: "Conflicts", keep: (meeting: Meeting) => meeting.conflicts.length > 0 },
	{ label: "CRM only", keep: onlyFrom("crm") },
	{ label: "Calendar only", keep: onlyFrom("calendar") },
];

export type Filter = (typeof FILTERS)[number];
