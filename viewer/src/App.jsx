import { useEffect, useState } from "react";
import { marked } from "marked";

const RECOMMENDATION_LABELS = {
  default: "Default for new starters",
  team_specific: "Team-specific",
  needs_review: "Needs human review",
};

export default function App() {
  const [manifest, setManifest] = useState(null);
  const [norms, setNorms] = useState("");
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([
      fetch("/data/manifest.json").then((r) => {
        if (!r.ok) throw new Error("manifest.json not found - run the pipeline first");
        return r.json();
      }),
      fetch("/data/norms_guide.md").then((r) => (r.ok ? r.text() : "")),
    ])
      .then(([m, n]) => {
        setManifest(m);
        setNorms(n);
      })
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <main className="page"><p className="error">{error}</p></main>;
  if (!manifest) return <main className="page"><p>Loading…</p></main>;

  return (
    <main className="page">
      <header>
        <h1>Onboarding docs: {manifest.workspace}</h1>
        <p className="note">{manifest.generated_note}</p>
        <nav className="downloads">
          <a href="/data/manifest.json" download>Download JSON</a>
          <a href="/data/manifest.csv" download>Download CSV (Sheets/Airtable)</a>
          <a href="/data/norms_guide.md" download>Download norms guide (.md)</a>
        </nav>
      </header>

      <section>
        <h2>Channels manifest</h2>
        <table>
          <thead>
            <tr>
              <th>Channel</th>
              <th>Category</th>
              <th>Purpose</th>
              <th>Activity</th>
              <th>Recommendation</th>
              <th>Evidence</th>
              <th>Confidence</th>
            </tr>
          </thead>
          <tbody>
            {manifest.entries.map((e) => (
              <tr key={e.name}>
                <td className="mono">#{e.name}</td>
                <td>{e.category}</td>
                <td>{e.purpose}</td>
                <td><span className={`badge activity-${e.activity}`}>{e.activity}</span></td>
                <td><span className={`badge rec-${e.recommendation}`}>{RECOMMENDATION_LABELS[e.recommendation] || e.recommendation}</span></td>
                <td className="evidence">{e.evidence}</td>
                <td>{e.confidence}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>Norms guide (draft)</h2>
        <article
          className="norms"
          dangerouslySetInnerHTML={{ __html: marked.parse(norms) }}
        />
      </section>
    </main>
  );
}
