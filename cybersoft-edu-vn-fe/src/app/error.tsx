"use client";

export default function Error({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="shell" style={{ padding: "96px 0", textAlign: "center" }}>
      <h1>Có lỗi khi hiển thị trang.</h1>
      <p className="course-description">Bạn thử tải lại, nếu vẫn lỗi hãy quay lại sau ít phút.</p>
      <button type="button" className="button primary" onClick={reset}>
        Thử lại
      </button>
    </main>
  );
}
