// Types mirror the API schemas (see the OpenAPI docs at /docs on the backend).

export type MovementType = 'inbound' | 'outbound';

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Product {
  id: number;
  name: string;
  description: string | null;
  category: string;
  unit_price: number;
  quantity: number;
  stock_value: number;
  created_at: string;
  updated_at: string;
}

export interface ProductInput {
  name: string;
  description?: string | null;
  category: string;
  unit_price: number;
  quantity?: number; // opening stock, only accepted on creation
}

export interface StockMovement {
  id: number;
  product_id: number;
  product_name: string;
  type: MovementType;
  quantity: number;
  unit_price: number;
  total_value: number;
  occurred_at: string;
}

export interface StockMovementInput {
  product_id: number;
  type: MovementType;
  quantity: number;
}

export interface Period {
  start: string;
  end: string;
}

export interface StockPosition {
  product_id: number;
  name: string;
  category: string;
  quantity: number;
  unit_price: number;
  stock_value: number;
}

export interface Dashboard {
  period: Period;
  currency: string;
  kpis: {
    stock_value: number;
    items_in_stock: number;
    revenue: number;
    items_sold: number;
    movements: number;
  };
  monthly_sales: { month: string; revenue: number; items_sold: number }[];
  top_products: {
    product_id: number;
    name: string;
    movement_count: number;
    inbound_quantity: number;
    outbound_quantity: number;
  }[];
  stock: StockPosition[];
}

export interface AssistantResponse {
  action: 'register_movement' | 'sales_query';
  message: string;
  movement_id?: number;
  product_name?: string;
  movement_type?: MovementType;
  quantity?: number;
  stock_after?: number;
  start?: string;
  end?: string;
  revenue?: number;
  items_sold?: number;
}
