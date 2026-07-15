import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LitRAG · 설명 가능한 논문 검색",
  description: "컴퓨터공학 논문의 선정과 배제 이유를 함께 제공하는 로컬 RAG 문헌검토 도구",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}

