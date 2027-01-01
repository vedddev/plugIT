import { useEffect, useState } from "react";
import { Activity, ArrowDownToLine, ArrowUpFromLine, Coins, Layers, Zap } from "lucide-react";
import { TopBar } from "../layouts/TopBar";
import { ProviderName } from "../components/ProviderName";
import { StatCard, StatGrid } from "../components/StatCard";
import { DataTable, type Column } from "../components/DataTable";
import { HorizontalBars } from "../components/HorizontalBars";
import { EmptyState } from "../components/EmptyState";
import { useAsync } from "../hooks/useAsync";
import { api, ApiError } from "../services/api";
import { useToast } from "../services/toast";
import {
  formatCost,
  formatInteger,
  formatNumber,
} from "../services/format";
import { providerColor } from "../services/providers";
import type { Period, UsageBucket } from "../types/api";

export function UsagePage() {
  const [period, setPeriod] = useState<Period>("7d");
  const toast = useToast();

  const statsAsync = useAsync(() => api.stats(period), [period]);
  const usageAsync = useAsync(() => api.usage(period), [period]);

  const refresh = () => {
    statsAsync.reload();
    usageAsync.reload();
  };

  const handleError = (err: Error) => {
    if (err instanceof ApiError && err.isAuth) return;
    toast.show("error", "Could not load usage", err.message);
  };
  useEffect(() => {
    [statsAsync.error, usageAsync.error]
      .filter((error): error is Error => error !== null)
      .forEach(handleError);
  }, [statsAsync.error, usageAsync.error]);

  const stats = statsAsync.data;
  const usage = usageAsync.data;

  const providerColumns: Column<UsageBucket>[] = [
    { key: "name", header: "Provider", cell: (row) => <ProviderName name={row.name} /> },
    { key: "requests", header: "Requests", align: "right", cell: (row) => formatInteger(row.requests) },
    { key: "tokens", header: "Tokens", align: "right", cell: (row) => formatInteger(row.total_tokens) },
    { key: "cost", header: "Cost", align: "right", cell: (row) => formatCost(row.total_cost) },
  ];

  const modelColumns: Column<UsageBucket>[] = [
    { key: "name", header: "Model", cell: (row) => <span className="mono">{row.name}</span> },
    { key: "requests", header: "Requests", align: "right", cell: (row) => formatInteger(row.requests) },
    { key: "tokens", header: "Tokens", align: "right", cell: (row) => formatInteger(row.total_tokens) },
    { key: "cost", header: "Cost", align: "right", cell: (row) => formatCost(row.total_cost) },
  ];

  const providerBars = (usage?.provider_usage ?? []).map((p) => ({
    key: p.name,
    label: <ProviderName name={p.name} />,
    color: providerColor(p.name),
    value: p.requests,
    secondary: formatInteger(p.total_tokens) + " tokens, " + formatCost(p.total_cost),
  }));
  const modelBars = (usage?.model_usage ?? []).map((m) => ({
    key: m.name,
    label: m.name,
    value: m.requests,
    secondary: formatInteger(m.total_tokens) + " tokens, " + formatCost(m.total_cost),
  }));

  return (
    <>
      <TopBar
        title="Usage"
        description="Tokens and estimated cost by provider and model."
        period={period}
        onPeriodChange={setPeriod}
        onRefresh={refresh}
        loading={statsAsync.loading || usageAsync.loading}
      />
      <div className="page">
        <StatGrid>
          <StatCard icon={Activity} tone="peach" label="Requests" value={formatNumber(stats?.total_requests)} detail={`${formatInteger(stats?.requests_today)} today`} />
          <StatCard icon={ArrowDownToLine} tone="sky" label="Input tokens" value={formatNumber(stats?.total_input_tokens)} />
          <StatCard icon={ArrowUpFromLine} tone="pink" label="Output tokens" value={formatNumber(stats?.total_output_tokens)} />
          <StatCard icon={Layers} tone="blue" label="Total tokens" value={formatNumber(stats?.total_tokens)} />
          <StatCard icon={Coins} tone="mint" label="Estimated cost" value={formatCost(stats?.total_cost)} />
          <StatCard icon={Zap} tone="yellow" label="Cache hit rate" value={formatNumber((stats?.cache_hit_rate ?? 0) * 100) + "%"} />
        </StatGrid>

        <section className="grid-2">
          <article className="card">
            <header className="card__header">
              <h2>Requests by provider</h2>
            </header>
            {providerBars.length === 0 ? (
              <EmptyState title="No provider activity" description="No usage recorded for this period." />
            ) : (
              <HorizontalBars data={providerBars} valueFormat={(v) => formatInteger(v)} />
            )}
          </article>
          <article className="card">
            <header className="card__header">
              <h2>Requests by model</h2>
            </header>
            {modelBars.length === 0 ? (
              <EmptyState title="No model activity" description="No usage recorded for this period." />
            ) : (
              <HorizontalBars data={modelBars} valueFormat={(v) => formatInteger(v)} />
            )}
          </article>
        </section>

        <section className="grid-2">
          <article className="card">
            <header className="card__header">
              <h2>Provider totals</h2>
            </header>
            <DataTable
              columns={providerColumns}
              data={usage?.provider_usage ?? []}
              rowKey={(row) => row.name}
              isLoading={usageAsync.loading}
              emptyState="No provider activity."
            />
          </article>
          <article className="card">
            <header className="card__header">
              <h2>Model totals</h2>
            </header>
            <DataTable
              columns={modelColumns}
              data={usage?.model_usage ?? []}
              rowKey={(row) => row.name}
              isLoading={usageAsync.loading}
              emptyState="No model activity."
            />
          </article>
        </section>
      </div>
    </>
  );
}
