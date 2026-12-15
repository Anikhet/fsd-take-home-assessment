import type { ReactNode } from "react";

// Paths from Lucide (https://lucide.dev, ISC license), inlined to avoid a dependency.
const PATHS = {
	crm: (
		<>
			<ellipse cx="12" cy="5" rx="9" ry="3" />
			<path d="M3 5v14a9 3 0 0 0 18 0V5" />
			<path d="M3 12a9 3 0 0 0 18 0" />
		</>
	),
	calendar: (
		<>
			<path d="M8 2v3" />
			<path d="M16 2v3" />
			<rect x="3" y="3" width="18" height="18" rx="2" />
			<path d="M3 9h18" />
		</>
	),
	agree: <path d="M20 6 9 17l-5-5" />,
	compatible: (
		<>
			<path d="M5 15a6.5 6.5 0 0 1 7 0 6.5 6.5 0 0 0 7 0" />
			<path d="M5 9a6.5 6.5 0 0 1 7 0 6.5 6.5 0 0 0 7 0" />
		</>
	),
	single_source: (
		<>
			<circle cx="12" cy="12" r="1" />
			<circle cx="12" cy="12" r="10" />
		</>
	),
	missing: <path d="M5 12h14" />,
	chevron: <path d="m9 18 6-6-6-6" />,
	conflict: (
		<>
			<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3" />
			<path d="M12 9v4" />
			<path d="M12 17h.01" />
		</>
	),
	error: (
		<>
			<circle cx="12" cy="12" r="10" />
			<path d="M12 8v4" />
			<path d="M12 16h.01" />
		</>
	),
	cancelled: (
		<>
			<circle cx="12" cy="12" r="10" />
			<path d="m4.9 4.9 14.2 14.2" />
		</>
	),
	duplicate: (
		<>
			<rect width="14" height="14" x="8" y="8" rx="2" />
			<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" />
		</>
	),
};

type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
	return (
		<svg
			className={`icon icon-${name}`}
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			strokeWidth="2"
			strokeLinecap="round"
			strokeLinejoin="round"
			aria-hidden="true"
		>
			{PATHS[name]}
		</svg>
	);
}

type IconLabelProps = { icon: IconName; className?: string; children: ReactNode };

/** An icon followed by its words. The icon is decorative: the words carry the meaning. */
export function IconLabel({ icon, className, children }: IconLabelProps) {
	return (
		<span className={className ? `icon-label ${className}` : "icon-label"}>
			<Icon name={icon} />
			{children}
		</span>
	);
}
