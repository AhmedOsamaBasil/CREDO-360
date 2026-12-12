/* One serial activation of the history-12 recovery paths. */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const zlib = require('node:zlib');
const {spawnSync} = require('node:child_process');
const {isDeepStrictEqual} = require('node:util');
const {session, runtime, hash, requireNewOutsideRepo, validateEntry} = require('../wu_playback/measure.cjs');
const plan = path.join(__dirname, 'results/plan_v1');
const save = (p, value) => fs.writeFileSync(p, JSON.stringify(value), {flag:'wx'});

// The frozen page uses positive sleeps only to pace requests. Avoid the
// fractional-millisecond truncation of setTimeout; still audit observed gaps.
function guardCadence() {
  const original = window.setTimeout.bind(window);
  window.setTimeout = (fn, ms, ...args) =>
    original(fn, ms > 0 ? Math.ceil(ms)+2 : ms, ...args);
}

function isolated(browser) {
  return {
    version: () => browser.version(),
    async newContext(options) {
      const context = await browser.newContext(options);
      await context.addInitScript(guardCadence);
      return context;
    }
  };
}

async function main() {
  const args = process.argv.slice(2);
  const modulePath = process.env.PLAYWRIGHT_MODULE, executable = process.env.PLAYER_BROWSER;
  const [activate, media, target] = args;
  if (args.length !== 3 || !modulePath || !executable || !process.env.WU_PYTHON)
    throw Error('Require activation digest, private root, new output and isolated runtime');
  const output = requireNewOutsideRepo(target, media);
  const registration = fs.readFileSync(path.join(plan, 'registration.json'));
  const reg = JSON.parse(registration);
  const current = runtime(executable, modulePath);
  if (hash(registration) !== activate || !isDeepStrictEqual(current, reg.runtime))
    throw Error('Activation/runtime mismatch');
  const checked = spawnSync(process.env.WU_PYTHON, ['-m','wu_certified.plan','--private',media,
    '--activate',activate], {cwd:path.resolve(__dirname,'..'),encoding:'utf8',windowsHide:true});
  if (checked.status !== 0) throw Error('Read-only plan/media preflight failed');
  const preflight = JSON.parse(checked.stdout);
  const raw = fs.readFileSync(path.join(plan, 'delivery.json'));
  const entries = JSON.parse(raw);
  if (hash(raw) !== reg.delivery_sha256 || entries.length !== 98 ||
      preflight.registration_sha256 !== activate || preflight.delivery_sha256 !== hash(raw))
    throw Error('Delivery binding changed');
  for (const e of entries) validateEntry(e);
  fs.mkdirSync(output);
  save(path.join(output, 'metadata.json'), {preflight, runtime:current, automatic_retries:0});
  const completion = [];
  let browser;
  try {
    browser = await require(modulePath).chromium.launch({executablePath:executable, headless:true,args:current.args});
    const player = isolated(browser);
    for (const e of entries) {
      let row;
      try {
        row = await session(player, e, media);
      } catch (err) {
        const {index,case_id,repetition,control} = e;
        row = {index,case_id,repetition,control,status:'failed',error:String(err)};
      }
      const name = 'session_'+String(e.index).padStart(3,'0')+'.json.gz';
      fs.writeFileSync(path.join(output,name),zlib.gzipSync(JSON.stringify(row)),{flag:'wx'});
      const result = {index:e.index,status:row.status,sha256:hash(fs.readFileSync(path.join(output,name)))};
      completion.push(result);
      console.log(JSON.stringify(result));
      await new Promise(resolve => setTimeout(resolve,250));
    }
    save(path.join(output,'completion.json'), completion);
  } catch (err) {
    save(path.join(output,'incomplete.json'), {completion,error:String(err)});
    throw err;
  } finally {
    if (browser) await browser.close();
  }
}
if (require.main === module) main().catch(e => {console.error(String(e));process.exitCode=1;});
module.exports = {guardCadence};
