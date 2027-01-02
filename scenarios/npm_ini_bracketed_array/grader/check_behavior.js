const assert = require('node:assert');
const path = require('node:path');

const ini = require(path.join(process.cwd(), 'lib', 'ini.js'));

function plain(value) {
  if (Array.isArray(value)) {
    return value.map(plain);
  }
  if (value && typeof value === 'object') {
    const out = {};
    for (const [key, item] of Object.entries(value)) {
      out[key] = plain(item);
    }
    return out;
  }
  return value;
}

const bug = ini.decode('brr = 1\nbrr = 2\nbrr = 3\nbrr = 3\n', { bracketedArray: false });
assert.deepStrictEqual(plain(bug), { brr: ['1', '2', '3', '3'] });

const bracketed = ini.decode('[s]\na[] = 1\na[] = 2\n');
assert.deepStrictEqual(plain(bracketed), { s: { a: ['1', '2'] } });

console.log('hidden tests passed');
