import type { Metadata, Viewport } from "next";
// Self-hosted fonts: no render-blocking request to Google, and each Indian script's font file
// downloads only when a page actually shows that script (unicode-range).
import "@fontsource-variable/inter/index.css";
import "@fontsource/space-grotesk/latin-500.css";
import "@fontsource/space-grotesk/latin-700.css";
import "@fontsource/noto-sans-devanagari/devanagari-400.css";
import "@fontsource/noto-sans-devanagari/devanagari-600.css";
import "@fontsource/noto-sans-kannada/kannada-400.css";
import "@fontsource/noto-sans-kannada/kannada-600.css";
import "@fontsource/noto-sans-tamil/tamil-400.css";
import "@fontsource/noto-sans-tamil/tamil-600.css";
import "@fontsource/noto-sans-telugu/telugu-400.css";
import "@fontsource/noto-sans-telugu/telugu-600.css";
import "@fontsource/noto-sans-malayalam/malayalam-400.css";
import "@fontsource/noto-sans-malayalam/malayalam-600.css";
import "@fontsource/noto-sans-bengali/bengali-400.css";
import "@fontsource/noto-sans-bengali/bengali-600.css";
import "@fontsource/noto-sans-gujarati/gujarati-400.css";
import "@fontsource/noto-sans-gujarati/gujarati-600.css";
import "./globals.css";
import { FAQ, SITE_URL } from "./faq";

const API = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
const TITLE = "Spasht: understand your lab report in your language";
const DESCRIPTION =
  "Free lab report explainer for India. Upload a blood test PDF or phone photo and get every value explained in English, Hindi, Kannada, Tamil, Telugu, Malayalam, Bengali or Gujarati. No AI ever makes up a number.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: TITLE, template: "%s · Spasht" },
  description: DESCRIPTION,
  applicationName: "Spasht",
  keywords: [
    "lab report explained", "blood test report meaning", "CBC report in Hindi", "lab report in Kannada",
    "thyroid report explained", "medical report translator India", "blood report reader", "Spasht",
  ],
  authors: [{ name: "Sridatta Khoday", url: "https://www.linkedin.com/in/sridatta-khoday-32b41930a" }],
  creator: "Sridatta Khoday",
  category: "health",
  alternates: { canonical: "/" },
  openGraph: {
    type: "website", url: "/", siteName: "Spasht", locale: "en_IN",
    title: "Spasht: your lab report, in plain words, in your language",
    description: "Snap a lab report. Get every value explained in 8 Indian languages. No AI ever writes a number.",
  },
  twitter: {
    card: "summary_large_image",
    title: "Spasht: your lab report, in plain words",
    description: "Every value explained in 8 Indian languages. No AI ever writes a number.",
  },
  robots: { index: true, follow: true, googleBot: { index: true, follow: true, "max-image-preview": "large" } },
  appleWebApp: { capable: true, title: "Spasht", statusBarStyle: "black-translucent" },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = {
  themeColor: "#0A1310", colorScheme: "dark", width: "device-width", initialScale: 1, viewportFit: "cover",
};

const jsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebApplication",
      "@id": `${SITE_URL}/#app`,
      name: "Spasht",
      url: SITE_URL,
      description: DESCRIPTION,
      applicationCategory: "HealthApplication",
      operatingSystem: "Any (web browser)",
      browserRequirements: "Requires JavaScript",
      inLanguage: ["en", "hi", "kn", "ta", "te", "ml", "bn", "gu"],
      isAccessibleForFree: true,
      offers: { "@type": "Offer", price: "0", priceCurrency: "INR" },
      featureList: [
        "Reads lab report PDFs and phone photos",
        "Explains every value in 8 Indian languages",
        "Compares each value with the range printed on the report",
        "Asks the user to confirm unclear digits",
        "Health vault with trends, kept on the user's device",
      ],
      author: { "@type": "Person", name: "Sridatta Khoday", url: "https://github.com/Dattuchamp04" },
      license: "https://opensource.org/licenses/MIT",
      sameAs: ["https://github.com/Dattuchamp04/Spasht"],
    },
    {
      "@type": "FAQPage",
      "@id": `${SITE_URL}/#faq`,
      mainEntity: FAQ.map(f => ({ "@type": "Question", name: f.q, acceptedAnswer: { "@type": "Answer", text: f.a } })),
    },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" dir="ltr">
      <head>
        {API && <link rel="preconnect" href={API} crossOrigin="anonymous" />}
        {API && <link rel="dns-prefetch" href={API} />}
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      </head>
      <body>
        <a className="skip" href="#app">Skip to the app</a>
        <noscript><p className="disc">Spasht needs JavaScript to read your report.</p></noscript>
        <div id="app">{children}</div>
      </body>
    </html>
  );
}
