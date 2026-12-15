import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { SourceCell } from "@/ComparisonTable";
import type { MergedField } from "@/types";

const location: MergedField = {
	value: "Zoom",
	chosen_from: ["CAL-1"],
	state: "single_source",
	conflict_scope: null,
	values: [{ source: "calendar", record_id: "CAL-1", value: "Zoom" }],
	empty_in: ["CRM-1"],
};

function render(recordId: string, inferred = false) {
	return renderToStaticMarkup(<SourceCell field={location} recordId={recordId} inferred={inferred} />);
}

test("shows the value from the record", () => {
	expect(render("CAL-1")).toBe("Zoom");
});

test("separates a blank value from a field the source does not have", () => {
	expect(render("CRM-1")).toContain("Left blank");
	expect(render("CRM-2")).toContain("Not in this source");
});

test("labels an inferred value", () => {
	expect(render("CAL-1", true)).toContain("inferred from the location");
});
