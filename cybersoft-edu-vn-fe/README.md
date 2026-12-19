# cybersoft-edu-vn-fe

Giao diện CareerPath (Next.js 16, React 19, TypeScript): danh sách lộ trình, khung chat với trợ lý tư vấn, thẻ gợi ý khóa học và nguồn trích dẫn từ Graph RAG.

## Chạy

```bash
cd cybersoft-edu-vn-fe
cp .env.local.example .env.local
npm ci
npm run dev
```

Mở <http://localhost:3000>. Trang vẫn hiện catalog dự phòng khi API chưa chạy, nhưng khung chat cần backend ở `NEXT_PUBLIC_API_BASE_URL` (mặc định `http://localhost:8000`). Cách chạy backend và nạp catalog khóa học có trong [README chính](../README.md).

`NEXT_PUBLIC_API_BASE_URL` được build cứng vào bundle, nên đổi giá trị thì phải chạy lại `npm run build` (hoặc build lại image Docker với build arg cùng tên).

## Lệnh

| Lệnh | Việc |
| --- | --- |
| `npm run dev` | Chạy dev server |
| `npm run lint` | ESLint (cấu hình Next.js) |
| `npm run typecheck` | Kiểm tra kiểu TypeScript |
| `npm test` | Test bằng Vitest và Testing Library |
| `npm run build` | Build production (`output: "standalone"` cho Docker) |

## Cấu trúc

- `src/app/page.tsx`: trang chính và khung chat.
- `src/lib/api.ts`: gọi API, cắt lịch sử chat theo giới hạn của backend, chuyển lỗi thành thông báo dễ hiểu.
- `src/lib/courses.ts`: catalog dự phòng khi API không phản hồi.
