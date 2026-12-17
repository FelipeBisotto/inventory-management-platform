import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { dashboardApi } from '@/api/endpoints';
import { Alert, EmptyState, KpiCard, PageHeader, Spinner } from '@/components/ui';
import {
  defaultPeriod,
  formatCompactMoney,
  formatDate,
  formatInteger,
  formatMoney,
  formatMonth,
} from '@/lib/format';
import { useAsync } from '@/lib/useAsync';

export default function DashboardPage() {
  const [draft, setDraft] = useState(defaultPeriod);
  const [period, setPeriod] = useState(draft);
  const dashboard = useAsync(() => dashboardApi.get(period), [period]);
  const data = dashboard.data;

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Sales performance for the selected period and the current stock position."
      />

      <form
        className="card toolbar filters"
        onSubmit={(e) => {
          e.preventDefault();
          setPeriod(draft);
        }}
      >
        <label>
          From
          <input
            type="date"
            className="input"
            value={draft.start}
            max={draft.end}
            onChange={(e) => setDraft((p) => ({ ...p, start: e.target.value }))}
          />
        </label>
        <label>
          To
          <input
            type="date"
            className="input"
            value={draft.end}
            min={draft.start}
            onChange={(e) => setDraft((p) => ({ ...p, end: e.target.value }))}
          />
        </label>
        <button type="submit" className="btn btn-primary">
          Apply
        </button>
      </form>

      {dashboard.error && <Alert tone="danger">{dashboard.error.message}</Alert>}
      {dashboard.loading && !data && <Spinner />}

      {data && (
        <div className={dashboard.loading ? 'is-refreshing' : undefined}>
          <div className="kpis">
            <KpiCard
              label="Revenue"
              value={formatMoney(data.kpis.revenue)}
              hint={`${formatDate(data.period.start)} – ${formatDate(data.period.end)}`}
            />
            <KpiCard label="Items sold" value={formatInteger(data.kpis.items_sold)} />
            <KpiCard
              label="Stock value"
              value={formatMoney(data.kpis.stock_value)}
              hint="Right now"
            />
            <KpiCard
              label="Items in stock"
              value={formatInteger(data.kpis.items_in_stock)}
              hint={`${formatInteger(data.kpis.movements)} movements in period`}
            />
          </div>

          <section className="card">
            <h2>Monthly sales</h2>
            {data.monthly_sales.every((m) => m.revenue === 0) ? (
              <EmptyState>No sales in this period.</EmptyState>
            ) : (
              <div className="chart" aria-label="Monthly sales chart">
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={data.monthly_sales} margin={{ left: 8, right: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="month" tickFormatter={formatMonth} />
                    <YAxis tickFormatter={(v: number) => formatCompactMoney(v)} width={80} />
                    <Tooltip
                      labelFormatter={(label) => formatMonth(String(label))}
                      formatter={(value) => [formatMoney(Number(value)), 'Revenue']}
                    />
                    <Bar dataKey="revenue" fill="var(--color-primary)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>

          <div className="grid-2">
            <section className="card">
              <h2>Most moved products</h2>
              {data.top_products.length === 0 ? (
                <EmptyState>No movements in this period.</EmptyState>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Product</th>
                      <th className="num">Movements</th>
                      <th className="num">In</th>
                      <th className="num">Out</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.top_products.map((p) => (
                      <tr key={p.product_id}>
                        <td>{p.name}</td>
                        <td className="num">{p.movement_count}</td>
                        <td className="num">{formatInteger(p.inbound_quantity)}</td>
                        <td className="num">{formatInteger(p.outbound_quantity)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>

            <section className="card">
              <h2>Stock position</h2>
              {data.stock.length === 0 ? (
                <EmptyState>No products yet.</EmptyState>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Product</th>
                      <th className="num">Qty</th>
                      <th className="num">Value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.stock.map((p) => (
                      <tr key={p.product_id}>
                        <td>{p.name}</td>
                        <td className="num">{formatInteger(p.quantity)}</td>
                        <td className="num">{formatMoney(p.stock_value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          </div>
        </div>
      )}
    </>
  );
}
