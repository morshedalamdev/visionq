export function Brand() {
  return (
    <a className="brand" href="#" aria-label="VisionQ home">
      <img src="/visionq.png" alt="" width="36" height="32" />
      VisionQ
    </a>
  );
}

export function Icon({ name }: { name: string }) {
  return (
    <svg className="icon" aria-hidden="true" viewBox="0 0 24 24">
      <use href={`/icons/lucide.svg#${name}`} />
    </svg>
  );
}
