# LitRAG backend

## 실행

```powershell
Copy-Item .env.example .env
# .env에 OPENAI_API_KEY 입력
uv sync --extra dev
uv run lit-rag index ../papers
uv run lit-rag serve
```

논문은 `papers/<분야명>/*.pdf` 형태로 두면 상위 폴더 이름이 분야로 저장됩니다.

