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
| `ADVISOR_RATE_LIMIT_PER_MINUTE` | Số câu hỏi tư vấn tối đa mỗi phút cho một IP (mặc định 20, `0` để tắt). |
| `CORS_ORIGINS` | Danh sách origin của frontend, cách nhau bằng dấu phẩy. Không chấp nhận `*`. |
| `SEED_COURSE_CATALOG` | `true` để nạp catalog khóa học khi khởi động. |

Frontend chỉ cần `NEXT_PUBLIC_API_BASE_URL` (mặc định `http://localhost:8000`). Biến này được build cứng vào bundle, nên đổi giá trị thì phải build lại.

## Kiểm thử

```bash
# Backend: lint và test (test Neo4j thật chỉ chạy khi có NEO4J_TEST_URI)
cd cybersoft-edu-vn-be && ruff check . && ruff format --check . && pytest -q

# Frontend: lint, kiểm tra kiểu, test và build
cd cybersoft-edu-vn-fe && npm run lint && npm run typecheck && npm test && npm run build
```

GitHub Actions chạy các bước trên cho mỗi pull request, chạy test đồ thị trên một Neo4j thật, rồi dựng toàn bộ stack bằng Docker Compose để kiểm tra health, API và trang web.

## Lưu ý khi đưa lên môi trường thật

- Endpoint tư vấn `/v1/advisor/chat` công khai và mỗi câu hỏi tốn chi phí OpenAI. Giới hạn tần suất hiện lưu trong bộ nhớ của một tiến trình; khi chạy nhiều instance, nên đặt giới hạn ở reverse proxy hoặc API gateway.
- Khi chạy sau reverse proxy, cấu hình để uvicorn nhận đúng IP người dùng (`--forwarded-allow-ips`), nếu không mọi người dùng sẽ chung một hạn mức.
- Việc nạp tài liệu chạy đồng bộ theo từng đoạn. Với tài liệu lớn, nên chuyển sang hàng đợi công việc.
