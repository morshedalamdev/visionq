// An original schematic for the empty workspace. No image or model input.
export function Timber() {
  return (
    <svg aria-hidden="true" viewBox="0 0 300 200" className="timber" fill="none">
      <defs>
        <pattern id="dots" width="13" height="13" patternUnits="userSpaceOnUse">
          <circle cx="6" cy="6" r="1.1" fill="#dcd9f5" />
        </pattern>
        <linearGradient id="wood" x2="1" y2="1">
          <stop stopColor="#f8f7ff" /><stop offset="1" stopColor="#d7d1ff" />
        </linearGradient>
      </defs>
      <rect width="300" height="200" fill="url(#dots)" />
      <g strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round">
        <path d="M48 58V36H70M230 36H252V58M48 142V164H70M230 164H252V142" stroke="#7462dc" strokeWidth="3" />
        <path d="M63 131L178 65L238 99L123 166Z" fill="#e4dffe" />
        <g stroke="#6857be">
          <path d="M64 107L124 141V155L64 121Z" fill="#b8aff4" />
          <path d="M124 141L236 77V91L124 155Z" fill="#9687e9" />
          <path d="M64 107L176 43L236 77L124 141Z" fill="url(#wood)" />
          <path d="M69 114l20 12m7 3 12 7m23 11 34-20m6-3 57-33" strokeWidth="1" />
        </g>
        <g transform="matrix(1 -.571 .99 .566 64 107)" stroke="#9c8fe4" strokeWidth="1.5">
          <path d="M4 7Q32 10 53 6T108 7M4 13Q28 16 50 11T108 13M5 19Q29 21 48 16T108 19M5 25C40 30 37 18 64 21S84 29 108 25M4 31C40 37 40 23 65 26S81 35 108 31M4 37C49 42 46 27 65 31S80 42 108 37M4 43C38 45 39 41 48 41S70 50 108 43M4 49Q37 46 56 49T108 49M5 55Q30 52 54 55T108 55" />
          <ellipse cx="60" cy="37" rx="10" ry="4" stroke="#7460d2" />
          <ellipse cx="60" cy="37" rx="4" ry="1.3" fill="#7764d1" />
        </g>
        <path d="M93 58L156 94V135L93 99Z" fill="#8062ff" opacity=".14" />
        <path d="M93 99L156 135" stroke="#6541fd" strokeWidth="3" />
      </g>
    </svg>
  )
}
