import type { Metadata, Viewport } from "next";
import { Geist_Mono, Jost } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";

const jost = Jost({ subsets: ["latin"], weight: ["600", "700", "900"], variable: "--font-jost" });
const geistMono = Geist_Mono({ subsets: ["latin"], weight: ["400"], variable: "--font-geist-mono" });

export const metadata: Metadata = {
  title: "Tijori",
  description: "Dump anything. Find everything by asking.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#f4f1ea",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${jost.variable} ${geistMono.variable}`}>
      <head>
        {/* Switzer is not on Google Fonts; it is served by Fontshare. */}
        <link rel="preconnect" href="https://api.fontshare.com" />
        <link rel="stylesheet" href="https://api.fontshare.com/v2/css?f[]=switzer@400,500,600&display=swap" />
      </head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
