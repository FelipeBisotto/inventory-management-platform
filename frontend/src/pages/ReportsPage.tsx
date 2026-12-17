import { useState } from 'react';
import { toApiError } from '@/api/client';
import { reportsApi, type ExportFormat } from '@/api/endpoints';
import { Alert, Badge, EmptyState, PageHeader, Spinner } from '@/components/ui';
import { saveBlob } from '@/lib/download';
import { defaultPeriod, formatDateTime, formatInteger, formatMoney } from '@/lib/format';
import { useAsync } from '@/lib/useAsync';

export default function ReportsPage() {
  const [draft, setDraft] = useState(defaultPeriod);
  const [period, setPeriod] = useState(draft);
  const movements = useAsync(() => reportsApi.movements(period), [period]);
  const [error, setError] = useState<string>();
  const [downloading, setDownloading] = useState<string>();

  const download = async (path: 'stock' | 'movements', format: ExportFormat) => {
    const key = `${path}-${format}`;
    setDownloading(key);
    setError(undefined);
    try {
      const { blob, filename } = await reportsApi.download(
        path,
        format,
        path === 'movements' ? period : {},
      );
      saveBlob(blob, filename);
    } catch (err) {
      setError(toApiError(err).message);
    } finally {
      setDownloading(undefined);
    }
  };

  const button = (path: 'stock' | 'movements', format: ExportFormat) => (
    <button
      type="button"
      className="btn btn-ghost"
      disabled={downloading !== undefined}
      onClick={() => download(path, format)}
    >
      {downloading === `${path}-${format}` ? 'Preparing…' : format.toUpperCase()}
    </button>
  );

  const rows = movements.data ?? [];
  const totals = rows.reduce(
    (acc, m) => {
      if (m.type === 'outbound') {
        acc.revenue += m.total_value;
        acc.sold += m.quantity;
      }
      return acc;
    },
    { revenue: 0, sold: 0 },
  );

  return (
    <>
      <PageHeader
        title="Reports"
        description="Export the stock position or the movement history."
      />
      {error && (
        <Alert tone="danger" onClose={() => setError(undefined)}>
          {error}
        </Alert>
      )}

      <section className="card toolbar">
        <div>
          <h2>Current stock</h2>
          <p className="muted small">Quantity and value of every product right now.</p>
        </div>
        <div className="page-actions">
          {button('stock', 'csv')}
          {button('stock', 'pdf')}
        </div>
      </section>

      <section className="card">
        <form
          className="toolbar"
          onSubmit={(e) => {
            e.preventDefault();
            setPeriod(draft);
          }}
        >
          <h2>Movements</h2>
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
          {button('movements', 'csv')}
        </form>

        {movements.loading && <Spinner />}
        {movements.error && <Alert tone="danger">{movements.error.message}</Alert>}
        {!movements.loading && rows.length === 0 && (
          <EmptyState>No movements in this period.</EmptyState>
        )}
        {!movements.loading && rows.length > 0 && (
          <>
            <p className="muted">
              {formatInteger(rows.length)} movements · {formatInteger(totals.sold)} items sold ·{' '}
              {formatMoney(totals.revenue)} revenue
            </p>
            <div className="table-wrapper tall">
              <table className="table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Product</th>
                    <th>Type</th>
                    <th className="num">Qty</th>
                    <th className="num">Unit price</th>
                    <th className="num">Value</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((m) => (
                    <tr key={m.id}>
                      <td>{formatDateTime(m.occurred_at)}</td>
                      <td>{m.product_name}</td>
                      <td>
                        <Badge tone={m.type === 'inbound' ? 'in' : 'out'}>
                          {m.type === 'inbound' ? 'Inbound' : 'Outbound'}
                        </Badge>
                      </td>
                      <td className="num">{formatInteger(m.quantity)}</td>
                      <td className="num">{formatMoney(m.unit_price)}</td>
                      <td className="num">{formatMoney(m.total_value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </>
  );
}
