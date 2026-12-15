import { Icon } from "./Icon";
import { SOURCE_NAMES } from "./labels";
import type { Source } from "./types";

/** A source name with its icon and color, so CRM and Calendar are told apart at a glance. */
export function SourceTag({ source }: { source: Source }) {
	return (
		<span className={`source source-${source}`}>
			<Icon name={source} />
			{SOURCE_NAMES[source]}
		</span>
	);
}
