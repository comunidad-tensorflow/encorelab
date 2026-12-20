// Adaptador de paridad (EncoreLab): no modifica el legado; solo lo invoca.
// stdin: {"items":[{"name","sellIn","quality"}], "days": N} → stdout: {"items":[...], "same_list": bool}
const path = require("path");
const { Shop, Item } = require(path.resolve("src/gilded_rose"));
let raw = "";
process.stdin.on("data", d => (raw += d)).on("end", () => {
  const req = JSON.parse(raw);
  const items = req.items.map(i => new Item(i.name, i.sellIn, i.quality));
  const shop = new Shop(items);
  let ret = items;
  for (let d = 0; d < (req.days ?? 1); d++) ret = shop.updateQuality();
  const out = { items: items.map(i => ({ name: i.name, sellIn: i.sellIn, quality: i.quality })), same_list: ret === items };
  if (req.trace) {
    const it2 = req.items.map(i => new Item(i.name, i.sellIn, i.quality)); const s2 = new Shop(it2); const days = [];
    for (let d = 0; d <= req.trace; d++) { days.push(it2.map(i => [i.name, i.sellIn, i.quality])); s2.updateQuality(); }
    out.trace = days;
  }
  console.log(JSON.stringify(out));
});
