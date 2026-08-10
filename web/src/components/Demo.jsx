import { useRef, useState } from "react";
import { Download, FileText, Loader2, TriangleAlert, Upload } from "lucide-react";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { StatusBadge } from "./ui/Badge";
import { api } from "../lib/api";
import { cn } from "../lib/cn";

const STAGE_LABEL = {
  "ingesting-spec": "Uploading + ingesting spec PDF…",
  "ingesting-submittal": "Uploading + ingesting submittal PDF…",
  reviewing: "Running compliance review — this can take a minute…",
};

const CSV_COLUMNS = [
  ["Unit", (r) => r.equipment_tag ?? ""],
  ["Spec requirement", (r) => r.spec_requirement],
  ["Spec pg.", (r) => r.spec_ref_page ?? ""],
  ["Submittal value", (r) => r.submittal_value],
  ["Sub. pg.", (r) => r.submittal_ref_page ?? ""],
  ["Status", (r) => r.status],
];

function escapeCsvCell(value) {
  const s = String(value ?? "");
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function reportToCsv(rows) {
  const lines = [CSV_COLUMNS.map(([label]) => label), ...rows.map(
    (row) => CSV_COLUMNS.map(([, get]) => get(row))
  )];
  return lines.map((line) => line.map(escapeCsvCell).join(",")).join("\n");
}

function downloadReportCsv(rows) {
  const blob = new Blob([reportToCsv(rows)], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `submittal-review-${Date.now()}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

function Dropzone({ label, file, onChange }) {
  const inputRef = useRef(null);
  return (
    <Card
      glass
      className="cursor-pointer p-6 text-center"
      onClick={() => inputRef.current?.click()}
    >
      <input
        ref={inputRef}
        type="file"
        accept="application/pdf"
        className="hidden"
        onChange={(e) => onChange(e.target.files?.[0] ?? null)}
      />
      <Upload className="mx-auto mb-3 h-6 w-6 text-bitcoin" strokeWidth={1.75} />
      <p className="font-heading text-sm font-semibold">{label}</p>
      <p className="mt-1 truncate font-mono text-xs text-stardust">
        {file ? file.name : "Click to choose a PDF"}
      </p>
    </Card>
  );
}

export function Demo() {
  const [specFile, setSpecFile] = useState(null);
  const [submittalFile, setSubmittalFile] = useState(null);
  const [stage, setStage] = useState("idle");
  const [error, setError] = useState("");
  const [report, setReport] = useState(null);

  const busy = stage !== "idle" && stage !== "done" && stage !== "error";

  async function runReview() {
    if (!specFile || !submittalFile) {
      setError("Choose both a spec PDF and a submittal PDF first.");
      setStage("error");
      return;
    }
    setError("");
    setReport(null);
    try {
      setStage("ingesting-spec");
      const specDoc = await api.ingest(specFile, "SPEC");

      setStage("ingesting-submittal");
      const submittalDoc = await api.ingest(submittalFile, "SUBMITTAL");

      setStage("reviewing");
      const result = await api.review(submittalDoc.document_id, specDoc.document_id);

      setReport(result);
      setStage("done");
    } catch (e) {
      setError(
        `${e.message} — is the API running at ${api.API_URL}? (see .env / VITE_API_URL)`
      );
      setStage("error");
    }
  }

  return (
    <section id="demo" className="py-24">
      <div className="mx-auto max-w-5xl px-6">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-heading text-2xl font-semibold md:text-4xl">Live demo</h2>
          <p className="mt-4 text-stardust">
            Calls the real SubmittalAI API — nothing here is mocked.
          </p>
        </div>

        <div className="mt-12 grid gap-4 sm:grid-cols-2">
          <Dropzone label="Spec PDF" file={specFile} onChange={setSpecFile} />
          <Dropzone label="Submittal PDF" file={submittalFile} onChange={setSubmittalFile} />
        </div>

        <div className="mt-8 flex flex-col items-center gap-4">
          <Button size="lg" onClick={runReview} disabled={busy}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            {busy ? STAGE_LABEL[stage] : "Run review"}
          </Button>

          {stage === "error" && (
            <div className="flex items-center gap-2 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              <TriangleAlert className="h-4 w-4 shrink-0" />
              {error}
            </div>
          )}
        </div>

        {report && (
          <div className="mt-12">
            <div className="mb-6 flex flex-wrap items-center justify-center gap-3 font-mono text-xs uppercase tracking-wider">
              <SummaryPill label="Pass" value={report.summary?.pass} tone="gold" />
              <SummaryPill label="Fail" value={report.summary?.fail} tone="red" />
              <SummaryPill label="Needs info" value={report.summary?.needs_info} tone="muted" />
              <SummaryPill
                label="Sign-off required"
                value={report.summary?.requires_signoff}
                tone="bitcoin"
              />
              <Button
                variant="outline"
                size="sm"
                onClick={() => downloadReportCsv(report.rows ?? [])}
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </Button>
            </div>

            <Card className="overflow-x-auto p-0" interactive={false}>
              <table className="w-full min-w-[720px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-white/10 font-mono text-xs uppercase tracking-wider text-stardust">
                    <th className="p-4">Unit</th>
                    <th className="p-4">Spec requirement</th>
                    <th className="p-4">Spec pg.</th>
                    <th className="p-4">Submittal value</th>
                    <th className="p-4">Sub. pg.</th>
                    <th className="p-4">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {(report.rows ?? []).map((row, i) => (
                    <tr key={i} className="border-b border-white/5 align-top">
                      <td className="p-4 font-mono text-bitcoin">{row.equipment_tag || "—"}</td>
                      <td className="max-w-xs p-4">{row.spec_requirement}</td>
                      <td className="p-4 font-mono text-stardust">
                        {row.spec_ref_page ? `p.${row.spec_ref_page}` : "—"}
                      </td>
                      <td className="max-w-xs p-4 text-stardust">{row.submittal_value}</td>
                      <td className="p-4 font-mono text-stardust">
                        {row.submittal_ref_page ? `p.${row.submittal_ref_page}` : "—"}
                      </td>
                      <td className="p-4">
                        <StatusBadge status={row.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </div>
        )}
      </div>
    </section>
  );
}

const PILL_TONE = {
  gold: "border-gold/40 text-gold",
  red: "border-red-500/40 text-red-400",
  muted: "border-stardust/40 text-stardust",
  bitcoin: "border-bitcoin/40 text-bitcoin",
};

function SummaryPill({ label, value, tone }) {
  return (
    <span className={cn("rounded-full border bg-white/5 px-3 py-1", PILL_TONE[tone])}>
      <FileText className="mr-1 inline h-3 w-3" />
      {label}: {value ?? 0}
    </span>
  );
}
