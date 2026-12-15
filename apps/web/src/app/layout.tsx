import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DEADLINE ZERO — Never Miss an Opportunity. Never Miss a Deadline.",
  description:
    "AI-powered Student Opportunity & Career Intelligence Platform for internships, jobs, hackathons, scholarships, and deadline management.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
