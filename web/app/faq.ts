// One source for the visible FAQ and its structured data (Google requires the two to match).
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || "https://spasht-app.vercel.app").replace(/\/$/, "");

export const FAQ: { q: string; a: string }[] = [
  {
    q: "What does Spasht do?",
    a: "Spasht reads a blood test or lab report from a PDF or a phone photo and explains every value in plain words: what was tested, whether it is inside the range printed on your report, and what to ask your doctor. It works in English, Hindi, Kannada, Tamil, Telugu, Malayalam, Bengali and Gujarati.",
  },
  {
    q: "Can the AI make up a number?",
    a: "No. Every number you see is copied from a line on your own report and checked again before it is shown. Sentences come from fixed, reviewed templates, never from a chatbot, so no model ever writes a digit. In testing, 0 of 9,036 numbers shown were invented.",
  },
  {
    q: "What happens when the photo is blurry?",
    a: "Two independent OCR engines read the photo. When they disagree, or a digit is unclear, Spasht shows you that part of your photo and asks you to confirm the number before explaining it.",
  },
  {
    q: "Is my report private?",
    a: "Names and phone numbers are masked before anything is explained. Reports are read on our server, kept in memory only and erased half an hour after your last use. Your health vault of past reports stays on your own phone or computer.",
  },
  {
    q: "Does Spasht diagnose diseases or suggest medicines?",
    a: "No. Spasht explains what your report says and refuses questions about diagnosis, medicines or doses. It is educational only. Please talk to your doctor about your results.",
  },
  {
    q: "Is Spasht free?",
    a: "Yes. Spasht is free to use and open source under the MIT licence.",
  },
];
