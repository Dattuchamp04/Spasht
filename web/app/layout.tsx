import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Spasht · Lab reports, made clear",
  description:
    "Upload a lab report or a phone photo. Spasht explains every value in English, Hindi, Kannada, Tamil, Telugu, Malayalam, Bengali or Gujarati, and never makes up a number.",
  openGraph: {
    title: "Spasht · Lab reports, made clear",
    description: "Your lab report in plain words, in your language. No AI ever writes a number.",
    type: "website",
  },
};

export const viewport: Viewport = { themeColor: "#0A1310", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;700&family=Noto+Sans+Kannada:wght@400;600&family=Noto+Sans+Devanagari:wght@400;600&family=Noto+Sans+Tamil:wght@400;600&family=Noto+Sans+Telugu:wght@400;600&family=Noto+Sans+Malayalam:wght@400;600&family=Noto+Sans+Bengali:wght@400;600&family=Noto+Sans+Gujarati:wght@400;600&display=swap"
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
