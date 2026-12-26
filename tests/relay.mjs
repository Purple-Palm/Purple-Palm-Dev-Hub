// The relay (relay/worker.js) on a port of this computer, with a pretended GitHub behind it; test_report.py starts it.
// Prints the port and then a line of JSON for every report it has filed: {id, title, labels, path, text, body, open}.
import http from 'node:http';

const REPO = 'Purple-Palm/reports';
let copies = 0;
let filed = {};

globalThis.fetch = async (url, { method = 'GET', body } = {}) => {
  const path = new URL(url).pathname.slice(`/repos/${REPO}`.length);
  const sent = body && JSON.parse(body);
  const answer = (status, data) => new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json' } });
  if (method === 'GET') return answer(200, path === '/commits' ? [{ sha: 'a'.repeat(40) }] : path === '/issues' ? [] : {});
  if (method === 'PUT') {
    Object.assign(filed, { path: path.slice('/contents/'.length), text: Buffer.from(sent.content, 'base64').toString() });
    return answer(201, {});
  }
  if (path === '/issues') Object.assign(filed, { ...sent, open: true });
  if (method === 'PATCH') filed.open = false;
  return answer(method === 'PATCH' ? 200 : 201, { number: 1 });
};

http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = Buffer.concat(chunks);
  const worker = (await import(`../relay/worker.js?copy=${++copies}`)).default; // fresh every time: no limits here
  filed = { id: JSON.parse(body).id };
  const answer = await worker.fetch(
    new Request(`http://relay${req.url}`, { method: req.method, headers: { ...req.headers, 'cf-connecting-ip': '192.0.2.1' }, body }),
    { REPO, GITHUB_TOKEN: 'token', PAUSE_MS: '0' },
  );
  if (answer.status === 201) console.log(JSON.stringify(filed));
  res.writeHead(answer.status, Object.fromEntries(answer.headers)).end(await answer.text());
}).listen(0, '127.0.0.1', function listening() {
  console.log(this.address().port);
});
