const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
global.TfIdfEngine = require('../app/js/tfidf');
const engine = require('../app/js/engine');
const intent = require('../app/js/support-intent');
const names = ['Order tracking', 'Order cancellation', 'Order changes', 'Refund request',
  'Refund status', 'Invoice download', 'Invoice review', 'Account creation', 'Account deletion', 'Password reset'];
const policies = names.map(name => ({ name }));
const examples = [
  ['I want to cancel my order', 'Order cancellation'],
  ['I want to change my order', 'Order changes'],
  ['How can I track my order?', 'Order tracking'],
  ['I want a refund', 'Refund request'],
  ['Where can I track my refund?', 'Refund status'],
  ['I want to download my invoice', 'Invoice download'],
  ['I want to delete my account', 'Account deletion'],
  ['I forgot my password', 'Password reset'],
  ['My printer is broken', undefined]
];
for (const useIntent of [false, true]) {
  let correct = 0;
  for (const [title, expected] of examples) {
    const result = engine.matchTicket({ title }, policies, { useIntent });
    if (result.topMatch?.name === expected) correct++;
    if (useIntent) assert.equal(result.topMatch?.name, expected, title);
  }
  console.log({ useIntent, correct, cases: examples.length });
}
assert.equal(intent.predict(''), null);
assert.equal(intent.forRanking('do not cancel my order'), null);
assert.equal(intent.forRanking('i need a copy of my invoice'), null);
assert.equal(engine.matchTicket({title: 'compass'}, [{keywords: ['pass']}]).matched, false);
assert.equal(engine.detectDirectiveConflict('ineligible', 'not eligible'), false);
assert.equal(engine.detectDirectiveConflict('eligible', 'ineligible'), true);
assert.equal(engine.matchTicket({title: 'I want to cancel my order'}, [{name:'VPN'}]).matched, false);
const duplicate = engine.matchTicket({title:'printer'}, [null, {id:'A',name:'VPN'}, {id:'A',name:'printer installation'}]);
assert.equal(duplicate.topMatch.name, 'printer installation');
const browser = vm.createContext({});
for (const script of ['tfidf', 'intent-weights', 'support-intent', 'engine']) {
  vm.runInContext(fs.readFileSync(require.resolve('../app/js/' + script), 'utf8'), browser);
}
browser.policies = policies;
const result = vm.runInContext("PolicyEngine.matchTicket({title:'I want to cancel my order'},policies)", browser);
assert.equal(result.supportIntent.label, 'cancel_order');
assert.equal(result.topMatch.name, 'Order cancellation');
console.log('Support intent and browser parity checks passed');
