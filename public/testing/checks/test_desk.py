import unittest
from desk import lookup, predict

POLICIES = [
    dict(policyId='IT-01', name='Password reset', conditions='I forgot my password',
         resolution='Verify identity.\n  Send a reset link.', exceptions='Contractors require approval.'),
    dict(policyId='IT-010', name='Account lockout', conditions='Too many failed attempts'),
    dict(policyId='ORD-1', name='Order cancellation', conditions='Cancel a pending order'),
    dict(policyId='ORD-2', name='Order tracking', conditions='Track my order')
]


class DeskTests(unittest.TestCase):
    def test_exact(self):
        for q in ['it-01', ' PASSWORD   reset ', 'I forgot my password']:
            data = lookup(q, POLICIES)
            self.assertEqual(data['status'], 'exact')
            self.assertEqual(data['results'][0]['resolution'], POLICIES[0]['resolution'])
            self.assertEqual(data['results'][0]['exceptions'], POLICIES[0]['exceptions'])

    def test_no_invention(self):
        self.assertEqual(lookup('IT-010', POLICIES)['results'][0]['resolution'], '')
        self.assertNotEqual(lookup('IT-0', POLICIES)['status'], 'exact')
        self.assertEqual(lookup('weather forecast', POLICIES)['status'], 'none')

    def test_duplicate(self):
        self.assertEqual(lookup('IT-01', POLICIES * 2)['status'], 'duplicate')

    def test_corrections(self):
        result = lookup('passwrod reset', POLICIES)
        self.assertEqual(result['status'], 'review')
        self.assertEqual(result['corrections'], {'passwrod':'password'})
        self.assertEqual(result['results'][0]['id'], 'IT-01')

    def test_intent(self):
        self.assertEqual(predict('I want to cancel my order'), 'cancel_order')
        result = lookup('I want to cancel my order', POLICIES)
        self.assertEqual(result['results'][0]['intent'], 'cancel_order')
        self.assertEqual(result['results'][0]['id'], 'ORD-1')
        self.assertEqual(result['status'], 'review')
        self.assertFalse(any(p['intent'] for p in lookup('do not cancel my order', POLICIES)['results']))


if __name__ == '__main__':
    unittest.main()
