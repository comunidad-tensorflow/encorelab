// Validación de RUT chileno (dígito verificador módulo 11).
function cleanRut(rut) {
  return String(rut || '').replace(/[.\-\s]/g, '').toUpperCase();
}

function validRut(rut) {
  const r = cleanRut(rut);
  if (!/^\d{7,8}[0-9K]$/.test(r)) return false;
  const body = r.slice(0, -1);
  const dv = r.slice(-1);
  let sum = 0;
  let mul = 2;
  for (let i = body.length - 1; i >= 0; i--) {
    sum += Number(body[i]) * mul;
    mul = mul === 7 ? 2 : mul + 1;
  }
  const res = 11 - (sum % 11);
  const expected = res === 11 ? '0' : res === 10 ? 'K' : String(res);
  return dv === expected;
}

module.exports = { validRut, cleanRut };
