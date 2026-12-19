"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { askAdvisor, getCourses } from "@/lib/api";
import type { AdvisorResponse, ChatMessage, Course } from "@/lib/types";

const starterQuestions = [
  "Mình chưa biết lập trình, muốn đi làm trong khoảng 6 tháng thì nên học gì?",
  "Mình đã biết Python cơ bản, muốn đi theo Data thì lộ trình nào phù hợp?",
  "Khóa Java có học Spring Boot, Docker và Microservice không?",
];

const fallbackCourses: Course[] = [
  { id: "data-analytics-prediction", title: "Chuyên gia phân tích & dự đoán dữ liệu", short_description: "Từ Python đến phân tích và dự đoán dữ liệu.", duration: "6–8 tháng", level: "Từ cơ bản", accent: "violet", skills: ["Python", "SQL", "Power BI", "ETL"], careers: ["Data Analyst", "Data Scientist"] },
  { id: "java-backend-cloud", title: "Bootcamp Back-End Java Spring, Cloud & Microservice", short_description: "Java backend thực chiến cùng Spring, Cloud và Microservice.", duration: "6,5 tháng", level: "Từ con số 0", accent: "orange", skills: ["Java", "Spring Boot", "Docker", "Cloud"], careers: ["Java Back-End Developer", "API Developer"] },
  { id: "fullstack-javascript", title: "Bootcamp Full-Stack Website JavaScript", short_description: "Xây website từ Front-End đến Back-End và DevOps.", duration: "7,5 tháng", level: "Từ con số 0", accent: "blue", skills: ["JavaScript", "ReactJS", "Node.js", "REST API"], careers: ["Front-End Developer", "Full-Stack Developer"] },
  { id: "mlops-cloud-ai", title: "MLOps/Cloud – Triển khai AI", short_description: "Đưa mô hình AI lên môi trường Cloud và vận hành thực tế.", duration: "2,5 tháng", level: "Định hướng triển khai AI", accent: "emerald", skills: ["MLOps", "Docker", "CI/CD", "MLflow"], careers: ["MLOps Engineer", "ML Engineer"] },
];

export default function Home() {
  const [courses, setCourses] = useState<Course[]>(fallbackCourses);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [answer, setAnswer] = useState<AdvisorResponse | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getCourses().then(setCourses).catch(() => undefined);
  }, []);

  const recommendationIds = useMemo(
    () => new Set(answer?.recommendations.map((item) => item.course.id) ?? []),
    [answer],
  );

  async function sendQuestion(event?: FormEvent, prompt?: string) {
    event?.preventDefault();
    const message = (prompt ?? input).trim();
    if (!message || loading) return;
    const nextHistory = [...messages, { role: "user" as const, content: message }];
    setMessages(nextHistory);
    setInput("");
    setError("");
    setLoading(true);
    try {
      const response = await askAdvisor(message, messages);
      setAnswer(response);
      setMessages([...nextHistory, { role: "assistant", content: response.answer }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Có lỗi khi kết nối advisor.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <nav className="nav shell">
        <a className="brand" href="#top"><span>c</span>careerpath</a>
        <div className="nav-links"><a href="#courses">Khóa học</a><a href="#advisor">Tư vấn lộ trình</a></div>
        <a className="nav-cta" href="#advisor">Nhận tư vấn <span>↗</span></a>
      </nav>

      <section className="hero shell" id="top">
        <div className="hero-copy">
          <p className="eyebrow"><i /> AI-POWERED CAREER GUIDANCE</p>
          <h1>Học đúng lộ trình.<br /><em>Đi xa</em> hơn mỗi ngày.</h1>
          <p className="hero-description">Khám phá con đường công nghệ phù hợp với mục tiêu của bạn, được giải thích bằng dữ liệu chương trình học thực tế.</p>
          <div className="hero-actions"><a href="#courses" className="button primary">Khám phá khóa học <span>→</span></a><a href="#advisor" className="button ghost">Trò chuyện với advisor</a></div>
          <div className="trust-row"><div><strong>4</strong><span>lộ trình<br />chuyên sâu</span></div><div><strong>100%</strong><span>tư vấn dựa trên<br />course data</span></div></div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="orb orb-one" /><div className="orb orb-two" /><div className="grid-lines" />
          <div className="floating-card path-card"><small>YOUR NEXT PATH</small><b>Build with purpose</b><span>● Đang chờ bạn khám phá</span></div>
          <div className="floating-card stat-card"><small>GRAPH RAG</small><b>Grounded advice</b><span className="signal">● Live course data</span></div>
          <div className="hero-mark">✦</div>
        </div>
      </section>

      <section className="course-section shell" id="courses">
        <div className="section-heading"><div><p className="eyebrow"><i /> CHỌN HƯỚNG ĐI</p><h2>Các lộ trình nổi bật</h2></div><p>Không chỉ là một khóa học. Đây là nền móng cho bước chuyển nghề tiếp theo của bạn.</p></div>
        <div className="course-grid">
          {courses.map((course, index) => (
            <article className={`course-card ${course.accent} ${recommendationIds.has(course.id) ? "recommended" : ""}`} key={course.id}>
              <div className="card-top"><span className="course-number">0{index + 1}</span><span className="duration">◷ {course.duration}</span></div>
              <div className="course-symbol">{["◈", "⌘", "◒", "✦"][index]}</div>
              <p className="course-level">{course.level}</p><h3>{course.title}</h3><p className="course-description">{course.short_description}</p>
              <div className="skill-list">{course.skills.slice(0, 4).map((skill) => <span key={skill}>{skill}</span>)}</div>
              <button onClick={() => { setInput(`Mình muốn tìm hiểu về ${course.title}. Khóa này phù hợp với ai?`); document.querySelector("#advisor")?.scrollIntoView({ behavior: "smooth" }); }}>Xem lộ trình <span>→</span></button>
            </article>
          ))}
        </div>
      </section>

      <section className="advisor-section" id="advisor"><div className="advisor shell">
        <div className="advisor-intro"><p className="eyebrow light"><i /> COURSE ADVISOR</p><h2>Chưa biết bắt đầu từ đâu?<br /><em>Hãy kể mình nghe.</em></h2><p>Advisor dùng Graph RAG để kết nối mục tiêu của bạn với kỹ năng, thời lượng và hướng nghề trong từng chương trình.</p><div className="advisor-notes"><span>✦ Không trả lời theo mẫu có sẵn</span><span>◌ Có nguồn dữ liệu khóa học</span></div></div>
        <div className="chat-panel">
          <div className="chat-head"><div className="assistant-avatar">c</div><div><b>Career Advisor</b><small><i /> Online · Graph RAG enabled</small></div><span className="head-mark">⋯</span></div>
          <div className="chat-body">
            {messages.length === 0 && <div className="empty-chat"><div className="chat-star">✦</div><p>Chào bạn! Mình có thể giúp chọn lộ trình phù hợp với mục tiêu, nền tảng và quỹ thời gian của bạn.</p><div className="prompt-list">{starterQuestions.map((question) => <button key={question} onClick={() => sendQuestion(undefined, question)}>{question}<span>↗</span></button>)}</div></div>}
            {messages.map((message, index) => <div className={`message ${message.role}`} key={`${message.role}-${index}`}>{message.content}</div>)}
            {loading && <div className="message assistant typing"><i /><i /><i /></div>}
            {error && <p className="chat-error">{error}</p>}
          </div>
          <form className="chat-input" onSubmit={sendQuestion}><input value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ví dụ: Mình muốn chuyển sang Data..." /><button type="submit" disabled={loading || !input.trim()} aria-label="Gửi câu hỏi">↑</button></form>
          <small className="chat-foot">AI có thể cần thêm thông tin để tư vấn chính xác.</small>
        </div>
      </div></section>

      {answer && <section className="result-section shell"><div className="result-heading"><p className="eyebrow"><i /> ADVISOR MATCH</p><h2>Đề xuất cho bạn</h2></div><div className="recommendation-grid">
        {answer.recommendations.map(({ course, reason }) => <article className="recommendation" key={course.id}><span className={`mini-dot ${course.accent}`} /><div><p>Gợi ý lộ trình</p><h3>{course.title}</h3><span>{reason}</span></div></article>)}
      </div>{answer.sources.length > 0 && <details className="evidence"><summary>Graph RAG đã dùng {answer.sources.length} nguồn dữ liệu để trả lời</summary><ul>{answer.sources.map((source) => <li key={source.chunk_id}><b>{source.title}</b> · {source.chunk_id}</li>)}</ul></details>}</section>}

      <footer className="footer shell"><a className="brand" href="#top"><span>c</span>careerpath</a><p>Course exploration powered by Graph RAG.</p><a href="#top">Về đầu trang ↑</a></footer>
    </main>
  );
}
