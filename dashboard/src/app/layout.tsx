import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Gym Growth System — Dashboard",
  description: "CRM Dashboard for gym owners",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
