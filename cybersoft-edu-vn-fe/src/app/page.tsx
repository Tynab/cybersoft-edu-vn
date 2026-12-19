"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { MAX_MESSAGE_LENGTH, askAdvisor, getCourses, stripCitations } from "@/lib/api";
import { courseSymbols, fallbackCourses } from "@/lib/courses";
import type { AdvisorResponse, ChatMessage, Course } from "@/lib/types";

const starterQuestions = [
  "Mình chưa biết lập trình, muốn đi làm trong khoảng 6 tháng thì nên học gì?",
  "Mình đã biết Python cơ bản, muốn đi theo Data thì lộ trình nào phù hợp?",
  "Khóa Java có học Spring Boot, Docker và Microservice không?",
];

export default function Home() {
  const [courses, setCourses] = useState<Course[]>(fallbackCourses);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [answer, setAnswer] = useState<AdvisorResponse | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [failedMessage, setFailedMessage] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const chatBodyRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    getCourses(controller.signal)
      .then((items) => {
        if (items.length > 0) setCourses(items);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const body = chatBodyRef.current;
    if (body) body.scrollTop = body.scrollHeight;
  }, [messages, loading]);

  const recommendationIds = useMemo(
    () => new Set(answer?.recommendations.map((item) => item.course.id) ?? []),
    [answer],
  );

  async function sendQuestion(event?: FormEvent, prompt?: string) {
    event?.preventDefault();
    const message = (prompt ?? input).trim();
    if (!message || loading) return;
    const history = messages;
    const nextMessages = [...history, { role: "user" as const, content: message }];
    setMessages(nextMessages);
    setInput("");
    setError("");
    setFailedMessage("");
    setLoading(true);
    try {
      const response = await askAdvisor(message, history);
      const reply = stripCitations(response.answer) || "Advisor chưa có câu trả lời cho câu hỏi này.";
      setAnswer(response);
      setMessages([...nextMessages, { role: "assistant", content: reply }]);
    } catch (err) {
      // Take the unanswered question back out of the conversation so it is not sent as history,
      // and give it back to the user to edit or resend.
      setMessages(history);
      setInput(message);
      setFailedMessage(message);
      setError(err instanceof Error ? err.message : "Có lỗi khi kết nối advisor.");
    } finally {
      setLoading(false);
    }
  }

  function askAboutCourse(course: Course) {
    setInput(`Mình muốn tìm hiểu về ${course.title}. Khóa này phù hợp với ai?`);
    document.querySelector("#advisor")?.scrollIntoView({ behavior: "smooth" });
    inputRef.current?.focus({ preventScroll: true });
  }

  return (
    <main>
      <nav className="nav shell" aria-label="Điều hướng chính">
        <a className="brand" href="#top">
          <span>c</span>careerpath
        </a>
        <div className="nav-links">
          <a href="#courses">Khóa học</a>
          <a href="#advisor">Tư vấn lộ trình</a>
        </div>
        <a className="nav-cta" href="#advisor">
          Nhận tư vấn <span aria-hidden="true">↗</span>
        </a>
      </nav>

      <section className="hero shell" id="top">
        <div className="hero-copy">
          <p className="eyebrow">
            <i /> AI-POWERED CAREER GUIDANCE
          </p>
          <h1>
            Học đúng lộ trình.
            <br />
            <em>Đi xa</em> hơn mỗi ngày.
          </h1>
          <p className="hero-description">
            Khám phá con đường công nghệ phù hợp với mục tiêu của bạn, được giải thích bằng dữ liệu chương trình học
            thực tế.
          </p>
          <div className="hero-actions">
            <a href="#courses" className="button primary">
              Khám phá khóa học <span aria-hidden="true">→</span>
            </a>
            <a href="#advisor" className="button ghost">
              Trò chuyện với advisor
            </a>
          </div>
          <div className="trust-row">
            <div>
              <strong>{courses.length}</strong>
              <span>
                lộ trình
                <br />
                chuyên sâu
              </span>
            </div>
            <div>
              <strong>100%</strong>
              <span>
                tư vấn dựa trên
                <br />
                course data
              </span>
            </div>
          </div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="orb orb-one" />
          <div className="orb orb-two" />
          <div className="grid-lines" />
          <div className="floating-card path-card">
            <small>YOUR NEXT PATH</small>
            <b>Build with purpose</b>
            <span>● Đang chờ bạn khám phá</span>
          </div>
          <div className="floating-card stat-card">
            <small>GRAPH RAG</small>
            <b>Grounded advice</b>
            <span className="signal">● Live course data</span>
          </div>
          <div className="hero-mark">✦</div>
        </div>
      </section>

      <section className="course-section shell" id="courses">
        <div className="section-heading">
          <div>
            <p className="eyebrow">
              <i /> CHỌN HƯỚNG ĐI
            </p>
            <h2>Các lộ trình nổi bật</h2>
          </div>
          <p>Không chỉ là một khóa học. Đây là nền móng cho bước chuyển nghề tiếp theo của bạn.</p>
        </div>
        <div className="course-grid">
          {courses.map((course, index) => (
            <article
              className={`course-card ${course.accent} ${recommendationIds.has(course.id) ? "recommended" : ""}`}
              key={course.id}
            >
              <div className="card-top">
                <span className="course-number">{String(index + 1).padStart(2, "0")}</span>
                <span className="duration">◷ {course.duration}</span>
              </div>
              <div className="course-symbol" aria-hidden="true">
                {courseSymbols[index % courseSymbols.length]}
              </div>
              <p className="course-level">{course.level}</p>
              <h3>{course.title}</h3>
              <p className="course-description">{course.short_description}</p>
              <div className="skill-list">
                {course.skills.slice(0, 4).map((skill) => (
                  <span key={skill}>{skill}</span>
                ))}
              </div>
              <button type="button" onClick={() => askAboutCourse(course)} aria-label={`Hỏi advisor về ${course.title}`}>
                Hỏi advisor <span aria-hidden="true">→</span>
              </button>
            </article>
          ))}
        </div>
      </section>

      <section className="advisor-section" id="advisor">
        <div className="advisor shell">
          <div className="advisor-intro">
            <p className="eyebrow light">
              <i /> COURSE ADVISOR
            </p>
            <h2>
              Chưa biết bắt đầu từ đâu?
              <br />
              <em>Hãy kể mình nghe.</em>
            </h2>
            <p>
              Advisor dùng Graph RAG để kết nối mục tiêu của bạn với kỹ năng, thời lượng và hướng nghề trong từng chương
              trình.
            </p>
            <div className="advisor-notes">
              <span>✦ Không trả lời theo mẫu có sẵn</span>
              <span>◌ Có nguồn dữ liệu khóa học</span>
            </div>
          </div>
          <div className="chat-panel">
            <div className="chat-head">
              <div className="assistant-avatar" aria-hidden="true">
                c
              </div>
              <div>
                <b>Career Advisor</b>
                <small>
                  <i /> Online · Graph RAG enabled
                </small>
              </div>
              <span className="head-mark" aria-hidden="true">
                ⋯
              </span>
            </div>
            <div className="chat-body" ref={chatBodyRef} aria-live="polite">
              {messages.length === 0 && (
                <div className="empty-chat">
                  <div className="chat-star" aria-hidden="true">
                    ✦
                  </div>
                  <p>
                    Chào bạn! Mình có thể giúp chọn lộ trình phù hợp với mục tiêu, nền tảng và quỹ thời gian của bạn.
                  </p>
                  <div className="prompt-list">
                    {starterQuestions.map((question) => (
                      <button type="button" key={question} onClick={() => sendQuestion(undefined, question)}>
                        {question}
                        <span aria-hidden="true">↗</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {messages.map((message, index) => (
                <div className={`message ${message.role}`} key={`${message.role}-${index}`}>
                  {message.content}
                </div>
              ))}
              {loading && (
                <div className="message assistant typing" role="status">
                  <span className="sr-only">Advisor đang trả lời</span>
                  <i aria-hidden="true" />
                  <i aria-hidden="true" />
                  <i aria-hidden="true" />
                </div>
              )}
              {error && (
                <p className="chat-error" role="alert">
                  {error}
                  {failedMessage && (
                    <button type="button" className="chat-retry" onClick={() => sendQuestion(undefined, failedMessage)}>
                      Gửi lại
                    </button>
                  )}
                </p>
              )}
            </div>
            <form className="chat-input" onSubmit={sendQuestion}>
              <input
                ref={inputRef}
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder="Ví dụ: Mình muốn chuyển sang Data..."
                aria-label="Câu hỏi cho advisor"
                maxLength={MAX_MESSAGE_LENGTH}
              />
              <button type="submit" disabled={loading || !input.trim()} aria-label="Gửi câu hỏi">
                ↑
              </button>
            </form>
            <small className="chat-foot">AI có thể cần thêm thông tin để tư vấn chính xác.</small>
          </div>
        </div>
      </section>

      {answer && (
        <section className="result-section shell" aria-labelledby="result-title">
          <div className="result-heading">
            <p className="eyebrow">
              <i /> ADVISOR MATCH
            </p>
            <h2 id="result-title">Đề xuất cho bạn</h2>
          </div>
          {answer.recommendations.length > 0 ? (
            <div className="recommendation-grid">
              {answer.recommendations.map(({ course, reason }) => (
                <article className="recommendation" key={course.id}>
                  <span className={`mini-dot ${course.accent}`} />
                  <div>
                    <p>Gợi ý lộ trình</p>
                    <h3>{course.title}</h3>
                    <span>{reason}</span>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <p className="course-description">Kể thêm cho advisor về nền tảng và mục tiêu để nhận gợi ý lộ trình.</p>
          )}
          {answer.sources.length > 0 && (
            <details className="evidence">
              <summary>Graph RAG đã dùng {answer.sources.length} nguồn dữ liệu để trả lời</summary>
              <ul>
                {answer.sources.map((source) => (
                  <li key={source.chunk_id}>
                    <b>{source.title}</b> · {source.chunk_id}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </section>
      )}

      <footer className="footer shell">
        <a className="brand" href="#top">
          <span>c</span>careerpath
        </a>
        <p>Course exploration powered by Graph RAG.</p>
        <a href="#top">Về đầu trang ↑</a>
      </footer>
    </main>
  );
}
