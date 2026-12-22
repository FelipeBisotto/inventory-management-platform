# Use cases

Each use case lists the main flow and the alternative flows that the tests cover. Rule ids refer
to [requirements.md](requirements.md).

## UC-01 Create a product

**Actor:** Manager · **Requirements:** FR-01, BR-01 to BR-05

1. The manager opens **Products** and selects **New product**.
2. Fills in name, description, category, unit price and opening stock.
3. Saves. The product appears in the list with its stock value.

**Alternative flows**

- A required field is empty or invalid: the form shows the error next to the field and nothing is
  sent (the API validates again and answers `422` if called directly).
- The name already exists, in any letter case: the API answers `409` and the form shows the message.

## UC-02 Edit a product

**Actor:** Manager · **Requirements:** FR-02, BR-07, BR-09

1. The manager selects **Edit** on a product.
2. Changes name, description, category or price. The stock field is read only.
3. Saves.

**Alternative flows**

- Renaming to another product's name answers `409`.
- Sending `quantity` to the API answers `422`: stock only changes through movements.

## UC-03 Delete a product

**Actor:** Manager · **Requirements:** FR-03, BR-06, BR-08

1. The manager selects **Delete**; a dialog asks for confirmation.
2. The manager confirms and the product is removed.

**Alternative flows**

- The product has movements: the API answers `409` and the product is kept.
- The API is called without `confirm=true`: `422`.

## UC-04 Register a restock or a sale

**Actor:** Operator · **Requirements:** FR-06 to FR-08, BR-10 to BR-17

1. The operator opens **Stock movements**, selects the product, the type and the quantity.
2. Registers. The stock is updated, and the movement appears at the top of the history with the
   unit price and total value.

**Alternative flows**

- Outbound larger than the stock: the form warns before sending; if two operators sell at the
  same time, the API serializes the requests and rejects the one that would make the stock
  negative (`422 insufficient_stock`).
- Quantity zero, negative or fractional: `422`.

## UC-05 Follow sales on the dashboard

**Actor:** Owner · **Requirements:** FR-10 to FR-14, BR-18 to BR-23

1. The owner opens **Dashboard**; the last 12 months are shown.
2. Optionally changes the period and applies it.
3. Reads revenue, items sold, stock value, the monthly chart, the most moved products and the
   current stock.

**Alternative flows**

- Start after end: the date inputs prevent it and the API answers `422`.

## UC-06 Export reports

**Actor:** Owner · **Requirements:** FR-15, FR-16

1. The owner opens **Reports**.
2. Downloads the current stock as CSV or PDF, or picks a period and downloads its movements as CSV.

## UC-07 Use the assistant

**Actor:** Operator, Owner · **Requirements:** FR-17 to FR-19, BR-24, BR-25

1. The user types a command such as `sell 2 notebook pro 14` or `sales last month`.
2. The assistant registers the movement and answers with the new stock, or answers with revenue
   and items sold in the period.

**Alternative flows**

- Unknown product: `404` with the product name.
- Not enough stock: same `422 insufficient_stock` as the API.
- Command not understood: `422` with example commands.

## UC-08 Reserve stock for an order

**Actor:** Order & Checkout · **Requirements:** FR-20 to FR-22, BR-26 to BR-29

1. Order & Checkout publishes `order.placed` with the products and quantities.
2. The inventory worker registers one outbound movement per product, all in one transaction.
3. It answers `stock.reserved` with the price of each line and the total.

**Alternative flows**

- A product does not exist or has too little stock: nothing is reserved and the answer is
  `stock.rejected` with the reason.
- The order is cancelled: the stock returns through inbound movements and the answer is
  `stock.released`.
- The cancellation arrives before the order: the order is never reserved afterwards.
- A message is delivered twice: the stored answer is sent again and the stock does not change.
