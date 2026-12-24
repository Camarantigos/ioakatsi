// node src/markdown.test.ts
import assert from 'node:assert/strict';
import { asWritten } from './markdown.ts';

assert.equal(asWritten('- Καλημέρα, είπε.'), '\\- Καλημέρα, είπε.');          // dialogue dash is text, not a list
assert.equal(asWritten('1. Πρώτο'), '1\\. Πρώτο');                            // numbering is text
assert.equal(asWritten('    στίχος'), '\u00a0\u00a0\u00a0\u00a0στίχος');     // indent kept, not a code block
assert.equal(asWritten('<h2 style="x">  Τίτλος</h2>'), '<h2 style="x">  Τίτλος</h2>'); // HTML untouched
assert.equal(asWritten('## Υπότιτλος\n![εικόνα](/uploads/a.jpg)'), '## Υπότιτλος\n![εικόνα](/uploads/a.jpg)');
assert.equal(asWritten('-λέξη'), '-λέξη');                                    // no space after dash: unchanged
console.log('markdown.test: ok');
