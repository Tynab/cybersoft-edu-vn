import type { AdvisorResponse, ChatMessage, Course } from "./types";

const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function getCourses(): Promise<Course[]> {
  const response = await fetch(`${apiBaseUrl}/v1/courses`, { cache: "no-store" });
  if (!response.ok) throw new Error("Không thể tải danh sách khóa học.");
  return response.json();
}

export async function askAdvisor(message: string, history: ChatMessage[]): Promise<AdvisorResponse> {
  const response = await fetch(`${apiBaseUrl}/v1/advisor/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dataset_id: "cybersoft-courses", message, history }),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    throw new Error(detail?.detail || "Advisor hiện chưa phản hồi được. Vui lòng thử lại.");
  }
  return response.json();
}
