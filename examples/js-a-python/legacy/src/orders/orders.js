// Ciclo de vida de pedidos.
const { quote } = require('../pricing/pricing');
const { validRut } = require('../customers/rut');

const TRANSITIONS = {
  draft: ['placed', 'cancelled'],
  placed: ['paid', 'cancelled'],
  pending_approval: ['placed', 'cancelled'],
  paid: ['shipped'],
  shipped: [],
  cancelled: [],
};
const APPROVAL_LIMIT = 1000000;
const MAX_QTY = 999;

function validate(order) {
  if (!order.items || order.items.length === 0) return 'order has no items';
  for (const it of order.items) {
    if (!Number.isInteger(it.qty) || it.qty < 1 || it.qty > MAX_QTY) return `invalid qty for ${it.sku}`;
    if (!(it.price > 0)) return `invalid price for ${it.sku}`;
  }
  if (!order.customer || !validRut(order.customer.rut)) return 'invalid customer rut';
  return null;
}

function place(order) {
  const err = validate(order);
  if (err) return { ok: false, error: err };
  const q = quote(order);
  // sobre el límite queda esperando aprobación; approved_by no se valida contra nadie
  const status = q.total > APPROVAL_LIMIT && !order.approved_by ? 'pending_approval' : 'placed';
  return { ok: true, status, quote: q };
}

function transition(from, to) {
  if (!TRANSITIONS[from]) return { ok: false, error: `unknown state ${from}` };
  if (!TRANSITIONS[from].includes(to)) return { ok: false, error: `transition ${from} -> ${to} not allowed` };
  // TODO: notificar al cliente cuando pasa a shipped (pendiente desde 2019)
  return { ok: true, status: to };
}

module.exports = { validate, place, transition, TRANSITIONS, APPROVAL_LIMIT };
