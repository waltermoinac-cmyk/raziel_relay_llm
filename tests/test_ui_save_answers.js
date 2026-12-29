// Offline tests of the export helpers in the inline UI script.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '../static/index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const context = vm.createContext({
    window: {}, console, document: { getElementById: () => ({ addEventListener() {} }) },
});
vm.runInContext(script, context);

test('the saved file keeps the answer exactly as written', () => {
    const answer = '# Title\n\n$E = mc^2$ and `<b>`';
    assert.equal(context.exportMarkdown('What?', answer), '> What?\n\n' + answer + '\n');
});

test('a question with several lines stays in one quote', () => {
    assert.equal(context.exportMarkdown('One\r\n\r\nTwo', 'ok'), '> One\n>\n> Two\n\nok\n');
});

test('file names come from the timestamp and are always safe', () => {
    assert.equal(context.exportName('2026-01-31T15:45:00.123'), 'raziel-2026-01-31-154500');
    assert.equal(context.exportName('../../x'), 'raziel-answer');
    assert.equal(context.exportName(undefined), 'raziel-answer');
});
