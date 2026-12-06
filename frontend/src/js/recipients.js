const EMAIL_PATTERN = /[^\s<>,;"']+@[^\s<>,;"']+\.[^\s<>,;"']+/;

// One recipient per line. Accepts "jan@firma.cz", "Jan Novák <jan@firma.cz>",
// "Jan Novák, jan@firma.cz" or "jan@firma.cz; Jan Novák".
// Returns valid unique recipients and the line numbers without an email.
export function parseRecipients(text) {
  const recipients = [];
  const invalidLines = [];
  const seen = new Set();

  text.split(/\r?\n/).forEach((rawLine, index) => {
    const line = rawLine.trim();
    if (!line) return;

    const email = line.match(EMAIL_PATTERN)?.[0];
    if (!email) {
      invalidLines.push(index + 1);
      return;
    }

    const key = email.toLowerCase();
    if (seen.has(key)) return;
    seen.add(key);

    recipients.push({ name: extractName(line, email), email });
  });

  return { recipients, invalidLines };
}

// Falls back to the part before "@" so the API does not use a placeholder name.
function extractName(line, email) {
  const name = line
    .replace(email, "")
    .replace(/[<>,;"]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return name || email.split("@")[0];
}
