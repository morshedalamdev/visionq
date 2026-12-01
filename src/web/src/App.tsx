import { openInspectionGroup } from "./inspectionNavigation";
import { useEffect } from "react";
import { Layout, destinations } from "./components/Layout";
import { Overview } from "./features/Overview";
import { Analytics } from "./features/Analytics";
import { Datasets } from "./features/Datasets";
import { Evidence } from "./features/Evidence";
import { AgentAnswers } from "./features/AgentAnswers";
import { History } from "./features/History";
import { Inspection } from "./features/Inspection";
import { UploadHistory } from "./features/UploadRecords";
import { Upload } from "./features/Upload";

function Sections({ items, active }: { items: string[][]; active: string }) {
  return (
    <div className="sections" aria-label="Sections">
      {items.map(([route, label]) => (
        <a
          key={route}
          href={`#app/${route}`}
          aria-current={route === active ? "page" : undefined}
        >
          {label}
        </a>
      ))}
    </div>
  );
}

export default function App({
  route = "overview",
  onSignOut,
}: {
  route?: string;
  onSignOut?: () => void;
}) {
  const [page, section, id] = route.split("/");
  // Keep previously bookmarked links usable while giving the open group a clean address.
  useEffect(() => {
    if (page === "inspection" && section === "run" && id) {
      history.replaceState({ inspectionGroup: id }, "", "#app/inspection/run");
    }
  }, [page, section, id]);
  const groupId: string | undefined = id || history.state?.inspectionGroup;
  const view = destinations.find(([key]) => key === page)?.[0] ?? "overview";
  useEffect(() => {
    document.title = `${destinations.find(([key]) => key === view)?.[1]} · VisionQ`;
    document.documentElement.scrollTop = 0;
  }, [route, view]);
  return (
    <Layout view={view} onSignOut={onSignOut}>
      {view === "overview" && <Overview />}
      {view === "inspection" && (
        <>
          {section === "run" ? (
            <Inspection key={groupId} initialRunId={groupId} />
          ) : (
            <Upload />
          )}
        </>
      )}
      {view === "analytics" && (
        <>
          <Sections
            active={section === "quality" ? "analytics/quality" : "analytics"}
            items={[
              ["analytics", "Run analytics"],
              ["analytics/quality", "Dataset quality"],
            ]}
          />
          {section === "quality" ? <Datasets /> : <Analytics />}
        </>
      )}
      {view === "history" && (
        <>
          <Sections
            active={section ? "history/" + section : "history"}
            items={[
              ["history", "Uploaded images"],
              ["history/runs", "Inspection groups"],
              ["history/answers", "Saved answers"],
            ]}
          />
          {!section || section === "uploads" ? (
            <UploadHistory />
          ) : section === "answers" ? (
            <>
              <header className="page-header">
                <h1>Saved answers</h1>
              </header>
              <AgentAnswers historyOnly />
            </>
          ) : (
            <History onInspect={openInspectionGroup} />
          )}
        </>
      )}
      {view === "assistant" && <Evidence />}
    </Layout>
  );
}
