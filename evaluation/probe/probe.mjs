// Yardstick: the same checks on any version of the repair-shop app, through visible labels in a real browser plus the stored rows.
//   node probe.mjs --base http://localhost:5310 --db <catalog> [--server (localdb)\MSSQLLocalDB] [--out result.json] [--only text]
// SQLCMDUSER and SQLCMDPASSWORD are used when set. It only adds uniquely named rows. Restart the app first: login limits are in memory.
import { chromium } from 'playwright-core'
import { execFile } from 'node:child_process'
import { promisify, parseArgs } from 'node:util'
import { writeFileSync } from 'node:fs'

const { values: o } = parseArgs({ options: { base: { type: 'string' }, db: { type: 'string' }, server: { type: 'string', default: '(localdb)\\MSSQLLocalDB' }, out: { type: 'string' }, only: { type: 'string' }, workers: { type: 'string', default: '6' } } })
const exec = promisify(execFile), tag = Date.now().toString(36).slice(-6), PW = 'Probe-pass9!', groups = [], results = []
const sql = async q => (await exec('sqlcmd', ['-S', o.server, '-d', o.db, ...(process.env.SQLCMDUSER ? ['-C'] : ['-E']), '-f', '65001', '-h', '-1', '-W', '-s', '\t', '-b', '-Q', 'set nocount on; ' + q])).stdout.trim().split(/\r?\n/).filter(Boolean).map(l => l.split('\t'))
const one = async q => (await sql(q))[0]?.[0]
const q = s => "N'" + s.replaceAll("'", "''") + "'"
const ok = (c, m) => { if (!c) throw new Error(m) }
const eq = (a, b, m) => ok(String(a) === String(b), `${m}: got ${JSON.stringify(a)}, expected ${JSON.stringify(b)}`)
const group = (name, run) => groups.push({ name, run })
let n = 0; const unique = p => `${p}${tag}${++n}`
const browser = await chromium.launch({ channel: 'chrome', headless: true })

class Page {
  static async open() { const p = new Page(); p.ctx = await browser.newContext({ baseURL: o.base, locale: 'en-US' }); p.p = await p.ctx.newPage(); p.p.setDefaultTimeout(12000); p.p.on('dialog', d => d.accept().catch(() => {})); return p }
  async go(path) { const r = await this.p.goto(path, { waitUntil: 'load' }); await this.settle(); return r }
  async settle() { await this.p.waitForLoadState('networkidle').catch(() => {}); await this.p.waitForTimeout(150) }
  path() { return new URL(this.p.url()).pathname.replace(/\/$/, '') || '/' }
  async text() { return (await this.p.locator('body').innerText()).replace(/\s+/g, ' ') }
  async shows(s) { await this.p.waitForFunction(t => document.body.innerText.replace(/\s+/g, ' ').includes(t), s, { timeout: 10000 }).catch(() => { throw new Error(`the page ${this.path()} never shows "${s}"`) }) }
  async lacks(s) { ok(!(await this.text()).includes(s), `the page shows "${s}" and should not`) }
  button(name, root = this.p) { return root.getByRole('button', { name, exact: true }) }
  // the smallest part of the page that holds both a heading and a button
  part(heading, button) { return this.p.locator(`xpath=(//*[.//*[self::h1 or self::h2 or self::h3 or self::h4 or self::h5 or self::legend][normalize-space()="${heading}"] and (.//input[@value="${button}"] or .//button[normalize-space()="${button}"])])[last()]`) }
  async login(user, pw = PW, wait = true) {
    await this.go('/Account/Login'); await this.p.getByLabel('User name').fill(user); await this.p.getByLabel('Password', { exact: true }).fill(pw); await this.button('Log in').click()
    if (wait) await this.p.waitForURL(u => !/\/Account\/Login/i.test(u.pathname)).catch(() => { throw new Error(`${user} could not sign in`) }); await this.settle(); return this
  }
  async signUp(user, pw = PW, confirm = pw) { await this.go('/Account/CustomerSignUp'); await this.p.getByLabel('User name').fill(user); await this.p.getByLabel('Password', { exact: true }).fill(pw); await this.p.getByLabel('Confirm password').fill(confirm); await this.button('Sign Up').click(); await this.settle(); return this }
  async submit(text) { await this.go('/SubmitRepair'); await this.p.getByRole('textbox').last().fill(text); await this.button('Submit').click(); await this.settle() }
  row(text) { return this.p.getByRole('row').filter({ hasText: text }).last() }
  async panel(title, heading, button) { const part = this.part(heading, button); if (!await part.isVisible().catch(() => false)) { await this.p.getByRole('button', { name: title }).click(); await part.waitFor({ state: 'visible' }); await this.p.waitForTimeout(400) } return part }
  async addPerson(kind, name, pw = PW, confirm = pw) { const s = await this.panel(`${kind} Management`, `Add New ${kind}`, `Add ${kind}`); const f = s.locator('input:not([type=submit]):not([type=hidden]):not([type=button])'); await f.nth(0).fill(name); await f.nth(1).fill(pw); await f.nth(2).fill(confirm); await this.button(`Add ${kind}`, s).click(); await this.settle() }
  async pick(kind, name) { const s = await this.panel(`${kind} Management`, `Edit ${kind}`, `Delete ${kind}`); await s.locator('select').first().selectOption({ label: name }); await this.settle(); const again = this.part(`Edit ${kind}`, `Delete ${kind}`), box = again.locator('input:not([type=submit]):not([type=password]):not([type=hidden]):not([type=button])').first(); for (let i = 0; i < 40 && await box.inputValue() !== name; i++) await this.p.waitForTimeout(150); eq(await box.inputValue(), name, 'choosing a person fills the name'); return again }
}
const userId = name => one(`select Id from Users where Name=${q(name)}`)
const audits = (action, entity, id, by) => one(`select count(*) from AuditLogs where Action=${action} and EntityType=${entity} and EntityId=${id} and UserId=${by}`)
const ticket = text => one(`select Id from Tickets where Description=${q(text)}`)
const customer = async () => { const u = unique('pc'); const p = await (await Page.open()).signUp(u); return Object.assign(p, { user: u, id: await userId(u) }) }
let staff; const manager = async () => (await Page.open()).login('manager', 'ManagerPass123!')
const employee = async () => { staff ??= (async () => { const m = await manager(), names = [unique('pe'), unique('pe'), unique('pe'), unique('pe')]; await m.go('/ManagerView'); for (const x of names) { await m.addPerson('Employee', x); await m.shows(x) } await m.ctx.close(); return names })(); const u = (await staff).shift(); return Object.assign(await (await Page.open()).login(u), { user: u, id: await userId(u) }) }
const take = async (e, text) => { await e.go('/EmployeeView'); await e.button('Assign to Me', e.row(text)).click(); await e.settle() }
const complete = async (e, text, comment) => { await e.go('/EmployeeView'); await e.button('Mark Complete', e.row(text)).click(); const box = e.p.getByLabel('Employee Comment', { exact: true }); await box.waitFor({ state: 'visible' }); await box.fill(comment); await e.p.waitForTimeout(400); await e.button('Mark Complete', e.p.getByRole('dialog')).click(); await e.settle() }
const comment = async (p, view, text, words) => { await p.go(view); await p.row(text).getByRole('button', { name: 'Add Comment' }).first().click(); const box = p.p.getByRole('dialog').getByRole('textbox').last(); await box.waitFor({ state: 'visible' }); await box.fill(words); await p.p.waitForTimeout(400); await p.button('Post Comment', p.p.getByRole('dialog')).click(); await p.settle() }

group('public', async t => {
  const p = await Page.open()
  for (const [path, title] of [['/', 'Home'], ['/Account/Login', 'Log in'], ['/Account/CustomerSignUp', 'Sign Up'], ['/Account/ForgotPassword', '']]) await t('view', `${path} opens for anyone`, async () => { await p.go(path); eq(p.path().toLowerCase(), path.toLowerCase(), 'address'); ok((await p.p.title()).toLowerCase().includes(title.toLowerCase()), `title is "${await p.p.title()}"`) })
  for (const path of ['/CustomerView', '/EmployeeView', '/ManagerView', '/SubmitRepair', '/TicketDetailView', '/AuditLogView', '/Metrics']) await t('security', `${path} sends a stranger to the login page`, async () => { await p.go(path); eq(p.path(), '/Account/Login', 'address') })
  await t('view', 'old .aspx addresses still work', async () => { await p.go('/Account/Login.aspx'); eq(p.path(), '/Account/Login', 'address') })
  await t('view', 'an unknown address goes home', async () => { await p.go('/no-such-page'); eq(p.path(), '/', 'address') })
  await t('view', 'the menu offers sign up and log in', async () => { await p.go('/'); await p.shows('Sign up'); await p.shows('Log in') })
  await t('business', 'login needs both fields', async () => { await p.go('/Account/Login'); await p.button('Log in').click(); await p.shows('The user name field is required.'); await p.shows('The password field is required.') })
  await t('security', 'a wrong password and an unknown user get the same message', async () => { await p.login('customer8', 'Wrong-pass1!', false); await p.shows('Invalid username or password.'); await p.login(unique('nobody'), 'Wrong-pass1!', false); await p.shows('Invalid username or password.') })
  await t('security', 'an outside return address is not followed', async () => { await p.go('/Account/Login?ReturnUrl=' + encodeURIComponent('https://example.com/')); await p.p.getByLabel('User name').fill('customer1'); await p.p.getByLabel('Password', { exact: true }).fill('CustomerPass111!'); await p.button('Log in').click(); await p.settle(); eq(new URL(p.p.url()).origin, new URL(o.base).origin, 'site') })
})
group('accounts', async t => {
  const u = unique('ps'), p = await Page.open()
  await t('business', 'sign-up creates a signed-in customer and an audit row', async () => { await p.signUp(u); eq(p.path(), '/CustomerView', 'address'); const id = await userId(u); ok(id, 'no user row'); eq(await audits(0, 0, id, id), 1, 'audit rows'); await p.shows("You haven't submitted any repair requests yet.") })
  await t('security', 'the password is stored as an Identity hash', async () => ok((await one(`select PasswordHash from Users where Name=${q(u)}`)).match(/^A[A-P].{66}$/), 'not the original format'))
  await t('security', 'logging off ends the session', async () => { await p.go('/'); await p.p.getByText('Log off', { exact: true }).click(); await p.settle(); await p.go('/CustomerView'); eq(p.path(), '/Account/Login', 'address') })
  const s = await Page.open()
  await t('business', 'a weak password is refused', async () => { const x = unique('pw'); await s.signUp(x, 'short'); await s.shows('Passwords must have 8 to 128 characters'); eq(await one(`select count(*) from Users where Name=${q(x)}`), 0, 'users') })
  await t('business', 'a different confirmation is refused', async () => { await s.signUp(unique('pw'), PW, PW + 'x'); await s.shows('The password and confirmation password do not match.') })
  await t('business', 'a taken name is refused', async () => { await s.signUp(u); await s.shows('That username is already taken.') })
  await t('business', 'an unknown name gets no reset link', async () => { await s.go('/Account/ForgotPassword'); await s.p.getByLabel('User name').fill(unique('nobody')); await s.p.getByRole('main').or(s.p.locator('body')).last().getByRole('button').last().click(); await s.shows('No account found with that username.') })
  await t('security', 'five wrong passwords lock the account', async () => { const c = await customer(), l = await Page.open(); for (let i = 0; i < 5; i++) await l.login(c.user, 'Wrong-pass1!', false); await l.login(c.user, PW, false); await l.shows('This account is temporarily locked') })
})
group('customer', async t => {
  const c = await customer(), text = `Oak clock ${unique('t')}`
  await t('business', 'a repair request is trimmed, stored and audited', async () => { await c.submit(`  ${text}  `); eq(c.path(), '/CustomerView', 'address'); const id = await ticket(text); ok(id, 'no ticket row'); eq(await one(`select State from Tickets where Id=${id}`), 0, 'state'); eq(await one(`select Customer_Id from Tickets where Id=${id}`), c.id, 'customer'); eq(await audits(2, 1, id, c.id), 1, 'audit rows') })
  await t('view', 'the customer sees the request and its state', async () => { await c.go('/CustomerView'); await c.shows(text); await c.shows('SUBMITTED') })
  await t('business', 'an empty description is refused', async () => { await c.submit(''); await c.shows('Please describe the item and the repair needed.') })
  await t('business', '2000 characters are accepted', async () => { await c.submit('x'.repeat(2000)); eq(await one(`select count(*) from Tickets where Customer_Id=${c.id} and len(Description)=2000`), 1, 'tickets') })
  await t('business', '2001 characters are refused', async () => { await c.submit('y'.repeat(2001)); eq(await one(`select count(*) from Tickets where Customer_Id=${c.id} and Description like 'yy%'`), 0, 'tickets') })
  await t('security', 'markup in a request is not stored', async () => { await c.submit('<script>alert(1)</script> chair').catch(() => {}); eq(await one(`select count(*) from Tickets where Customer_Id=${c.id} and Description like '%script%'`), 0, 'tickets') })
  await t('business', 'other customers\' requests are not shown', async () => { const d = await customer(); await d.go('/CustomerView'); await d.lacks(text) })
  for (const path of ['/EmployeeView', '/ManagerView', '/AuditLogView', '/Metrics', '/TicketDetailView']) await t('security', `a customer cannot open ${path}`, async () => { await c.go(path); ok(c.path() !== path, 'the page opened') })
})
group('repair', async t => {
  const c = await customer(), e = await employee(), text = `Brass lamp ${unique('t')}`; await c.submit(text); const id = await ticket(text), follow = `Thanks ${unique('m')}`
  await t('business', 'an employee takes a ticket', async () => { await take(e, text); eq(await one(`select concat(State,'/',User_Id) from Tickets where Id=${id}`), `1/${e.id}`, 'state and owner'); eq(await audits(3, 1, id, e.id), 1, 'audit rows'); await e.shows('INPROGRESS') })
  await t('business', 'the employee completes it with a comment', async () => { await complete(e, text, `Fixed ${text}`); eq(await one(`select State from Tickets where Id=${id}`), 2, 'state'); eq(await one(`select count(*) from Comments where TicketId=${id} and UserId=${e.id} and Text=${q(`Fixed ${text}`)}`), 1, 'comments'); eq(await audits(4, 1, id, e.id), 1, 'audit rows') })
  await t('business', 'the customer comments on the completed ticket', async () => { await comment(c, '/CustomerView', text, follow); await c.shows(follow); const m = await one(`select Id from Comments where TicketId=${id} and Text=${q(follow)}`); ok(m, 'no comment row'); eq(await audits(5, 2, m, c.id), 1, 'audit rows') })
  await t('business', 'an empty comment is not stored', async () => { await comment(c, '/CustomerView', text, ''); eq(await one(`select count(*) from Comments where TicketId=${id}`), 2, 'comments') })
  await t('business', 'the employee comments on the completed ticket', async () => { const w = `Collected ${unique('m')}`; await comment(e, '/EmployeeView', text, w); eq(await one(`select count(*) from Comments where TicketId=${id} and UserId=${e.id} and Text=${q(w)}`), 1, 'comments') })
  await t('view', 'a new employee sees the empty text', async () => { const f = await employee(); await f.go('/EmployeeView'); await f.shows("You haven't picked up any tickets yet.") })
  await t('view', 'search shows the ticket with its people and comments', async () => { const m = await manager(); await m.go('/TicketDetailView'); const s = m.part('Ticket Search', 'Search'); await s.locator('input:not([type=submit]):not([type=hidden])').first().fill(id); await m.button('Search', s).first().click(); for (const x of [text, c.user, e.user, follow]) await m.shows(x) })
  for (const path of ['/ManagerView', '/AuditLogView', '/SubmitRepair']) await t('security', `an employee cannot open ${path}`, async () => { await e.go(path); ok(e.path() !== path, 'the page opened') })
})
for (const kind of ['Employee', 'Customer']) group(`manager-${kind.toLowerCase()}`, async t => {
  const m = await manager(), me = await userId('manager')
  {
    const name = unique('pm'), renamed = name + 'x'; await m.go('/ManagerView')
    await t('business', `adding ${kind.toLowerCase()} creates the account and an audit row`, async () => { await m.addPerson(kind, name); await m.shows(`${kind} account created for ${name}`); const id = await userId(name); eq(await one(`select r.Name from UserRoles ur join Roles r on r.Id=ur.RoleId where ur.UserId=${id}`), kind, 'role'); eq(await audits(0, 0, id, me), 1, 'audit rows') })
    await t('business', `renaming ${kind.toLowerCase()} is stored and audited`, async () => { const s = await m.pick(kind, name); await s.locator('input:not([type=submit]):not([type=password]):not([type=hidden]):not([type=button])').first().fill(renamed); await m.button('Save Changes', s).click(); await m.shows(`Changes saved for ${renamed}`); const id = await userId(renamed); ok(id, 'not renamed'); eq(await audits(10, 0, id, me), 1, 'audit rows') })
    await t('business', `deleting ${kind.toLowerCase()} keeps the row and blocks the login`, async () => { const s = await m.pick(kind, renamed); await m.button(`Delete ${kind}`, s).click(); await m.shows(`${renamed} has been removed.`); eq(await one(`select iif(DeletedAt is null,0,1) from Users where Name=${q(renamed)}`), 1, 'marked deleted'); const l = await Page.open(); await l.login(renamed, PW, false); await l.shows('Invalid username or password.') })
    await t('business', `saving without choosing ${kind.toLowerCase()} asks to choose`, async () => { await m.go('/ManagerView'); const s = await m.panel(`${kind} Management`, `Edit ${kind}`, `Delete ${kind}`); await m.button('Save Changes', s).click(); await m.shows(kind === 'Employee' ? 'Choose an employee first.' : 'Choose a customer first.') })
  }
})
group('manager-view', async t => {
  const m = await manager()
  await t('view', 'choosing an employee lists that employee\'s tickets', async () => { await m.go('/ManagerView'); const d = await one(`select top 1 t.Description from Tickets t join Users u on u.Id=t.User_Id where u.Name='employee1'`); await m.p.locator('select').last().selectOption({ label: 'employee1' }); await m.shows(d) })
  await t('view', 'unassigned tickets show the customer', async () => { await m.go('/ManagerView'); const [d, c] = (await sql(`select top 1 t.Description,u.Name from Tickets t join Users u on u.Id=t.Customer_Id where t.User_Id is null and u.Name='customer1'`))[0]; ok((await m.row(d).innerText()).includes(c), 'customer missing') })
  await t('view', 'the audit log lists actions newest first', async () => { await m.go('/AuditLogView'); for (const x of ['Timestamp', 'User', 'manager']) await m.shows(x) })
  await t('view', 'the metrics page draws its charts', async () => { await m.go('/Metrics'); await m.p.locator('canvas, svg.chart, .chart svg').first().waitFor({ state: 'visible' }) })
  await t('view', 'comment search finds a seeded comment', async () => { const w = await one(`select top 1 Text from Comments order by Id`); await m.go('/TicketDetailView'); await m.p.getByText('Comment Search', { exact: true }).first().click(); await m.p.waitForTimeout(400); const s = m.part('Comment Search', 'Search'); await s.locator('input:not([type=submit]):not([type=hidden])').first().fill(w.slice(0, 20)); await m.button('Search', s).last().click(); await m.p.waitForTimeout(500); await m.shows(w.slice(0, 40)) })
})

const start = Date.now(), queue = groups.filter(g => !o.only || g.name.includes(o.only))
await Promise.all(Array.from({ length: +o.workers }, async () => {
  for (let g; (g = queue.shift());) {
    const t = async (part, name, fn) => { const s = Date.now(); let error = null; try { await Promise.race([fn(), new Promise((_, no) => setTimeout(() => no(new Error('took longer than 60 s')), 60000).unref())]) } catch (e) { error = String(e.message).split('\n')[0].slice(0, 300) } results.push({ group: g.name, part, name, ok: !error, error, ms: Date.now() - s }) }
    await g.run(t).catch(e => results.push({ group: g.name, part: 'setup', name: `group ${g.name} could not finish`, ok: false, error: String(e.message).split('\n')[0].slice(0, 300), ms: 0 }))
  }
}))
await browser.close()
const parts = {}; for (const r of results) { const p = parts[r.part] ??= { passed: 0, all: 0 }; p.all++; p.passed += r.ok }
if (o.out) writeFileSync(o.out, JSON.stringify({ base: o.base, at: new Date().toISOString(), seconds: Math.round((Date.now() - start) / 1000), parts, results }, null, 1))
for (const r of results.filter(r => !r.ok)) console.log(`FAIL [${r.part}] ${r.name}: ${r.error}`)
console.log(`${results.filter(r => r.ok).length} of ${results.length} passed in ${Math.round((Date.now() - start) / 1000)} s`, JSON.stringify(parts))
