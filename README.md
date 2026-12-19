# cybersoft-edu-vn

[![CI](https://github.com/Tynab/cybersoft-edu-vn/actions/workflows/ci.yml/badge.svg)](https://github.com/Tynab/cybersoft-edu-vn/actions/workflows/ci.yml)

**CareerPath** là trang giới thiệu lộ trình học kèm trợ lý tư vấn khóa học. Trợ lý dùng **Graph RAG**: thông tin khóa học được lưu thành đồ thị tri thức trong Neo4j, câu trả lời chỉ dựa trên các dữ kiện và đoạn nguồn lấy ra từ đồ thị, kèm trích dẫn.

| Thư mục | Nội dung | Công nghệ |
| --- | --- | --- |
| [`cybersoft-edu-vn-fe`](cybersoft-edu-vn-fe) | Giao diện web: danh sách lộ trình, khung chat tư vấn, gợi ý và nguồn trích dẫn | Next.js 16, React 19, TypeScript |
| [`cybersoft-edu-vn-be`](cybersoft-edu-vn-be) | API Graph RAG: nạp tài liệu, trích xuất entity/quan hệ, truy vấn nhiều bước, tư vấn khóa học | FastAPI, OpenAI, Neo4j 5 |

## Kiến trúc

```mermaid
flowchart LR
  U["Trình duyệt"] -->|"GET /v1/courses, POST /v1/advisor/chat"| BE["FastAPI (cybersoft-edu-vn-be)"]
  U -->|"trang web"| FE["Next.js (cybersoft-edu-vn-fe)"]
  BE -->|"chọn khóa học, trả lời"| AI["OpenAI"]
  BE -->|"truy vấn đồ thị nhiều bước"| DB[("Neo4j")]
```

Khi người học đặt câu hỏi, backend chọn tối đa hai khóa phù hợp trong catalog, lấy các dữ kiện và đoạn nguồn của các khóa đó từ Neo4j, rồi nhờ OpenAI trả lời chỉ từ những bằng chứng này.

## Chạy nhanh bằng Docker Compose

Cần Docker và một OpenAI API key.

```bash
cp .env.example .env
# điền OPENAI_API_KEY và NEO4J_PASSWORD (tối thiểu 8 ký tự) trong .env
docker compose up --build -d
```

Compose dựng Neo4j, backend và frontend, đồng thời nạp sẵn catalog 4 khóa học (bước này không gọi OpenAI).

- Trang web: <http://localhost:3000>
- Swagger UI: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>
- Neo4j Browser: <http://localhost:7474> (chỉ mở trên máy local)

Muốn dùng Neo4j Aura thay cho Neo4j trong Compose, chạy backend riêng với `NEO4J_URI=neo4j+s://<instance-id>.databases.neo4j.io` như hướng dẫn trong [README backend](cybersoft-edu-vn-be/README.md).

## Phát triển local

Backend (Python 3.12, cần một Neo4j 5 đang chạy):

```bash
cd cybersoft-edu-vn-be
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # điền OPENAI_API_KEY, NEO4J_*
python -m app.seed              # nạp catalog khóa học, không gọi OpenAI
uvicorn app.main:app --reload
```

Frontend (Node.js 22):

```bash
cd cybersoft-edu-vn-fe
cp .env.local.example .env.local
npm ci
npm run dev
```

## Cấu hình

Biến môi trường của backend nằm trong [`cybersoft-edu-vn-be/.env.example`](cybersoft-edu-vn-be/.env.example). Các biến quan trọng:

| Biến | Ý nghĩa |
| --- | --- |
| `OPENAI_API_KEY` | Bắt buộc. Khóa OpenAI dùng để chọn khóa học, trích xuất đồ thị và trả lời. |
| `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` | Bắt buộc. Kết nối Neo4j. |
| `ADMIN_API_KEY` | Khóa cho các endpoint quản trị (nạp tài liệu, `/v1/query`, `/v1/graph`), gửi qua header `X-API-Key`. Để trống thì các endpoint này tắt. |
| `ADVISOR_RATE_LIMIT_PER_MINUTE` | Số câu hỏi tư vấn tối đa mỗi phút cho một IP, IPv6 tính theo dải /64 (mặc định 20, `0` để tắt). |
| `ADVISOR_GLOBAL_RATE_LIMIT_PER_MINUTE` | Tổng số câu hỏi tư vấn mỗi phút cho cả hệ thống, để chặn chi phí OpenAI (mặc định 120). |
| `ADVISOR_MAX_CONCURRENCY` | Số câu hỏi tư vấn xử lý cùng lúc; vượt quá thì trả 503 thay vì làm treo API (mặc định 8). |
| `FORWARDED_ALLOW_IPS` | IP hoặc dải IP của reverse proxy, để API thấy IP thật của người dùng (mặc định `127.0.0.1`). |
| `CORS_ORIGINS` | Danh sách origin của frontend, cách nhau bằng dấu phẩy. Không chấp nhận `*`. |
| `SEED_COURSE_CATALOG` | `true` để nạp catalog khóa học khi khởi động. |

Frontend chỉ cần `NEXT_PUBLIC_API_BASE_URL` (mặc định `http://localhost:8000`). Biến này được build cứng vào bundle, nên đổi giá trị thì phải build lại.

## Kiểm thử

Chạy từ thư mục gốc:

```bash
# Backend: lint và test (test Neo4j thật chỉ chạy khi có NEO4J_TEST_URI)
(cd cybersoft-edu-vn-be && ruff check . && ruff format --check . && pytest -q)

# Frontend: lint, kiểm tra kiểu, test và build
(cd cybersoft-edu-vn-fe && npm run lint && npm run typecheck && npm test && npm run build)
```

GitHub Actions chạy các bước trên cho mỗi pull request, chạy test đồ thị trên một Neo4j thật, rồi dựng toàn bộ stack bằng Docker Compose để kiểm tra health, API, CORS, giới hạn kích thước request và trang web.

## Bảo trì

- **Catalog khóa học:** nguồn duy nhất là `cybersoft-edu-vn-be/app/course_catalog.py`. Sau khi sửa, chạy `(cd cybersoft-edu-vn-be && python -m app.export_catalog > ../cybersoft-edu-vn-fe/src/lib/catalog.json)` để cập nhật bản dự phòng của frontend; test sẽ báo lỗi nếu quên.
- **Thư viện Python:** khai báo khoảng phiên bản trong `requirements.txt`, còn phiên bản cài thật nằm trong `requirements.lock`. Muốn nâng cấp thì chạy `pip-compile --strip-extras --output-file requirements.lock requirements.txt` trong `cybersoft-edu-vn-be`.
- **Dependabot:** chỉ mở PR khi có lỗ hổng bảo mật, không mở PR nâng phiên bản định kỳ.
- **Mật khẩu Neo4j trong Compose:** chỉ áp dụng khi volume `neo4j-data` được tạo lần đầu. Đổi mật khẩu sau đó thì phải đổi cả trong Neo4j, hoặc xóa volume (mất dữ liệu).

## Lưu ý khi đưa lên môi trường thật

- Endpoint tư vấn `/v1/advisor/chat` công khai và mỗi câu hỏi tốn chi phí OpenAI. API đã giới hạn theo IP, giới hạn tổng mỗi phút, số câu xử lý cùng lúc, độ dài lịch sử chat và độ dài câu trả lời. Các giới hạn này lưu trong bộ nhớ của một tiến trình; khi chạy nhiều instance, nên đặt thêm giới hạn ở reverse proxy hoặc API gateway, và đặt hạn mức chi tiêu trong tài khoản OpenAI.
- Khi chạy sau reverse proxy, đặt `FORWARDED_ALLOW_IPS` bằng IP của proxy, nếu không mọi người dùng sẽ chung một hạn mức. Không đặt `*` nếu API vẫn truy cập trực tiếp được, vì người dùng có thể giả IP.
- Request JSON tối đa 64 KB, file tải lên tối đa `MAX_UPLOAD_MB`; nên đặt giới hạn tương tự ở reverse proxy (ví dụ `client_max_body_size` của Nginx).
- Việc nạp tài liệu chạy đồng bộ theo từng đoạn. Với tài liệu lớn, nên chuyển sang hàng đợi công việc.
