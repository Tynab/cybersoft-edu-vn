import { describe, expect, it, vi } from "vitest";
import { AdvisorError, MAX_HISTORY_MESSAGES, MAX_MESSAGE_LENGTH, askAdvisor, getCourses, stripCitations, trimHistory } from "./api";
import type { ChatMessage } from "./types";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("trimHistory", () => {
  it("keeps the most recent turns within the API limits", () => {
    const history: ChatMessage[] = Array.from({ length: 20 }, (_, index) => ({
      role: index % 2 === 0 ? "user" : "assistant",
      content: `message ${index}`,
    }));

    const trimmed = trimHistory(history);

    expect(trimmed).toHaveLength(MAX_HISTORY_MESSAGES);
    expect(trimmed[0].content).toBe(`message ${20 - MAX_HISTORY_MESSAGES}`);
    expect(trimmed.at(-1)?.content).toBe("message 19");
  });

  it("truncates very long answers and drops blank ones", () => {
    const trimmed = trimHistory([
      { role: "assistant", content: "x".repeat(9_000) },
      { role: "user", content: "   " },
    ]);

    expect(trimmed).toHaveLength(1);
    expect(trimmed[0].content).toHaveLength(MAX_MESSAGE_LENGTH);
  });
});

describe("askAdvisor", () => {
  it("posts the message with trimmed history", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse({ answer: "Hi", recommendations: [], seed_entities: [], sources: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const history: ChatMessage[] = Array.from({ length: 15 }, () => ({ role: "user", content: "hello" }));

    const result = await askAdvisor("Học gì?", history);

    expect(result.answer).toBe("Hi");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://localhost:8000/v1/advisor/chat");
    const body = JSON.parse(init.body);
    expect(body.message).toBe("Học gì?");
    expect(body.history).toHaveLength(MAX_HISTORY_MESSAGES);
    expect(body).not.toHaveProperty("dataset_id");
  });

  it("shows the server's message for handled errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: "Dịch vụ AI tạm thời lỗi." }, 502)));

    await expect(askAdvisor("?", [])).rejects.toMatchObject({ message: "Dịch vụ AI tạm thời lỗi.", status: 502 });
  });

  it("turns validation error lists into readable text", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: [{ msg: "too long" }] }, 422)));

    await expect(askAdvisor("?", [])).rejects.toThrow("Câu hỏi chưa hợp lệ");
  });

  it("explains rate limiting and network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 429 })));
    await expect(askAdvisor("?", [])).rejects.toThrow("hơi nhanh");

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(askAdvisor("?", [])).rejects.toBeInstanceOf(AdvisorError);
    await expect(askAdvisor("?", [])).rejects.toThrow("Không kết nối được");
  });
});

describe("getCourses", () => {
  it("throws when the API fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 500 })));

    await expect(getCourses()).rejects.toThrow("Không thể tải danh sách khóa học.");
  });
});

describe("response handling", () => {
  it("rejects a 200 response that is not JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>Bad gateway</html>", { status: 200 })));

    await expect(askAdvisor("?", [])).rejects.toThrow("dữ liệu không hợp lệ");
  });

  it("fills in missing lists and drops malformed items", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(jsonResponse({ answer: "Hi", recommendations: [{ course: { id: 1 } }] })),
    );

    await expect(askAdvisor("?", [])).resolves.toEqual({
      answer: "Hi",
      recommendations: [],
      seed_entities: [],
      sources: [],
    });
  });

  it("keeps only well-formed courses", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse([{ id: "x" }])));

    await expect(getCourses()).resolves.toEqual([]);
  });
});

describe("stripCitations", () => {
  it("removes internal chunk ids but keeps ordinary brackets", () => {
    expect(stripCitations("Học Java [course-java-backend-cloud:catalog:0001], [doc-1:chunk:0002].")).toBe("Học Java.");
    expect(stripCitations("Mảng [1, 2] vẫn giữ nguyên.")).toBe("Mảng [1, 2] vẫn giữ nguyên.");
  });
});
