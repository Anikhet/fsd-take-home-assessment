import type { MergedField, Source, Value } from "./types";

export const SOURCE_NAMES: Record<Source, string> = { crm: "CRM", calendar: "Calendar" };

export const STATE_NAMES: Record<MergedField["state"], string> = {
	agree: "Agree",
	compatible: "Compatible",
	conflict: "Conflict",
	single_source: "One source",
	missing: "Missing",
};

export function showValue(value: Value): string {
	if (value === null) return "None";
	if (Array.isArray(value)) return value.join(", ");
	if (typeof value === "boolean") return value ? "Yes" : "No";
	return value;
}
