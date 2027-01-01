import { useEffect, useMemo, useRef, useState } from "react";
import { Bug, Code2, Network, Plus, Send, Square } from "lucide-react";
import { Button } from "../components/Button";
import { CopyButton } from "../components/CopyButton";
import { useAuth } from "../services/AuthContext";
import { providerLabel } from "../services/providers";
import { buildRequestMessages, dropEmptyReply, listPlaygroundModels, streamCompletion, type PlaygroundModel } from "../services/playground";

type Message = { id: string; role: "user" | "assistant"; content: string; model?: string };

const SUGGESTIONS = [
  { icon: Code2, tone: "blue", title: "Explain some code", hint: "Paste a function and ask what it does", prompt: "Explain what this code does, step by step:\n\n" },
  { icon: Network, tone: "peach", title: "Design an API", hint: "Describe the app, get endpoints", prompt: "Draft REST endpoints for an app that " },
  { icon: Bug, tone: "pink", title: "Fix an error", hint: "Paste the message and the code", prompt: "Help me fix this error:\n\n" },
];

export function PlaygroundPage() {
  const { user } = useAuth();
  const [models, setModels] = useState<PlaygroundModel[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [temperature, setTemperature] = useState(0.7);
  const [maxTokens, setMaxTokens] = useState(4096);
  const [loadingModels, setLoadingModels] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const conversationRef = useRef<HTMLDivElement>(null);
  const draftRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!user) return;
    let active = true;
    setLoadingModels(true);
    listPlaygroundModels().then((data) => {
      if (!active) return;
      setModels(data);
      setSelectedModel((current) => current || data[0]?.id || "");
    }).catch((reason: Error) => active && setError(reason.message)).finally(() => active && setLoadingModels(false));
    return () => { active = false; abortRef.current?.abort(); };
  }, [user]);

  useEffect(() => { if (messages.length) conversationRef.current?.scrollTo({ top: conversationRef.current.scrollHeight, behavior: "smooth" }); }, [messages, streaming]);
  const activeModel = useMemo(() => models.find((model) => model.id === selectedModel), [models, selectedModel]);
  const supportsSampling = activeModel?.owned_by === "groq";
  const providers = useMemo(() => [...new Set(models.filter((model) => model.id !== "auto").map((model) => model.owned_by))], [models]);
  const suggest = (prompt: string) => { setDraft(prompt); draftRef.current?.focus(); };
  const newConversation = () => { abortRef.current?.abort(); setMessages([]); setDraft(""); setError(null); };

  const send = async () => {
    const content = draft.trim();
    if (!content || streaming || !selectedModel) return;
    const userMessage: Message = { id: crypto.randomUUID(), role: "user", content };
    const assistantId = crypto.randomUUID();
    const requestMessages = buildRequestMessages(messages, content);
    setMessages((current) => [...current, userMessage, { id: assistantId, role: "assistant", content: "" }]);
    setDraft(""); setError(null); setStreaming(true);
    const controller = new AbortController(); abortRef.current = controller;
    try {
      await streamCompletion(requestMessages, selectedModel, supportsSampling ? { temperature, maxTokens } : {}, controller.signal, (text, model) => {
        setMessages((current) => current.map((message) => message.id === assistantId ? { ...message, content: message.content + text, model } : message));
      });
    } catch (reason) {
      if ((reason as Error).name !== "AbortError") setError((reason as Error).message);
    } finally { if (abortRef.current === controller) abortRef.current = null; setMessages((current) => dropEmptyReply(current, assistantId)); setStreaming(false); }
  };

  return (
    <div className="playground">
      <div className="playground__sheet">
        <header className="playground__toolbar">
          <h1>Playground</h1>
          <Button size="sm" type="button" onClick={newConversation} disabled={!messages.length && !draft && !error}>
            <Plus size={15} />New chat
          </Button>
        </header>

        <div className="playground__chat" ref={conversationRef}>
          <div className="playground__conversation">
            {!messages.length && !error && <Welcome model={activeModel} loading={loadingModels} onSuggest={suggest} />}
            {messages.map((message) => (
              <ChatMessage key={message.id} message={message} streaming={streaming && message.role === "assistant" && !message.content} />
            ))}
            {error && <div className="playground__error" role="alert"><strong>Request failed</strong>{error}</div>}
          </div>
        </div>

        <div className="playground__composer-wrap">
          <div className="playground__composer">
            <textarea
              ref={draftRef}
              aria-label="Message"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(); } }}
              placeholder={loadingModels ? "Loading models…" : "Write a message"}
              disabled={loadingModels || streaming}
              rows={2}
            />
            <div className="playground__composer-bottom">
              <label className="playground__setting">
                Model
                <select value={selectedModel} onChange={(event) => setSelectedModel(event.target.value)} disabled={loadingModels || streaming || !models.length}>
                  {!models.length && <option value="">{loadingModels ? "Loading…" : "None available"}</option>}
                  {models.some((model) => model.id === "auto") && <option value="auto">Auto</option>}
                  {providers.map((provider) => (
                    <optgroup key={provider} label={providerLabel(provider)}>
                      {models.filter((model) => model.owned_by === provider && model.id !== "auto").map((model) => (
                        <option key={model.id} value={model.id}>{model.id}</option>
                      ))}
                    </optgroup>
                  ))}
                </select>
              </label>
              {supportsSampling && <>
                <label className="playground__setting">
                  Temperature
                  <input type="number" min="0" max="2" step="0.1" value={temperature} onChange={(event) => setTemperature(Math.min(2, Math.max(0, Number(event.target.value) || 0)))} disabled={streaming} />
                </label>
                <label className="playground__setting">
                  Max tokens
                  <input type="number" min="1" max="32768" step="1" value={maxTokens} onChange={(event) => setMaxTokens(Math.min(32768, Math.max(1, Number(event.target.value) || 1)))} disabled={streaming} />
                </label>
              </>}
              {streaming
                ? <Button variant="danger" type="button" onClick={() => abortRef.current?.abort()}><Square size={13} />Stop</Button>
                : <Button variant="primary" type="button" onClick={() => void send()} disabled={!draft.trim() || loadingModels || !selectedModel}><Send size={15} />Send</Button>}
            </div>
          </div>
          <p className="playground__hint">Press Enter to send, Shift + Enter for a new line.</p>
        </div>
      </div>
    </div>
  );
}

function Welcome({ model, loading, onSuggest }: { model?: PlaygroundModel; loading: boolean; onSuggest: (prompt: string) => void }) {
  let status = "No models are available. Add a provider key to the gateway to start.";
  if (loading) status = "Loading models…";
  else if (model?.id === "auto") status = "Auto picks a model for each message. You can also choose one below.";
  else if (model) status = `Your message goes to ${model.id} on ${providerLabel(model.owned_by)}.`;
  return (
    <section className="playground__welcome">
      <h2>Try your models</h2>
      <p>{status}</p>
      <div className="playground__suggestions">
        {SUGGESTIONS.map((item) => (
          <button key={item.title} className={`playground__suggestion stat-card--${item.tone}`} type="button" disabled={loading} onClick={() => onSuggest(item.prompt)}>
            <item.icon size={24} />
            <strong>{item.title}</strong>
            <span>{item.hint}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

function ChatMessage({ message, streaming }: { message: Message; streaming: boolean }) {
  const own = message.role === "user";
  return (
    <article className={`chat-message chat-message--${message.role}`}>
      {own
        ? <span className="sr-only">You</span>
        : <div className="chat-message__label"><strong>RIM</strong>{message.model && ` using ${message.model}`}</div>}
      {message.content
        ? <Markdown content={message.content} />
        : streaming && <div className="chat-message__typing" role="status" aria-label="Writing a reply"><i /><i /><i /></div>}
      {!own && message.content && <CopyButton text={message.content} label="Copy reply" />}
    </article>
  );
}

function Markdown({ content }: { content: string }) { const parts = content.split(/```([\w+-]*)\n?([\s\S]*?)```/g); return <div className="markdown">{parts.map((part, index) => index % 3 === 2 ? <CodeBlock key={index} language={parts[index - 1] || "text"} code={part} /> : index % 3 === 0 && part ? <p key={index}>{inlineText(part)}</p> : null)}</div>; }
function inlineText(text: string) { return text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).map((piece, index) => piece.startsWith("`") ? <code key={index}>{piece.slice(1, -1)}</code> : piece.startsWith("**") ? <strong key={index}>{piece.slice(2, -2)}</strong> : <span key={index}>{piece}</span>); }
function CodeBlock({ language, code }: { language: string; code: string }) { return <div className="code-block"><header><span>{language || "text"}</span><CopyButton text={code} label="Copy code" /></header><pre><code className={`language-${language}`}>{highlightCode(code)}</code></pre></div>; }
function highlightCode(code: string) { return code.split(/(\b(?:def|return|function|const|let|var|if|else|for|while|class|import|from|async|await|true|false|None|True|False)\b|(?:"[^"]*"|'[^']*')|\b\d+(?:\.\d+)?\b)/g).map((token, index) => /^(def|return|function|const|let|var|if|else|for|while|class|import|from|async|await|true|false|None|True|False)$/.test(token) ? <span className="syntax-keyword" key={index}>{token}</span> : /^("|')/.test(token) ? <span className="syntax-string" key={index}>{token}</span> : /^\d/.test(token) ? <span className="syntax-number" key={index}>{token}</span> : token); }
