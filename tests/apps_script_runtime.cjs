const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../docs/templates/apps-script/SheetTarget.gs'), 'utf8');
const binding = { environment: 'test', scriptId: 'test-script', spreadsheetId: 'test-file' };
const properties = { APP_ENV: 'test', SPREADSHEET_ID: 'test-file' };
const opens = [];
const context = vm.createContext({
  RELEASE_TARGET: binding,
  ScriptApp: { getScriptId: () => 'test-script' },
  PropertiesService: { getScriptProperties: () => ({ getProperty: key => properties[key] }) },
  SpreadsheetApp: { openById: id => opens.push(id) },
});
vm.runInContext(source, context);

for (const [key, value] of [['APP_ENV', 'production'], ['SPREADSHEET_ID', 'live-file'], ['SPREADSHEET_ID', null]]) {
  const original = properties[key];
  properties[key] = value;
  assert.throws(() => vm.runInContext('openReleaseSpreadsheet_()', context), /configuration/);
  properties[key] = original;
}
binding.scriptId = 'production-script';
assert.throws(() => vm.runInContext('openReleaseSpreadsheet_()', context), /configuration/);
binding.scriptId = 'test-script';
assert.throws(() => vm.runInContext('openReleaseSpreadsheet_({getId: () => "live-file"})', context), /another file/);
assert.deepEqual(opens, []);
vm.runInContext('openReleaseSpreadsheet_({getId: () => "test-file"})', context);
assert.deepEqual(opens, ['test-file']);
