import { useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

function parsePkgs(s) {
  return Object.fromEntries(
    s.split(",").map((x) => x.split("=").map((y) => y.trim())).filter((p) => p.length === 2 && p[0] && p[1])
  );
}

function ScorePanel({ score, id }) {
  return (
    <section className="score">
      <h2>Résultat</h2>
      {score.insufficient_evidence ? (
        <p className="error big">Trust Score : Insufficient evidence</p>
      ) : (
        <p className="big">Trust Score : {score.trust_score.toFixed(1)} / 100</p>
      )}
      <p className="big">Verification Coverage : {score.coverage.toFixed(1)} %</p>
      {score.insufficient_evidence && (
        <p>La couverture est inférieure à 50 % : le Trust Score n'est pas affiché.</p>
      )}
      {score.capped && <p className="error">Plafond de 30 appliqué : {score.cap_reason}.</p>}
      {score.alerts.map((a, i) => (
        <p key={i} className="error">Alerte : {a}</p>
      ))}
      <table>
        <thead>
          <tr><th>Critère</th><th>Poids</th><th>Note /100</th><th>Vérifié</th><th>Détail</th></tr>
        </thead>
        <tbody>
          {score.criteria.map((c) => (
            <tr key={c.name}>
              <td>{c.label}</td>
              <td>{c.weight}</td>
              <td>{c.score === null ? "non évalué" : c.score.toFixed(1)}</td>
              <td>{Math.round(c.verified * 100)} %</td>
              <td>{c.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <a className="download" href={`${API}/analyses/${id}/report.pdf`}>Télécharger le rapport PDF</a>
    </section>
  );
}

export default function App() {
  const [code, setCode] = useState("");
  const [requirement, setRequirement] = useState("");
  const [testCode, setTestCode] = useState("");
  const [pkgs, setPkgs] = useState("");
  const [withMutation, setWithMutation] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [fixedCode, setFixedCode] = useState("");
  const [retestRes, setRetestRes] = useState(null);

  async function analyze() {
    setError("");
    setResult(null);
    setRetestRes(null);
    setLoading(true);
    try {
      const r = await fetch(`${API}/analyses`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          code,
          requirement,
          test_code: testCode,
          overrides: parsePkgs(pkgs),
          with_mutation: withMutation,
        }),
      });
      const data = await r.json();
      if (!r.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Entrée invalide");
      } else {
        setResult(data);
      }
    } catch {
      setError("API injoignable (uvicorn est-il lancé ?)");
    } finally {
      setLoading(false);
    }
  }

  async function retest() {
    setError("");
    setRetestRes(null);
    try {
      const r = await fetch(`${API}/analyses/${result.id}/retest`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fixed_code: fixedCode, test_code: testCode }),
      });
      const data = await r.json();
      if (!r.ok) setError(typeof data.detail === "string" ? data.detail : "Erreur");
      else setRetestRes(data);
    } catch {
      setError("API injoignable");
    }
  }

  return (
    <div className="app">
      <h1>CodeLieDetector</h1>
      <label>Exigence</label>
      <input value={requirement} onChange={(e) => setRequirement(e.target.value)} />
      <label>Code Python</label>
      <textarea rows={12} value={code} onChange={(e) => setCode(e.target.value)} />
      <label>Tests pytest / Hypothesis (importer le code avec : from solution import ...)</label>
      <textarea rows={8} value={testCode} onChange={(e) => setTestCode(e.target.value)} />
      <label>Paquets ambigus (ex : cv2=opencv-python, yaml=pyyaml)</label>
      <input value={pkgs} onChange={(e) => setPkgs(e.target.value)} />
      <label className="check">
        <input type="checkbox" checked={withMutation} onChange={(e) => setWithMutation(e.target.checked)} />
        Mesurer la mutation (peut durer jusqu'à 150 s)
      </label>
      <button onClick={analyze} disabled={loading}>
        {loading ? (withMutation ? "Analyse en cours (mutation : patience)..." : "Analyse...") : "Lancer l'analyse"}
      </button>
      {error && <p className="error">{error}</p>}
      {result && <ScorePanel score={result.score} id={result.id} />}
      {result && result.results.map((m) => (
        <section key={m.module}>
          <h2>{m.module} <small>({m.status})</small></h2>
          {m.error && <p className="error">{m.error}</p>}
          <p>{Object.entries(m.metrics).map(([k, v]) => `${k}: ${Number.isInteger(v) ? v : v.toFixed(1)}`).join(" | ")}</p>
          {m.evidences.length === 0 ? (m.status === "OK" && <p>Aucun défaut détecté.</p>) : (
            <table>
              <thead>
                <tr><th>Ligne</th><th>Type</th><th>Sévérité</th><th>Détail</th><th>Commande</th></tr>
              </thead>
              <tbody>
                {m.evidences.map((e, i) => (
                  <tr key={i}>
                    <td>{e.line}</td><td>{e.type}</td>
                    <td className={e.severity}>{e.severity}</td>
                    <td>{e.actual}</td><td>{e.command && <code>{e.command}</code>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      ))}
      {result && (
        <section>
          <h2>Re-tester un correctif</h2>
          <textarea rows={6} placeholder="Code complet corrigé (avec def)" value={fixedCode} onChange={(e) => setFixedCode(e.target.value)} />
          <button onClick={retest}>Re-tester le correctif</button>
          {retestRes && (
            <p className={retestRes.validated ? "ok" : "error"}>
              {retestRes.validated ? "Correctif valide : les tests passent" : "Correctif non valide : les tests échouent"}
            </p>
          )}
        </section>
      )}
    </div>
  );
}