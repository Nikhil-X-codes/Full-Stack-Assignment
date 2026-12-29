// End-to-end check of the running Compose stack, through the public proxy.
//
//   docker compose up --build -d
//   node scripts/e2e.mjs
//
// Real: Nginx, Django, PostgreSQL, Redis, MinIO, JWT cookies, CSRF, rate limits.
// Not covered: GitHub's login page and Razorpay's payment window, which need your
// accounts. Test users get their JWTs from `manage.py` inside the container, so
// running this requires Docker access; the app itself has no login shortcut.
// Set RAZORPAY_WEBHOOK_SECRET in the environment to include signed webhook checks.
// All records created here belong to e2e_* users and are removed at the end.
import { execFileSync } from 'node:child_process';
import { createHmac } from 'node:crypto';
import { deflateSync, crc32 } from 'node:zlib';

const ORIGIN = process.env.E2E_ORIGIN || 'http://localhost:8080';
const WEBHOOK_SECRET = process.env.RAZORPAY_WEBHOOK_SECRET || '';
let failed = 0;

function check(name, ok, detail = '') {
  if (!ok) failed += 1;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok || !detail ? '' : `  -> ${detail}`}`);
}

function django(code) {
  const out = execFileSync('docker', ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'shell', '-v', '0', '-c', code],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] });
  return out.trim().split('\n').pop();
}

const CLEANUP = `
from market.models import User, Session, Booking, PaymentEvent
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from market.storage import client
from django.conf import settings
users = User.objects.filter(username__startswith='e2e_')
s3 = client()
for u in users:
    for o in s3.list_objects_v2(Bucket=settings.S3_BUCKET, Prefix=f'users/{u.pk}/').get('Contents', []):
        s3.delete_object(Bucket=settings.S3_BUCKET, Key=o['Key'])
Booking.objects.filter(session__creator__in=users).delete()
Session.objects.filter(creator__in=users).delete()
OutstandingToken.objects.filter(user__in=users).delete()
PaymentEvent.objects.filter(event_id__startswith='evt_e2e_').delete()
users.delete()
`;

class Browser {
  constructor(cookies = {}) { this.cookies = cookies; }
  async call(path, { method = 'GET', json, body, headers = {}, csrf = true } = {}) {
    const h = { ...headers, cookie: Object.entries(this.cookies).map(([k, v]) => `${k}=${v}`).join('; ') };
    if (json !== undefined) { h['content-type'] = 'application/json'; body = JSON.stringify(json); }
    if (csrf && this.cookies.csrftoken) h['x-csrftoken'] = this.cookies.csrftoken;
    const res = await fetch(ORIGIN + path, { method, headers: h, body, redirect: 'manual' });
    for (const line of res.headers.getSetCookie()) {
      const [name, value] = line.split(';')[0].split(/=(.*)/s);
      if (value && value !== '""') this.cookies[name] = value; else delete this.cookies[name];
    }
    const text = await res.text();
    let data = null;
    try { data = JSON.parse(text); } catch { /* not JSON */ }
    return { status: res.status, data, text, headers: res.headers };
  }
}

// Smallest useful valid PNG, built by hand so the script needs no dependencies.
function png(size = 64) {
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type), data]);
    const out = Buffer.alloc(body.length + 8);
    out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE(crc32(body), body.length + 4);
    return out;
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(size, 0); head.writeUInt32BE(size, 4); head.set([8, 2, 0, 0, 0], 8);
  const rows = Buffer.concat(Array.from({ length: size }, () => Buffer.concat([Buffer.from([0]), Buffer.alloc(size * 3, 120)])));
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}
const imageForm = (bytes, name) => { const f = new FormData(); f.append('file', new Blob([bytes]), name); return f; };

const inDays = (n) => new Date(Date.now() + n * 864e5).toISOString();
const draft = (extra) => ({ title: 'E2E session', description: 'Created by the end-to-end check.', category: 'yoga',
  starts_at: inDays(3), duration_minutes: 45, capacity: 2, price_paise: 0, published: true, ...extra });

async function main() {
  console.log('\nPhase 1-2: stack and public catalog');
  const guest = new Browser();
  check('health endpoint', (await guest.call('/api/health/')).status === 200);
  const home = await guest.call('/');
  check('SPA served with security headers', home.text.includes('id="root"') && !!home.headers.get('content-security-policy'));
  check('client route refresh loads SPA', (await guest.call('/creator')).text.includes('id="root"'));
  const catalog = await guest.call('/api/sessions/');
  check('catalog is public', catalog.status === 200 && Array.isArray(catalog.data?.results));
  const yoga = await guest.call('/api/sessions/?category=yoga');
  check('category filter', yoga.data?.results.every((s) => s.category === 'yoga'));

  console.log('\nPhase 3: JWT cookies, refresh, profile, logout');
  const tokens = JSON.parse(django(`${CLEANUP}
import json
from rest_framework_simplejwt.tokens import RefreshToken
out = {}
for name in ('creator', 'rival', 'alice', 'bob'):
    u = User.objects.create(username='e2e_' + name, display_name='E2E ' + name.title())
    u.set_unusable_password(); u.save()
    r = RefreshToken.for_user(u)
    out[name] = {'id': u.pk, 'access': str(r.access_token), 'refresh': str(r)}
print(json.dumps(out))`));
  const login = async (name) => {
    const b = new Browser({ access: tokens[name].access, refresh: tokens[name].refresh });
    await b.call('/api/auth/config/');
    return b;
  };
  const [creator, rival, alice, bob] = await Promise.all(['creator', 'rival', 'alice', 'bob'].map(login));
  check('profile is private', (await guest.call('/api/profile/')).status === 401);
  check('profile name update', (await alice.call('/api/profile/', { method: 'PATCH', json: { display_name: 'E2E Alice R.' } })).data?.display_name === 'E2E Alice R.');
  check('write without CSRF header blocked', (await alice.call('/api/profile/', { method: 'PATCH', json: { display_name: 'x' }, csrf: false })).status === 403);
  await alice.call('/api/profile/', { method: 'PATCH', json: { role: 'creator' } });
  check('role cannot be changed through profile', (await alice.call('/api/profile/')).data?.role === 'user');
  const oldRefresh = alice.cookies.refresh;
  delete alice.cookies.access; // what the browser does after 15 minutes
  const refreshed = await alice.call('/api/auth/refresh/', { method: 'POST' });
  check('refresh issues HttpOnly cookies', refreshed.status === 200 && refreshed.headers.getSetCookie().every((c) => !/^(access|refresh)=/.test(c) || /httponly/i.test(c)));
  check('refreshed login works', (await alice.call('/api/profile/')).status === 200);
  const replay = new Browser({ ...alice.cookies, refresh: oldRefresh });
  check('old refresh token rejected', (await replay.call('/api/auth/refresh/', { method: 'POST' })).status === 401);

  console.log('\nPhase 4: creator sessions');
  check('user role cannot publish', (await alice.call('/api/sessions/', { method: 'POST', json: draft() })).status === 403);
  await creator.call('/api/profile/become-creator/', { method: 'POST' });
  await rival.call('/api/profile/become-creator/', { method: 'POST' });
  const made = await creator.call('/api/sessions/', { method: 'POST', json: draft() });
  check('creator creates session', made.status === 201, made.text);
  const path = `/api/sessions/${made.data?.id}/`;
  check('creator edits session', (await creator.call(path, { method: 'PATCH', json: { title: 'E2E renamed' } })).data?.title === 'E2E renamed');
  check('another creator cannot edit', (await rival.call(path, { method: 'PATCH', json: { title: 'stolen' } })).status === 404);
  check('another creator cannot delete', (await rival.call(path, { method: 'DELETE' })).status === 404);
  const hidden = await creator.call('/api/sessions/', { method: 'POST', json: draft({ published: false }) });
  const hiddenPath = `/api/sessions/${hidden.data?.id}/`;
  check('draft hidden from public, visible to owner', (await guest.call(hiddenPath)).status === 404 && (await creator.call(hiddenPath)).status === 200);
  check('unbooked session can be deleted', (await creator.call(hiddenPath, { method: 'DELETE' })).status === 204);
  const invalid = await Promise.all([{ price_paise: -1 }, { capacity: 0 }, { starts_at: inDays(-1) }]
    .map((bad) => creator.call('/api/sessions/', { method: 'POST', json: draft(bad) })));
  check('negative price, zero capacity, past start rejected', invalid.every((r) => r.status === 400));

  console.log('\nPhase 5: booking and dashboards');
  check('creator cannot book own session', (await creator.call(`${path}book/`, { method: 'POST' })).status === 403);
  const first = await alice.call(`${path}book/`, { method: 'POST' });
  const again = await alice.call(`${path}book/`, { method: 'POST' });
  check('free booking confirmed', first.data?.booking?.status === 'confirmed', first.text);
  check('repeat booking returns the same one', again.data?.booking?.id === first.data?.booking?.id);
  const last = await creator.call('/api/sessions/', { method: 'POST', json: draft({ title: 'E2E last seat', capacity: 1 }) });
  const race = await Promise.all([alice, bob].map((b) => b.call(`/api/sessions/${last.data.id}/book/`, { method: 'POST' })));
  check('two users race for one seat: exactly one wins', race.map((r) => r.status).sort().join() === '200,400', race.map((r) => r.status).join());
  check('booked price is locked', (await creator.call(path, { method: 'PATCH', json: { price_paise: 90000 } })).status === 400);
  check('booked session cannot be deleted', (await creator.call(path, { method: 'DELETE' })).status === 400);
  const mine = await alice.call('/api/bookings/?period=active');
  check('user sees upcoming booking', mine.data?.results.some((b) => b.id === first.data.booking.id));
  const attendees = await creator.call('/api/creator/bookings/');
  check('creator sees attendee', attendees.data?.results.some((b) => b.attendee === 'E2E Alice R.'));
  check('other creator sees no attendees', (await rival.call('/api/creator/bookings/')).data?.count === 0);
  django(`from market.models import Session
from django.utils import timezone; from datetime import timedelta
Session.objects.filter(pk='${made.data.id}').update(starts_at=timezone.now()-timedelta(hours=2))`);
  check('started session moves to past bookings', (await alice.call('/api/bookings/?period=past')).data?.results.some((b) => b.id === first.data.booking.id));

  console.log('\nPhase 6: paid bookings');
  const paid = await creator.call('/api/sessions/', { method: 'POST', json: draft({ title: 'E2E paid', price_paise: 49900 }) });
  const config = (await guest.call('/api/auth/config/')).data;
  if (!config.payments_enabled) {
    check('paid booking refused clearly without Razorpay keys', (await alice.call(`/api/sessions/${paid.data.id}/book/`, { method: 'POST' })).status === 503);
  }
  if (WEBHOOK_SECRET) {
    const bookingId = django(`from market.models import Booking, Session, User
from django.utils import timezone; from datetime import timedelta
print(Booking.objects.create(user=User.objects.get(username='e2e_bob'), session=Session.objects.get(pk='${paid.data.id}'),
  status='pending', amount_paise=49900, order_id='order_e2e', hold_until=timezone.now()+timedelta(minutes=31)).pk)`);
    const send = (id, amount, secret = WEBHOOK_SECRET) => {
      const body = JSON.stringify({ entity: 'event', event: 'payment.captured', payload: { payment: { entity: {
        id: 'pay_e2e', order_id: 'order_e2e', amount, currency: 'INR', status: 'captured', amount_refunded: 0 } } } });
      const signature = createHmac('sha256', secret).update(body).digest('hex');
      return new Browser().call('/api/payments/webhook/', { method: 'POST', body,
        headers: { 'content-type': 'application/json', 'x-razorpay-signature': signature, 'x-razorpay-event-id': id } });
    };
    const statusNow = async () => (await bob.call('/api/bookings/')).data.results.find((b) => b.id === bookingId)?.status;
    check('forged browser confirmation rejected', (await bob.call('/api/payments/verify/', { method: 'POST', json: {
      razorpay_order_id: 'order_e2e', razorpay_payment_id: 'pay_e2e', razorpay_signature: '0'.repeat(64) } })).status === 400 && (await statusNow()) === 'pending');
    check('forged webhook rejected', (await send('evt_e2e_1', 49900, 'wrong')).status === 400 && (await statusNow()) === 'pending');
    check('wrong amount rejected', (await send('evt_e2e_2', 1)).status === 400 && (await statusNow()) === 'pending');
    check('signed payment confirms booking', (await send('evt_e2e_3', 49900)).status === 200 && (await statusNow()) === 'confirmed');
    check('duplicate delivery is harmless', (await send('evt_e2e_3', 49900)).status === 200 && (await statusNow()) === 'confirmed');
  } else console.log('SKIP  signed webhook checks (set RAZORPAY_WEBHOOK_SECRET)');

  console.log('\nPhase 7: private image storage');
  const up = await creator.call('/api/uploads/', { method: 'POST', body: imageForm(png(), 'holiday photo.png') });
  check('valid image accepted', up.status === 201, up.text);
  check('stored name is random, not the original', /^users\/\d+\/[0-9a-f-]{36}\.jpg$/.test(up.data?.key || ''));
  const cover = await creator.call(`/api/sessions/${last.data.id}/`, { method: 'PATCH', json: { image_key: up.data?.key } });
  const signed = cover.data?.image_url || '';
  const image = signed ? await fetch(signed) : { status: 0, headers: new Headers() };
  check('signed URL displays through proxy', image.status === 200 && image.headers.get('content-type') === 'image/jpeg', `${image.status}`);
  check('unsigned URL denied', (await fetch(signed.split('?')[0])).status === 403);
  check('bucket listing denied', (await fetch(`${ORIGIN}/ahoum-images/`)).status === 403);
  check('avatar update', !!(await creator.call('/api/profile/', { method: 'PATCH', json: { avatar_key: up.data?.key } })).data?.avatar_url);
  check('cannot use another account\'s image', (await rival.call('/api/profile/', { method: 'PATCH', json: { avatar_key: up.data?.key } })).status === 400);
  check('renamed text file rejected', (await creator.call('/api/uploads/', { method: 'POST', body: imageForm(Buffer.from('not an image'), 'x.jpg') })).status === 400);
  check('oversized file rejected', [400, 413].includes((await creator.call('/api/uploads/', { method: 'POST', body: imageForm(Buffer.alloc(5.5 * 1024 * 1024), 'big.jpg') })).status));

  console.log('\nPhase 8: rate limits and sign-out');
  const uploads = [];
  for (let i = 0; i < 11; i += 1) uploads.push((await rival.call('/api/uploads/', { method: 'POST' })).status);
  check('per-user upload limit returns 429', uploads.includes(429), uploads.join());
  check('logout', (await bob.call('/api/auth/logout/', { method: 'POST' })).status === 200 && !bob.cookies.access && !bob.cookies.refresh);
  // Let the general allowance (30 burst, refilled at 10/s) recover from this script's own traffic.
  await new Promise((done) => { setTimeout(done, 4000); });
  const pages = await Promise.all(Array.from({ length: 20 }, () => guest.call('/api/auth/config/')));
  check('20 quick page loads are not rate limited', pages.every((r) => r.status === 200));
  const logins = await Promise.all(Array.from({ length: 25 }, () => new Browser().call('/api/auth/github/start/')));
  check('sign-in flood returns 429 at the proxy', logins.some((r) => r.status === 429));
}

try {
  await main();
} catch (error) {
  failed += 1;
  console.error('ERROR', error);
} finally {
  django(CLEANUP);
}
console.log(failed ? `\n${failed} check(s) failed` : '\nAll checks passed');
process.exit(failed ? 1 : 0);
