const { Router } = require('express');
const { charge } = require('../payments/gateway');
const STATUS = ['draft', 'placed', 'paid', 'shipped', 'cancelled'];
const router = Router();

router.post('/', async (req, res) => {
  const order = req.body;
  if (order.total <= 0) return res.status(400).send('total must be positive');
  if (order.total > 10000 && !req.user?.isAdmin) return res.status(403).send('approval required');
  order.status = 'placed';
  await charge(order);
  order.status = 'paid';
  res.json(order);
});

module.exports = router;
