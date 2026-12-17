import { http } from './client';
import type {
  AssistantResponse,
  Dashboard,
  MovementType,
  Page,
  Product,
  ProductInput,
  StockMovement,
  StockMovementInput,
  StockPosition,
} from './types';

export interface PageParams {
  limit?: number;
  offset?: number;
}

export interface PeriodParams {
  start?: string;
  end?: string;
}

export const productsApi = {
  list: async (params: PageParams & { search?: string; category?: string } = {}) =>
    (await http.get<Page<Product>>('/products', { params })).data,
  create: async (input: ProductInput) => (await http.post<Product>('/products', input)).data,
  update: async (id: number, input: Omit<ProductInput, 'quantity'>) =>
    (await http.patch<Product>(`/products/${id}`, input)).data,
  remove: async (id: number) => {
    await http.delete(`/products/${id}`, { params: { confirm: true } });
  },
};

export const movementsApi = {
  list: async (
    params: PageParams & PeriodParams & { product_id?: number; type?: MovementType } = {},
  ) => (await http.get<Page<StockMovement>>('/stock-movements', { params })).data,
  create: async (input: StockMovementInput) =>
    (await http.post<StockMovement>('/stock-movements', input)).data,
};

export const dashboardApi = {
  get: async (params: PeriodParams = {}) =>
    (await http.get<Dashboard>('/dashboard', { params })).data,
};

export type ExportFormat = 'csv' | 'pdf';

export const reportsApi = {
  stock: async () => (await http.get<StockPosition[]>('/reports/stock')).data,
  movements: async (params: PeriodParams) =>
    (await http.get<StockMovement[]>('/reports/movements', { params })).data,
  download: async (
    path: 'stock' | 'movements',
    format: ExportFormat,
    params: PeriodParams = {},
  ) => {
    const response = await http.get<Blob>(`/reports/${path}`, {
      params: { ...params, format },
      responseType: 'blob',
    });
    const disposition = String(response.headers['content-disposition'] ?? '');
    const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? `${path}.${format}`;
    return { blob: response.data, filename };
  },
};

export const assistantApi = {
  run: async (command: string) =>
    (await http.post<AssistantResponse>('/assistant/commands', { command })).data,
};
