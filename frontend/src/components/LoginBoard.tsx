import { providerColor, providerLabel } from "../services/providers";

export function LoginBoard() {
  return (
    <div className="login__board" aria-hidden="true">
      <p>One gateway, every model</p>
      <ul>
        {["openai", "anthropic", "gemini", "groq"].map((name) => (
          <li key={name}><i style={{ background: providerColor(name) }} />{providerLabel(name)}</li>
        ))}
      </ul>
    </div>
  );
}
