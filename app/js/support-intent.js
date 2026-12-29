/* Local TF-IDF + linear intent classifier. Feature extraction mirrors ml/train_intent.py. */
const SupportIntent = (function () {
  'use strict';
  const model = typeof module !== 'undefined' ? require('./intent-weights.js')
    : typeof IntentWeights !== 'undefined' ? IntentWeights : null;

  function predict(text) {
    if (!model || typeof text !== 'string') return null;
    const words = text.slice(0, 4096).toLowerCase().replace(/\{\{.*?\}\}/g, ' ').match(/[a-z]+/g) || [];
    const counts = new Map();
    function add(term) {
      if (Object.hasOwn(model.features, term)) counts.set(term, (counts.get(term) || 0) + 1);
    }
    words.forEach((word, i) => {
      add(word);
      if (i) add(words[i - 1] + ' ' + word);
      const padded = '^' + word + '$';
      for (let j = 0; j + 2 < padded.length; j++) add('#' + padded.slice(j, j + 3));
    });
    let norm = 0;
    const scores = model.bias.map(() => 0);
    for (const [term, count] of counts) {
      const row = model.features[term];
      const value = row[0] * (1 + Math.log(count));
      norm += value * value;
      for (let i = 0; i < scores.length; i++) scores[i] += value * row[i + 1];
    }
    if (!norm) return null;
    const ranked = scores.map((s, i) => ({ label: model.labels[i], score: s / Math.sqrt(norm) + model.bias[i] }))
      .sort((a, b) => b.score - a.score);
    return { ...ranked[0], margin: ranked[0].score - ranked[1].score, algorithm: model.algorithm };
  }

  // Only use clear intents with an identifiable subject in both ticket and policy.
  // The SVM score is a decision value, never a probability of policy eligibility.
  const anchors = {
    recover_password: /\b(?:passwords?|passcodes?|credentials?)\b/,
    cancel_order: /\b(?:orders?|purchases?|bookings?)\b/,
    change_order: /\b(?:orders?|purchases?|bookings?)\b/,
    track_order: /\b(?:orders?|parcels?|shipments?|packages?)\b/,
    check_cancellation_fee: /\b(?:cancel\w*|termination)\b/,
    payment_issue: /\b(?:payments?|paid|pay|charged|debit\w*|transaction\w*)\b/,
    get_refund: /\b(?:refund\w*|money back|reimburse\w*)\b/,
    check_refund_policy: /\brefund\w*\b/,
    track_refund: /\brefund\w*\b/,
    get_invoice: /\b(?:invoices?|receipts?)\b/,
    check_invoice: /\b(?:invoices?|receipts?)\b/,
    change_shipping_address: /\baddress\w*\b/,
    delete_account: /\b(?:accounts?|profiles?)\b/,
    create_account: /\b(?:accounts?|profiles?)\b/
  };
  const actions = {
    recover_password: /\b(?:reset|recover|forgot|lost|restor)\w*\b/,
    cancel_order: /\bcancel\w*\b/,
    change_order: /\b(?:edit|chang|modif|amend)\w*\b/,
    track_order: /\b(?:track\w*|status|location)\b/,
    check_cancellation_fee: /\b(?:fees?|charges?|costs?)\b/,
    payment_issue: /\b(?:fail\w*|duplicate|declin\w*|errors?|issues?|double|pending)\b/,
    get_refund: /\b(?:request\w*|claim\w*|process\w*|eligib\w*)\b/,
    check_refund_policy: /\b(?:polic\w*|terms|eligib\w*)\b/,
    track_refund: /\b(?:track\w*|status|pending|timeline)\b/,
    get_invoice: /\b(?:get|download|request|obtain|send|copy)\w*\b/,
    check_invoice: /\b(?:view|check|review|verify)\w*\b/,
    change_shipping_address: /\b(?:update|edit|chang|modif)\w*\b/,
    delete_account: /\b(?:delet|clos|remov|deactivat)\w*\b/,
    create_account: /\b(?:creat|regist|open|sign up)\w*\b/
  };

  function forRanking(text) {
    const result = predict(text);
    if (!result || result.score < 0 || result.margin < 0.5 ||
        !anchors[result.label]?.test(text) || /\b(?:not|never|no|without)\b/.test(text)) return null;
    // For easily confused actions require explicit wording too.
    if (/^(?:check_invoice|get_invoice|delete_account|create_account|change_order|cancel_order)$/.test(result.label)
        && !actions[result.label].test(text)) return null;
    return result;
  }

  function supports(intent, policyText) {
    return !!intent && anchors[intent.label].test(policyText) && actions[intent.label].test(policyText);
  }

  return { predict, forRanking, supports };
})();
if (typeof module !== 'undefined') module.exports = SupportIntent;
