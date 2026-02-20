1. docker-compose up --build
2. POST /products/seed
3. POST /prices/ingest (expects 202)
4. Verify worker logs processing success
5. GET pending suggestions shows item
