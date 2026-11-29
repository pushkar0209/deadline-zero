import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DEADLINE ZERO — Bid readiness, without the guesswork",
  description: "Find. Qualify. Prepare. Pursue. AI-powered procurement intelligence for India's IT companies.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
