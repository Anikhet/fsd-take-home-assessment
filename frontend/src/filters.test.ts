import { expect, test } from "vitest";
import { FILTERS } from "@/filters";
import type { Meeting } from "@/types";

const meeting = (sources: Meeting["sources"], conflicts: string[] = []) => ({ sources, conflicts }) as Meeting;
const both = meeting(["crm", "calendar"], ["location"]);
const crm = meeting(["crm"]);
const calendar = meeting(["calendar"]);

function labelsKeeping(m: Meeting): string[] {
	return FILTERS.filter((filter) => filter.keep(m)).map((filter) => filter.label);
}

test("a meeting in both sources is only in All, or Conflicts when it has one", () => {
	expect(labelsKeeping(both)).toEqual(["All", "Conflicts"]);
});

test("a meeting from one source is in that source's filter only", () => {
	expect(labelsKeeping(crm)).toEqual(["All", "CRM only"]);
	expect(labelsKeeping(calendar)).toEqual(["All", "Calendar only"]);
});
