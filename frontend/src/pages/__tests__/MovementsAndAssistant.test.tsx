import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError } from '@/api/client';
import { assistantApi, movementsApi, productsApi } from '@/api/endpoints';
import AssistantPage from '@/pages/AssistantPage';
import MovementsPage from '@/pages/MovementsPage';
import { page, product } from '@/test/factories';

vi.mock('@/api/endpoints', () => ({
  productsApi: { list: vi.fn() },
  movementsApi: { list: vi.fn(), create: vi.fn() },
  assistantApi: { run: vi.fn() },
}));

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(productsApi.list).mockResolvedValue(page([product({ quantity: 2 })]));
  vi.mocked(movementsApi.list).mockResolvedValue(page([]));
});

describe('MovementsPage', () => {
  it('blocks an outbound larger than the stock before calling the API', async () => {
    const user = userEvent.setup();
    render(<MovementsPage />);

    await user.selectOptions(await screen.findByLabelText('Product *'), '1');
    await user.selectOptions(screen.getByLabelText('Type *'), 'outbound');
    await user.clear(screen.getByLabelText('Quantity *'));
    await user.type(screen.getByLabelText('Quantity *'), '5');
    await user.click(screen.getByRole('button', { name: 'Register' }));

    expect(await screen.findByText('Only 2 unit(s) available')).toBeInTheDocument();
    expect(movementsApi.create).not.toHaveBeenCalled();
  });

  it('registers a movement and confirms it', async () => {
    const user = userEvent.setup();
    vi.mocked(movementsApi.create).mockResolvedValue({
      id: 9,
      product_id: 1,
      product_name: 'Notebook',
      type: 'inbound',
      quantity: 3,
      unit_price: 4500,
      total_value: 13500,
      occurred_at: '2025-05-15T12:00:00Z',
    });
    render(<MovementsPage />);

    await user.selectOptions(await screen.findByLabelText('Product *'), '1');
    await user.clear(screen.getByLabelText('Quantity *'));
    await user.type(screen.getByLabelText('Quantity *'), '3');
    await user.click(screen.getByRole('button', { name: 'Register' }));

    expect(await screen.findByText('3 unit(s) added to “Notebook”.')).toBeInTheDocument();
    expect(movementsApi.create).toHaveBeenCalledWith({
      product_id: 1,
      type: 'inbound',
      quantity: 3,
    });
  });
});

describe('AssistantPage', () => {
  it('shows the answer and errors in the conversation', async () => {
    const user = userEvent.setup();
    vi.mocked(assistantApi.run)
      .mockResolvedValueOnce({ action: 'sales_query', message: '7 item(s) sold this month.' })
      .mockRejectedValueOnce(
        new ApiError('Sorry, I did not understand.', 422, 'command_not_understood'),
      );
    render(<AssistantPage />);

    await user.click(screen.getByRole('button', { name: 'sales this month' }));
    expect(await screen.findByText('7 item(s) sold this month.')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Command'), 'hello{Enter}');
    expect(await screen.findByText('Sorry, I did not understand.')).toBeInTheDocument();
    expect(screen.getByText('hello')).toBeInTheDocument();
  });
});
