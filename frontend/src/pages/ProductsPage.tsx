import { useState, type FormEvent } from 'react';
import { toApiError } from '@/api/client';
import { productsApi } from '@/api/endpoints';
import type { Product } from '@/api/types';
import {
  Alert,
  Badge,
  EmptyState,
  Field,
  Modal,
  PageHeader,
  Pagination,
  Spinner,
} from '@/components/ui';
import { formatInteger, formatMoney } from '@/lib/format';
import { useAsync } from '@/lib/useAsync';
import { fieldErrors, productFormSchema, type ProductFormValues } from '@/lib/validation';

const PAGE_SIZE = 10;
const LOW_STOCK = 5;
const emptyForm: ProductFormValues = {
  name: '',
  description: '',
  category: '',
  unit_price: '',
  quantity: '0',
};

type Feedback = { tone: 'success' | 'danger'; message: string } | null;

export default function ProductsPage() {
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const products = useAsync(
    () => productsApi.list({ search: search || undefined, limit: PAGE_SIZE, offset }),
    [search, offset],
  );

  const [feedback, setFeedback] = useState<Feedback>(null);
  const [editing, setEditing] = useState<Product | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Product | null>(null);
  const [form, setForm] = useState<ProductFormValues>(emptyForm);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  const openCreate = () => {
    setForm(emptyForm);
    setErrors({});
    setEditing('new');
  };

  const openEdit = (product: Product) => {
    setForm({
      name: product.name,
      description: product.description ?? '',
      category: product.category,
      unit_price: String(product.unit_price),
      quantity: String(product.quantity),
    });
    setErrors({});
    setEditing(product);
  };

  const closeForm = () => setEditing(null);

  const update = (field: keyof ProductFormValues) => (value: string) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => ({ ...prev, [field]: '' }));
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const parsed = productFormSchema.safeParse(form);
    if (!parsed.success) {
      setErrors(fieldErrors(parsed.error));
      return;
    }
    setSaving(true);
    try {
      if (editing === 'new') {
        const created = await productsApi.create(parsed.data);
        setFeedback({ tone: 'success', message: `“${created.name}” was created.` });
      } else if (editing) {
        // Stock is not editable here: it only changes through movements.
        const { name, description, category, unit_price } = parsed.data;
        const updated = await productsApi.update(editing.id, {
          name,
          description,
          category,
          unit_price,
        });
        setFeedback({ tone: 'success', message: `“${updated.name}” was updated.` });
      }
      closeForm();
      products.reload();
    } catch (error) {
      setErrors({ form: toApiError(error).message });
    } finally {
      setSaving(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    setSaving(true);
    try {
      await productsApi.remove(deleting.id);
      setFeedback({ tone: 'success', message: `“${deleting.name}” was deleted.` });
      products.reload();
    } catch (error) {
      setFeedback({ tone: 'danger', message: toApiError(error).message });
    } finally {
      setSaving(false);
      setDeleting(null);
    }
  };

  const isNew = editing === 'new';

  return (
    <>
      <PageHeader
        title="Products"
        description="Catalog with prices and current stock. Stock changes through movements."
        actions={
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            New product
          </button>
        }
      />

      {feedback && (
        <Alert tone={feedback.tone} onClose={() => setFeedback(null)}>
          {feedback.message}
        </Alert>
      )}

      <section className="card">
        <div className="toolbar">
          <input
            type="search"
            className="input"
            placeholder="Search by name"
            aria-label="Search products by name"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setOffset(0);
            }}
          />
        </div>

        {products.loading && <Spinner />}
        {products.error && <Alert tone="danger">{products.error.message}</Alert>}
        {!products.loading && products.data && products.data.items.length === 0 && (
          <EmptyState>No products found.</EmptyState>
        )}
        {!products.loading && products.data && products.data.items.length > 0 && (
          <>
            <div className="table-wrapper">
              <table className="table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Category</th>
                    <th className="num">Unit price</th>
                    <th className="num">In stock</th>
                    <th className="num">Stock value</th>
                    <th aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {products.data.items.map((product) => (
                    <tr key={product.id}>
                      <td>
                        <strong>{product.name}</strong>
                        {product.description && (
                          <div className="muted small">{product.description}</div>
                        )}
                      </td>
                      <td>{product.category}</td>
                      <td className="num">{formatMoney(product.unit_price)}</td>
                      <td className="num">
                        {formatInteger(product.quantity)}{' '}
                        {product.quantity <= LOW_STOCK && <Badge tone="warn">Low</Badge>}
                      </td>
                      <td className="num">{formatMoney(product.stock_value)}</td>
                      <td className="actions">
                        <button
                          type="button"
                          className="btn btn-ghost"
                          onClick={() => openEdit(product)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost danger"
                          onClick={() => setDeleting(product)}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              total={products.data.total}
              limit={PAGE_SIZE}
              offset={offset}
              onChange={setOffset}
            />
          </>
        )}
      </section>

      <Modal
        open={editing !== null}
        title={isNew ? 'New product' : 'Edit product'}
        onClose={closeForm}
        footer={
          <>
            <button type="button" className="btn btn-ghost" onClick={closeForm}>
              Cancel
            </button>
            <button type="submit" form="product-form" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving…' : 'Save'}
            </button>
          </>
        }
      >
        <form id="product-form" className="form" onSubmit={submit} noValidate>
          {errors.form && <Alert tone="danger">{errors.form}</Alert>}
          <Field label="Name *" error={errors.name}>
            {(props) => (
              <input
                {...props}
                className="input"
                value={form.name}
                onChange={(e) => update('name')(e.target.value)}
              />
            )}
          </Field>
          <Field label="Description" error={errors.description}>
            {(props) => (
              <textarea
                {...props}
                className="input"
                rows={3}
                value={form.description ?? ''}
                onChange={(e) => update('description')(e.target.value)}
              />
            )}
          </Field>
          <Field label="Category *" error={errors.category}>
            {(props) => (
              <input
                {...props}
                className="input"
                value={form.category}
                onChange={(e) => update('category')(e.target.value)}
              />
            )}
          </Field>
          <div className="form-row">
            <Field label="Unit price *" error={errors.unit_price}>
              {(props) => (
                <input
                  {...props}
                  className="input"
                  inputMode="decimal"
                  value={form.unit_price}
                  onChange={(e) => update('unit_price')(e.target.value)}
                />
              )}
            </Field>
            <Field
              label={isNew ? 'Opening stock' : 'Stock (change it with movements)'}
              error={errors.quantity}
            >
              {(props) => (
                <input
                  {...props}
                  className="input"
                  inputMode="numeric"
                  value={form.quantity}
                  disabled={!isNew}
                  onChange={(e) => update('quantity')(e.target.value)}
                />
              )}
            </Field>
          </div>
        </form>
      </Modal>

      <Modal
        open={deleting !== null}
        title="Delete product"
        onClose={() => setDeleting(null)}
        footer={
          <>
            <button type="button" className="btn btn-ghost" onClick={() => setDeleting(null)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={confirmDelete}
              disabled={saving}
            >
              {saving ? 'Deleting…' : 'Delete'}
            </button>
          </>
        }
      >
        <p>
          Delete <strong>{deleting?.name}</strong>? This cannot be undone.
        </p>
        <p className="muted small">
          Products with stock movements are kept for auditing and cannot be deleted.
        </p>
      </Modal>
    </>
  );
}
