import { useEffect, useState } from "react";
import type { Meeting, Rejected } from "@/types";

type MeetingsState =
	| { status: "loading" }
	| { status: "error"; message: string }
	| { status: "ready"; meetings: Meeting[]; rejected: Rejected[] };

async function getJson<T>(url: string): Promise<T> {
	const response = await fetch(url);
	if (!response.ok) throw new Error(`${url} returned ${response.status}`);
	return response.json();
}

/**
 * Load the meetings and the rejected records once, when the page opens.
 * One state value, so the page can never be both loading and failed.
 */
export function useMeetings(): MeetingsState {
	const [state, setState] = useState<MeetingsState>({ status: "loading" });

	useEffect(() => {
		// Drop a response that arrives after unmount (React's documented fetch pattern).
		let ignore = false;
		Promise.all([getJson<Meeting[]>("/api/meetings"), getJson<Rejected[]>("/api/rejected")])
			.then(([meetings, rejected]) => {
				if (!ignore) setState({ status: "ready", meetings, rejected });
			})
			.catch((error: Error) => {
				if (!ignore) setState({ status: "error", message: error.message });
			});
		return () => {
			ignore = true;
		};
	}, []);

	return state;
}
