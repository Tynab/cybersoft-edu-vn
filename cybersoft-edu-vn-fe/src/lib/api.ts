import type { AdvisorResponse, ChatMessage, Course } from "./types";

export const apiBaseUrl = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/+$/, "");

/** Limits enforced by the backend's AdvisorRequest schema. */
export const MAX_HISTORY_MESSAGES = 12;
export const MAX_MESSAGE_LENGTH = 4_000;
const MAX_HISTORY_CONTENT_LENGTH = 8_000;
const ADVISOR_TIMEOUT_MS = 90_000;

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
  return response.json();
}

/** Keep only the most recent turns, each within the size the API accepts. */
export function trimHistory(history: ChatMessage[]): ChatMessage[] {
  return history
    .slice(-MAX_HISTORY_MESSAGES)
    .map((message) => ({ role: message.role, content: message.content.slice(0, MAX_HISTORY_CONTENT_LENGTH) }))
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
  return response.json();
}

async function errorMessage(response: Response): Promise<string> {
  if (response.status === 429) return "Bạn gửi câu hỏi hơi nhanh. Vui lòng đợi một chút rồi thử lại.";
  const body = await response.json().catch(() => null);
  // FastAPI returns a string for handled errors and a list of issues for validation errors.
  if (typeof body?.detail === "string" && body.detail.trim()) return body.detail;
  if (response.status === 422) return "Câu hỏi chưa hợp lệ. Vui lòng viết ngắn gọn hơn và thử lại.";
  return "Advisor hiện chưa phản hồi được. Vui lòng thử lại.";
}
