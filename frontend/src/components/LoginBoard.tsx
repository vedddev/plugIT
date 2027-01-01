import { BrandMark } from "./Brand";
import { providerColor, providerLabel } from "../services/providers";

const PROVIDERS = ["openai", "anthropic", "gemini", "groq"];
const TRAFFIC = [14, 24, 18, 34, 26, 42, 30, 38, 22, 32, 44, 28];

/** What the gateway does, drawn: one app plugs into RIM, and RIM is wired to every provider. */
export function LoginBoard() {
  return (
    <div className="login__board" aria-hidden="true">
      <p>One gateway, every model</p>
      <svg viewBox="0 0 640 560">
        {/* The app, on a laptop */}
        <rect x="200" y="6" width="240" height="160" rx="16" fill="var(--board-box)" />
        <rect x="210" y="16" width="220" height="140" rx="8" fill="var(--board-card)" />
        <rect x="312" y="30" width="104" height="30" rx="13" fill="var(--hero)" />
        <rect x="326" y="42" width="76" height="6" rx="3" fill="#fff" />
        <g fill="var(--line-strong)">
          <rect x="226" y="76" width="130" height="8" rx="4" />
          <rect x="226" y="92" width="152" height="8" rx="4" />
          <rect x="226" y="108" width="88" height="8" rx="4" />
        </g>
        <rect x="226" y="128" width="188" height="16" rx="8" fill="var(--hover)" />
        <path d="M164 166h312v4a14 14 0 0 1-14 14H178a14 14 0 0 1-14-14z" fill="var(--board-edge)" />
        <rect x="288" y="166" width="64" height="6" rx="3" fill="var(--line-strong)" />

        {/* Its one cable into the gateway */}
        <path d="M320 184C320 214 300 206 300 236" fill="none" stroke="var(--ink)" strokeWidth="9" />
        <rect x="288" y="222" width="24" height="26" rx="5" fill="var(--ink)" />

        {/* The gateway */}
        <rect x="80" y="256" width="480" height="116" rx="24" fill="var(--board-edge)" />
        <rect x="80" y="246" width="480" height="116" rx="24" fill="var(--board-box)" />
        <BrandMark x={108} y={270} size={50} ink="#fff" out="#8097ff" />
        <text x="174" y="304" fill="#fff" fontSize="28">RIM</text>
        {TRAFFIC.map((height, index) => (
          <rect key={index} x={352 + index * 15} y={318 - height} width="8" height={height} rx="4" fill="#fff" opacity={index === 10 ? 1 : 0.35} />
        ))}

        {/* One cable out to each provider */}
        {PROVIDERS.map((name, index) => {
          const from = 170 + index * 100;
          const to = 80 + index * 160;
          const color = providerColor(name);
          return (
            <g key={name}>
              <circle cx={from} cy="344" r="11" fill="var(--board-edge)" stroke={color} strokeWidth="4" />
              <path d={`M${from} 350C${from} 440 ${to} 390 ${to} 478`} fill="none" stroke={color} strokeWidth="10" />
              <rect x={from - 11} y="346" width="22" height="30" rx="6" fill={color} />
              <rect x={to - 72} y="476" width="144" height="74" rx="20" fill="var(--board-card)" />
              <rect x={to - 14} y="462" width="28" height="22" rx="6" fill={color} />
              <text x={to} y="523" textAnchor="middle" fontSize="20" fill="var(--ink)">{providerLabel(name)}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
