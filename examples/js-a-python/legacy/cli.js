#!/usr/bin/env node
// Punto de entrada: recibe una petición JSON por stdin y responde JSON por stdout.
const { quote } = require('./src/pricing/pricing');
const { place, transition } = require('./src/orders/orders');
const { validRut } = require('./src/customers/rut');

function handle(req) {
  switch (req.op) {
    case 'quote': return quote(req.order);
    case 'place': return place(req.order);
    case 'transition': return transition(req.from, req.to);
    case 'validate_rut': return { valid: validRut(req.rut) };
    default: return { ok: false, error: `unknown op ${req.op}` };
  }
}

let data = '';
process.stdin.on('data', (c) => { data += c; });
process.stdin.on('end', () => {
  process.stdout.write(JSON.stringify(handle(JSON.parse(data))));
});
