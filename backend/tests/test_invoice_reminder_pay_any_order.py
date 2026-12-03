# Invoice reminder email (unpaid card-pay mode) + public /orders/pay/{id} for any order
import os
import subprocess
import time
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
ADMIN = {'email': 'admin@ghp-health.com', 'password': 'GHP-Health26'}
WEB_PENDING_ORDER = '0aeb69a7-0a2b-4cfd-be80-e890b886db09'   # GHP-041, web checkout, owner email
PAYLINK_ORDER = '0c4f11cb-6231-4215-91b7-b6613006fa7f'       # GHP-067, paylink, example.com
PAID_ORDER = 'e79de5fe-da09-4d4b-8e4c-8be2606eea17'          # GHP-043, paid, owner email


@pytest.fixture(scope='module')
def admin():
    s = requests.Session()
    r = s.post(f'{BASE_URL}/api/auth/login', json=ADMIN)
    if r.status_code != 200:
        pytest.skip(f'admin login failed {r.status_code}')
    tok = r.json().get('token') or r.json().get('access_token')
    if tok:
        s.headers['Authorization'] = f'Bearer {tok}'
    return s


# Public pay endpoint now serves ANY order
class TestPayPublic:
    def test_web_order_served(self):
        r = requests.get(f'{BASE_URL}/api/orders/pay/{WEB_PENDING_ORDER}')
        assert r.status_code == 200, r.text
        d = r.json()
        assert d['id'] == WEB_PENDING_ORDER
        assert d['order_number'] == 'GHP-041'
        assert d['payment_status'] == 'pending'
        assert d['total'] > 0

    def test_paylink_order_served(self):
        r = requests.get(f'{BASE_URL}/api/orders/pay/{PAYLINK_ORDER}')
        assert r.status_code == 200
        assert r.json()['id'] == PAYLINK_ORDER

    def test_unknown_404(self):
        r = requests.get(f'{BASE_URL}/api/orders/pay/does-not-exist-xyz')
        assert r.status_code == 404

    def test_web_order_address_put_same_values(self):
        """Pay page Continue calls PUT /pay/{id}/address — must work for web orders too."""
        o = requests.get(f'{BASE_URL}/api/orders/pay/{WEB_PENDING_ORDER}').json()
        addr = o['shipping_address']
        body = {k: addr.get(k, '') for k in ['first_name', 'last_name', 'email', 'phone', 'address1', 'address2', 'city', 'postcode', 'country']}
        r = requests.put(f'{BASE_URL}/api/orders/pay/{WEB_PENDING_ORDER}/address', json=body)
        assert r.status_code == 200, f'{r.status_code} {r.text}'


# Resend invoice modes (unpaid / bank_transfer / paid)
class TestResendInvoice:
    def test_unpaid_mode_without_bank(self, admin):
        settings = admin.get(f'{BASE_URL}/api/settings/admin').json()
        original = settings.get('bank_account_number', '')
        try:
            r = admin.put(f'{BASE_URL}/api/settings', json={**{k: v for k, v in settings.items() if k not in ('id', '_id')}, 'bank_account_number': ''})
            assert r.status_code == 200, r.text
            assert admin.get(f'{BASE_URL}/api/settings/admin').json().get('bank_account_number', '') == ''
            r = admin.post(f'{BASE_URL}/api/orders/admin/{WEB_PENDING_ORDER}/resend-invoice', json={})
            assert r.status_code == 200, r.text
            d = r.json()
            assert d['mode'] == 'unpaid'
            assert d['sent_to'] == 'jongent@hotmail.co.uk'
        finally:
            cur = admin.get(f'{BASE_URL}/api/settings/admin').json()
            admin.put(f'{BASE_URL}/api/settings', json={**{k: v for k, v in cur.items() if k not in ('id', '_id')}, 'bank_account_number': original})
            assert admin.get(f'{BASE_URL}/api/settings/admin').json().get('bank_account_number') == original
        time.sleep(1)
        log = subprocess.run(['tail', '-n', '200', '/var/log/supervisor/backend.err.log'], capture_output=True, text=True).stdout
        assert 'invoice re-sent for GHP-041 (unpaid)' in log

    def test_bank_mode_with_bank(self, admin):
        assert admin.get(f'{BASE_URL}/api/settings/admin').json().get('bank_account_number')
        r = admin.post(f'{BASE_URL}/api/orders/admin/{WEB_PENDING_ORDER}/resend-invoice', json={})
        assert r.status_code == 200, r.text
        assert r.json()['mode'] == 'bank_transfer'

    def test_paid_mode(self, admin):
        r = admin.post(f'{BASE_URL}/api/orders/admin/{PAID_ORDER}/resend-invoice', json={})
        assert r.status_code == 200, r.text
        assert r.json()['mode'] == 'paid'

    def test_requires_admin(self):
        r = requests.post(f'{BASE_URL}/api/orders/admin/{WEB_PENDING_ORDER}/resend-invoice', json={})
        assert r.status_code in (401, 403)

    def test_unknown_order_404(self, admin):
        r = admin.post(f'{BASE_URL}/api/orders/admin/nope-xyz/resend-invoice', json={})
        assert r.status_code == 404
