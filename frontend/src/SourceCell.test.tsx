import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { SourceCell } from "@/ComparisonTable";
import type { MergedField, Source } from "@/types";

const location: MergedField = {
	value: "Zoom",
	chosen_from: ["calendar:CAL-1"],
	state: "single_source",
	conflict_scope: null,
	values: [{ source: "calendar", record_id: "CAL-1", value: "Zoom" }],
	empty_in: ["crm:CRM-1"],
	unusable_in: ["crm:CRM-2"],
};

function render(recordId: string, inferred = false, source: Source = "calendar") {
	return renderToStaticMarkup(
		<SourceCell field={location} source={source} recordId={recordId} inferred={inferred} />,
	);
}

test("shows the value from the record", () => {
	expect(render("CAL-1")).toBe("Zoom");
});

test("separates a blank value from a field the source does not have", () => {
	expect(render("CRM-1", false, "crm")).toContain("Left blank");
	expect(render("CRM-2")).toContain("Not in this source");
});

test("labels an inferred value", () => {
	expect(render("CAL-1", true)).toContain("inferred from the location");
});

test("does not show one source's value under another source with the same ID", () => {
	expect(render("CAL-1", false, "crm")).toContain("Not in this source");
});

test("says when a value could not be read, instead of calling it blank", () => {
	expect(render("CRM-2", false, "crm")).toContain("No usable value");
});
