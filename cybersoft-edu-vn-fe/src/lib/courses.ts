import catalog from "./catalog.json";
import type { Course } from "./types";

/**
 * Shown while the API is unreachable so the page is never empty.
 * catalog.json is generated from the backend (python -m app.export_catalog) and CI checks it is current.
 */
export const fallbackCourses: Course[] = catalog;

export const courseSymbols = ["◈", "⌘", "◒", "✦"];
