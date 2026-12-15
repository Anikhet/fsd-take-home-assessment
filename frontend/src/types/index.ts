// These mirror the response models in backend/app/models.py.

export type Source = "crm" | "calendar";

export type Value = string | boolean | string[] | null;

export type MatchStatus = "matched" | "ambiguous" | "possible_match" | "unmatched";

export type MergedField = {
	value: Value;
	chosen_from: string[]; // "source:id", such as "calendar:CAL-A2"
	state: "agree" | "compatible" | "conflict" | "single_source" | "missing";
	conflict_scope: "between_sources" | "within_source" | null;
	values: { source: Source; record_id: string; value: Value }[];
	empty_in: string[]; // "source:id"
	unusable_in: string[]; // "source:id", records whose value could not be read
};

export type Meeting = {
	id: string;
	date: string;
	sources: Source[];
	fields: Record<string, MergedField>;
	conflicts: string[];
	possible_duplicates: string[];
	warnings: string[];
	match: { rule: string; status: MatchStatus; reasons: string[] };
	issues: { record_id: string; field: string; raw: unknown; message: string }[];
	records: { source: Source; record_id: string; raw: Record<string, unknown> }[];
};

export type Rejected = { source: Source; record_id: string | null; reason: string };
