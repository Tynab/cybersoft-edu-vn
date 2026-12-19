# cybersoft-edu-vn-be

API Graph RAG cho trợ lý tư vấn khóa học CareerPath (FastAPI, OpenAI, Neo4j). Luồng xử lý:

1. Đọc và chia nhỏ tài liệu.
2. Dùng OpenAI Structured Outputs để trích xuất entity và relationship có evidence.
3. Lưu `Document`, `Chunk`, `Entity`, `MENTIONS`, `RELATED` vào Neo4j.
4. Link entity trong câu hỏi với catalog của dataset.
5. Traverse graph 1-5 hop, lấy facts và source chunks liên quan.
6. Sinh câu trả lời grounded, kèm citation dạng `[chunk_id]`.

## Cấu trúc graph

```mermaid
graph LR
  D["Document"] -->|CONTAINS| C["Chunk"]
  C -->|MENTIONS| E1["Entity"]
  C -->|MENTIONS| E2["Entity"]
  E1 -->|RELATED: type + evidence + chunk_id| E2
```

Mọi node và edge đều có `dataset_id`, nên nhiều bộ tài liệu có thể dùng chung một Neo4j database mà không trộn dữ liệu.

## Chạy

Cách nhanh nhất là chạy cả stack bằng Docker Compose ở thư mục gốc, xem [README chính](../README.md).

Chạy riêng backend (cần một Neo4j 5 đang chạy):

```bash
cd cybersoft-edu-vn-be
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # cài đúng phiên bản trong requirements.lock
cp .env.example .env
uvicorn app.main:app --reload
```

- Swagger UI: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>

## API

Các endpoint công khai: `GET /health`, `GET /v1/courses`, `POST /v1/advisor/chat`.

Các endpoint quản trị (nạp tài liệu, `/v1/query`, `/v1/graph`) cần header `X-API-Key` bằng giá trị `ADMIN_API_KEY`. Nếu `ADMIN_API_KEY` để trống, các endpoint này trả về 503. Ví dụ bên dưới giả định đã `export ADMIN_API_KEY=...`.

### Tư vấn khóa học

Nạp catalog 4 khóa học một lần trước khi gọi advisor (hoặc đặt `SEED_COURSE_CATALOG=true`). Script chạy lại nhiều lần vẫn an toàn, chỉ ghi vào dataset `cybersoft-courses` và không gọi OpenAI:

```bash
python -m app.seed
```

Sau đó:

```bash
curl http://localhost:8000/v1/courses

curl -X POST http://localhost:8000/v1/advisor/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "Mình chưa biết lập trình, muốn đi làm backend thì nên học gì?"
  }'
```

`/v1/advisor/chat` chọn tối đa hai khóa phù hợp trong catalog, lấy dữ kiện và đoạn nguồn của chúng từ Neo4j rồi chỉ trả lời dựa trên bằng chứng đó. Response gồm câu trả lời, thẻ khóa học gợi ý và các đoạn nguồn. Endpoint này chỉ đọc dataset `cybersoft-courses` và bị giới hạn theo `ADVISOR_RATE_LIMIT_PER_MINUTE` (vượt quá trả về 429).

### Ingest text

```bash
curl -X POST http://localhost:8000/v1/documents/text \
  -H "X-API-Key: $ADMIN_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{
    "dataset_id": "business-demo",
    "document_id": "supplier-news",
    "title": "Supplier update",
    "text": "Mekong Plastics supplies EcoFoam to PrismaticAI. RiverPort Logistics transports the material from Da Nang. A typhoon delayed RiverPort by five days."
  }'
```

Gửi lại cùng `dataset_id` + `document_id` sẽ thay thế graph facts của tài liệu cũ, không tạo bản trùng.

### Upload file

Hỗ trợ `.txt`, `.md`, `.pdf`, `.docx`, `.csv`, `.xlsx`, `.html`, `.htm`, tối đa `MAX_UPLOAD_MB` (mặc định 20 MB). File hỏng hoặc có mật khẩu trả về 422:

```bash
curl -X POST http://localhost:8000/v1/documents/upload \
  -H "X-API-Key: $ADMIN_API_KEY" \
  -F 'dataset_id=business-demo' \
  -F 'file=@./report.pdf'
```

### Query Graph RAG

```bash
curl -X POST http://localhost:8000/v1/query \
  -H "X-API-Key: $ADMIN_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{
    "dataset_id": "business-demo",
    "question": "Vì sao việc giao EcoFoam có thể bị trễ?",
    "max_hops": 3,
    "max_facts": 40,
    "max_chunks": 8
  }'
```

Response trả về `answer`, `seed_entities`, đường graph trong `facts`, và evidence gốc trong `sources` để frontend có thể giải thích câu trả lời.

### Lấy graph để visualize

```bash
curl -H "X-API-Key: $ADMIN_API_KEY" 'http://localhost:8000/v1/graph?dataset_id=business-demo&limit=500'
```

## Test

Unit test dùng OpenAI và Neo4j giả nên không tốn API credit và không cần database:

```bash
ruff check . && ruff format --check .
pytest -q
```

Test Cypher trên Neo4j thật (`tests/test_graph_store_integration.py`) chỉ chạy khi có `NEO4J_TEST_URI`; CI tự dựng Neo4j cho bước này:

```bash
NEO4J_TEST_URI=bolt://localhost:7687 NEO4J_TEST_PASSWORD=... pytest -q
```

Test tự xóa dữ liệu của mình sau khi chạy, nhưng vẫn nên dùng một database riêng để test.

## Lưu ý production

- Endpoint ingest hiện chạy đồng bộ theo từng chunk để dễ quan sát lỗi và kiểm soát rate limit. Với tài liệu lớn, nên đưa ingest vào job queue.
- Entity catalog được giới hạn 1.000 entity/request. Với graph lớn, nên thêm candidate retrieval bằng Neo4j full-text/vector index trước bước LLM entity linking.
- Các endpoint quản trị dùng một khóa chung `ADMIN_API_KEY`, chưa phân quyền theo người dùng hay theo dataset.
- Giới hạn tần suất của advisor lưu trong bộ nhớ một tiến trình; khi chạy nhiều instance nên giới hạn ở reverse proxy.
- Lỗi hoặc kết quả hỏng từ OpenAI trả về 502, lỗi kết nối Neo4j trả về 503, advisor quá tải trả về 503 kèm `Retry-After`; chi tiết lỗi chỉ ghi trong log server.
- Request JSON tối đa 64 KB và bị từ chối trước khi đọc body; endpoint quản trị kiểm tra API key trước khi nhận file.
- Khi dataset có hơn 1.000 entity, `/v1/query` dùng full-text index của Neo4j để chọn các entity khớp với câu hỏi trước khi gửi cho OpenAI.
- Citation được grounding bằng `chunk_id`; frontend nên hiển thị `sources` thay vì chỉ hiển thị câu trả lời.

## Khắc phục lỗi Neo4j Aura routing/TLS

Backend tự dùng CA bundle của `certifi` khi hệ Python không có CA file mặc định. Nếu cần dùng CA riêng, đặt `SSL_CERT_FILE=/path/to/ca-bundle.pem`; giá trị này sẽ được giữ nguyên.

Với Aura, URI đúng thường có dạng:

```dotenv
NEO4J_URI=neo4j+s://<instance-id>.databases.neo4j.io
```

Không đổi sang `neo4j+ssc://` để né lỗi certificate vì scheme đó bỏ xác minh CA.
