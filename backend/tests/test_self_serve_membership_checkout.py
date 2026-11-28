# Self-serve coaching membership checkout (portal plan picker) + admin mark-paid activation + coach paylink regression
import os
import uuid
from datetime import datetime, timedelta

import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"

ADMIN = ('admin@ghp-health.com', 'GHP-Health26')
COACH = ('coachghp@gmail.com', 'CoachGHP26')
STATE = {}


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={'email': email, 'password': pw})
    assert r.status_code == 200, r.text
    return {'Authorization': f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope='module')
def admin_h():
    return _login(*ADMIN)


@pytest.fixture(scope='module')
def coach_h():
    return _login(*COACH)


@pytest.fixture(scope='module')
def cust():
    email = f"test_selfserve_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={'email': email, 'password': 'TestPass123!',
                                                     'first_name': 'TEST_Self', 'last_name': 'Serve'})
    assert r.status_code == 200, r.text
    STATE['email'] = email
    return {'Authorization': f"Bearer {r.json()['access_token']}"}


class TestSelfServeCheckout:
    def test_no_auth_401(self):
        r = requests.post(f"{API}/coaching/my/membership-checkout", json={'tier': 'silver'})
        assert r.status_code == 401

    def test_invalid_tier_400(self, cust):
        r = requests.post(f"{API}/coaching/my/membership-checkout", json={'tier': 'platinum'}, headers=cust)
        assert r.status_code == 400

    def test_membership_before_purchase(self, cust):
        r = requests.get(f"{API}/coaching/my/membership", headers=cust)
        assert r.status_code == 200
        assert r.json()['client_id'] is None and r.json()['active'] is False

    def test_first_checkout_creates_client(self, cust):
        r = requests.post(f"{API}/coaching/my/membership-checkout", json={'tier': 'silver'}, headers=cust)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d['new_client'] is True
        assert d['payment_link'] == f"/paylink/{d['order_id']}"
        assert d['amount'] == 89.0 and d['tier'] == 'silver'
        STATE['order1'] = d['order_id']

    def test_membership_pending(self, cust):
        d = requests.get(f"{API}/coaching/my/membership", headers=cust).json()
        assert d['client_id']
        assert d['active'] is False
        assert d['pending_order']['id'] == STATE['order1']
        assert d['pending_order']['tier'] == 'silver'
        STATE['client_id'] = d['client_id']

    def test_paylink_public_view(self):
        r = requests.get(f"{API}/orders/pay/{STATE['order1']}")
        print(r.status_code, r.text[:300])
        assert r.status_code == 200
        j = r.json()
        assert j['total'] == 89.0
        assert 'Silver coaching' in j['items'][0]['name'] and 'first month' in j['items'][0]['name']

    def test_second_checkout_replaces_pending(self, cust, admin_h):
        r = requests.post(f"{API}/coaching/my/membership-checkout", json={'tier': 'gold'}, headers=cust)
        assert r.status_code == 200
        d = r.json()
        assert d['new_client'] is False and d['amount'] == 149.0
        STATE['order2'] = d['order_id']
        orders = requests.get(f"{API}/orders/all", params={'q': STATE['email']}, headers=admin_h).json()
        ids = [o['id'] for o in orders]
        assert STATE['order2'] in ids
        assert STATE['order1'] not in ids
        pend = [o for o in orders if o['payment_status'] != 'paid']
        assert len(pend) == 1
        m = requests.get(f"{API}/coaching/my/membership", headers=cust).json()
        assert m['pending_order']['id'] == STATE['order2'] and m['pending_order']['tier'] == 'gold'

    def test_coach_sees_new_client(self, coach_h):
        r = requests.get(f"{API}/coaching/coach/clients", headers=coach_h)
        assert r.status_code == 200
        assert STATE['client_id'] in [c['id'] for c in r.json()]

    def test_admin_mark_paid_activates(self, cust, admin_h):
        r = requests.patch(f"{API}/orders/{STATE['order2']}", json={'payment_status': 'paid'}, headers=admin_h)
        assert r.status_code == 200, r.text
        assert r.json()['payment_status'] == 'paid'
        m = requests.get(f"{API}/coaching/my/membership", headers=cust).json()
        assert m['active'] is True
        assert m['tier'] == 'gold'
        assert m['pending_order'] is None
        pu = datetime.fromisoformat(m['paid_until'].replace('Z', ''))
        assert abs((pu - (datetime.utcnow() + timedelta(days=30))).total_seconds()) < 3600
        assert 'checkin' in m['modules'] or len(m['modules']) > 0

    def test_renewal_after_active_labels_renewal(self, cust):
        r = requests.post(f"{API}/coaching/my/membership-checkout", json={'tier': 'bronze'}, headers=cust)
        assert r.status_code == 200
        STATE['order3'] = r.json()['order_id']
        j = requests.get(f"{API}/orders/pay/{STATE['order3']}").json()
        assert 'renewal' in j['items'][0]['name']
        m = requests.get(f"{API}/coaching/my/membership", headers=cust).json()
        assert m['active'] is True and m['tier'] == 'gold'  # tier unchanged until paid

    def test_coach_paylink_regression(self, coach_h):
        r = requests.post(f"{API}/coaching/coach/clients/{STATE['client_id']}/membership-paylink",
                          json={'tier': 'bronze', 'send_email': False}, headers=coach_h)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d['payment_link'] == f"/paylink/{d['order_id']}" and d['amount'] == 49.0
        STATE['order4'] = d['order_id']

    def test_cleanup(self, admin_h, coach_h):
        for k in ('order2', 'order3', 'order4'):
            if STATE.get(k):
                requests.delete(f"{API}/orders/{STATE[k]}", headers=admin_h)
        if STATE.get('client_id'):
            requests.delete(f"{API}/coaching/coach/clients/{STATE['client_id']}", headers=coach_h)
