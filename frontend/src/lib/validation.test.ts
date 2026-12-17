import { fieldErrors, movementFormSchema, productFormSchema } from './validation';

const valid = {
  name: 'Notebook',
  description: '',
  category: 'Electronics',
  unit_price: '10,5',
  quantity: '0',
};

describe('productFormSchema', () => {
  it('accepts a valid product and normalizes values', () => {
    const result = productFormSchema.parse({ ...valid, name: '  Notebook ' });
    expect(result).toEqual({
      name: 'Notebook',
      description: null,
      category: 'Electronics',
      unit_price: 10.5,
      quantity: 0,
    });
  });

  it.each([
    ['name', ' ', 'at least 2'],
    ['category', '', 'Category is required'],
    ['unit_price', '0', 'greater than zero'],
    ['unit_price', 'abc', 'must be a number'],
    ['unit_price', '1.999', 'at most 2 decimal'],
    ['quantity', '-1', 'zero or more'],
    ['quantity', '1.5', 'whole number'],
  ])('rejects invalid %s = %j', (field, value, message) => {
    const result = productFormSchema.safeParse({ ...valid, [field]: value });
    expect(result.success).toBe(false);
    if (!result.success) expect(fieldErrors(result.error)[field]).toContain(message);
  });
});

describe('movementFormSchema', () => {
  it('coerces form strings to numbers', () => {
    expect(movementFormSchema.parse({ product_id: '3', type: 'outbound', quantity: '2' })).toEqual({
      product_id: 3,
      type: 'outbound',
      quantity: 2,
    });
  });

  it('requires a product and a positive whole quantity', () => {
    const result = movementFormSchema.safeParse({ product_id: '', type: 'inbound', quantity: '0' });
    expect(result.success).toBe(false);
    if (!result.success) {
      const errors = fieldErrors(result.error);
      expect(errors.product_id).toBe('Select a product');
      expect(errors.quantity).toBe('Quantity must be greater than zero');
    }
  });
});
