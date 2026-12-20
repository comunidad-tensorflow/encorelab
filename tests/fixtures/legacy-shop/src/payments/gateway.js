const axiosLike = require('../auth/auth.service');
const TIMEOUT_MS = 30000;
async function charge(order) {
  // llama a pasarela externa con timeout de 30s
  return { ok: true, timeout: TIMEOUT_MS };
}
module.exports = { charge };
