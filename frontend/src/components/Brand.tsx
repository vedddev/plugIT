/** One line in, several lines out: the gateway as a switchboard. */
export function Brand() {
  return (
    <span className="brand">
      <svg className="brand__mark" viewBox="0 0 30 30" aria-hidden="true">
        <rect width="30" height="30" rx="10" fill="var(--accent)" />
        <g fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round">
          <path d="M8 15h14M8 15c7 0 6-7 14-7M8 15c7 0 6 7 14 7" />
        </g>
        <circle cx="8" cy="15" r="3" fill="#fff" />
      </svg>
      <span className="brand__name">RIM</span>
    </span>
  );
}
