import type { AdvisorResponse, ChatMessage, Course } from "./types";

export const apiBaseUrl = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/+$/, "");

/** Limits enforced by the backend's AdvisorRequest schema. */
export const MAX_HISTORY_MESSAGES = 8;
export const MAX_MESSAGE_LENGTH = 2_000;
// The backend gives up after two OpenAI calls of at most 25 s with one retry each (~100 s).
const ADVISOR_TIMEOUT_MS = 110_000;

export class AdvisorError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "AdvisorError";
  }
}

export async function getCourses(signal?: AbortSignal): Promise<Course[]> {
  const response = await fetch(`${apiBaseUrl}/v1/courses`, { cache: "no-store", signal });
  if (!response.ok) throw new AdvisorError("Không thể tải danh sách khóa học.", response.status);
  const body: unknown = await response.json().catch(() => null);
  if (!Array.isArray(body)) throw new AdvisorError("Danh sách khóa học không hợp lệ.");
  return body.filter(isCourse);
}

/** Keep only the most recent turns, each within the size the API accepts. */
export function trimHistory(history: ChatMessage[]): ChatMessage[] {
  return history
    .slice(-MAX_HISTORY_MESSAGES)
    .map((message) => ({ role: message.role, content: message.content.trim().slice(0, MAX_MESSAGE_LENGTH) }))
    .filter((message) => message.content.trim().length > 0);
}

export async function askAdvisor(message: string, history: ChatMessage[]): Promise<AdvisorResponse> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}/v1/advisor/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message.slice(0, MAX_MESSAGE_LENGTH), history: trimHistory(history) }),
      signal: AbortSignal.timeout(ADVISOR_TIMEOUT_MS),
    });
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === "TimeoutError";
    throw new AdvisorError(
      timedOut
        ? "Advisor phản hồi quá lâu. Vui lòng thử lại."
        : "Không kết nối được tới advisor. Vui lòng kiểm tra mạng hoặc thử lại sau.",
    );
  }
  if (!response.ok) {
    throw new AdvisorError(await errorMessage(response), response.status);
  }
  const body: unknown = await response.json().catch(() => null);
  const parsed = parseAdvisorResponse(body);
  if (!parsed) throw new AdvisorError("Advisor trả về dữ liệu không hợp lệ. Vui lòng thử lại.", response.status);
  return parsed;
}

const CITATION = /\s*\[[\w.-]+:(?:chunk|catalog):\d+\](?:\s*,?\s*\[[\w.-]+:(?:chunk|catalog):\d+\])*/g;

/** Remove internal source ids such as [course-java:catalog:0001]; the page lists sources separately. */
export function stripCitations(text: string): string {
  return text.replace(CITATION, "").trim();
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function isCourse(value: unknown): value is Course {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    typeof value.short_description === "string" &&
    typeof value.duration === "string" &&
    typeof value.level === "string" &&
    typeof value.accent === "string" &&
    isStringArray(value.skills) &&
    isStringArray(value.careers)
  );
}

function parseAdvisorResponse(value: unknown): AdvisorResponse | null {
  if (!isRecord(value) || typeof value.answer !== "string") return null;
  const recommendations = Array.isArray(value.recommendations)
    ? value.recommendations.filter(
        (item): item is AdvisorResponse["recommendations"][number] =>
          isRecord(item) && isCourse(item.course) && typeof item.reason === "string",
      )
    : [];
  const sources = Array.isArray(value.sources)
    ? value.sources.filter(
        (item): item is AdvisorResponse["sources"][number] =>
          isRecord(item) && typeof item.chunk_id === "string" && typeof item.title === "string",
      )
    : [];
  return {
    answer: value.answer,
    recommendations,
    seed_entities: isStringArray(value.seed_entities) ? value.seed_entities : [],
    sources,
  };
}

async function errorMessage(response: Response): Promise<string> {
  if (response.status === 429) return "Bạn gửi câu hỏi hơi nhanh. Vui lòng đợi một chút rồi thử lại.";
  const body = await response.json().catch(() => null);
  // FastAPI returns a string for handled errors and a list of issues for validation errors.
  if (typeof body?.detail === "string" && body.detail.trim()) return body.detail;
  if (response.status === 422) return "Câu hỏi chưa hợp lệ. Vui lòng viết ngắn gọn hơn và thử lại.";
  return "Advisor hiện chưa phản hồi được. Vui lòng thử lại.";
}
