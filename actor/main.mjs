// runs inside apify: gets one chat request as input, sends it once to the
// apify/openrouter proxy, and saves the answer as OUTPUT. no retries.
// the token is given by apify to the run, it is not written here
const { APIFY_TOKEN, ACTOR_DEFAULT_KEY_VALUE_STORE_ID: STORE } = process.env;
const KEY = process.env.ACTOR_INPUT_KEY || 'INPUT';
const PROXY = 'https://openrouter.apify.actor/api/v1/chat/completions';
const auth = { Authorization: `Bearer ${APIFY_TOKEN}` };
const record = (key) => `https://api.apify.com/v2/key-value-stores/${STORE}/records/${key}`;

const got = await fetch(record(KEY), { headers: auth });
if (!got.ok) throw new Error(`could not read the input: ${got.status}`);
const input = await got.json();

const res = await fetch(PROXY, {
    method: 'POST',
    headers: { ...auth, 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
});
const text = await res.text();
console.log(`the proxy answered ${res.status}`);

const saved = await fetch(record('OUTPUT'), {
    method: 'PUT',
    headers: { ...auth, 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: res.status, text }),
});
if (!saved.ok) throw new Error(`could not save the answer: ${saved.status}`);
