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
- `src/lib/api.ts`: gọi API, cắt lịch sử chat theo giới hạn của backend, kiểm tra dữ liệu trả về, bỏ mã trích dẫn nội bộ và chuyển lỗi thành thông báo dễ hiểu.
- `src/lib/catalog.json`: catalog dự phòng khi API không phản hồi, sinh tự động từ backend (`python -m app.export_catalog`); test backend báo lỗi nếu file này lệch.
- Font Manrope, Playfair Display và DM Mono được `next/font` tải và đóng gói khi build, trình duyệt không cần gọi Google Fonts.
