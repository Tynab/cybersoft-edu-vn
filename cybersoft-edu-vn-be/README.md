# Graph RAG Backend

Backend này nâng cấp notebook `OpenAI_với_RAG.ipynb` từ vector similarity RAG thành Graph RAG thực sự:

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

## Chạy nhanh bằng Docker

```bash
cd "11.2 Graph RAG Implementation"
cp .env.example .env
# sửa OPENAI_API_KEY, NEO4J_URI, NEO4J_USERNAME và NEO4J_PASSWORD của Neo4j Aura trong .env
docker compose up --build -d
```

Docker Compose kết nối trực tiếp Neo4j Aura và khởi tạo course catalog mẫu. Sau khi chạy:

- Swagger UI: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>

## Chạy local

Khởi động một Neo4j 5.x trước, sau đó:

```bash
cd "11.2 Graph RAG Implementation/backend"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## API

### Course Advisor demo

Seed the curated four-course catalog once before calling the advisor. The script is idempotent, only writes `cybersoft-courses`, and does not call OpenAI:

```bash
python -m app.seed --dataset-id cybersoft-courses
```

Then use:

```bash
curl http://localhost:8000/v1/courses

curl -X POST http://localhost:8000/v1/advisor/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "message": "Mình chưa biết lập trình, muốn đi làm backend thì nên học gì?"
  }'
```

`/v1/advisor/chat` first selects up to two candidate courses from the curated catalog, then retrieves their Neo4j facts/chunks and answers only from that Graph RAG evidence. It returns course cards and source chunks alongside the answer for the frontend.

### Ingest text

```bash
curl -X POST http://localhost:8000/v1/documents/text \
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

Hỗ trợ `.txt`, `.md`, `.pdf`, `.docx`, `.csv`, `.xlsx`, `.html`:

```bash
curl -X POST http://localhost:8000/v1/documents/upload \
  -F 'dataset_id=business-demo' \
  -F 'file=@./report.pdf'
```

### Query Graph RAG

```bash
curl -X POST http://localhost:8000/v1/query \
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
curl 'http://localhost:8000/v1/graph?dataset_id=business-demo&limit=500'
```

## Test

Test dùng fake OpenAI/Neo4j nên không tiêu tốn API credit và không cần database đang chạy:

```bash
pytest -q
```

## Lưu ý production

- Endpoint ingest hiện chạy đồng bộ theo từng chunk để dễ quan sát lỗi và kiểm soát rate limit. Với tài liệu lớn, nên đưa ingest vào job queue.
- Entity catalog được giới hạn 1.000 entity/request. Với graph lớn, nên thêm candidate retrieval bằng Neo4j full-text/vector index trước bước LLM entity linking.
- API chưa có authentication/tenant authorization; cần bổ sung trước khi public Internet.
- Citation được grounding bằng `chunk_id`; frontend nên hiển thị `sources` thay vì chỉ hiển thị câu trả lời.

## Khắc phục lỗi Neo4j Aura routing/TLS

Backend tự dùng CA bundle của `certifi` khi hệ Python không có CA file mặc định. Nếu cần dùng CA riêng, đặt `SSL_CERT_FILE=/path/to/ca-bundle.pem`; giá trị này sẽ được giữ nguyên.

Với Aura, URI đúng thường có dạng:

```dotenv
NEO4J_URI=neo4j+s://<instance-id>.databases.neo4j.io
```

Không đổi sang `neo4j+ssc://` để né lỗi certificate vì scheme đó bỏ xác minh CA.
