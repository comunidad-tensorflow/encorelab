// Cálculo de precios — sistema de pedidos v3 (2014). Montos en CLP enteros.
const IVA = 0.19;
const TIERS = [
  { min: 500000, pct: 0.10 },
  { min: 100000, pct: 0.05 },
];
const WHOLESALE_EXTRA = 0.03;
const MAX_DISCOUNT = 0.15;
const FREE_SHIPPING_MIN = 50000;
const FREE_SHIPPING_MIN_RM = 30000;
const SHIPPING_RM = 4990;
const SHIPPING_OTHER = 7990;
const COUPONS = { BIENVENIDA: 0.10 };

function subtotal(items) {
  return items.reduce((acc, it) => acc + it.price * it.qty, 0);
}

function discountRate(sub, customer, coupon) {
  let rate = 0;
  for (const t of TIERS) {
    if (sub >= t.min) { rate = t.pct; break; }
  }
  if (customer && customer.type === 'mayorista') rate += WHOLESALE_EXTRA;
  if (coupon && COUPONS[coupon] !== undefined) {
    // el cupón solo vale en la primera compra y no se suma: gana el mayor
    if (customer && customer.orders === 0) rate = Math.max(rate, COUPONS[coupon]);
  }
  return Math.min(rate, MAX_DISCOUNT);
}

function shipping(net, region) {
  if (net >= FREE_SHIPPING_MIN) return 0;
  if (region === 'RM' && net >= FREE_SHIPPING_MIN_RM) return 0;
  return region === 'RM' ? SHIPPING_RM : SHIPPING_OTHER;
}

function quote(order) {
  const sub = subtotal(order.items);
  const rate = discountRate(sub, order.customer, order.coupon);
  const discount = Math.round(sub * rate);
  const net = sub - discount;
  const iva = Math.round(net * IVA);
  const ship = shipping(net, order.region);
  return { subtotal: sub, discount_rate: rate, discount, net, iva, shipping: ship, total: net + iva + ship };
}

module.exports = { quote, subtotal, discountRate, shipping, IVA };
