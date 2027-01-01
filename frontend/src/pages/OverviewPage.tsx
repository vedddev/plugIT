import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CircleAlert, Coins, Gauge, Layers, Zap } from "lucide-react";
import { TopBar } from "../layouts/TopBar";
import { ProviderName } from "../components/ProviderName";
import { DashboardHero } from "../components/DashboardHero";
import { StatCard, StatGrid } from "../components/StatCard";
import { LineChart } from "../components/LineChart";
import { DataTable, type Column } from "../components/DataTable";
import { EmptyState } from "../components/EmptyState";
import { useAsync } from "../hooks/useAsync";
import { api, ApiError } from "../services/api";
import { useToast } from "../services/toast";
import {
  formatCost,
  formatDay,
  formatInteger,
  formatLatency,
  formatNumber,
  formatPercent,
  formatTime,
} from "../services/format";
import type { Period, ProviderMetric, RequestEvent } from "../types/api";

export function OverviewPage() {
  const [period, setPeriod] = useState<Period>("7d");
  const toast = useToast();

  const statsAsync = useAsync(() => api.stats(period), [period]);
  const usageAsync = useAsync(() => api.usage(period), [period]);
  const providersAsync = useAsync(() => api.providers(period), [period]);
  const recentAsync = useAsync(() => api.requests({ period, limit: 10 }), [period]);

  const refresh = () => {
    statsAsync.reload();
    usageAsync.reload();
    providersAsync.reload();
    recentAsync.reload();
  };

  const handleError = (err: Error) => {
    if (err instanceof ApiError && err.isAuth) return;
    toast.show("error", "Could not load dashboard", err.message);
  };

  useEffect(() => {
    [statsAsync.error, usageAsync.error, recentAsync.error, providersAsync.error]
      .filter((error): error is Error => error !== null)
      .forEach(handleError);
  }, [statsAsync.error, usageAsync.error, recentAsync.error, providersAsync.error]);

  const stats = statsAsync.data;
  const usage = usageAsync.data;
  const recent = recentAsync.data?.data ?? [];
  const timeSeries = usage?.time_series ?? [];
  const requestsSeries = timeSeries.map((p) => ({
    label: formatDay(p.date),
    value: p.requests,
  }));
  const tokensSeries = timeSeries.map((p) => ({
    label: formatDay(p.date),
    value: p.total_tokens,
  }));
  const costSeries = timeSeries.map((p) => ({
    label: formatDay(p.date),
    value: p.total_cost,
  }));
  const hasData = Boolean(stats && stats.total_requests > 0);

  const recentColumns: Column<RequestEvent>[] = [
    {
      key: "time",
      header: "Time",
      cell: (r) => <span className="cell-nowrap">{formatTime(r.created_at)}</span>,
      width: "100px",
    },
    {
      key: "provider",
      header: "Provider",
      cell: (r) => <ProviderName name={r.provider} />,
      width: "120px",
    },
    {
      key: "model",
      header: "Model",
      cell: (r) => <span className="mono">{r.model ?? "—"}</span>,
    },
    {
      key: "tokens",
      header: "Tokens",
      cell: (r) => formatInteger(r.total_tokens),
      align: "right",
      width: "100px",
    },
    {
      key: "latency",
      header: "Latency",
      cell: (r) => formatLatency(r.latency_ms),
      align: "right",
      width: "100px",
    },
    {
      key: "cost",
      header: "Cost",
      cell: (r) => formatCost(r.cost),
      align: "right",
      width: "100px",
    },
    {
      key: "status",
      header: "Status",
      cell: (r) =>
        r.success ? (
          <span className="pill pill--success">
            {r.cached ? "Cached" : "Success"}
          </span>
        ) : (
          <span className="pill pill--danger">Failed</span>
        ),
      width: "100px",
    },
  ];

  return (
    <>
      <TopBar
        title="Overview"
        description="What your gateway handled, and how well."
        period={period}
        onPeriodChange={setPeriod}
        onRefresh={refresh}
        loading={statsAsync.loading || usageAsync.loading}
      />
      <div className="page">
        {stats && !hasData && (
          <section className="card">
            <EmptyState
              title="No requests yet"
              description={`Nothing was sent through the gateway ${periodLabel(period)}. Send a message in the Playground to see it here.`}
              action={<Link className="btn btn--primary btn--md" to="/playground">Open Playground</Link>}
            />
          </section>
        )}
        {hasData && (
          <>
            <DashboardHero
              total={stats?.total_requests ?? 0}
              today={stats?.requests_today ?? 0}
              days={requestsSeries}
              metrics={providersAsync.data?.metrics ?? []}
            />
            <StatGrid>
              <StatCard
                label="Tokens"
                icon={Layers}
                tone="blue"
                value={formatNumber(stats?.total_tokens)}
                detail={`${formatNumber(stats?.total_input_tokens)} in, ${formatNumber(stats?.total_output_tokens)} out`}
              />
              <StatCard icon={Coins} tone="mint" label="Estimated cost" value={formatCost(stats?.total_cost)} />
              <StatCard icon={Gauge} tone="yellow" label="Average latency" value={formatLatency(stats?.average_latency)} />
              <StatCard
                label="Cache hit rate"
                icon={Zap}
                tone="sky"
                value={formatPercent(stats?.cache_hit_rate, 1)}
                detail={`${formatInteger(stats?.cache_hits)} answered from cache`}
              />
              <StatCard
                label="Error rate"
                icon={CircleAlert}
                tone="pink"
                value={formatPercent(errorRate(stats), 2)}
                detail={`${formatInteger(stats?.failed_requests)} failed`}
              />
            </StatGrid>

            <section className="chart-grid">
              <article className="card">
                <header className="card__header"><h2>Tokens per day</h2></header>
                <LineChart title="Tokens per day" data={tokensSeries} format={formatNumber} wholeNumbers />
              </article>
              <article className="card">
                <header className="card__header"><h2>Estimated cost per day</h2></header>
                <LineChart title="Estimated cost per day" data={costSeries} format={formatCost} kind="bars" />
              </article>
            </section>

            <section className="card">
              <header className="card__header"><h2>Provider performance</h2></header>
              <ProviderPerformanceTable metrics={providersAsync.data?.metrics ?? []} />
            </section>

            <section className="card">
              <header className="card__header">
                <h2>Recent requests</h2>
                <Link className="card__action" to="/requests">View all requests</Link>
              </header>
              <DataTable
                columns={recentColumns}
                data={recent}
                rowKey={(r) => r.id}
                isLoading={recentAsync.loading}
                emptyState="No requests in this period yet."
              />
            </section>
          </>
        )}
      </div>
    </>
  );
}

function errorRate(stats?: { total_requests?: number; failed_requests?: number } | null): number {
  if (!stats || !stats.total_requests) return 0;
  return (stats.failed_requests ?? 0) / stats.total_requests;
}

function periodLabel(period: Period): string {
  switch (period) {
    case "today":
      return "today";
    case "7d":
      return "in the last 7 days";
    case "30d":
      return "in the last 30 days";
    default:
      return "so far";
  }
}

function ProviderPerformanceTable({ metrics }: { metrics: ProviderMetric[] }) {
  if (!metrics.length) {
    return <EmptyState title="No provider activity" description="No requests were routed to any provider in this range." />;
  }
  return (
    <DataTable
      rowKey={(row) => row.name}
      data={metrics}
      isLoading={false}
      columns={[
        { key: "provider", header: "Provider", cell: (row) => <ProviderName name={row.name} /> },
        { key: "requests", header: "Requests", align: "right", cell: (row) => formatInteger(row.requests) },
        { key: "latency", header: "Avg latency", align: "right", cell: (row) => formatLatency(row.average_latency) },
        { key: "error", header: "Error rate", align: "right", cell: (row) => formatPercent(row.error_rate, 2) },
        { key: "cost", header: "Cost", align: "right", cell: (row) => formatCost(row.total_cost) },
      ]}
    />
  );
}
