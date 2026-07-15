# LitRAG

컴퓨터공학 논문을 로컬에서 색인하고, OpenAI API로 연구 프로토콜과 독립 판정을 생성해 **선정 논문과 배제 논문 모두에 이유를 제공**하는 웹앱입니다.

## 구성

- `backend/`: FastAPI, SQLite, PDF 파싱, 임베딩 검색, 2회 독립 LLM 판정
- `app/`: 검색·색인·프로토콜·선정/배제 결과를 보여주는 웹 화면
- `papers/`: 분야별 PDF 저장소 (`papers/<분야명>/*.pdf`)

## 1. 환경 설정

```powershell
Copy-Item backend/.env.example backend/.env
```

`backend/.env`의 `OPENAI_API_KEY`를 입력합니다. 기본 판정 모델은 `gpt-5.4-mini`, 임베딩 모델은 `text-embedding-3-small`입니다.

## 2. 백엔드 실행 (uv)

```powershell
cd backend
uv sync --extra dev
uv run lit-rag serve
```

기본 API 주소는 `http://127.0.0.1:8000`입니다. 웹 화면에서도 폴더를 색인할 수 있으며, CLI로는 `uv run lit-rag index ../papers`를 사용합니다.

## 3. 웹 화면 실행

새 터미널에서 다음을 실행합니다.

```powershell
cd app
pnpm install
pnpm dev
```

터미널에 표시되는 로컬 주소를 브라우저에서 엽니다.

## 판정 방식

1. 연구 질문에서 검색어와 1·2차 포함/배제 기준을 자동 생성합니다.
2. 질의를 임베딩하고 모든 논문에서 가장 관련 있는 전문 구간을 찾습니다.
3. 제목·초록·관련 전문 구간을 압축해 두 번의 독립 LLM 판정에 넣습니다.
4. 판정이 불일치하면 재현율 우선 원칙에 따라 포함 후보로 취급합니다.
5. 임베딩 유사도와 LLM 적합도를 합산해 정확히 k개를 반환하고, 나머지 모든 논문에는 배제 이유를 표시합니다.

LLM 판정은 연구자의 최종 검토를 대체하지 않습니다. API 키는 프런트엔드로 전달되지 않고 백엔드 환경변수에서만 읽습니다.

