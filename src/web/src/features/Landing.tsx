import { Brand, Icon } from "../components/Brand";

const features = [
  [
    "ScanLine",
    "Locate surface defects",
    "Inspect steel images for six known defect classes and review the location of each prediction.",
  ],
  [
    "ChartNoAxesColumn",
    "Understand the results",
    "Explore dataset quality, inspection coverage and model performance within a selected scope.",
  ],
  [
    "MessagesSquare",
    "Ask about the evidence",
    "Choose a supported question to explore inspection records and retrieved documents.",
  ],
  [
    "ListChecks",
    "Verify an answer",
    "Review supported claims, source citations and the checks behind each saved response.",
  ],
];

export function Landing() {
  return (
    <div className="public">
      <a className="skip" href="#content">
        Skip to content
      </a>
      <header className="mast">
        <Brand />
        <nav aria-label="Public navigation">
          <a href="#features">Features</a>
          <a href="#project">Project</a>
        </nav>
        <a className="action small" href="#app/overview">
          Open dashboard <Icon name="ArrowUpRight" />
        </a>
      </header>
      <main id="content">
        <section className="hero">
          <div>
            <p className="kicker">
              <i /> Surface inspection
            </p>
            <h1>
              Surface defects,
              <br />
              <em>in focus.</em>
            </h1>
            <p className="lead">
              Inspect steel surfaces, locate defects and explore the evidence
              behind each result with AI.
            </p>
            <div className="actions">
              <a className="action" href="#app/overview">
                Open dashboard <Icon name="ArrowRight" />
              </a>
              <a className="quiet-link" href="#features">
                Explore features <span aria-hidden="true">↓</span>
              </a>
            </div>
          </div>
          <figure className="preview">
            <div className="preview-title">
              <span>
                <Icon name="ScanLine" /> Inspection preview
              </span>
              <small>Illustration</small>
            </div>
            <div className="sample">
              <div className="box-mark">
                <span>Scratch</span>
              </div>
            </div>
            <figcaption>
              <span>Brushed steel surface</span>
              <span>Illustrative overlay</span>
            </figcaption>
          </figure>
        </section>
        <section
          className="validation"
          aria-label="Frozen YOLO11n detector evaluation"
        >
          <div>
            <strong>Detector evaluation</strong>
            <small>Frozen NEU-DET test split</small>
          </div>
          <div>
            <b>252</b>
            <small>Images evaluated</small>
          </div>
          <div>
            <b>72.8%</b>
            <small>Average precision at IoU 0.50</small>
          </div>
          <div>
            <b>66.4%</b>
            <small>Operating recall</small>
          </div>
        </section>
        <section id="features" className="public-section">
          <p className="kicker">Capabilities</p>
          <h2>From image to evidence.</h2>
          <div className="feature-grid">
            {features.map(([icon, title, body]) => (
              <article className="panel" key={title}>
                <Icon name={icon} />
                <h3>{title}</h3>
                <p>{body}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="project-section" id="project">
          <div>
            <p className="kicker">Project information</p>
            <h2>Why VisionQ?</h2>
            <p>
              Fine scratches, inclusions and changes in texture can be difficult
              to distinguish on steel. VisionQ brings inspection images,
              predictions and their supporting evidence into one workspace.
            </p>
            <p>
              A Tech Infiny project.{" "}
              <a href="https://github.com/morshedalamdev/visionq">
                Project repository ↗
              </a>
            </p>
          </div>
          <div>
            <h3>How inspection works</h3>
            <ol className="workflow">
              <li>Choose a PNG or JPEG surface image.</li>
              <li>Run the detector and review the marked regions.</li>
              <li>Explore recorded results and verify cited answers.</li>
            </ol>
          </div>
        </section>
      </main>
      <footer className="public-footer">
        <Brand />
        <p>
          VisionQ is an open-project initiative by Tech Infiny for surface
          defect detection, inspection analytics and AI-assisted exploration of
          inspection evidence.
        </p>
      </footer>
    </div>
  );
}
