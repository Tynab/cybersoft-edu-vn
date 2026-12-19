import type { Metadata, Viewport } from "next";
import { DM_Mono, Manrope, Playfair_Display } from "next/font/google";
import "./globals.css";

// Self-hosted by next/font at build time: no request to Google from the visitor's browser.
const manrope = Manrope({ subsets: ["latin", "vietnamese"], variable: "--font-manrope", display: "swap" });
const playfair = Playfair_Display({
  subsets: ["latin", "vietnamese"],
  weight: ["600", "700"],
  style: ["normal", "italic"],
  variable: "--font-playfair",
  display: "swap",
});
const dmMono = DM_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-dm-mono", display: "swap" });

export const metadata: Metadata = {
  title: "Lộ trình nghề nghiệp | Course Advisor",
  description: "Khám phá lộ trình học và nhận tư vấn từ Graph RAG.",
  openGraph: {
    title: "Lộ trình nghề nghiệp | Course Advisor",
    description: "Khám phá lộ trình học và nhận tư vấn từ Graph RAG.",
    locale: "vi_VN",
    type: "website",
  },
};

export const viewport: Viewport = { themeColor: "#102f40" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi" className={`${manrope.variable} ${playfair.variable} ${dmMono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
