import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { fallbackCourses } from "@/lib/courses";
import Home from "./page";

const advisorAnswer = {
  answer: "Bạn nên học Java Spring [course-java-backend-cloud:catalog:0001].",
  recommendations: [{ course: fallbackCourses[1], reason: "Phù hợp với Java Back-End Developer." }],
  seed_entities: [fallbackCourses[1].title],
  sources: [
    {
      chunk_id: "course-java-backend-cloud:catalog:0001",
      document_id: "course-java-backend-cloud",
      title: fallbackCourses[1].title,
      text: "Java, Spring Boot",
    },
  ],
};

function mockApi(advisor: () => Promise<Response>) {
  const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>((url) => {
    if (url.endsWith("/v1/courses")) return Promise.reject(new TypeError("offline"));
    return advisor();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Home", () => {
  it("shows the fallback catalog when the API is offline", async () => {
    mockApi(() => Promise.reject(new TypeError("offline")));

    render(<Home />);

    for (const course of fallbackCourses) {
      expect(screen.getByRole("heading", { name: course.title })).toBeInTheDocument();
    }
    expect(screen.getByText("01")).toBeInTheDocument();
  });

  it("sends a question and shows the answer, recommendation and sources", async () => {
    const user = userEvent.setup();
    const fetchMock = mockApi(async () => new Response(JSON.stringify(advisorAnswer), { status: 200 }));
    render(<Home />);

    await user.type(screen.getByLabelText("Câu hỏi cho advisor"), "Mình muốn học backend");
    await user.click(screen.getByRole("button", { name: "Gửi câu hỏi" }));

    expect(await screen.findByText("Bạn nên học Java Spring.")).toBeInTheDocument();
    expect(screen.getByText("Mình muốn học backend")).toBeInTheDocument();
    const results = screen.getByRole("region", { name: "Đề xuất cho bạn" });
    expect(within(results).getByText("Phù hợp với Java Back-End Developer.")).toBeInTheDocument();
    expect(within(results).getByText(/đã dùng 1 nguồn dữ liệu/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/v1/advisor/chat",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("shows an error message when the advisor fails", async () => {
    const user = userEvent.setup();
    mockApi(async () => new Response(JSON.stringify({ detail: "Dịch vụ AI tạm thời lỗi." }), { status: 502 }));
    render(<Home />);

    await user.click(screen.getByRole("button", { name: /chưa biết lập trình/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Dịch vụ AI tạm thời lỗi.");
    await waitFor(() => expect(screen.queryByRole("status")).not.toBeInTheDocument());
  });

  it("puts a failed question back in the input and leaves it out of the next request", async () => {
    const user = userEvent.setup();
    let attempt = 0;
    const fetchMock = mockApi(async () => {
      attempt += 1;
      if (attempt === 1) return new Response("", { status: 503 });
      return new Response(JSON.stringify(advisorAnswer), { status: 200 });
    });
    render(<Home />);
    const input = screen.getByLabelText("Câu hỏi cho advisor");

    await user.type(input, "Câu hỏi đầu tiên");
    await user.click(screen.getByRole("button", { name: "Gửi câu hỏi" }));

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(input).toHaveValue("Câu hỏi đầu tiên");
    expect(screen.queryByText("Câu hỏi đầu tiên", { selector: ".message" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Gửi lại" }));

    expect(await screen.findByText("Bạn nên học Java Spring.")).toBeInTheDocument();
    const advisorCalls = fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/v1/advisor/chat"));
    const lastBody = JSON.parse(String(advisorCalls.at(-1)?.[1]?.body));
    expect(lastBody.history).toEqual([]);
    expect(lastBody.message).toBe("Câu hỏi đầu tiên");
  });

  it("prefills the question when a course card is clicked", async () => {
    const user = userEvent.setup();
    mockApi(() => Promise.reject(new TypeError("offline")));
    render(<Home />);

    await user.click(screen.getByRole("button", { name: `Hỏi advisor về ${fallbackCourses[0].title}` }));

    expect(screen.getByLabelText("Câu hỏi cho advisor")).toHaveValue(
      `Mình muốn tìm hiểu về ${fallbackCourses[0].title}. Khóa này phù hợp với ai?`,
    );
    expect(screen.getByLabelText("Câu hỏi cho advisor")).toHaveFocus();
  });
});
