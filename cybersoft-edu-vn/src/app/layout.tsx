import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Lộ trình nghề nghiệp | Course Advisor",
  description: "Khám phá lộ trình học và nhận tư vấn từ Graph RAG.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
