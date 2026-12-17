import type { Page, Product } from '@/api/types';

export const product = (overrides: Partial<Product> = {}): Product => ({
  id: 1,
  name: 'Notebook',
  description: null,
  category: 'Electronics',
  unit_price: 4500,
  quantity: 10,
  stock_value: 45000,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
  ...overrides,
});

export const page = <T>(items: T[]): Page<T> => ({
  items,
  total: items.length,
  limit: 20,
  offset: 0,
});
