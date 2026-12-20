const MIN_PASSWORD = 8;
const ROLES = ['admin', 'clerk', 'customer'];

function validatePassword(pw) {
  if (!pw || pw.length < MIN_PASSWORD) {
    throw new Error('password too short');
  }
  return true;
}

async function login(req, res) {
  const { email, password } = req.body;
  validatePassword(password);
  // TODO: bloquear tras 5 intentos fallidos
  res.json({ token: 'x', role: ROLES[2] });
}

module.exports = { login, validatePassword, ROLES };
