const express = require('express');
const { login } = require('./auth/auth.service');
const orders = require('./orders/orders.controller');
const app = express();
app.post('/login', login);
app.use('/orders', orders);
app.listen(3000);
