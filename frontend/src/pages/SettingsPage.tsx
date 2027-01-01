import { useEffect, type ReactNode } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { TopBar } from "../layouts/TopBar";
import { CopyButton } from "../components/CopyButton";
import { ProviderName } from "../components/ProviderName";
import { Segmented } from "../components/Segmented";
import { useAsync } from "../hooks/useAsync";
import { api, ApiError } from "../services/api";
import { compareProviders } from "../services/providers";
import { useAuth } from "../services/AuthContext";
import { setThemeChoice, useThemeChoice } from "../services/theme";
import { useToast } from "../services/toast";
import { getUserDisplayName } from "../services/user";

export function SettingsPage() {
  const toast = useToast();
  const { user } = useAuth();
  const theme = useThemeChoice();
  const providersAsync = useAsync(() => api.providers("all"), []);
  const filtersAsync = useAsync(() => api.filters(), []);

  useEffect(() => {
    for (const error of [providersAsync.error, filtersAsync.error]) {
      if (!error || (error instanceof ApiError && error.isAuth)) continue;
      toast.show("error", "Could not load settings", error.message);
    }
  }, [providersAsync.error, filtersAsync.error]);

  const registered = [...(providersAsync.data?.registered ?? [])].sort(compareProviders);
  const catalog = Object.entries(providersAsync.data?.catalog ?? {}).sort(([a], [b]) => compareProviders(a, b));
  const seen = filtersAsync.data?.models ?? [];
  const apiAddress = `${window.location.origin}/v1`;
  const dashboardAddress = `${window.location.origin}/dashboard/`;
  const waiting = (loading: boolean, empty: string) => <span className="muted">{loading ? "Loading…" : empty}</span>;

  return (
    <>
      <TopBar title="Settings" description="Your preferences, and how this gateway is set up." />
      <div className="page settings">
        <Section title="Appearance" description="Saved in this browser.">
          <Row label="Theme">
            <Segmented
              label="Theme"
              value={theme}
              onChange={setThemeChoice}
              options={[
                { value: "system", label: <><Monitor size={14} />Device</> },
                { value: "light", label: <><Sun size={14} />Light</> },
                { value: "dark", label: <><Moon size={14} />Dark</> },
              ]}
            />
          </Row>
        </Section>

        <Section title="Account" description="Who you are signed in as.">
          <Row label="Name">{getUserDisplayName(user)}</Row>
          <Row label="Email">{user?.email ?? "—"}</Row>
          <Row label="Role">{user?.role === "admin" ? "Admin" : "Member"}</Row>
        </Section>

        <Section title="Gateway" description="Point your apps at the API address and sign requests with an API key.">
          <Row label="API address"><code className="mono">{apiAddress}</code><CopyButton iconOnly text={apiAddress} label="Copy API address" /></Row>
          <Row label="Dashboard"><code className="mono">{dashboardAddress}</code><CopyButton iconOnly text={dashboardAddress} label="Copy dashboard address" /></Row>
          <Row label="Connected providers">
            {registered.length ? registered.map((name) => <ProviderName key={name} name={name} />) : waiting(providersAsync.loading, "None yet")}
          </Row>
        </Section>

        <Section title="Models" description="The models each provider offers through this gateway.">
          {catalog.length ? catalog.map(([name, models]) => (
            <Row key={name} label={<ProviderName name={name} />}>
              {models.length ? models.map((model) => <span className="tag" key={model}>{model}</span>) : <span className="muted">None</span>}
            </Row>
          )) : <Row label="Providers">{waiting(providersAsync.loading, "None yet")}</Row>}
        </Section>

        <Section title="Used so far" description="Models that have answered at least one request.">
          <Row label="Models">
            {seen.length
              ? seen.map((item) => <span className="tag" key={`${item.provider}-${item.model}`}>{item.model}</span>)
              : waiting(filtersAsync.loading, "No requests yet")}
          </Row>
        </Section>
      </div>
    </>
  );
}

function Section({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <section className="settings__section">
      <div className="settings__intro"><h2>{title}</h2><p>{description}</p></div>
      <dl className="card settings__rows">{children}</dl>
    </section>
  );
}

function Row({ label, children }: { label: ReactNode; children: ReactNode }) {
  return <div className="settings__row"><dt>{label}</dt><dd>{children}</dd></div>;
}
