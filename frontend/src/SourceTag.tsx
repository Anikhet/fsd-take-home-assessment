import { IconLabel } from "@/Icon";
import { SOURCE_NAMES } from "@/labels";
import type { Source } from "@/types";

/** A source name with its icon and color, so CRM and Calendar are told apart at a glance. */
export function SourceTag({ source }: { source: Source }) {
	return (
		<IconLabel icon={source} className={`badge source-${source}`}>
			{SOURCE_NAMES[source]}
		</IconLabel>
	);
}
