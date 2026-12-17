import { z } from 'zod';

// Client-side validation mirrors the backend business rules for fast feedback.
// The backend is still the source of truth and validates everything again.

const decimalString = (label: string) =>
  z
    .string()
    .trim()
    .min(1, `${label} is required`)
    .transform((value) => Number(value.replace(',', '.')))
    .refine((value) => Number.isFinite(value), `${label} must be a number`);

export const productFormSchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, 'Name must have at least 2 characters')
    .max(100, 'Name must have at most 100 characters'),
  description: z
    .string()
    .trim()
    .max(1000, 'Description must have at most 1000 characters')
    .transform((value) => value || null),
  category: z
    .string()
    .trim()
    .min(1, 'Category is required')
    .max(50, 'Category must have at most 50 characters'),
  unit_price: z
    .string()
    .trim()
    .min(1, 'Unit price is required')
    // Checked on the text, not on the parsed number, to avoid floating point surprises.
    .refine((value) => !/[.,]\d{3,}$/.test(value), 'Use at most 2 decimal places')
    .pipe(decimalString('Unit price'))
    .refine((value) => value > 0, 'Unit price must be greater than zero'),
  quantity: decimalString('Opening stock').refine(
    (value) => Number.isInteger(value) && value >= 0,
    'Opening stock must be a whole number, zero or more',
  ),
});

export type ProductFormValues = z.input<typeof productFormSchema>;
export type ProductFormOutput = z.output<typeof productFormSchema>;

export const movementFormSchema = z.object({
  product_id: z.coerce.number().int().positive('Select a product'),
  type: z.enum(['inbound', 'outbound'], 'Select a movement type'),
  quantity: z.coerce
    .number('Quantity must be a number')
    .int('Quantity must be a whole number')
    .positive('Quantity must be greater than zero'),
});

export type MovementFormValues = z.input<typeof movementFormSchema>;

/** Maps zod issues to { field: firstMessage }. */
export function fieldErrors(error: z.ZodError): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const issue of error.issues) {
    const field = String(issue.path[0] ?? 'form');
    errors[field] ??= issue.message;
  }
  return errors;
}
