import type { MetadataRoute } from "next";

/** Installable on Android and iOS home screens: opens full-screen like an app, no store needed. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Spasht: lab reports, made clear",
    short_name: "Spasht",
    description: "Your lab report in plain words, in 8 Indian languages. No AI ever writes a number.",
    start_url: "/?source=pwa",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#0A1310",
    theme_color: "#0A1310",
    lang: "en-IN",
    categories: ["health", "medical", "utilities"],
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
