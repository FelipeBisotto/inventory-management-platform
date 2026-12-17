import { useState, type FormEvent } from 'react';
import { toApiError } from '@/api/client';
import { movementsApi, productsApi } from '@/api/endpoints';
import type { MovementType } from '@/api/types';
import { Alert, Badge, EmptyState, Field, PageHeader, Pagination, Spinner } from '@/components/ui';
import { formatDateTime, formatInteger, formatMoney } from '@/lib/format';
import { useAsync } from '@/lib/useAsync';
import { fieldErrors, movementFormSchema, type MovementFormValues } from '@/lib/validation';

const PAGE_SIZE = 15;
const emptyForm: MovementFormValues = { product_id: '', type: 'inbound', quantity: '1' };

export default function MovementsPage() {
  const [offset, setOffset] = useState(0);
  const [typeFilter, setTypeFilter] = useState<MovementType | ''>('');
  const movements = useAsync(
    () => movementsApi.list({ limit: PAGE_SIZE, offset, type: typeFilter || undefined }),
    [offset, typeFilter],
  );
  // The form needs every product; the API caps pages at 100, which covers this catalog size.
  const products = useAsync(() => productsApi.list({ limit: 100 }), []);

  const [form, setForm] = useState<MovementFormValues>(emptyForm);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'danger'; message: string } | null>(
    null,
  );
  const [saving, setSaving] = useState(false);

  const selected = products.data?.items.find((p) => String(p.id) === String(form.product_id));

  const update = (field: keyof MovementFormValues) => (value: string) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => ({ ...prev, [field]: '' }));
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const parsed = movementFormSchema.safeParse(form);
    if (!parsed.success) {
      setErrors(fieldErrors(parsed.error));
      return;
    }
    if (selected && parsed.data.type === 'outbound' && parsed.data.quantity > selected.quantity) {
      setErrors({ quantity: `Only ${selected.quantity} unit(s) available` });
      return;
    }
    setSaving(true);
    try {
      const movement = await movementsApi.create(parsed.data);
      const verb = movement.type === 'inbound' ? 'added to' : 'removed from';
      setFeedback({
        tone: 'success',
        message: `${movement.quantity} unit(s) ${verb} “${movement.product_name}”.`,
      });
      setForm({ ...emptyForm, product_id: form.product_id });
      setOffset(0);
      movements.reload();
      products.reload();
    } catch (error) {
      setFeedback({ tone: 'danger', message: toApiError(error).message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Stock movements"
        description="Register inbound (restock) and outbound (sale) movements. Movements are immutable."
      />

      {feedback && (
        <Alert tone={feedback.tone} onClose={() => setFeedback(null)}>
          {feedback.message}
        </Alert>
      )}

      <div className="grid-2">
        <form className="card form" onSubmit={submit} noValidate aria-label="Register movement">
          <h2>Register movement</h2>
          <Field label="Product *" error={errors.product_id}>
            {(props) => (
              <select
                {...props}
                className="input"
                value={form.product_id as string}
                onChange={(e) => update('product_id')(e.target.value)}
              >
                <option value="">Select a product</option>
                {products.data?.items.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.quantity} in stock)
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field label="Type *" error={errors.type}>
            {(props) => (
              <select
                {...props}
                className="input"
                value={form.type}
                onChange={(e) => update('type')(e.target.value)}
              >
                <option value="inbound">Inbound (restock)</option>
                <option value="outbound">Outbound (sale)</option>
              </select>
            )}
          </Field>
          <Field label="Quantity *" error={errors.quantity}>
            {(props) => (
              <input
                {...props}
                className="input"
                inputMode="numeric"
                value={form.quantity as string}
                onChange={(e) => update('quantity')(e.target.value)}
              />
            )}
          </Field>
          {selected && (
            <p className="muted small">
              Unit price {formatMoney(selected.unit_price)} is recorded with the movement.
            </p>
          )}
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Saving…' : 'Register'}
          </button>
        </form>

        <section className="card span-2">
          <div className="toolbar">
            <h2>History</h2>
            <select
              className="input narrow"
              aria-label="Filter by type"
              value={typeFilter}
              onChange={(e) => {
                setTypeFilter(e.target.value as MovementType | '');
                setOffset(0);
              }}
            >
              <option value="">All types</option>
              <option value="inbound">Inbound</option>
              <option value="outbound">Outbound</option>
            </select>
          </div>
          {movements.loading && <Spinner />}
          {movements.error && <Alert tone="danger">{movements.error.message}</Alert>}
          {!movements.loading && movements.data?.items.length === 0 && (
            <EmptyState>No movements yet.</EmptyState>
          )}
          {!movements.loading && movements.data && movements.data.items.length > 0 && (
            <>
              <div className="table-wrapper">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Product</th>
                      <th>Type</th>
                      <th className="num">Qty</th>
                      <th className="num">Value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {movements.data.items.map((m) => (
                      <tr key={m.id}>
                        <td>{formatDateTime(m.occurred_at)}</td>
                        <td>{m.product_name}</td>
                        <td>
                          <Badge tone={m.type === 'inbound' ? 'in' : 'out'}>
                            {m.type === 'inbound' ? 'Inbound' : 'Outbound'}
                          </Badge>
                        </td>
                        <td className="num">{formatInteger(m.quantity)}</td>
                        <td className="num">{formatMoney(m.total_value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination
                total={movements.data.total}
                limit={PAGE_SIZE}
                offset={offset}
                onChange={setOffset}
              />
            </>
          )}
        </section>
      </div>
    </>
  );
}
