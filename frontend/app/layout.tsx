import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LinguaVault",
  description: "Multilingual document and webpage knowledge chatbot"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
