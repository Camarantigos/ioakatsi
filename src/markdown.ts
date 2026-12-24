/**
 * Keep literary text as the author typed it: leading spaces stay as indentation (not a code block),
 * and lines starting "- ", "* " or "1. " (dialogue, numbering) stay text (not lists). HTML lines are untouched.
 */
export function asWritten(md: string) {
  return md
    .split('\n')
    .map(line => {
      if (/^\s*</.test(line)) return line;
      const indent = line.match(/^[ \t]+/)?.[0] ?? '';
      const rest = line.slice(indent.length).replace(/^([-+*])(?=\s)/, '\\$1').replace(/^(\d+)([.)])(?=\s)/, '$1\\$2');
      return '\u00a0'.repeat(indent.replace(/\t/g, '    ').length) + rest;
    })
    .join('\n');
}
