// Yardstick for the second project (Microsoft's eShopLegacyWebForms). Same options and output as probe.mjs.
import { chromium } from 'playwright-core'
import { execFile } from 'node:child_process'
import { promisify, parseArgs } from 'node:util'
import { writeFileSync } from 'node:fs'

const { values: o } = parseArgs({ options: { base: { type: 'string' }, db: { type: 'string' }, server: { type: 'string', default: '(localdb)\\MSSQLLocalDB' }, out: { type: 'string' } } })
const exec = promisify(execFile), tag = Date.now().toString(36).slice(-6), results = [], start = Date.now()
const sql = async q => (await exec('sqlcmd', ['-S', o.server, '-d', o.db, ...(process.env.SQLCMDUSER ? ['-C'] : ['-E']), '-f', '65001', '-h', '-1', '-W', '-s', '\t', '-b', '-Q', 'set nocount on; ' + q])).stdout.trim().split(/\r?\n/).filter(Boolean).map(l => l.split('\t'))
const q = s => "N'" + s.replaceAll("'", "''") + "'", eq = (a, b, m) => { if (String(a) !== String(b)) throw new Error(`${m}: got ${JSON.stringify(a)}, expected ${JSON.stringify(b)}`) }
const item = async name => (await sql(`select concat(cast(Price as decimal(18,2)),'/',AvailableStock,'/',RestockThreshold,'/',MaxStockThreshold,'/',CatalogBrandId,'/',CatalogTypeId,'/',Description) from Catalog where Name=${q(name)}`))[0]?.[0]
const browser = await chromium.launch({ channel: 'chrome', headless: true })
const open = async () => { const p = await (await browser.newContext({ baseURL: o.base, locale: 'en-US' })).newPage(); p.setDefaultTimeout(12000); return p }
const go = async (p, path) => { await p.goto(path); await p.waitForLoadState('networkidle').catch(() => {}) }
const text = async p => (await p.locator('body').innerText()).replace(/\s+/g, ' ')
const shows = async (p, s) => p.waitForFunction(t => document.body.innerText.replace(/\s+/g, ' ').includes(t), s, { timeout: 10000 }).catch(() => { throw new Error(`${new URL(p.url()).pathname} never shows "${s}"`) })
const button = (p, name) => p.getByRole('button', { name, exact: true })
const field = (p, label) => p.locator(`xpath=//*[normalize-space(text())="${label}"]/following::*[self::input[not(@type="hidden")] or self::textarea or self::select][1]`)
const fill = async (p, v) => { for (const [k, x] of Object.entries(v)) { const f = field(p, k); if (await f.evaluate(e => e.tagName) === 'SELECT') await f.selectOption({ label: x }); else await f.fill(x) } }
const valid = n => ({ Name: n, Description: `About ${n}`, Brand: 'Azure', Type: 'Mug', Price: '12.34', Stock: '7', Restock: '2', 'Max stock': '50' })
const t = async (part, name, fn) => { const s = Date.now(); let error = null; try { await fn() } catch (e) { error = String(e.message).split('\n')[0].slice(0, 300) } results.push({ group: 'eshop', part, name, ok: !error, error, ms: Date.now() - s }) }
const first = (await sql('select top 1 Id, Name from Catalog order by Id'))[0]

await Promise.all([
  (async () => { const p = await open()
    await t('view', 'the home page lists the first ten products in order', async () => { await go(p, '/'); const names = (await sql('select top 10 Name from Catalog order by Id')).map(r => r[0]), body = await text(p); let at = -1; for (const n of names) { const i = body.indexOf(n, at + 1); if (i < 0) throw new Error(`"${n}" is missing or out of order`); at = i } })
    await t('view', 'the pager shows the total', async () => { const n = (await sql('select count(*) from Catalog'))[0][0]; if (!/Showing 10 of \d+ products/.test(await text(p))) throw new Error(`no "Showing 10 of ${n} products"`) })
    await t('view', 'the second page shows the next products', async () => { await p.getByRole('link', { name: /Next/ }).first().click(); await shows(p, (await sql('select Name from Catalog order by Id offset 10 rows fetch next 1 rows only'))[0][0]); eq(new URL(p.url()).pathname.toLowerCase(), '/default/index/1/size/10', 'address') })
    await t('view', 'a product address opens its details', async () => { await go(p, `/Catalog/Details/${first[0]}`); await shows(p, first[1]) })
    await t('view', 'the links on the list open edit, details and delete', async () => { for (const [a, b] of [['Edit', 'Edit'], ['Details', 'Details'], ['Delete', 'Delete']]) { await go(p, '/'); await p.getByRole('link', { name: a, exact: true }).first().click(); await p.waitForURL(u => u.pathname.toLowerCase() === `/catalog/${b.toLowerCase()}/${first[0]}`) } })
    await t('view', 'the picture of a product loads', async () => { await go(p, `/Catalog/Details/${first[0]}`); if (!await p.locator('img').evaluateAll(l => l.some(i => i.naturalWidth > 50 && /\/\d+\.png|pics?/i.test(i.src)))) throw new Error('no picture') })
    await t('view', 'About and Contact open', async () => { for (const x of ['/About.aspx', '/Contact.aspx']) { const r = await p.goto(x); eq(r.status(), 200, x) } })
  })(),
  (async () => { const p = await open(), n = `Probe mug ${tag}`, m = `Probe cup ${tag}`
    await t('business', 'a new product is stored with every value', async () => { await go(p, '/Catalog/Create'); await fill(p, valid(n)); await button(p, '[ Create ]').click(); await p.waitForURL(u => u.pathname === '/'); const [b, y] = (await sql("select (select Id from CatalogBrand where Brand='Azure'),(select Id from CatalogType where Type='Mug')"))[0]; eq(await item(n), `12.34/7/2/50/${b}/${y}/About ${n}`, 'stored row') })
    await t('business', 'the new product takes the next number', async () => { const [a, b] = (await sql(`select Id,(select max(Id) from Catalog) from Catalog where Name=${q(n)}`))[0]; eq(a, b, 'id') })
    await t('business', 'an edit is stored and keeps the rest', async () => { const id = (await sql(`select Id from Catalog where Name=${q(n)}`))[0][0]; await go(p, `/Catalog/Edit/${id}`); await fill(p, { Name: m, Price: '15.5' }); await button(p, '[ Save ]').click(); await p.waitForURL(u => u.pathname === '/'); if (!(await item(m) ?? '').startsWith('15.50/7/2/50/')) throw new Error(`stored ${await item(m)}`); eq(await item(n), undefined, 'old name') })
    await t('business', 'a deleted product is gone', async () => { const id = (await sql(`select Id from Catalog where Name=${q(m)}`))[0][0]; await go(p, `/Catalog/Delete/${id}`); await shows(p, m); await button(p, '[ Delete ]').click(); await p.waitForURL(u => u.pathname === '/'); eq(await item(m), undefined, 'row') })
  })(),
  (async () => { const p = await open(); let i = 0
    for (const [what, change, message] of [['a missing name', { Name: '' }, 'The Name field is required.'], ['a negative price', { Price: '-1' }, 'The Price must be a positive number with maximum two decimals between 0 and 1 million.'], ['a price above one million', { Price: '1000001' }, 'The Price must be a positive number'], ['a price that is not a number', { Price: 'abc' }, 'The Price must be a positive number'], ['a price with three decimals', { Price: '1.234' }, 'The Price must be a positive number'], ['a stock above ten million', { Stock: '10000001' }, 'The field Stock must be between 0 and 10 million.'], ['a negative restock level', { Restock: '-1' }, 'The field Restock must be between 0 and 10 million.'], ['a fractional maximum stock', { 'Max stock': '1.5' }, 'The field Max stock must be between 0 and 10 million.']])
      await t('business', `${what} is refused`, async () => { const n = `Probe bad ${tag} ${++i}`; await go(p, '/Catalog/Create'); await fill(p, { ...valid(n), ...change }); await button(p, '[ Create ]').click(); await shows(p, message); eq((await sql(`select count(*) from Catalog where Description=${q(`About ${n}`)}`))[0][0], 0, 'rows') })
    await t('business', 'the limits themselves are accepted', async () => { const n = `Probe edge ${tag}`; await go(p, '/Catalog/Create'); await fill(p, { ...valid(n), Price: '1000000', Stock: '10000000', Restock: '0', 'Max stock': '10000000' }); await button(p, '[ Create ]').click(); await p.waitForURL(u => u.pathname === '/'); if (!(await item(n) ?? '').startsWith('1000000.00/10000000/0/10000000/')) throw new Error(`stored ${await item(n)}`) })
  })(),
])
await browser.close()
const parts = {}; for (const r of results) { const p = parts[r.part] ??= { passed: 0, all: 0 }; p.all++; p.passed += r.ok }
if (o.out) writeFileSync(o.out, JSON.stringify({ base: o.base, at: new Date().toISOString(), seconds: Math.round((Date.now() - start) / 1000), parts, results }, null, 1))
for (const r of results.filter(r => !r.ok)) console.log(`FAIL [${r.part}] ${r.name}: ${r.error}`)
console.log(`${results.filter(r => r.ok).length} of ${results.length} passed in ${Math.round((Date.now() - start) / 1000)} s`, JSON.stringify(parts))
