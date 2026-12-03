import { FAQ } from "./faq";

const STEPS = [
  ["📷", "Snap or upload", "A PDF from the lab, or a photo of the printed slip. Even a tilted, shadowy one."],
  ["🔍", "Read twice, checked twice", "Two OCR engines read every digit. Anything unsure is shown back to you to confirm."],
  ["🗣️", "Explained in your language", "Each value in plain words, against the range printed on your own report."],
] as const;

const PROOF = [
  ["0", "invented numbers", "of 9,036 shown in testing"],
  ["40/40", "unsafe questions refused", "diagnosis, doses, jailbreaks"],
  ["8", "Indian languages", "same numbers in every one"],
  ["₹0", "to use", "open source, no sign-up"],
] as const;

/** Server-rendered explainer: what first-time visitors and search engines read before the app loads. */
export default function About() {
  return (
    <section className="about" aria-labelledby="about-h">
      <h2 id="about-h">Understand your lab report in minutes, in your own language</h2>
      <p className="lead">
        Spasht turns a confusing blood test report into clear sentences in English, हिन्दी, ಕನ್ನಡ, தமிழ், తెలుగు, മലയാളം,
        বাংলা or ગુજરાતી. Built for India: works on low-end phones, reads Indian lab formats like 1,00,000 and lakhs/cumm,
        and never guesses a number.
      </p>
      <ol className="steps3">
        {STEPS.map(([icon, title, text]) => (
          <li key={title}><span className="ic" aria-hidden>{icon}</span><h3>{title}</h3><p>{text}</p></li>
        ))}
      </ol>
      <ul className="proof">
        {PROOF.map(([big, label, sub]) => (
          <li key={label}><b>{big}</b><span>{label}</span><small>{sub}</small></li>
        ))}
      </ul>
      <h2 className="faq-h">Questions people ask</h2>
      <div className="faq">
        {FAQ.map(f => (
          <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>
        ))}
      </div>
    </section>
  );
}
