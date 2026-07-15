"use client";

import { FormEvent, useEffect, useState } from "react";

type Health = {
  status: string;
  papers: number;
  api_key_configured: boolean;
  paper_dir: string;
};

type Protocol = {
  research_question: string;
  search_terms: string[];
  primary_inclusion_criteria: string[];
  primary_exclusion_criteria: string[];
  secondary_inclusion_criteria: string[];
  secondary_exclusion_criteria: string[];
};

type Paper = {
  paper_id: number;
  title: string;
  authors: string;
  year: number | null;
  field: string;
  file_path: string;
  selected: boolean;
  passed_screening: boolean;
  rank: number | null;
  similarity: number;
  llm_score: number;
  final_score: number;
  reason: string;
  matched_criteria: string[];
  failed_criteria: string[];
  evidence_quote: string;
  judge_agreement: string;
};

type SearchResult = {
  run_id: number;
  protocol: Protocol;
  requested_k: number;
  selected: Paper[];
  excluded: Paper[];
  total_papers: number;
  warning: string | null;
};

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

function criteriaLabel(items: string[]) {
  return items.length ? items.join(" · ") : "해당 없음";
}

function PaperCard({ paper, selected }: { paper: Paper; selected: boolean }) {
  return (
    <article className={`paper-card ${selected ? "selected" : "excluded"}`}>
      <div className="paper-head">
        <div className="rank-mark" aria-label={selected ? `${paper.rank}위` : "배제"}>
          {selected ? String(paper.rank).padStart(2, "0") : "—"}
        </div>
        <div className="paper-title-wrap">
          <div className="paper-meta">
            <span>{paper.field}</span>
            {paper.year && <span>{paper.year}</span>}
            <span>{paper.judge_agreement}</span>
            {!paper.passed_screening && <span className="low-confidence">저신뢰</span>}
          </div>
          <h3>{paper.title}</h3>
          {paper.authors && <p className="authors">{paper.authors}</p>}
        </div>
        <div className="score-block">
          <strong>{Math.round(paper.llm_score)}</strong>
          <span>적합도</span>
        </div>
      </div>
      <div className="reason-box">
        <span className="reason-label">{selected ? "선정 근거" : "배제 사유"}</span>
        <p>{paper.reason}</p>
      </div>
      <div className="criteria-grid">
        <div>
          <span>충족 기준</span>
          <p>{criteriaLabel(paper.matched_criteria)}</p>
        </div>
        <div>
          <span>미충족 기준</span>
          <p>{criteriaLabel(paper.failed_criteria)}</p>
        </div>
      </div>
      {paper.evidence_quote && <blockquote>“{paper.evidence_quote}”</blockquote>}
      <div className="score-line" aria-label={`최종 점수 ${paper.final_score}`}>
        <span style={{ width: `${Math.max(2, paper.final_score * 100)}%` }} />
      </div>
    </article>
  );
}

export function ResearchWorkspace() {
  const [health, setHealth] = useState<Health | null>(null);
  const [query, setQuery] = useState(
    "그래프 신경망의 설명 가능성을 향상시키고 실제 노드 분류 성능을 평가한 연구"
  );
  const [k, setK] = useState(5);
  const [folder, setFolder] = useState("");
  const [result, setResult] = useState<SearchResult | null>(null);
  const [busy, setBusy] = useState<"index" | "search" | null>(null);
  const [error, setError] = useState("");

  const refresh = async () => {
    try {
      const response = await fetch(`${API}/api/health`);
      if (!response.ok) throw new Error("백엔드에 연결할 수 없습니다.");
      setHealth(await response.json());
    } catch {
      setHealth(null);
    }
  };

  useEffect(() => {
    let active = true;
    fetch(`${API}/api/health`)
      .then((response) => {
        if (!response.ok) throw new Error("백엔드에 연결할 수 없습니다.");
        return response.json() as Promise<Health>;
      })
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch(() => {
        if (active) setHealth(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const readError = async (response: Response) => {
    const body = await response.json().catch(() => null);
    return body?.detail ?? `요청에 실패했습니다 (${response.status}).`;
  };

  const indexPapers = async () => {
    setBusy("index");
    setError("");
    try {
      const response = await fetch(`${API}/api/index`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder: folder.trim() || null }),
      });
      if (!response.ok) throw new Error(await readError(response));
      const summary = await response.json();
      await refresh();
      setError(
        `색인 완료 · 새로 처리 ${summary.indexed}개 · 건너뜀 ${summary.skipped}개` +
          (summary.failed.length ? ` · 실패 ${summary.failed.length}개` : "")
      );
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "색인 중 오류가 발생했습니다.");
    } finally {
      setBusy(null);
    }
  };

  const search = async (event: FormEvent) => {
    event.preventDefault();
    setBusy("search");
    setError("");
    setResult(null);
    try {
      const response = await fetch(`${API}/api/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, k }),
      });
      if (!response.ok) throw new Error(await readError(response));
      setResult(await response.json());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "검색 중 오류가 발생했습니다.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <main>
      <header className="topbar">
        <a className="brand" href="#top" aria-label="LitRAG 처음으로">
          <span className="brand-mark">LR</span>
          <span>
            <strong>LitRAG</strong>
            <small>Systematic Review Workbench</small>
          </span>
        </a>
        <div className="status-strip">
          <span className={`status-dot ${health ? "online" : ""}`} />
          {health ? `${health.papers}편 색인됨` : "백엔드 연결 대기"}
          <span className="divider" />
          {health?.api_key_configured ? "OpenAI 연결됨" : "API 키 확인 필요"}
        </div>
      </header>

      <section className="hero" id="top">
        <div className="eyebrow">EVIDENCE, NOT JUST SIMILARITY</div>
        <h1>질문에서 논문 리스트까지,<br />선정과 배제의 이유를 함께.</h1>
        <p>
          컴퓨터공학 논문을 초록과 전문으로 단계별 검토하고, 독립 판정 결과와 근거를
          모든 논문에 남깁니다.
        </p>
      </section>

      <section className="workspace">
        <aside className="setup-panel">
          <div className="panel-kicker">CORPUS</div>
          <h2>로컬 논문 저장소</h2>
          <p>분야별 하위 폴더를 포함한 PDF 폴더를 지정하세요. 비워두면 환경설정의 기본 경로를 사용합니다.</p>
          <label htmlFor="folder">PDF 폴더 경로</label>
          <input
            id="folder"
            value={folder}
            onChange={(event) => setFolder(event.target.value)}
            placeholder={health?.paper_dir ?? "../papers"}
          />
          <button className="secondary-button" onClick={indexPapers} disabled={busy !== null}>
            {busy === "index" ? "논문을 읽는 중…" : "폴더 색인하기"}
          </button>
          <div className="corpus-note">
            <strong>{health?.papers ?? 0}</strong>
            <span>현재 검색 가능한 논문</span>
          </div>
          <ol className="pipeline">
            <li className="active"><span>01</span> 연구 프로토콜 생성</li>
            <li><span>02</span> 초록 기반 1차 선정</li>
            <li><span>03</span> 전문 근거 2차 선정</li>
            <li><span>04</span> 선정·배제 사유 종합</li>
          </ol>
        </aside>

        <div className="search-panel">
          <div className="panel-kicker">RESEARCH QUERY</div>
          <form onSubmit={search}>
            <label htmlFor="research-query">찾고 싶은 연구 내용을 자연어로 입력하세요</label>
            <textarea
              id="research-query"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              rows={5}
              required
            />
            <div className="search-controls">
              <label htmlFor="k-value">
                최종 선정 개수
                <input
                  id="k-value"
                  type="number"
                  min="1"
                  max="50"
                  value={k}
                  onChange={(event) => setK(Number(event.target.value))}
                />
              </label>
              <button className="primary-button" disabled={busy !== null || query.trim().length < 3}>
                {busy === "search" ? "전체 논문을 판정하는 중…" : "설명 가능한 검색 시작"}
              </button>
            </div>
          </form>
          <div className="cost-note">
            <span>i</span>
            모든 논문에 코멘트를 생성하므로 논문 수에 따라 처리 시간과 API 비용이 증가합니다.
          </div>
          {error && <div className="message" role="status">{error}</div>}
        </div>
      </section>

      {busy === "search" && (
        <section className="loading-state" aria-live="polite">
          <div className="scan-line" />
          <span>프로토콜을 만들고 두 명의 독립 판정자가 전체 논문을 검토하고 있습니다.</span>
        </section>
      )}

      {result && (
        <section className="results">
          <div className="results-heading">
            <div>
              <div className="panel-kicker">RUN #{result.run_id}</div>
              <h2>문헌 선정 결과</h2>
              <p>{result.total_papers}편 검토 · {result.selected.length}편 선정 · {result.excluded.length}편 배제</p>
            </div>
            <div className="result-count"><strong>{result.selected.length}</strong><span>SELECTED</span></div>
          </div>

          {result.warning && <div className="warning">{result.warning}</div>}

          <details className="protocol-card" open>
            <summary>자동 생성된 검토 프로토콜</summary>
            <div className="protocol-content">
              <div><span>검색 키워드</span><p>{result.protocol.search_terms.join(" · ")}</p></div>
              <div><span>1차 포함 기준</span><p>{criteriaLabel(result.protocol.primary_inclusion_criteria)}</p></div>
              <div><span>1차 배제 기준</span><p>{criteriaLabel(result.protocol.primary_exclusion_criteria)}</p></div>
              <div><span>2차 포함 기준</span><p>{criteriaLabel(result.protocol.secondary_inclusion_criteria)}</p></div>
              <div><span>2차 배제 기준</span><p>{criteriaLabel(result.protocol.secondary_exclusion_criteria)}</p></div>
            </div>
          </details>

          <div className="section-label"><span>선정 논문</span><em>{result.selected.length}</em></div>
          <div className="paper-list">
            {result.selected.map((paper) => <PaperCard key={paper.paper_id} paper={paper} selected />)}
          </div>

          <details className="excluded-section">
            <summary>
              <span>선정되지 않은 모든 논문과 배제 사유</span>
              <em>{result.excluded.length}편 보기</em>
            </summary>
            <div className="paper-list">
              {result.excluded.map((paper) => <PaperCard key={paper.paper_id} paper={paper} selected={false} />)}
            </div>
          </details>
        </section>
      )}

      <footer>
        <span>LitRAG · Local-first systematic review</span>
        <span>판정 결과는 연구자의 최종 검토를 대체하지 않습니다.</span>
      </footer>
    </main>
  );
}
