import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Tijori",
  description: "Dump anything. Find everything by asking.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", margin: 0 }}>{children}</body>
    </html>
  );
}
