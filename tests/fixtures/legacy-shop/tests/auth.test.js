const { validatePassword } = require('../src/auth/auth.service');
test('short password rejected', () => { expect(() => validatePassword('abc')).toThrow(); });
