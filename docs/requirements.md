# Requirements and business rules

This document is the specification of FbbStock. It was the first step of the project, written
before the first version, and was revised for version 2.0. It drives the code, the tests and the
user interface. Every business rule has an id (`BR-xx`) that
appears in the code comments and in the tests that verify it (see the
[traceability matrix](testing.md#business-rule-traceability)).

## 1. Context

Small and medium businesses need to know, at any moment, how many units of each product they
have, how much money is tied up in stock and how much they sold in a period. The main sources of
error in manual control are:

1. quantities edited by hand without history;
2. revenue recalculated with today's price instead of the price of the sale;
3. two simultaneous sales of the last unit;
4. reports that disagree on which day or month a sale belongs to.

The requirements below address each of these problems explicitly.

## 2. Actors

| Actor | Description |
|---|---|
| Operator | Registers restocks and sales during the day. |
| Manager | Maintains the catalog and prices. |
| Owner | Follows revenue and stock value, exports reports. |
| Order & Checkout | External service that asks for stock on behalf of an order. |

The people use the same application; access control is on the [roadmap](../README.md#roadmap).

## 3. Functional requirements

### Products

| Id | Requirement |
|---|---|
| FR-01 | Create a product with name, description, category, unit price and opening stock. |
| FR-02 | Edit a product's name, description, category and unit price. |
| FR-03 | Delete a product, after explicit confirmation. |
| FR-04 | List products sorted by name, with pagination, search by name and filter by category. |
| FR-05 | Show each product's current stock and stock value (quantity x unit price). |

### Stock movements

| Id | Requirement |
|---|---|
| FR-06 | Register an inbound movement (restock) for a product. |
| FR-07 | Register an outbound movement (sale) for a product. |
| FR-08 | Update the product's stock automatically when a movement is registered. |
| FR-09 | List movements, newest first, filtered by product, type and period, with pagination. |

### Dashboard

| Id | Requirement |
|---|---|
| FR-10 | Show revenue and number of items sold in a period. |
| FR-11 | Show the current total stock value and number of items in stock. |
| FR-12 | Show a monthly sales chart for the period. |
| FR-13 | Show the most moved products in the period. |
| FR-14 | Show the current stock position of every product. |

### Reports

| Id | Requirement |
|---|---|
| FR-15 | Export the current stock as JSON, CSV or PDF. |
| FR-16 | Export the movements of a period as JSON or CSV. |

### Assistant

| Id | Requirement |
|---|---|
| FR-17 | Register inbound and outbound movements from a natural language command. |
| FR-18 | Answer how much was sold in a period described in natural language (`today`, `last week`, `this month`, `last month`, `in April 2025`, `in 2025`, `in the last 30 days`, `on <date>`, `from <date> to <date>`). |
| FR-19 | Explain, with examples, when a command is not understood. |

### Orders

| Id | Requirement |
|---|---|
| FR-20 | Reserve the stock of an order placed in Order & Checkout and answer with the prices and total. |
| FR-21 | Reject an order that cannot be served, with the reason. |
| FR-22 | Give the stock back when an order is cancelled. |

## 4. Business rules

### Products

| Id | Rule | Enforced in |
|---|---|---|
| BR-01 | Name is required: 2 to 100 characters after trimming spaces. | Schema, UI |
| BR-02 | Name is unique, ignoring letter case. | Service + unique index on `lower(name)` |
| BR-03 | Unit price is greater than zero, with at most 2 decimal places. | Schema, UI, check constraint |
| BR-04 | Opening stock is a whole number, zero or more. | Schema, UI, check constraint |
| BR-05 | Category is required (1 to 50 characters). | Schema, UI |
| BR-06 | A product with stock movements cannot be deleted; its history is kept for auditing. | Service + `RESTRICT` foreign key |
| BR-07 | Edits are validated with the same rules as creation. | Schema |
| BR-08 | Deleting requires explicit confirmation (`confirm=true`). | Service, UI dialog |
| BR-09 | After creation, stock only changes through movements: it is not editable directly. | Update schema rejects `quantity` |

### Stock movements

| Id | Rule | Enforced in |
|---|---|---|
| BR-10 | A movement references an existing product. | Service, foreign key |
| BR-11 | Quantity is a whole number greater than zero. | Schema, UI, check constraint |
| BR-12 | Type is `inbound` or `outbound`. | Schema, database enum |
| BR-13 | An outbound movement cannot exceed the available stock, even under concurrent requests. | Service with row lock, check constraint |
| BR-14 | The stock update and the movement are saved in the same transaction. | Service |
| BR-15 | Movements are immutable: they cannot be edited or deleted. | No update or delete endpoints |
| BR-16 | The movement timestamp is set by the server at registration time. | Database default |
| BR-17 | A movement stores the product's unit price at that moment. | Service |

### Dashboard and reports

| Id | Rule | Enforced in |
|---|---|---|
| BR-18 | Without a period, the last 12 months up to today are used. | Period service |
| BR-19 | Periods are inclusive of both days, the start cannot be after the end, and days are computed in the business time zone. | Period service |
| BR-20 | A sale is an outbound movement; revenue is quantity x stored unit price. | Analytics queries |
| BR-21 | Stock value is computed in real time from current quantity x current price. | Analytics queries |
| BR-22 | Most moved products count inbound + outbound movements inside the period. | Analytics queries |
| BR-23 | Monthly sales include every month of the period, with zero when there were no sales. | Dashboard service |

### Assistant

| Id | Rule | Enforced in |
|---|---|---|
| BR-24 | Commands are case and accent insensitive, for both keywords and product names. | Parser, `unaccent` |
| BR-25 | Commands go through the same services as the API, so BR-10 to BR-17 also apply. | Assistant service |

### Orders from the Order & Checkout service

Orders are placed in the Order & Checkout service of
[fbbstock-platform](https://github.com/FelipeBisotto/fbbstock-platform) and reach the inventory as
RabbitMQ events, handled by the inventory worker.

| Id | Rule | Enforced in |
|---|---|---|
| BR-26 | An order is reserved entirely or not at all. A missing product or a line above the available stock rejects the whole order and leaves the stock untouched. | Order reservation service |
| BR-27 | An order is reserved at most once and released at most once, however many times its messages are delivered. | `order_reservations` keyed by order id |
| BR-28 | Cancelling a reserved order returns its stock through inbound movements. | Order reservation service |
| BR-29 | An order cancelled before its reservation arrives is never reserved afterwards. | Order reservation service |

## 5. Non-functional requirements

| Id | Requirement | How it is met |
|---|---|---|
| NFR-01 | Data is stored in a relational database with integrity constraints. | PostgreSQL, constraints and migrations |
| NFR-02 | The schema evolves through versioned, reversible migrations. | Alembic; CI checks that models and migrations match |
| NFR-03 | Money is never stored or computed as floating point. | `NUMERIC(12,2)` and `Decimal` |
| NFR-04 | Errors have a consistent, machine readable format and a human readable message. | Central error handlers |
| NFR-05 | Every request can be traced in the logs. | JSON logs with request id, OpenTelemetry |
| NFR-06 | The application runs with one command. | Docker Compose |
| NFR-07 | Every change is linted, type checked and tested automatically. | GitHub Actions |
| NFR-08 | Backend test coverage stays at or above 90%. | `--cov-fail-under=90` in CI |
| NFR-09 | The UI works on mobile screens and is usable with a keyboard and screen reader. | Responsive layout, labeled fields, dialogs with focus and Escape |
| NFR-10 | List endpoints are paginated with a maximum page size. | `limit` capped at 100 |
