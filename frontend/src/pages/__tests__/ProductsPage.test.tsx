import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError } from '@/api/client';
import { productsApi } from '@/api/endpoints';
import ProductsPage from '@/pages/ProductsPage';
import { page, product } from '@/test/factories';

vi.mock('@/api/endpoints', () => ({
  productsApi: { list: vi.fn(), create: vi.fn(), update: vi.fn(), remove: vi.fn() },
}));

const api = vi.mocked(productsApi);

beforeEach(() => {
  vi.resetAllMocks();
  api.list.mockResolvedValue(
    page([
      product(),
      product({ id: 2, name: 'Mouse', quantity: 3, stock_value: 300, unit_price: 100 }),
    ]),
  );
});

describe('ProductsPage', () => {
  it('lists products with value and a low stock badge', async () => {
    render(<ProductsPage />);

    const row = (await screen.findByText('Mouse')).closest('tr')!;
    expect(within(row).getByText('Low')).toBeInTheDocument();
    expect(within(row).getByText('R$300.00')).toBeInTheDocument();
  });

  it('validates the form before calling the API', async () => {
    const user = userEvent.setup();
    render(<ProductsPage />);

    await user.click(screen.getByRole('button', { name: 'New product' }));
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByText('Name must have at least 2 characters')).toBeInTheDocument();
    expect(screen.getByText('Unit price is required')).toBeInTheDocument();
    expect(api.create).not.toHaveBeenCalled();
  });

  it('creates a product and shows the backend error when it fails', async () => {
    const user = userEvent.setup();
    api.create.mockRejectedValueOnce(
      new ApiError("A product named 'Desk' already exists.", 409, 'conflict'),
    );
    render(<ProductsPage />);

    await user.click(screen.getByRole('button', { name: 'New product' }));
    await user.type(screen.getByLabelText('Name *'), 'Desk');
    await user.type(screen.getByLabelText('Category *'), 'Furniture');
    await user.type(screen.getByLabelText('Unit price *'), '999.90');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('already exists');
    expect(api.create).toHaveBeenCalledWith({
      name: 'Desk',
      description: null,
      category: 'Furniture',
      unit_price: 999.9,
      quantity: 0,
    });
  });

  it('does not send stock quantity when editing', async () => {
    const user = userEvent.setup();
    api.update.mockResolvedValue(product({ unit_price: 5000 }));
    render(<ProductsPage />);

    const row = (await screen.findByText('Notebook')).closest('tr')!;
    await user.click(within(row).getByRole('button', { name: 'Edit' }));
    expect(screen.getByLabelText(/Stock/)).toBeDisabled();
    await user.clear(screen.getByLabelText('Unit price *'));
    await user.type(screen.getByLabelText('Unit price *'), '5000');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    await waitFor(() =>
      expect(api.update).toHaveBeenCalledWith(1, {
        name: 'Notebook',
        description: null,
        category: 'Electronics',
        unit_price: 5000,
      }),
    );
  });

  it('asks for confirmation before deleting', async () => {
    const user = userEvent.setup();
    api.remove.mockResolvedValue();
    render(<ProductsPage />);

    const row = (await screen.findByText('Mouse')).closest('tr')!;
    await user.click(within(row).getByRole('button', { name: 'Delete' }));
    const dialog = screen.getByRole('dialog');
    expect(dialog).toHaveTextContent('cannot be undone');
    await user.click(within(dialog).getByRole('button', { name: 'Delete' }));

    expect(api.remove).toHaveBeenCalledWith(2);
  });
});
